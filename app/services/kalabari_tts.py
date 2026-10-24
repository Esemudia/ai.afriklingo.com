import os
import logging
from typing import Optional
import torch
import scipy.io.wavfile
import soundfile as sf
import librosa
import numpy as np

from app.services.tts_service import clean_and_normalize_audio

logger = logging.getLogger(__name__)

class KalabariTTS:
    """
    Kalabari Text-to-Speech Service.
    Optimized for low-latency inference on Contabo VPS CPU.
    Supports fine-tuned VITS/MMS-TTS checkpoints and graceful fallbacks.
    """

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path or os.getenv("KALABARI_TTS_MODEL", "models/kalabari_tts")
        self.device = os.getenv("TTS_DEVICE", "cpu")
        self.model = None
        self.tokenizer = None
        self.is_vits = False

    def load_model(self):
        if self.model is not None:
            return

        from transformers import AutoTokenizer, VitsModel

        target = self.model_path
        # Check if local directory with model weights exists
        if os.path.exists(target) and (
            os.path.exists(os.path.join(target, "config.json")) or 
            os.path.exists(os.path.join(target, "model.safetensors")) or
            os.path.exists(os.path.join(target, "pytorch_model.bin"))
        ):
            logger.info(f"Loading custom Kalabari VITS TTS model from {target}")
            load_target = target
        else:
            # Fallback to MMS-TTS (Meta Massively Multilingual Speech)
            # 'facebook/mms-tts-ijo' is the Ijaw cluster or mms-tts
            fallback_model = os.getenv("KALABARI_TTS_FALLBACK", "facebook/mms-tts-ijo")
            logger.warning(
                f"Kalabari local TTS weights not found at '{target}'. "
                f"Using foundation model '{fallback_model}' on {self.device}."
            )
            load_target = fallback_model

        try:
            self.tokenizer = AutoTokenizer.from_pretrained(load_target)
            self.model = VitsModel.from_pretrained(load_target).to(self.device)
            self.model.eval()
            self.is_vits = True
            logger.info(f"Loaded Kalabari TTS model ({load_target}) successfully.")
        except Exception as e:
            logger.error(f"Failed to load VITS model ({load_target}): {e}. Attempting universal fallback.")
            self._load_fallback_engine()

    def _load_fallback_engine(self):
        # Universal fallback using gtts or coqui if available
        self.is_vits = False

    def synthesize(self, text: str, output_path: str) -> str:
        """
        Synthesizes Kalabari text into a WAV file at output_path.
        """
        self.load_model()
        text = text.strip()
        if not text:
            raise ValueError("Input text cannot be empty.")

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        if self.is_vits and self.model is not None and self.tokenizer is not None:
            inputs = self.tokenizer(text, return_tensors="pt").to(self.device)
            with torch.no_grad():
                output = self.model(**inputs)
                waveform = output.waveform[0].cpu().numpy()
            
            rate = getattr(self.model.config, "sampling_rate", 16000)
            scipy.io.wavfile.write(output_path, rate=rate, data=waveform)
        else:
            # Fallback generation
            from gtts import gTTS
            tts = gTTS(text=text, lang="en")
            tts.save(output_path)

        # Audio clean-up & normalization
        try:
            y, sr = librosa.load(output_path, sr=None, mono=True)
            if y is not None and len(y) > 0:
                y_clean = clean_and_normalize_audio(y, int(sr))
                sf.write(output_path, y_clean, int(sr))
        except Exception as e:
            logger.warning(f"Audio post-processing skipped: {e}")

        return output_path

    def speak(self, text: str, output_path: str):
        """Standard interface for TTSService / model_manager."""
        return self.synthesize(text, output_path)
