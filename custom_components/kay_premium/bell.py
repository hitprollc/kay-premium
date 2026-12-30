"""The doorbell: when someone rings, the picture goes to the phones, to every open Kay Premium screen and to a chosen TV."""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import TYPE_CHECKING

from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util, slugify

from .vision import KEEP, Vision

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
SIGNAL_BELL = "kay_premium_bell"
QUIET = 15  # seconds: people press twice
TRIGGERS = ("event", "binary_sensor", "input_button", "button")


def rang(data: dict) -> bool:
    new, old = data["new_state"], data["old_state"]
    if new is None or old is None or new.state == old.state or new.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) or old.state == STATE_UNAVAILABLE:
        return False
    if new.domain == "binary_sensor":
        return new.state == "on" and old.state == "off"
    return True


class Bell:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager
        self.last: dict[str, float] = {}

    @property
    def conf(self) -> dict:
        return self.manager.config["bell"]

    def start(self) -> Callable[[], None]:
        @callback
        def ours(data: dict) -> bool:
            return self.conf["on"] and any(b["sensor"] == data["entity_id"] for b in self.conf["bells"]) and rang(data)

        async def pressed(event: Event) -> None:
            for bell in self.conf["bells"]:
                if bell["sensor"] == event.data["entity_id"]:
                    now = dt_util.utcnow().timestamp()
                    if now - self.last.get(bell["sensor"], 0) >= QUIET:
                        self.last[bell["sensor"]] = now
                        await self.ring(bell)

        return self.hass.bus.async_listen(EVENT_STATE_CHANGED, pressed, event_filter=ours)

    async def ring(self, bell: dict) -> dict:
        camera, state = bell.get("camera"), self.hass.states.get(bell["sensor"])
        name = state.attributes.get("friendly_name", bell["sensor"]) if state else bell["sensor"]
        at = dt_util.utcnow().isoformat()
        # the live camera first: the picture can take seconds
        async_dispatcher_send(self.hass, SIGNAL_BELL, {"at": at, "name": name, "camera": camera, "file": None})
        file = await Vision(self.hass, self.manager).picture(camera) if camera else None
        text = f"Gen moun nan pòt la: {name}."
        if camera:
            self.manager.shots = [*self.manager.shots, {"at": at, "camera": camera, "file": file, "text": text}][-KEEP:]
        self.manager.note(text)
        self.manager.journal.add("bell", "bell", name=name, file=file)
        self.manager.changed()
        if file:
            async_dispatcher_send(self.hass, SIGNAL_BELL, {"at": at, "name": name, "camera": camera, "file": file})
        sent = await self.manager.notify(text, urgent=True, image=file, tag=f"kay_bell_{slugify(bell['sensor'])}")
        shown = 0
        for tv in self.conf["tvs"] if file else []:
            try:
                await self.hass.services.async_call("media_player", "play_media", {
                    "entity_id": tv,
                    "media_content_id": f"media-source://media_source/local/{file.removeprefix('/media/local/')}",
                    "media_content_type": "image/png" if file.endswith("png") else "image/jpeg",
                }, blocking=True)
                shown += 1
            except Exception as err:  # noqa: BLE001 - a TV that is off must not stop the rest
                _LOGGER.warning("%s did not show the doorbell picture: %s", tv, type(err).__name__)
        return {"sent": sent, "file": bool(file), "tvs": shown}
