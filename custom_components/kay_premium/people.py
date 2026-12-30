"""What each person sees in Kay Premium.

This decides what the panel shows and what Kay Premium's own commands accept. It is not a lock on
Home Assistant itself: an account that opens Home Assistant's other pages has Home Assistant's rights.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.exceptions import Unauthorized

if TYPE_CHECKING:
    from homeassistant.auth.models import User
    from homeassistant.core import Context, HomeAssistant

    from . import Manager

CAN = ("modes", "alarm", "locks", "cams", "plugs", "climate", "media", "system", "journal", "ai")


def profile(manager: Manager, user: User | None) -> dict | None:
    """None means everything: an administrator, or a person without a profile."""
    return None if user is None or user.is_admin else manager.config["profiles"].get(user.id)


def allowed(manager: Manager, user: User | None, what: str) -> bool:
    mine = profile(manager, user)
    return mine is None or what in mine["can"]


async def require(hass: HomeAssistant, manager: Manager, context: Context, what: str) -> None:
    user = await hass.auth.async_get_user(context.user_id) if context.user_id else None
    if not allowed(manager, user, what):
        raise Unauthorized(context=context)
