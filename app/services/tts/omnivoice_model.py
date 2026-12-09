import os
import numpy as np
import soundfile as sf
import torch

from app.services.tts.base import BaseTTSModel


def _resolve_device_map(device_map: str) -> str:
    if device_map == "auto":
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    if device_map.startswith("cuda") and not torch.cuda.is_available():
        return "cpu"
    return device_map


class OmniVoiceTTSModel(BaseTTSModel):

    SAMPLE_RATE = 24000
    _MODEL_CACHE = {}

    def __init__(
        self,
        model_name,
        language="Amharic",
        device_map="auto",
        num_step=32,
        guidance_scale=2.0,
    ):
        from omnivoice import OmniVoice

        self.model_name = model_name
        self.language = language
        self.device_map = _resolve_device_map(device_map)
        self.num_step = int(num_step)
        self.guidance_scale = float(guidance_scale)

        cache_key = (self.model_name, self.device_map)

        if cache_key in self._MODEL_CACHE:
            self.model = self._MODEL_CACHE[cache_key]
            print(
                f"Reusing cached OmniVoice model: {self.model_name} "
                f"(language={self.language}, device={self.device_map})"
            )
            return

        print(
            f"Loading OmniVoice model: {self.model_name} "
            f"(language={self.language}, device={self.device_map})"
        )

        # CPU inference uses float32; GPU inference uses float16.
        dtype = (
            torch.float32
            if self.device_map == "cpu"
            else torch.float16
        )

        self.model = OmniVoice.from_pretrained(
            self.model_name,
            device_map=self.device_map,
            dtype=dtype,
        )
        self._MODEL_CACHE[cache_key] = self.model

        print(f"OmniVoice loaded successfully: {self.model_name}")

    def speak(self, text, output_path):
        from omnivoice import OmniVoiceGenerationConfig

        if not text or not text.strip():
            raise ValueError("TTS text cannot be empty.")

        os.makedirs(
            os.path.dirname(os.path.abspath(output_path)),
            exist_ok=True
        )

        print(
            f"Generating {self.language} speech "
            f"using OmniVoice..."
        )

        audio = self.model.generate(
            text=text,
            language=self.language,
            generation_config=OmniVoiceGenerationConfig(
                num_step=self.num_step,
                guidance_scale=self.guidance_scale,
            ),
        )

        if audio is None or len(audio) == 0:
            raise RuntimeError(
                "OmniVoice returned empty audio."
            )

        waveform = audio[0]

        if hasattr(waveform, "detach"):
            waveform = waveform.detach().cpu().numpy()

        waveform = np.asarray(
            waveform,
            dtype=np.float32
        ).squeeze()

        if waveform.ndim != 1 or waveform.size == 0:
            raise RuntimeError(
                "OmniVoice returned an invalid waveform."
            )

        if not np.isfinite(waveform).all():
            raise RuntimeError(
                "OmniVoice generated invalid audio values."
            )

        if np.max(np.abs(waveform)) == 0:
            raise RuntimeError(
                "OmniVoice generated silent audio."
            )

        sf.write(
            output_path,
            waveform,
            self.SAMPLE_RATE,
            subtype="PCM_16",
        )

        # Verify that the generated file is readable.
        info = sf.info(output_path)

        if info.frames <= 0:
            raise RuntimeError(
                "Generated audio file contains no frames."
            )

        print(
            f"OmniVoice audio generated: "
            f"{output_path} ({info.duration:.2f}s)"
        )
