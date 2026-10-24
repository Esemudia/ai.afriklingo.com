import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class KalabariSTT:
    """
    Kalabari Speech-to-Text Service.
    Optimized for Contabo VPS (CPU-based int8 inference via faster-whisper/CTranslate2).
    Supports fine-tuned Kalabari Whisper models as well as base fallbacks.
    """

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path or os.getenv("KALABARI_STT_MODEL", "models/kalabari_stt")
        self.device = os.getenv("STT_DEVICE", "cpu")
        self.compute_type = os.getenv("STT_COMPUTE_TYPE", "int8")  # int8 is optimal for Contabo VPS CPU
        self.model = None

    def load_model(self):
        if self.model is not None:
            return

        from faster_whisper import WhisperModel

        target = self.model_path
        if not os.path.exists(target):
            # If the fine-tuned folder doesn't exist yet, fallback to whisper-small or base
            fallback = os.getenv("WHISPER_FALLBACK_MODEL", "small")
            logger.warning(
                f"Custom Kalabari model path '{target}' not found on disk. "
                f"Falling back to faster-whisper '{fallback}' on {self.device} ({self.compute_type})."
            )
            target = fallback
        else:
            logger.info(f"Loading custom Kalabari STT model from: {target}")

        self.model = WhisperModel(
            target,
            device=self.device,
            compute_type=self.compute_type,
            cpu_threads=int(os.getenv("STT_CPU_THREADS", os.cpu_count() or 4)),
        )
        logger.info("Kalabari STT model loaded successfully.")

    def transcribe_file(self, audio_path: str, prompt: Optional[str] = None) -> str:
        """
        Transcribe an audio file into Kalabari text.
        """
        self.load_model()
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        # Kalabari initial prompt aids the decoder with domain vocabulary and diacritics
        initial_prompt = prompt or os.getenv(
            "KALABARI_STT_PROMPT",
            "Kalabari language speech transcription. Wakirike, Buguma, Abonnema, Bakana."
        )

        segments, _ = self.model.transcribe(
            audio_path,
            language=None,  # Kalabari is not a standard Whisper code; let model decode phonetics/prompt
            initial_prompt=initial_prompt,
            beam_size=5,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
        )

        transcription = " ".join([seg.text.strip() for seg in segments if seg.text.strip()]).strip()
        return transcription
