"""Blackouts: the laptop (or a UPS) keeps the server on, so it can say that the mains failed and bring plugs back one by one."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from typing import TYPE_CHECKING

from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Context, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .logic import ModeRunner

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
SURE_OUT = 10  # seconds, so that a loose plug or a flicker says nothing
SURE_BACK = 20
WAIT = 300  # seconds a plug gets to join the network again
LEVELS = (30, 10)


def find(hass: HomeAssistant) -> dict:
    """The mains and battery detectors of the server itself. A disabled one is reported, not used."""
    out = {"sensor": None, "battery": None, "off": [], "monitor": False}
    for entry in er.async_get(hass).entities.values():
        if entry.platform != "systemmonitor":
            continue
        out["monitor"] = True
        kind = entry.device_class or entry.original_device_class
        what = "sensor" if entry.domain == "binary_sensor" and kind == "battery_charging" else "battery" if entry.domain == "sensor" and kind == "battery" else None
        if what and entry.disabled_by:
            out["off"].append(entry.entity_id)
        elif what:
            out[what] = entry.entity_id
    return out


class Power:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager
        self._timer: CALLBACK_TYPE | None = None
        self._next: bool | None = None  # what the timer is about to confirm
        self._task: asyncio.Task | None = None
        self.told: set[int] = set()

    @property
    def conf(self) -> dict:
        return self.manager.config["blackout"]

    def sensor(self) -> str | None:
        return self.conf["sensor"] or find(self.hass)["sensor"]

    def mains(self) -> bool | None:
        """True on mains, False on battery, None when not sure."""
        state = self.hass.states.get(entity_id) if (entity_id := self.sensor()) else None
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        if state.domain == "sensor":  # a UPS says OL (on line) or OB (on battery)
            words = state.state.upper().split()
            return False if "OB" in words else True if "OL" in words else None
        return state.state == "on"

    def level(self) -> int | None:
        state = self.hass.states.get(entity_id) if (entity_id := self.conf["battery"] or find(self.hass)["battery"]) else None
        try:
            return round(float(state.state)) if state else None
        except ValueError:
            return None

    def start(self) -> Callable[[], None]:
        @callback
        def ours(data: dict) -> bool:
            if not self.conf["on"] or (new := data["new_state"]) is None or new.domain not in ("sensor", "binary_sensor"):
                return False
            if new.entity_id in (self.conf["sensor"], self.conf["battery"]):
                return True
            entry = er.async_get(self.hass).async_get(new.entity_id)
            return entry is not None and entry.platform == "systemmonitor" and new.attributes.get("device_class") in ("battery", "battery_charging")

        @callback
        def changed(_event: Event) -> None:
            self.evaluate()

        stop = self.hass.bus.async_listen(EVENT_STATE_CHANGED, changed, event_filter=ours)

        @callback
        def unload() -> None:
            stop()
            self.cancel()
            if self._task:
                self._task.cancel()

        return unload

    @callback
    def cancel(self) -> None:
        if self._timer:
            self._timer()
        self._timer = self._next = None

    @callback
    def evaluate(self) -> None:
        if not self.conf["on"]:
            self.cancel()
            if self.manager.outage:
                self.manager.outage = None
                self.manager.changed()
            return
        mains = self.mains()
        if mains is None or mains == (self.manager.outage is None):
            self.cancel()
        elif self._next != mains:
            self.cancel()
            self._next = mains
            self._timer = async_call_later(self.hass, SURE_BACK if mains else SURE_OUT, self._sure)
        if self.manager.outage and mains is False and (level := self.level()) is not None:
            low = [x for x in LEVELS if level <= x and x not in self.told]
            if low:
                self.told.update(low)
                self.hass.async_create_task(self.manager.notify(f"Kouran an poko tounen. Batri sèvè a rete {level} %.", urgent=True, tag="kay_power"))

    async def _sure(self, _now) -> None:
        mains, self._timer, self._next = self._next, None, None
        if self.mains() != mains:
            return
        if mains:
            await self.back()
        else:
            await self.out()

    async def out(self) -> None:
        if self._task:
            self._task.cancel()
        self.manager.outage, self.told = dt_util.utcnow().isoformat(), set()
        level = self.level()
        if level is not None:
            self.told = {x for x in LEVELS if level <= x}
        text = "Kouran an koupe. Sèvè a sou batri." if level is None else f"Kouran an koupe. Sèvè a sou batri: {level} %."
        self.manager.note(text)
        self.manager.journal.add("power", "power_out")
        self.manager.changed()
        await self.manager.notify(text, urgent=True, tag="kay_power")

    async def back(self) -> None:
        since = dt_util.parse_datetime(self.manager.outage or "") or dt_util.utcnow()
        minutes = max(1, round((dt_util.utcnow() - since).total_seconds() / 60))
        self.manager.outage = None
        text = f"Kouran an tounen apre {minutes} minit."
        self.manager.note(text)
        self.manager.journal.add("power", "power_back")
        self.manager.changed()
        if self.conf["plugs"]:
            self._task = self.hass.async_create_background_task(self.plugs(), "kay_premium plugs after a blackout")
        await self.manager.notify(text, urgent=True, tag="kay_power")

    async def plugs(self) -> None:
        """One at a time: everything at once can trip the breaker."""
        runner, late = ModeRunner(self.hass, self.manager.config, Context()), 0
        end = self.hass.loop.time() + WAIT
        for number, entity_id in enumerate(self.conf["plugs"]):
            if number:
                await asyncio.sleep(self.conf["gap"])
            while (s := self.hass.states.get(entity_id)) is None or s.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                if self.hass.loop.time() > end:
                    break
                await asyncio.sleep(2)
            if s is None or s.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                late += 1
                continue
            await runner.call(entity_id.split(".")[0], "turn_on", [entity_id])
        if count := late + len(runner.failed):
            text = f"{count} priz pa limen apre kouran an tounen. Verifye yo."
            self.manager.note(text)
            self.manager.changed()
            await self.manager.notify(text)
