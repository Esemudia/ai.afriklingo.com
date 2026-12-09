import os

import numpy as np
import scipy.io.wavfile
import torch

from transformers import (
    AutoConfig,
    AutoTokenizer,
    VitsModel,
)

from app.services.tts.base import BaseTTSModel


class HuggingFaceTTSModel(BaseTTSModel):

    def __init__(self, model_name):

        print(f"Loading Hugging Face VITS model: {model_name}")

        self.model_name = model_name
        config = AutoConfig.from_pretrained(model_name)

        if config.model_type != "vits":
            raise ValueError(
                f"Model '{model_name}' has architecture "
                f"'{config.model_type}', not VITS. "
                "Use its dedicated model loader."
            )

        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name
        )

        self.model = VitsModel.from_pretrained(
            model_name
        )

        self.model.eval()

        print(f"VITS model loaded: {model_name}")

    def _encode_text(self, text: str) -> dict:
        """
        Encode text safely for VITS tokenizers.

        Some MMS/Simba VITS checkpoints (e.g. UBC-NLP/Simba-TTS-twi-asanti)
        register a real alphabet character such as 'a' as pad_token (ID 0)
        with special=True. Calling tokenizer(text) splits on special tokens
        before VitsTokenizer._tokenize() can intersperse blanks, causing
        single-letter inputs like 'A' to collapse to a single blank token [0].
        Running prepare_for_tokenization -> _tokenize -> convert_tokens_to_ids
        preserves blank interspersing for every character in the vocabulary.
        """
        if hasattr(self.tokenizer, "prepare_for_tokenization") and hasattr(
            self.tokenizer, "_tokenize"
        ):
            stripped = text.strip()
            encoder = getattr(self.tokenizer, "encoder", {})
            if len(stripped) == 1 and stripped.lower() in encoder:
                text = stripped.lower()

            prepared, _ = self.tokenizer.prepare_for_tokenization(text)

            if not prepared or not prepared.strip():
                raise ValueError(
                    f"Input text {text!r} contains no characters supported by "
                    f"model '{self.model_name}'."
                )

            tokens = self.tokenizer._tokenize(prepared)
            token_ids = self.tokenizer.convert_tokens_to_ids(tokens)

            if not token_ids:
                raise ValueError(
                    f"Tokenizer produced no tokens for {text!r} "
                    f"in model '{self.model_name}'."
                )

            input_ids = torch.tensor([token_ids], dtype=torch.long)
            attention_mask = torch.ones_like(input_ids)
            return {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
            }

        return self.tokenizer(text, return_tensors="pt")

    def speak(self, text, output_path):

        if not text or not text.strip():
            raise ValueError("TTS text cannot be empty.")

        os.makedirs(
            os.path.dirname(os.path.abspath(output_path)),
            exist_ok=True,
        )

        inputs = self._encode_text(text)

        with torch.no_grad():
            waveform = self.model(**inputs).waveform

        audio = np.asarray(
            waveform.squeeze().cpu().numpy(),
            dtype=np.float32,
        )

        if audio.ndim != 1 or audio.size == 0:
            raise RuntimeError(
                "VITS generated empty or invalid audio."
            )

        if not np.isfinite(audio).all():
            raise RuntimeError(
                "VITS generated non-finite audio values."
            )

        if np.max(np.abs(audio)) == 0:
            raise RuntimeError(
                "VITS generated silent audio."
            )

        scipy.io.wavfile.write(
            output_path,
            rate=self.model.config.sampling_rate,
            data=audio,
        )
