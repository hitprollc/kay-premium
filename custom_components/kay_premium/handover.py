"""The report an installer gives when the work is done: a PDF with their own name, logo and colour. No code, no key, no address of a link."""

from __future__ import annotations

import base64
from io import BytesIO
import logging
from typing import TYPE_CHECKING

from aiohttp.web import Request, Response

from homeassistant.components.http import HomeAssistantView
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util, slugify

from .const import DOMAIN, VERSION
from .pdf import H, W, Pdf, wrap

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
SEEN = {
    "light", "switch", "fan", "cover", "lock", "climate", "media_player", "camera", "vacuum", "humidifier", "remote", "siren", "valve",
    "alarm_control_panel", "binary_sensor", "sensor", "event",
}
SKIP = {"kay_premium", "systemmonitor", "mobile_app", "backup", "sun", "hassio"}
MARGIN, LINE, GREY, GOLD = 48, 14, "#6d6252", "#9a6620"


def inventory(hass: HomeAssistant) -> dict[str | None, list[tuple[str, str]]]:
    """Room -> name and model of every real device, plus the things that have no device."""
    ents, areas, devs = er.async_get(hass), ar.async_get(hass), dr.async_get(hass)
    found: dict[str, dict[str | None, tuple[str, str]]] = {}
    for entry in ents.entities.values():
        if entry.disabled_by or entry.hidden_by or entry.entity_category or entry.domain not in SEEN or entry.platform in SKIP or not entry.device_id:
            continue
        device = devs.async_get(entry.device_id)
        if device is None or device.entry_type is dr.DeviceEntryType.SERVICE:
            continue
        area = areas.async_get_area(device.area_id or entry.area_id or "")
        model = " ".join(x for x in (device.manufacturer, device.model) if x)
        # a room given to the device wins over one given to a single entity
        if device.id not in found or (found[device.id][0] is None and area):
            found[device.id] = (area.name if area else None, device.name_by_user or device.name or entry.entity_id, model)
    out: dict[str | None, list[tuple[str, str]]] = {}
    for room, name, model in sorted(found.values(), key=lambda d: (d[0] is None, d[0] or "", d[1])):
        out.setdefault(room, []).append((name, model))
    return out


def functions(manager: Manager) -> list[tuple[str, bool]]:
    c = manager.config
    return [
        ("Avètisman sou telefòn", bool(c["notify"])),
        ("Alam poukont li", c["auto"]["leave"]),
        ("Alèt kamera", c["cam"]["on"]),
        ("Dlo, lafimen ak gaz", c["safety"]["lights"] or bool(c["safety"]["valves"])),
        ("Sonèt entelijan", c["bell"]["on"]),
        ("Mòd blakawout", c["blackout"]["on"]),
        ("Rapò chak jou", c["report"]["on"]),
        ("Woutin", any(r["on"] for r in c["routines"])),
        ("Alèt kouran", bool(c["energy"]["limit"])),
        ("Kopi nan cloud", manager.cloud is not None),
    ]


def _logo(data: str) -> tuple[bytes, int, int] | None:
    from PIL import Image  # noqa: PLC0415 - only for a report

    try:
        image = Image.open(BytesIO(base64.b64decode(data.split(",", 1)[1])))
        if image.width * image.height > 4_000_000:
            return None
        image = image.convert("RGBA")
        flat = Image.new("RGB", image.size, "white")
        flat.paste(image, mask=image.getchannel("A"))
        out = BytesIO()
        flat.save(out, "JPEG", quality=90)
    except Exception as err:  # noqa: BLE001 - the report is still useful without a logo
        _LOGGER.warning("The logo could not be used: %s", type(err).__name__)
        return None
    return out.getvalue(), *flat.size


