import asyncio
from concurrent.futures import ThreadPoolExecutor
import io
import os
import re
from typing import Optional

import numpy as np
import soundfile as sf

from app.services.tts.base import BaseTTSModel


_PIDGIN_PHONETIC_MAP = {
    "awfa": "how far",
    "howfa": "how far",
    "hafa": "how far",
    "dey": "day",
    "abeg": "ah-beg",
    "wahala": "wah-ha-lah",
    "wetin": "weh-tin",
    "comot": "com-mot",
    "sabi": "sah-bee",
    "omo": "oh-mo",
    "una": "oo-na",
    "pikin": "pee-kin",
    "shey": "shay",
    "abi": "ah-bee",
    "nawa": "nah-wa",
    "wey": "way",
    "dem": "dem",
    "naim": "na-im",
    "kolo": "ko-lo",
    "chop": "chop",
    "yarn": "yarn",
    "japa": "jah-pa",
    "gbege": "gbeh-geh",
    "shakara": "sha-ka-ra",
    "kpai": "kpa-ee",
    "yab": "yab",
    "gist": "gist",
}


def _normalize_pidgin_for_edge(text: str) -> str:
    """Map Nigerian Pidgin slang spellings to phonetic forms for en-NG neural voices."""
    def _replace(match):
        word = match.group(0)
        return _PIDGIN_PHONETIC_MAP.get(word.lower(), word)

    return re.sub(r"\b[A-Za-z]+\b", _replace, text)


def _decode_mp3_bytes_to_mono_float32(mp3_bytes: bytes) -> tuple[np.ndarray, int]:
    """Decode MP3 bytes into a mono float32 waveform and sample rate using PyAV."""
    import av

    container = av.open(io.BytesIO(mp3_bytes), format="mp3")
    resampler = av.audio.resampler.AudioResampler(
        format="fltp",
        layout="mono",
        rate=24000,
    )

    chunks = []
    for frame in container.decode(audio=0):
        for resampled in resampler.resample(frame):
            arr = resampled.to_ndarray()
            chunks.append(arr.reshape(-1))

    # Flush resampler
    for resampled in resampler.resample(None):
        arr = resampled.to_ndarray()
        chunks.append(arr.reshape(-1))

    container.close()

    if not chunks:
        raise RuntimeError("Decoded Edge TTS audio stream is empty.")

    waveform = np.concatenate(chunks).astype(np.float32)
    return waveform, 24000


async def _synthesize_edge_mp3(
    text: str,
    voice: str,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> bytes:
    import edge_tts

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
    )

    audio_chunks = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            audio_chunks.append(chunk["data"])

    if not audio_chunks:
        raise RuntimeError(f"Edge TTS returned no audio bytes for voice '{voice}'.")

    return b"".join(audio_chunks)


def _run_coro_sync(coro):
    """Run an async coroutine safely from either a sync or running-loop FastAPI context."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class EdgeTTSModel(BaseTTSModel):

    SAMPLE_RATE = 24000

    def __init__(
        self,
        voice: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        language: Optional[str] = None,
    ):
        # Verify edge_tts is installed at load time so ModelManager can fall back
        # cleanly to local HuggingFace/OmniVoice models if edge-tts is missing.
        import edge_tts  # noqa: F401

        self.voice = voice
        self.model_name = voice
        self.rate = rate
        self.pitch = pitch
        self.language = language
        print(f"Edge Neural TTS configured: {voice}")

    def speak(self, text: str, output_path: str):
        if not text or not text.strip():
            raise ValueError("TTS text cannot be empty.")

        os.makedirs(
            os.path.dirname(os.path.abspath(output_path)),
            exist_ok=True,
        )

        spoken_text = text.strip()
        if self.language == "pcm":
            spoken_text = _normalize_pidgin_for_edge(spoken_text)

        mp3_bytes = _run_coro_sync(
            _synthesize_edge_mp3(
                text=spoken_text,
                voice=self.voice,
                rate=self.rate,
                pitch=self.pitch,
            )
        )

        waveform, sample_rate = _decode_mp3_bytes_to_mono_float32(mp3_bytes)

        if waveform.ndim != 1 or waveform.size == 0:
            raise RuntimeError("Edge TTS produced an empty waveform.")

        if not np.isfinite(waveform).all():
            raise RuntimeError("Edge TTS produced non-finite audio values.")

        if np.max(np.abs(waveform)) == 0:
            raise RuntimeError("Edge TTS produced silent audio.")

        sf.write(
            output_path,
            waveform,
            sample_rate,
            subtype="PCM_16",
        )
