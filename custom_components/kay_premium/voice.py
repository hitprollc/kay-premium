"""Speech to text with the engine chosen in Home Assistant."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.components import stt
from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)
MAX_BYTES = 2_000_000


def language(engine, lang: str) -> str | None:
    """The engine's own name for a language, or None when it does not know it."""
    return next((x for x in engine.supported_languages if x.replace("_", "-").split("-")[0].lower() == lang), None)


def engine_for(hass: HomeAssistant, config: dict):
    chosen = config["voice"]["stt"]
    return stt.async_get_speech_to_text_entity(hass, chosen) if chosen else None


async def to_pcm(hass: HomeAssistant, data: bytes) -> bytes | None:
    """Any sound file to 16 kHz, 16 bit, one channel, without a header: what Home Assistant calls WAV."""
    try:
        proc = await asyncio.create_subprocess_exec(
            get_ffmpeg_manager(hass).binary, "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "pipe",
            "-i", "pipe:0", "-t", "60", "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return None
    try:
        out, _ = await asyncio.wait_for(proc.communicate(data), 20)
    except TimeoutError:
        proc.kill()
        return None
    return out or None


async def transcribe(hass: HomeAssistant, config: dict, data: bytes) -> tuple[str | None, str]:
    """Returns the words, and ok / none / language / failed."""
    engine = engine_for(hass, config)
    if engine is None:
        return None, "none"
    if not (lang := language(engine, config["lang"])):
        return None, "language"
    pcm = await to_pcm(hass, data) if len(data) <= MAX_BYTES else None
    if not pcm:
        return None, "failed"
    meta = stt.SpeechMetadata(
        language=lang, format=stt.AudioFormats.WAV, codec=stt.AudioCodecs.PCM, bit_rate=stt.AudioBitRates.BITRATE_16,
        sample_rate=stt.AudioSampleRates.SAMPLERATE_16000, channel=stt.AudioChannels.CHANNEL_MONO,
    )

    async def chunks():
        for i in range(0, len(pcm), 4096):
            yield pcm[i : i + 4096]

    try:
        result = await engine.internal_async_process_audio_stream(meta, chunks())
    except Exception as err:  # noqa: BLE001 - any engine can fail in its own way
        _LOGGER.warning("The speech engine failed: %s", type(err).__name__)
        return None, "failed"
    text = (result.text or "").strip()
    return (text, "ok") if text and result.result == stt.SpeechResultState.SUCCESS else (None, "failed")
