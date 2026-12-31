
from app.config.languages import LANGUAGE_MODELS

from app.services.tts.coqui_model import CoquiTTSModel
from app.services.tts.edge_model import EdgeTTSModel
from app.services.tts.huggingface_model import HuggingFaceTTSModel
from app.services.tts.azure_model import AzureTTSModel
from app.services.tts.google_model import GoogleTTSModel
from app.services.tts.xtts_model import XTTSModel
from app.services.tts.omnivoice_model import OmniVoiceTTSModel
from app.services.tts.spark_model import SparkTTSModel


class ModelManager:

    def __init__(self):
        self.loaded_models = {}

    def _build_model(self, provider, language_code=None, language_name=None):

        engine = provider["engine"]
        model_name = provider["model"]

        if engine == "coqui":
            return CoquiTTSModel(model_name)

        if engine == "edge":
            return EdgeTTSModel(
                voice=model_name,
                rate=provider.get("rate", "+0%"),
                pitch=provider.get("pitch", "+0Hz"),
                language=provider.get("language") or language_code,
            )

        if engine == "huggingface":
            return HuggingFaceTTSModel(
                model_name,
                speaking_rate=provider.get("speaking_rate"),
            )

        if engine == "xtts":
            return XTTSModel(
                model_name=model_name,
                language=provider.get("language") or language_code or "en",
                speaker_wav=provider.get("speaker_wav"),
                device=provider.get("device", "auto"),
                temperature=provider.get("temperature", 0.3),
                length_penalty=provider.get("length_penalty", 1.0),
                repetition_penalty=provider.get("repetition_penalty", 5.0),
                top_k=provider.get("top_k", 30),
                top_p=provider.get("top_p", 0.85),
            )

        if engine == "omnivoice":
            return OmniVoiceTTSModel(
                model_name=model_name,
                language=provider.get("language") or language_name or language_code,
                device_map=provider.get("device_map", "auto"),
                num_step=provider.get("num_step", 32),
                guidance_scale=provider.get("guidance_scale", 2.0),
            )

        if engine == "spark_tts":
            return SparkTTSModel(
                model_name=model_name,
                device=provider.get("device", "auto"),
                speaker_id=provider.get("speaker_id"),
                gender=provider.get("gender", "female"),
                pitch=provider.get("pitch", "moderate"),
                speed=provider.get("speed", "moderate"),
                prompt_speech_path=provider.get("prompt_speech_path"),
                prompt_text=provider.get("prompt_text"),
            )

        if engine == "azure":
            return AzureTTSModel(model_name)

        if engine == "google":
            return GoogleTTSModel(model_name)

        if engine == "custom":
            from app.services.kalabari_tts import KalabariTTS
            return KalabariTTS(model_name)

        raise ValueError(
            f"Unsupported TTS engine: {engine}"
        )

    def get_tts(self, language):

        language = language.strip().lower()

        if (
            language in LANGUAGE_MODELS
            and "alias_of" in LANGUAGE_MODELS[language]
        ):
            language = LANGUAGE_MODELS[language]["alias_of"]

        if language not in LANGUAGE_MODELS:
            raise ValueError(
                f"Unsupported language: {language}"
            )

        if language in self.loaded_models:
            return self.loaded_models[language]

        config = LANGUAGE_MODELS[language]
        providers = config.get("providers", [])

        if not providers:
            raise RuntimeError(
                f"No TTS providers configured for {language}"
            )

        errors = []

        for provider in providers:

            try:
                model = self._build_model(
                    provider,
                    language_code=language,
                    language_name=config.get("name"),
                )

                self.loaded_models[language] = model

                print(
                    f"{language} -> "
                    f"{provider['engine']} loaded successfully."
                )

                return model

            except Exception as e:

                message = (
                    f"{provider['engine']} failed: {e}"
                )

                print(message)
                errors.append(message)

        raise RuntimeError(
            f"No provider available for {language}. "
            + " | ".join(errors)
        )


    def speak(self, language, text, output_path):
        """
        Synthesize speech using the primary loaded provider, and automatically
        fall back to subsequent configured providers if synthesis fails at runtime
        (e.g. transient network failure on a cloud/Edge provider).
        """
        lang_key = language.strip().lower()
        if lang_key in LANGUAGE_MODELS and "alias_of" in LANGUAGE_MODELS[lang_key]:
            lang_key = LANGUAGE_MODELS[lang_key]["alias_of"]

        model = self.get_tts(lang_key)
        try:
            model.speak(text, output_path)
            return model
        except Exception as primary_err:
            config = LANGUAGE_MODELS[lang_key]
            providers = config.get("providers", [])
            failed_name = getattr(model, "model_name", None)
            print(
                f"Primary TTS provider for {lang_key} ({failed_name}) failed "
                f"during synthesis: {primary_err}. Trying fallbacks..."
            )

            errors = [f"{failed_name}: {primary_err}"]
            for provider in providers:
                if provider.get("model") == failed_name:
                    continue
                try:
                    fallback_model = self._build_model(
                        provider,
                        language_code=lang_key,
                        language_name=config.get("name"),
                    )
                    fallback_model.speak(text, output_path)
                    self.loaded_models[lang_key] = fallback_model
                    print(
                        f"{lang_key} -> fallback {provider['engine']} "
                        f"({provider['model']}) succeeded."
                    )
                    return fallback_model
                except Exception as fb_err:
                    errors.append(f"{provider['engine']}:{provider['model']} failed: {fb_err}")

            raise RuntimeError(
                f"All TTS providers failed for {lang_key}. " + " | ".join(errors)
            ) from primary_err


model_manager = ModelManager()
