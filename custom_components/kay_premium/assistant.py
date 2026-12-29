"""One place that answers a written request: fixed Creole commands first, then the chosen AI."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
import unicodedata

from homeassistant.components import conversation
from homeassistant.core import Context, HomeAssistant

from .i18n import LANGS
from .logic import ModeRunner, entity_areas
from .routines import report_text

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
HELP = (
    "Ou ka ekri: «kay la», «etenn limye», «mod fim», «mod sware», «mod domi», «mwen soti» oswa «etenn tout». "
    "Pou sekirite, mwen pa ka etenn alam nan ni louvri yon pòt."
)
PROMPT = (
    "You are the assistant of one private home. Always answer in {language}, in one to three short sentences, plain text without markdown. "
    "Only help with this home and its devices; politely decline other subjects. Say that something was done only after a tool confirmed it. "
    "If a request is unclear, ask one short question instead of guessing. Never unlock a door, open a garage or gate, or disarm an alarm."
)
# the whole message must be one of these: a sentence that only contains such a word is never run as a command
COMMANDS = {
    "help": ("ed", "help", "menu", "bonjou", "bonswa", "alo", "salu", "hi", "hello", "aide", "bonjour", "bonsoir", "good morning", "good evening", "ayuda", "hola", "buenos dias", "buenas noches", "yudansa", "bon dia", "bon tardi", "bon nochi", "hallo", "hoi", "goedemorgen", "goedemiddag", "goedenavond"),
    "report": ("kay la", "rapo", "eta kay la", "kijan kay la ye", "status", "la maison", "rapport", "the house", "home", "report", "la casa", "informe", "e kas", "kas", "raport", "het huis", "huis"),
    "lights": ("etenn limye", "etenn limye yo", "etenn tout limye", "etenn tout limye yo", "eteins les lumieres", "eteins toutes les lumieres", "lights off", "turn off the lights", "apaga las luces", "paga e lusnan", "paga e luznan", "paga tur lus", "paga lus", "lampen uit", "licht uit", "doe de lampen uit", "doe het licht uit", "alle lampen uit"),
    "fim": ("fim", "mod fim", "film", "mode film", "movie", "movie mode", "pelicula", "modo pelicula", "pelikula", "filmstand"),
    "sware": ("sware", "mod sware", "mode soiree", "evening", "evening mode", "modo tarde", "modo noche", "anochi", "avond", "avondstand"),
    "domi": ("domi", "mod domi", "m pral domi", "mwen pral domi", "dormir", "mode dormir", "je vais dormir", "sleep", "sleep mode", "modo dormir", "me voy a dormir", "drumi", "mi ta bai drumi", "slapen", "slaapstand", "ik ga slapen"),
    "soti": ("mwen soti", "m soti", "mod soti", "mod mwen soti", "je sors", "je pars", "i am leaving", "i m leaving", "leaving", "me voy", "salgo", "mi ta bai", "mi ta sali", "ik ga weg", "ik vertrek"),
    "off": ("etenn tout", "etenn tout bagay", "eteins tout", "everything off", "turn everything off", "apaga todo", "paga tur", "paga tur kos", "alles uit", "doe alles uit", "zet alles uit"),
}
DONE = {"fim": "Mòd fim limen.", "sware": "Mòd sware limen.", "domi": "Bòn nwit. Kay la pare pou dòmi.", "soti": "Kay la nan mòd «Mwen soti».", "off": "Tout bagay etenn."}


def flat(text: str) -> str:
    """Lower case, no accents, no punctuation, single spaces."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in plain).split())


def command(text: str) -> str | None:
    if "?" in text and flat(text) != "kijan kay la ye":
        return None
    said = flat(text)
    return next((k for k, words in COMMANDS.items() if said in words), None)


class Assistant:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager

    @property
    def agent(self) -> str | None:
        agent = self.manager.config["ai"]["agent"]
        return agent if agent and self.hass.states.get(agent) else None

    async def answer(self, text: str, conversation_id: str | None, context: Context) -> dict:
        """Reply to a message. Returns the text and the conversation to continue."""
        if do := command(text):
            return {"reply": await self.run(do, context), "conversation_id": conversation_id, "ok": True}
        return await self.ask(text, conversation_id, context)

    async def run(self, do: str, context: Context) -> str:
        t = self.manager.t
        if do == "help":
            return t(HELP) + (" " + t("Oswa jis ekri sa ou vle ak pwòp mo pa w.") if self.agent else "")
        if do == "report":
            await self.manager.check()
            return report_text(self.hass, self.manager.config, self.manager.problems, self.manager.t)
        runner = ModeRunner(self.hass, self.manager.config, context)
        if do == "lights":
            on = [e for e in entity_areas(self.hass, "light") if self.hass.states.is_state(e, "on")]
            await runner.call("light", "turn_off", on)
            text, alarm = t("Tout limyè etenn."), None
        else:
            alarm = (await runner.run(do))["alarm"]
            self.manager.set_mode(do)
            text = t(DONE[do])
        if runner.failed:
            text += " " + t(f"Men {len(runner.failed)} aparèy pa reponn.")
        if alarm == "code_required":
            text += " " + t("Alam nan PA limen: li mande yon kòd. Limen l nan aplikasyon an.")
        elif alarm == "failed":
            text += " " + t("Alam nan PA limen: li pa reponn byen.")
        return text

    async def ask(self, text: str, conversation_id: str | None, context: Context) -> dict:
        t = self.manager.t
        if not (agent := self.agent):
            return {"reply": f"{t('Mwen pa konprann.')} {t(HELP)}", "conversation_id": None, "ok": False}
        try:
            result = await conversation.async_converse(self.hass, text, conversation_id, context, agent_id=agent, extra_system_prompt=PROMPT.format(language=LANGS[self.manager.config["lang"]]))
        except Exception as err:  # noqa: BLE001 - any AI service can fail in its own way
            _LOGGER.warning("The AI did not answer: %s", type(err).__name__)
            return {"reply": t("IA a pa reponn. Eseye ankò talè."), "conversation_id": None, "ok": False}
        if result.response.error_code is not None:
            _LOGGER.warning("The AI answered with an error: %s", result.response.error_code)
            return {"reply": t("IA a pa ka reponn kounye a. Verifye kont li, oswa eseye ankò talè."), "conversation_id": None, "ok": False}
        said = result.response.speech.get("plain", {}).get("speech", "").strip()
        return {"reply": said or t("IA a pa voye repons."), "conversation_id": result.conversation_id, "ok": bool(said)}
