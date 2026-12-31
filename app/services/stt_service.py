import os
from typing import Any, Optional

from faster_whisper import WhisperModel

from app.config.languages import LANGUAGE_MODELS


class STTService:

    def __init__(self):
        self.model = None
        self.loaded_asr: dict[str, Any] = {}

    def load_model(self):
        if self.model is None:
            print("Loading Whisper model...")
            self.model = WhisperModel(
                "large-v3",
                device="cpu",
                compute_type="int8",
                local_files_only=True,
            )
            print("Whisper model loaded successfully.")

    def _resolve_language_config(
        self, language: Optional[str]
    ) -> tuple[Optional[str], Optional[dict]]:
        if not language:
            return None, None
        key = language.strip().lower()
        cfg = LANGUAGE_MODELS.get(key)
        if cfg and "alias_of" in cfg:
            key = cfg["alias_of"]
            cfg = LANGUAGE_MODELS.get(key)
        return key, cfg

    def _load_hf_asr_pipeline(self, model_id: str, engine: str, base_model: Optional[str] = None):
        cache_key = f"{engine}:{model_id}"
        if cache_key in self.loaded_asr:
            return self.loaded_asr[cache_key]

        import torch
        from transformers import pipeline

        device = 0 if torch.cuda.is_available() else -1
        torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        hf_token = os.getenv("HF_TOKEN")

        if engine == "peft_whisper":
            from peft import PeftModel
            from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

            base_id = base_model or "openai/whisper-large-v3"
            processor = AutoProcessor.from_pretrained(model_id, token=hf_token)
            base = AutoModelForSpeechSeq2Seq.from_pretrained(
                base_id,
                torch_dtype=torch_dtype,
                token=hf_token,
            )
            model = PeftModel.from_pretrained(base, model_id, token=hf_token)
            if torch.cuda.is_available():
                model = model.to("cuda")
            pipe = pipeline(
                "automatic-speech-recognition",
                model=model,
                tokenizer=processor.tokenizer,
                feature_extractor=processor.feature_extractor,
                torch_dtype=torch_dtype,
                device=device,
            )
        else:
            pipe = pipeline(
                "automatic-speech-recognition",
                model=model_id,
                torch_dtype=torch_dtype,
                device=device,
                token=hf_token,
            )

        self.loaded_asr[cache_key] = pipe
        return pipe

    def _transcribe_with_spec(
        self, audio_path: str, spec: dict, whisper_lang: Optional[str]
    ) -> str:
        engine = spec.get("engine")
        model_id = spec.get("model")

        if engine in ("eko_stt", "huggingface_asr", "peft_whisper"):
            pipe = self._load_hf_asr_pipeline(
                model_id=model_id,
                engine=engine,
                base_model=spec.get("base_model"),
            )
            result = pipe(audio_path)
            if isinstance(result, dict):
                return (result.get("text") or "").strip()
            return str(result).strip()

        if engine == "custom":
            from app.services.kalabari_stt import KalabariSTT

            stt = self.loaded_asr.get(f"custom:{model_id}")
            if stt is None:
                stt = KalabariSTT(model_id)
                self.loaded_asr[f"custom:{model_id}"] = stt
            return stt.transcribe_file(audio_path)

        # Default: faster-whisper
        self.load_model()
        assert self.model is not None, "Model failed to load"
        segments, _ = self.model.transcribe(audio_path, language=whisper_lang)
        return " ".join(seg.text for seg in segments).strip()

    def transcribe(self, audio_path, language=None):
        _, cfg = self._resolve_language_config(language)

        if cfg:
            stt_engine = cfg.get("stt_engine", "whisper")
            stt_model = cfg.get("stt_model")
            stt_lang = cfg.get("stt_language")

            # Whisper does not have a dedicated ISO token for 'pcm' (Pidgin) or 'kbo'.
            whisper_lang = (
                None if stt_lang in (None, "pcm", "kbo") else stt_lang
            )

            candidates = []
            if stt_engine in ("eko_stt", "huggingface_asr", "peft_whisper", "custom"):
                candidates.append(
                    {
                        "engine": stt_engine,
                        "model": stt_model,
                        "language": stt_lang,
                    }
                )
            fallback = cfg.get("stt_fallback")
            if isinstance(fallback, dict):
                candidates.append(fallback)
            elif isinstance(fallback, str) and fallback:
                candidates.append(
                    {"engine": "peft_whisper", "model": fallback, "language": stt_lang}
                )

            # Always keep local faster-whisper as the final safety net.
            candidates.append({"engine": "whisper", "model": "large-v3"})

            for spec in candidates:
                try:
                    return self._transcribe_with_spec(audio_path, spec, whisper_lang)
                except Exception as exc:
                    print(
                        f"STT provider {spec.get('engine')}:{spec.get('model')} "
                        f"failed: {exc}"
                    )

        self.load_model()
        assert self.model is not None, "Model failed to load"
        whisper_lang = None if language in (None, "pcm", "pidgin", "kbo") else language
        segments, _ = self.model.transcribe(audio_path, language=whisper_lang)
        return " ".join(seg.text for seg in segments).strip()
