"""Offers the owner's cloud as a place for Home Assistant's own backups. Home Assistant encrypts them before they get here."""

from collections.abc import AsyncIterator, Callable, Coroutine
import functools
import json
import logging
import re
from typing import Any

from homeassistant.components.backup import AgentBackup, BackupAgent, BackupAgentError, BackupNotFound
from homeassistant.core import HomeAssistant, callback

from .cloud import Cloud, problem
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
LISTENERS = f"{DOMAIN}_backup_listeners"
PART = 20 * 2**20  # a whole part is held in memory
READ = 64 * 1024


async def async_get_backup_agents(hass: HomeAssistant, **kwargs: Any) -> list[BackupAgent]:
    manager = hass.data.get(DOMAIN)
    return [CloudAgent(manager.cloud)] if manager and manager.cloud else []


@callback
def async_register_backup_agents_listener(hass: HomeAssistant, *, listener: Callable[[], None], **kwargs: Any) -> Callable[[], None]:
    listeners = hass.data.setdefault(LISTENERS, [])
    listeners.append(listener)
    return lambda: listeners.remove(listener)


@callback
def tell(hass: HomeAssistant) -> None:
    """The cloud was added, changed or removed."""
    for listener in list(hass.data.get(LISTENERS, [])):
        listener()


def guarded(func):
    @functools.wraps(func)
    async def run(self, *args, **kwargs):
        try:
            return await func(self, *args, **kwargs)
        except BackupAgentError:
            raise
        except Exception as err:
            self.cloud.error = problem(err)
            raise BackupAgentError(f"The cloud refused: {err}") from err

    return run


class CloudAgent(BackupAgent):
    domain = DOMAIN

    def __init__(self, cloud: Cloud) -> None:
        super().__init__()
        self.cloud = cloud
        self.name = f"{cloud.name} ({cloud.bucket})"
        self.unique_id = "cloud"

    async def _all(self) -> dict[str, AgentBackup]:
        out = {}
        for card in await self.cloud.cards():
            try:
                backup = AgentBackup.from_dict(card)
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Skipped a backup description that Home Assistant cannot read")
                continue
            out[backup.backup_id] = backup
        self.cloud.seen([b.date for b in out.values()])
        return out

    async def _one(self, backup_id: str) -> AgentBackup:
        if backup := (await self._all()).get(backup_id):
            return backup
        raise BackupNotFound(f"Backup {backup_id} not found")

    @guarded
    async def async_list_backups(self, **kwargs: Any) -> list[AgentBackup]:
        return list((await self._all()).values())

    @guarded
    async def async_get_backup(self, backup_id: str, **kwargs: Any) -> AgentBackup:
        return await self._one(backup_id)

    @guarded
    async def async_download_backup(self, backup_id: str, **kwargs: Any) -> AsyncIterator[bytes]:
        await self._one(backup_id)
        client = await self.cloud.client()
        got = await client.get_object(Bucket=self.cloud.bucket, Key=self.cloud.key(f"{backup_id}.tar"))

        async def chunks() -> AsyncIterator[bytes]:
            async with got["Body"] as body:
                while data := await body.read(READ):
                    yield data

        return chunks()

    @guarded
    async def async_delete_backup(self, backup_id: str, **kwargs: Any) -> None:
        await self._one(backup_id)
        # the description goes last: if the first step fails, the backup stays in the list and can be erased again
        await self.cloud.erase(f"{backup_id}.tar")
        await self.cloud.erase(f"{backup_id}.json")
        await self._all()

    @guarded
    async def async_upload_backup(
        self, *, open_stream: Callable[[], Coroutine[Any, Any, AsyncIterator[bytes]]], backup: AgentBackup, on_progress: Callable[..., None] | None = None, **kwargs: Any
    ) -> None:
        if not re.fullmatch(r"[\w-]+", backup.backup_id):
            raise BackupAgentError("This backup has an unusual id")
        client = await self.cloud.client()
        where = {"Bucket": self.cloud.bucket, "Key": self.cloud.key(f"{backup.backup_id}.tar")}
        upload, parts, sent, buffer = None, [], 0, bytearray()

        async def send(data: bytes) -> None:
            nonlocal sent
            number = len(parts) + 1
            done = await client.upload_part(**where, UploadId=upload, PartNumber=number, Body=data)
            parts.append({"PartNumber": number, "ETag": done["ETag"]})
            sent += len(data)
            if on_progress:
                on_progress(bytes_uploaded=sent)

        try:
            async for chunk in await open_stream():
                buffer.extend(chunk)
                while len(buffer) >= PART:
                    if upload is None:
                        upload = (await client.create_multipart_upload(**where))["UploadId"]
                    await send(bytes(buffer[:PART]))
                    del buffer[:PART]
            if upload is None:
                await client.put_object(**where, Body=bytes(buffer))
            else:
                if buffer:
                    await send(bytes(buffer))
                await client.complete_multipart_upload(**where, UploadId=upload, MultipartUpload={"Parts": parts})
        except BaseException:
            if upload is not None:
                try:
                    await client.abort_multipart_upload(**where, UploadId=upload)  # unfinished parts cost money
                except Exception:  # noqa: BLE001
                    _LOGGER.warning("An unfinished upload may still be in the cloud")
            raise
        await client.put_object(Bucket=self.cloud.bucket, Key=self.cloud.key(f"{backup.backup_id}.json"), Body=json.dumps(backup.as_dict()).encode())
        await self._all()
