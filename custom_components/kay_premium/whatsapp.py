"""WhatsApp through Meta's official Cloud API: messages from allowed numbers only."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
import hashlib
import hmac
import json
import logging
import re
import time
from typing import TYPE_CHECKING

from aiohttp import ClientError, ClientTimeout
from aiohttp.web import Request, Response

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import NoURLAvailableError

from .const import DOMAIN
from .voice import MAX_BYTES, transcribe

if TYPE_CHECKING:
    from . import Manager
    from .assistant import Assistant

_LOGGER = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com/v23.0"
MEDIA = "https://lookaside.fbsbx.com/"  # the only place the access token may follow a file to
DEAF = {
    "none": "Mesaj vwa poko regle. Ekri mesaj la.",
    "language": "Motè vwa a pa konprann lang sa a. Ekri mesaj la.",
    "failed": "Mwen pa tande mesaj la byen. Eseye ankò, oswa ekri l.",
}
TIMEOUT = ClientTimeout(total=20)
# Meta resends undelivered messages for days. An old "turn everything off" must not run late.
MAX_AGE = 300


def numbers(text: str) -> list[str]:
    """Phone numbers as WhatsApp writes them: digits only, with the country code."""
    return [d for part in re.split(r"[,;\n]", text) if (d := re.sub(r"\D", "", part).removeprefix("00"))]


async def callback_url(hass: HomeAssistant, webhook_id: str) -> str | None:
    """The public address Meta must call, or None when this home has none."""
    if "cloud" in hass.config.components:
        from homeassistant.components import cloud  # noqa: PLC0415 - only present with Home Assistant Cloud

        if cloud.async_active_subscription(hass):
            try:
                return await cloud.async_get_or_create_cloudhook(hass, webhook_id)
            except cloud.CloudNotAvailable:
                pass
    try:
        url = webhook.async_generate_url(hass, webhook_id, allow_internal=False, allow_ip=False)
    except NoURLAvailableError:
        return None
    return url if url.startswith("https://") else None


async def check_account(hass: HomeAssistant, phone_id: str, token: str) -> str | None:
    """Ask Meta about the number. Returns an error key, or None when it works."""
    try:
        async with async_get_clientsession(hass).get(
            f"{GRAPH}/{phone_id}", params={"fields": "display_phone_number"}, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT
        ) as answer:
            if answer.status == 200:
                return None
            return "invalid_auth" if answer.status in (400, 401, 403, 404) else "cannot_connect"
    except (ClientError, TimeoutError):
        return "cannot_connect"


class WhatsApp:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, manager: Manager, assistant: Assistant) -> None:
        self.hass, self.entry, self.manager, self.assistant = hass, entry, manager, assistant
        self.phone_id, self.token, self.secret = (entry.options[k] for k in ("phone_id", "token", "secret"))
        self.allowed = set(entry.options["numbers"])
        self.seen: OrderedDict[str, None] = OrderedDict()
        self.talks: dict[str, str | None] = {}
        self.locks = {n: asyncio.Lock() for n in self.allowed}
        self.error: str | None = None

    def start(self) -> None:
        hook = self.entry.data["webhook_id"]
        webhook.async_register(self.hass, DOMAIN, "Kay Premium WhatsApp", hook, self.receive, allowed_methods=["GET", "POST"])
        self.entry.async_on_unload(lambda: webhook.async_unregister(self.hass, hook))

    async def receive(self, hass: HomeAssistant, webhook_id: str, request: Request) -> Response:
        if request.method == "GET":
            ours = self.entry.data["verify_token"].encode()
            if request.query.get("hub.mode") == "subscribe" and hmac.compare_digest(request.query.get("hub.verify_token", "").encode(), ours):
                return Response(text=request.query.get("hub.challenge", ""))
            return Response(status=403)
        body = await request.read()
        good = "sha256=" + hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(request.headers.get("X-Hub-Signature-256", "").encode(), good.encode()):
            _LOGGER.warning("Refused a WhatsApp call with a wrong signature. Check the app secret")
            return Response(status=401)
        try:
            found = [
                message
                for entry in json.loads(body).get("entry", [])
                for change in entry.get("changes", [])
                if change.get("value", {}).get("metadata", {}).get("phone_number_id") == self.phone_id
                for message in change["value"].get("messages", [])
            ]
        except (ValueError, AttributeError, TypeError):
            return Response(status=400)
        for message in found:
            if self.accept(message):
                # answer Meta at once; the AI can take longer than it waits
                self.entry.async_create_background_task(hass, self.handle(message), "kay_premium_whatsapp")
        return Response()

    def accept(self, message: dict) -> bool:
        key, sender = message.get("id"), message.get("from")
        if not key or key in self.seen:
            return False
        self.seen[key] = None
        while len(self.seen) > 500:
            self.seen.popitem(last=False)
        if sender not in self.allowed:
            _LOGGER.warning("Ignored a WhatsApp message from a number that is not allowed, ending in %s", str(sender)[-4:])
            return False
        try:
            return time.time() - int(message["timestamp"]) < MAX_AGE
        except (KeyError, ValueError):
            return False

    async def handle(self, message: dict) -> None:
        sender = message["from"]
        async with self.locks[sender]:
            t = self.manager.t
            if message.get("type") == "text":
                text, heard = message["text"]["body"][:1000], ""
            elif message.get("type") == "audio":
                text, why = await self.listen(message["audio"].get("id", ""))
                if not text:
                    await self.send(sender, t(DEAF[why]))
                    return
                # show what was heard: a wrong word must be easy to notice
                heard = f"🎤 «{text}»\n"
            else:
                await self.send(sender, t("Mwen ka li mesaj tèks ak mesaj vwa sèlman."))
                return
            try:
                result = await self.assistant.answer(text, self.talks.get(sender), Context())
            except Exception:  # noqa: BLE001 - the person must hear that it failed
                _LOGGER.exception("A WhatsApp request failed")
                await self.send(sender, t("Gen yon pwoblèm. Lòd la ka pa fèt."))
                return
            self.talks[sender] = result["conversation_id"]
            self.manager.note(f"Mesaj WhatsApp soti nan …{sender[-4:]}.")
            self.manager.save()
            await self.send(sender, heard + result["reply"])

    async def listen(self, media_id: str) -> tuple[str | None, str]:
        """Fetch a voice message from Meta and turn it into words. The sound is not kept."""
        if not media_id.isdigit():
            return None, "failed"
        session, headers = async_get_clientsession(self.hass), {"Authorization": f"Bearer {self.token}"}
        try:
            async with session.get(f"{GRAPH}/{media_id}", headers=headers, timeout=TIMEOUT) as answer:
                info = await answer.json()
            if int(info.get("file_size", 0)) > MAX_BYTES or not str(info.get("url", "")).startswith(MEDIA):
                return None, "failed"
            async with session.get(info["url"], headers=headers, timeout=TIMEOUT) as answer:
                if answer.status != 200:
                    return None, "failed"
                data = await answer.content.read(MAX_BYTES + 1)
                while len(data) <= MAX_BYTES and (more := await answer.content.read(MAX_BYTES)):
                    data += more
        except (ClientError, TimeoutError, ValueError, TypeError, AttributeError):
            return None, "failed"
        return await transcribe(self.hass, self.manager.config, data)

    async def send(self, to: str, text: str) -> bool:
        body = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, "type": "text", "text": {"preview_url": False, "body": text[:4000]}}
        try:
            async with async_get_clientsession(self.hass).post(
                f"{GRAPH}/{self.phone_id}/messages", json=body, headers={"Authorization": f"Bearer {self.token}"}, timeout=TIMEOUT
            ) as answer:
                self.error = None if answer.status == 200 else f"HTTP {answer.status}"
                if self.error:
                    try:
                        self.error += f", kòd {(await answer.json())['error']['code']}"
                    except (ClientError, ValueError, KeyError, TypeError):
                        pass
        except (ClientError, TimeoutError) as err:
            self.error = type(err).__name__
        if self.error:
            _LOGGER.warning("WhatsApp did not take the reply: %s", self.error)
        return not self.error
