"""Backups in a cloud of the owner's choice: any storage that speaks S3, such as STRG, Backblaze B2 or a MinIO at home.

The library is installed only in a home that turns this on. A cloud that does not answer never stops the home from starting.
"""

import asyncio
import importlib
import ipaddress
import json
import logging
import re
from urllib.parse import urlparse

from homeassistant.requirements import async_process_requirements

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
LIBRARY = "aiobotocore>=3.0.0"


def good_address(url: str) -> bool:
    """https everywhere; plain http only for a machine inside the home."""
    parts = urlparse(url)
    if not parts.hostname or parts.username or parts.query or parts.path.strip("/"):
        return False
    if parts.scheme == "https":
        return True
    try:
        return parts.scheme == "http" and ipaddress.ip_address(parts.hostname).is_private
    except ValueError:
        return False


def region(url: str) -> str:
    """S3 signs the region into each request, and most addresses name it: s3.eu-central-1.strg.net."""
    found = re.match(r"s3[.-]([a-z]{2,}-[a-z]+-\d+)\.", urlparse(url).hostname or "")
    return found[1] if found else "us-east-1"


def problem(err: Exception) -> str:
    """One word for what went wrong; the same words are used by the settings form."""
    status = getattr(err, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
    if status == 404:
        return "no_bucket"
    if status in (400, 401, 403):
        return "bad_key"
    return "no_cloud"


class Cloud:
    """The storage of one home."""

    def __init__(self, hass, options: dict) -> None:
        self.hass, self.options = hass, options
        self.bucket, self.folder = options["bucket"], options["folder"]
        self.name = urlparse(options["endpoint"]).hostname
        self.last: str | None = None
        self.count: int | None = None
        self.error: str | None = None
        self._client = self._context = None
        self._lock = asyncio.Lock()

    def key(self, name: str) -> str:
        return f"{self.folder}/{name}"

    async def client(self):
        async with self._lock:
            if self._client is None:
                await async_process_requirements(self.hass, DOMAIN, [LIBRARY])
                load = self.hass.async_add_executor_job
                session = await load(importlib.import_module, "aiobotocore.session")
                config = await load(importlib.import_module, "aiobotocore.config")
                self._context = session.AioSession().create_client(
                    "s3",
                    endpoint_url=self.options["endpoint"],
                    region_name=region(self.options["endpoint"]),
                    aws_access_key_id=self.options["key"],
                    aws_secret_access_key=self.options["secret"],
                    config=config.AioConfig(
                        warm_up_loader_caches=True, s3={"addressing_style": "path"}, connect_timeout=20, read_timeout=120, retries={"mode": "standard", "max_attempts": 4}
                    ),
                )
                self._client = await self._context.__aenter__()
            return self._client

    async def close(self) -> None:
        if self._context is not None:
            context, self._context, self._client = self._context, None, None
            await context.__aexit__(None, None, None)

    async def check(self) -> str | None:
        """Write, read and erase one small file, so that a key with too few rights is found now and not at the first backup."""
        try:
            client = await self.client()
            await client.head_bucket(Bucket=self.bucket)
            await client.put_object(Bucket=self.bucket, Key=self.key("test.txt"), Body=b"Kay Premium")
            got = await client.get_object(Bucket=self.bucket, Key=self.key("test.txt"))
            await got["Body"].read()
            await self.erase("test.txt")
        except Exception as err:  # noqa: BLE001 - every failure becomes one line on the form
            _LOGGER.warning("The cloud did not pass the check: %s", err)
            return problem(err)
        return None

    async def erase(self, name: str) -> None:
        """Erase a file and its older versions. STRG keeps, and bills, every version until it is erased by its number."""
        client, key = await self.client(), self.key(name)
        try:
            pages = [page async for page in client.get_paginator("list_object_versions").paginate(Bucket=self.bucket, Prefix=key)]
        except Exception as err:  # noqa: BLE001
            if getattr(err, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") not in (400, 405, 501):
                raise
            pages = []  # this storage has no versions
        found = [v["VersionId"] for page in pages for kind in ("Versions", "DeleteMarkers") for v in page.get(kind, []) if v["Key"] == key and v.get("VersionId")]
        if not found:
            await client.delete_object(Bucket=self.bucket, Key=key)
        for version in found:
            await client.delete_object(Bucket=self.bucket, Key=key, VersionId=version)

    async def cards(self) -> list[dict]:
        """The description saved beside each backup."""
        client, out = await self.client(), []
        async for page in client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=self.folder + "/"):
            for item in page.get("Contents", []):
                if item["Key"].endswith(".json"):
                    got = await client.get_object(Bucket=self.bucket, Key=item["Key"])
                    try:
                        out.append(json.loads(await got["Body"].read()))
                    except ValueError:
                        _LOGGER.warning("Skipped a damaged backup description: %s", item["Key"])
        return out

    def seen(self, dates: list[str]) -> None:
        self.error, self.count, self.last = None, len(dates), max(dates, default=None)
