"""The security journal: alarm, doors, camera pictures, doorbell and power, newest last."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from . import Manager

KEEP = 3000
DAYS = 90
DOORS = ("door", "window", "garage_door", "opening")
GATES = ("garage", "door", "gate")


def what_happened(old: State | None, new: State | None) -> tuple[str, str] | None:
    """Kind and word for a change worth keeping. A device that only comes back online is not one."""
    if new is None or old is None or old.state == new.state or {old.state, new.state} & {STATE_UNAVAILABLE, STATE_UNKNOWN}:
        return None
    kind = new.attributes.get("device_class")
    if new.domain == "alarm_control_panel":
        if new.state.startswith("armed_") or new.state in ("disarmed", "triggered"):
            return "alarm", new.state
    elif new.domain == "lock":
        if new.state in ("locked", "unlocked"):
            return "door", new.state
    elif (new.domain == "binary_sensor" and kind in DOORS and new.state == "on") or (new.domain == "cover" and kind in GATES and old.state == "closed"):
        return "door", "opened"
    return None


class Journal:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager
        self.store: Store = Store(hass, 1, "kay_premium.journal")
        self.items: list[dict] = []
        self.who: dict[str, str] = {}  # alarm -> the person who started the countdown

    async def load(self) -> None:
        self.items = (await self.store.async_load() or {}).get("items", [])

    @callback
    def add(self, kind: str, what: str, *, name: str = "", by: str | None = None, file: str | None = None) -> dict:
        item = {"at": dt_util.utcnow().isoformat(), "kind": kind, "what": what, "name": name}
        if by:
            item["by"] = by
        if file:
            item["file"] = file
        oldest = (dt_util.utcnow() - timedelta(days=DAYS)).isoformat()
        self.items = [i for i in [*self.items, item][-KEEP:] if i["at"] > oldest]
        self.store.async_delay_save(lambda: {"items": self.items}, 5)
        return item

    def start(self) -> Callable[[], None]:
        @callback
        def ours(data: dict) -> bool:
            new, old = data["new_state"], data["old_state"]
            if new is None or new.domain not in ("alarm_control_panel", "lock", "cover", "binary_sensor"):
                return False
            return what_happened(old, new) is not None or (new.domain == "alarm_control_panel" and new.state in ("arming", "pending"))

        async def changed(event: Event) -> None:
            new, old = event.data["new_state"], event.data["old_state"]
            by = None
            if user_id := new.context.user_id:
                user = await self.hass.auth.async_get_user(user_id)
                by = user.name if user else None
            if new.state in ("arming", "pending"):
                self.who[new.entity_id] = by or ""
                return
            if new.domain == "alarm_control_panel":
                before = self.who.pop(new.entity_id, None)
                if new.state.startswith("armed_"):
                    by = by or before or None
            kind, what = what_happened(old, new)
            self.add(kind, what, name=new.attributes.get("friendly_name", new.entity_id), by=by)

        return self.hass.bus.async_listen(EVENT_STATE_CHANGED, changed, event_filter=ours)
