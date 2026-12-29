"""Creole is the source language. Other languages come from frontend/i18n.json, shared with the panel."""

from __future__ import annotations

import json
from pathlib import Path
import re

LANGS = {"ht": "simple Haitian Creole", "fr": "French", "en": "English", "es": "Spanish", "pap": "Papiamentu (Curaçao spelling)", "nl": "Dutch"}
FILE = Path(__file__).parent / "frontend" / "i18n.json"


class Words:
    """Finds a whole text first, then a text with gaps such as "{}: batri a fèb."."""

    def __init__(self, data: dict[str, dict[str, str]]) -> None:
        self.data = data
        gaps = sorted((k for k in data if "{}" in k), key=lambda k: -len(k.replace("{}", "")))
        self.gaps = [(re.compile("(.+?)".join(map(re.escape, k.split("{}"))), re.S), k) for k in gaps]

    @classmethod
    def load(cls) -> Words:
        return cls(json.loads(FILE.read_text(encoding="utf-8")))

    def tr(self, text: str, lang: str) -> str:
        if lang == "ht" or not text:
            return text
        if text in self.data:
            return self.data[text].get(lang, text)
        for pattern, key in self.gaps:
            if (found := pattern.fullmatch(text)) and lang in self.data[key]:
                parts = self.data[key][lang].split("{}")
                return parts[0] + "".join(self.tr(g, lang) + p for g, p in zip(found.groups(), parts[1:], strict=True))
        return text
