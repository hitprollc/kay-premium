"""Arms the alarm when everyone has left, and turns it off again when someone returns.

Off until people are chosen. It never disarms an alarm that a person armed, never one that is
ringing, and never one that needs a code: codes are not stored.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import TYPE_CHECKING

from homeassistant.core import CALLBACK_TYPE, Context, Event, HomeAssistant, callback
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.helpers.event import async_call_later

from .logic import ModeRunner, entity_areas, presence

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
WHY_NOT = {
    "code_required": "Tout moun soti, men alam nan bezwen yon kòd. Louvri Kay Premium pou limen l.",
    "none": "Tout moun soti, men alam nan pa reponn. Verifye l.",
    "failed": "Tout moun soti, men alam nan pa limen. Verifye pòt yo.",
}


class AutoArm:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager
        self._timer: CALLBACK_TYPE | None = None

    @property
    def conf(self) -> dict:
        return self.manager.config["auto"]

    def alarm_id(self) -> str | None:
        return self.manager.config.get("alarm") or next(iter(entity_areas(self.hass, "alarm_control_panel")), None)

    def start(self) -> Callable[[], None]:
        @callback
        def wanted(data: dict) -> bool:
            new, old = data["new_state"], data["old_state"]
            if new is None or (old is not None and old.state == new.state):
                return False
            return new.domain == "alarm_control_panel" or new.entity_id in self.conf["people"]

        @callback
        def changed(event: Event) -> None:
            new, old = event.data["new_state"], event.data["old_state"]
            if new.domain == "alarm_control_panel":
                if new.entity_id == self.alarm_id() and new.state == "disarmed" and self.manager.auto_armed:
                    self.manager.auto_armed = False
                    self.manager.save()
                return
            # a phone that only reconnects (unknown -> home) has not come home
            if new.state == "home" and old is not None and old.state not in ("unknown", "unavailable"):
                self.hass.async_create_task(self.back())
            self.evaluate()

        stop = self.hass.bus.async_listen(EVENT_STATE_CHANGED, changed, event_filter=wanted)

        @callback
        def unload() -> None:
            stop()
            self.cancel()

        return unload

    @callback
    def cancel(self) -> None:
        if self._timer:
            self._timer()
            self._timer = None

    @callback
    def evaluate(self) -> None:
        """Start the countdown when the house is empty; stop it when it is not, or not sure."""
        if not self.conf["leave"] or presence(self.hass, self.conf["people"]) != "away":
            self.cancel()
        elif self._timer is None and self.manager.started:
            self._timer = async_call_later(self.hass, self.conf["minutes"] * 60, self._left)

    async def _left(self, _now) -> None:
        self._timer = None
        if not self.conf["leave"] or presence(self.hass, self.conf["people"]) != "away":
            return
        result = await ModeRunner(self.hass, self.manager.config, Context()).run("soti")
        alarm = result["alarm"]
        if alarm == "already":
            return
        if alarm == "ok":
            self.manager.auto_armed = True
            text = "Tout moun soti. Alam nan limen poukont li."
        else:
            text = WHY_NOT[alarm]
        self.manager.note(text)
        self.manager.save()
        await self.manager.notify(text, urgent=alarm != "ok")

    async def back(self) -> None:
        alarm = self.alarm_id()
        state = self.hass.states.get(alarm) if alarm else None
        if not self.manager.auto_armed or not self.conf["back"] or state is None or state.state not in ("armed_away", "arming"):
            return
        if state.attributes.get("code_format"):
            await self.manager.notify("Byenveni. Antre kòd la pou etenn alam nan.")
            return
        runner = ModeRunner(self.hass, self.manager.config, Context())
        await runner.call("alarm_control_panel", "alarm_disarm", [alarm])
        text = "Alam nan pa etenn. Etenn li ak men w." if runner.failed else "Byenveni. Alam nan etenn poukont li."
        self.manager.note(text)
        self.manager.save()
        await self.manager.notify(text, urgent=bool(runner.failed))
