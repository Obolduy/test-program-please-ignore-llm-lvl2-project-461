import io
import wave
from functools import cache

from piper_tts import PiperVoice

from voice import config


@cache
def load_voice() -> PiperVoice:
    return PiperVoice.load(config.PIPER_VOICE)


def synthesize(text: str) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        load_voice().synthesize_wav(text, file)
    return buffer.getvalue()