def build(facts: dict, t) -> bytes:
    """Draws the report. Runs in a worker thread, so it only gets plain facts."""
    pdf, brand, accent = Pdf(), facts["brand"], facts["brand"].get("color") or GOLD
    pdf.box(0, 0, W, 6, accent)
    y, left = 40.0, MARGIN
    if brand.get("logo") and (logo := _logo(brand["logo"])):
        pdf.image = logo
        scale = min(130 / logo[1], 54 / logo[2])
        pdf.picture(MARGIN, y - 10, logo[1] * scale, logo[2] * scale)
        left += logo[1] * scale + 16
    pdf.text(left, y + 8, brand.get("name") or "Kay Premium", 17, bold=True)
    contact = "   ".join(x for x in (brand.get("phone"), brand.get("mail")) if x)
    pdf.text(left, y + 26, contact, 10, GREY)
    y = 122.0

    def need(space: float) -> None:
        nonlocal y
        if y + space > H - 60:
            pdf.add_page()
            pdf.box(0, 0, W, 6, accent)
            y = 50.0

    def title(text: str) -> None:
        nonlocal y
        need(50)
        y += 14
        pdf.text(MARGIN, y, text, 13, accent, True)
        pdf.box(MARGIN, y + 6, W - 2 * MARGIN, 0.7, "#d6c9b4")
        y += 22

    def row(text: str, right: str = "", color: str = "#221c15") -> None:
        nonlocal y
        first, second = wrap(text, 10, 270 if right else W - 2 * MARGIN), wrap(right, 9, 215) if right else []
        need(LINE * max(len(first), len(second)))
        for i in range(max(len(first), len(second))):
            if i < len(first):
                pdf.text(MARGIN, y, first[i], 10, color)
            if i < len(second):
                pdf.text(MARGIN + 284, y, second[i], 9, GREY)
            y += LINE

    pdf.text(MARGIN, y, t("Rapò enstalasyon"), 24, bold=True)
    y += 22
    for line in wrap(f"{facts['home']}, {facts['date']}", 12, W - 2 * MARGIN):
        pdf.text(MARGIN, y, line, 12, GREY)
        y += 16
    count = sum(len(v) for v in facts["rooms"].values())
    title(t("Kay la"))
    row(t("Kantite chanm"), str(facts["areas"]))
    row(t("Aparèy ki konekte"), str(count))
    row("Home Assistant", HA_VERSION)
    row("Kay Premium", VERSION)
    title(t("Aparèy nan chak chanm"))
    for room, devices in facts["rooms"].items():
        need(LINE * 2)
        pdf.text(MARGIN, y, room or t("San chanm"), 10.5, bold=True)
        y += LINE
        for name, model in devices:
            row(name, model or " ")
        y += 5
    if not count:
        row(t("Pa gen aparèy."), color=GREY)
    title(t("Fonksyon yo"))
    for name, on in facts["functions"]:
        row(t(name), t("Limen") if on else t("Etenn"))
    title(t("Pou verifye"))
    for text in facts["problems"]:
        row(t(text))
    if not facts["problems"]:
        row(t("Tout bagay te mache lè rapò a fèt."))
    if brand.get("note"):
        title(t("Nòt enstalatè a"))
        for line in brand["note"].splitlines():
            row(line or " ")
    need(110)
    y += 50
    for x, text in ((MARGIN, t("Siyati kliyan an")), (W / 2 + 12, t("Siyati enstalatè a"))):
        pdf.box(x, y, W / 2 - MARGIN - 12, 0.7, "#221c15")
        pdf.text(x, y + 14, text, 9, GREY)
    y += 34
    pdf.text(MARGIN, y, t("Kòd alam ak modpas yo pa janm nan rapò sa a."), 9, GREY)
    return pdf.output()


class ReportView(HomeAssistantView):
    url = "/api/kay_premium/report.pdf"
    name = "api:kay_premium:report"

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: Request) -> Response:
        if not request["hass_user"].is_admin:
            return self.json_message("admin only", 403)
        if (manager := self.hass.data.get(DOMAIN)) is None:
            return self.json_message("not ready", 503)
        facts = {
            "brand": manager.brand,
            "home": self.hass.config.location_name,
            "date": dt_util.now().strftime("%d/%m/%Y"),
            "areas": len(ar.async_get(self.hass).areas),
            "rooms": inventory(self.hass),
            "functions": functions(manager),
            "problems": [p["text"] for p in manager.problems if p["key"].startswith(("battery:", "offline:"))],
        }
        data = await self.hass.async_add_executor_job(build, facts, manager.t)
        name = slugify(self.hass.config.location_name) or "kay"
        return Response(body=data, content_type="application/pdf", headers={"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="{name}_{dt_util.now():%Y%m%d}.pdf"'})
