import json
import os
from pathlib import Path
import re
import sys
from typing import Optional

import numpy as np
import soundfile as sf
import torch

from app.services.tts.base import BaseTTSModel


def _resolve_device(device: str) -> str:
    if device == "auto":
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    if device.startswith("cuda") and not torch.cuda.is_available():
        return "cpu"
    return device


def _import_spark_tts_class():
    try:
        from spark_tts_lib import SparkTTS

        return SparkTTS
    except ImportError:
        pass

    spark_dir = os.getenv("SPARK_TTS_DIR")
    if spark_dir and os.path.isdir(spark_dir):
        if spark_dir not in sys.path:
            sys.path.insert(0, spark_dir)
        try:
            from cli.SparkTTS import SparkTTS

            return SparkTTS
        except ImportError:
            pass

    raise RuntimeError(
        "Spark-TTS runtime is not installed. Install 'spark-tts-lib' "
        "(pip install spark-tts-lib) or set SPARK_TTS_DIR to a SparkAudio/Spark-TTS checkout."
    )


class SparkTTSModel(BaseTTSModel):

    SAMPLE_RATE = 16000

    def __init__(
        self,
        model_name: str,
        device: str = "auto",
        speaker_id: Optional[str] = None,
        gender: str = "female",
        pitch: str = "moderate",
        speed: str = "moderate",
        prompt_speech_path: Optional[str] = None,
        prompt_text: Optional[str] = None,
    ):
        SparkTTS = _import_spark_tts_class()
        from huggingface_hub import snapshot_download

        self.model_name = model_name
        self.device = _resolve_device(device)
        self.speaker_id = speaker_id
        self.gender = gender
        self.pitch = pitch
        self.speed = speed
        self.prompt_speech_path = prompt_speech_path
        self.prompt_text = prompt_text

        local_path = Path(model_name)
        if local_path.is_dir():
            model_dir = local_path
        else:
            model_dir = Path(
                snapshot_download(
                    repo_id=model_name,
                    token=os.getenv("HF_TOKEN"),
                )
            )

        self.speaker_tokens = {}
        tokens_file = model_dir / "speaker_global_tokens.json"
        if tokens_file.is_file():
            with open(tokens_file, encoding="utf-8") as f:
                self.speaker_tokens = json.load(f)

        print(f"Loading Spark-TTS model: {model_name} (device={self.device})")
        self.model = SparkTTS(
            model_dir=str(model_dir),
            device=torch.device(self.device),
        )
        print(f"Spark-TTS loaded successfully: {model_name}")

    def _speak_with_speaker_id(self, text: str, speaker_id: str):
        from spark_tts_lib.utils.token_parser import TASK_TOKEN_MAP

        entry = self.speaker_tokens[speaker_id]
        global_str = entry["global_str"] if isinstance(entry, dict) else str(entry)
        global_ids = [int(t) for t in re.findall(r"bicodec_global_(\d+)", global_str)]
        if not global_ids:
            raise RuntimeError(f"No bicodec_global tokens found for speaker '{speaker_id}'.")

        prompt = "".join(
            [
                TASK_TOKEN_MAP["tts"],
                "<|start_content|>",
                text,
                "<|end_content|>",
                "<|start_global_token|>",
                global_str,
                "<|end_global_token|>",
                "<|start_semantic_token|>",
            ]
        )

        model_inputs = self.model.tokenizer([prompt], return_tensors="pt").to(
            self.model.device
        )

        pred_semantic_ids = None
        for attempt_temp in (0.7, 0.5, 0.9):
            generated_ids = self.model.model.generate(
                **model_inputs,
                max_new_tokens=3000,
                do_sample=True,
                top_k=50,
                top_p=0.95,
                temperature=attempt_temp,
            )
            trimmed = [
                output_ids[len(input_ids) :]
                for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
            ]
            predicts = self.model.tokenizer.batch_decode(
                trimmed, skip_special_tokens=True
            )[0]
            semantic_tokens = [
                int(t) for t in re.findall(r"bicodec_semantic_(\d+)", predicts)
            ]
            if semantic_tokens:
                pred_semantic_ids = torch.tensor(semantic_tokens).long().unsqueeze(0)
                break

        if pred_semantic_ids is None or pred_semantic_ids.numel() == 0:
            raise RuntimeError("Spark-TTS generated no semantic audio tokens.")

        global_token_tensor = torch.tensor(global_ids).long().unsqueeze(0)
        return self.model.audio_tokenizer.detokenize(
            global_token_tensor.to(self.model.device),
            pred_semantic_ids.to(self.model.device),
        )

    def speak(self, text: str, output_path: str):
        if not text or not text.strip():
            raise ValueError("TTS text cannot be empty.")

        os.makedirs(
            os.path.dirname(os.path.abspath(output_path)),
            exist_ok=True,
        )

        clean_text = text.strip()
        with torch.no_grad():
            if self.prompt_speech_path and os.path.isfile(self.prompt_speech_path):
                wav = self.model.inference(
                    text=clean_text,
                    prompt_speech_path=self.prompt_speech_path,
                    prompt_text=self.prompt_text,
                )
            elif self.speaker_id and self.speaker_id in self.speaker_tokens:
                wav = self._speak_with_speaker_id(clean_text, self.speaker_id)
            else:
                wav = self.model.inference(
                    text=clean_text,
                    gender=self.gender,
                    pitch=self.pitch,
                    speed=self.speed,
                )

        if hasattr(wav, "detach"):
            wav = wav.detach().cpu().numpy()

        waveform = np.asarray(wav, dtype=np.float32).squeeze()

        if waveform.ndim != 1 or waveform.size == 0:
            raise RuntimeError("Spark-TTS returned an empty or invalid waveform.")

        if not np.isfinite(waveform).all():
            raise RuntimeError("Spark-TTS generated non-finite audio values.")

        if np.max(np.abs(waveform)) == 0:
            raise RuntimeError("Spark-TTS generated silent audio.")

        sample_rate = getattr(self.model, "sample_rate", self.SAMPLE_RATE)
        sf.write(
            output_path,
            waveform,
            int(sample_rate),
            subtype="PCM_16",
        )
