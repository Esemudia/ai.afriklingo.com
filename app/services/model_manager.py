
from app.config.languages import LANGUAGE_MODELS

from app.services.tts.coqui_model import CoquiTTSModel
from app.services.tts.huggingface_model import HuggingFaceTTSModel
from app.services.tts.azure_model import AzureTTSModel
from app.services.tts.google_model import GoogleTTSModel
from app.services.tts.xtts_model import XTTSModel
from app.services.tts.omnivoice_model import OmniVoiceTTSModel


class ModelManager:

    def __init__(self):
        self.loaded_models = {}

    def _build_model(self, provider, language_code=None, language_name=None):

        engine = provider["engine"]
        model_name = provider["model"]

        if engine == "coqui":
            return CoquiTTSModel(model_name)

        if engine == "huggingface":
            return HuggingFaceTTSModel(model_name)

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


model_manager = ModelManager()
