import os
import logging
from typing import Optional
import torch

logger = logging.getLogger(__name__)

class KalabariTranslationService:
    """
    Kalabari Machine Translation Service (English <-> Kalabari).
    Uses Meta NLLB-200 (No Language Left Behind) pre-trained base model.
    Optimized for fast inference on Contabo VPS CPU.
    """

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path or os.getenv("KALABARI_TRANSLATION_MODEL", "facebook/nllb-200-distilled-600M")
        self.device = os.getenv("TRANSLATION_DEVICE", "cpu")
        self.model = None
        self.tokenizer = None

    def load_model(self):
        if self.model is not None:
            return

        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

        target = self.model_path
        if os.path.exists("models/kalabari_translation"):
            target = "models/kalabari_translation"
            logger.info(f"Loading custom fine-tuned Kalabari translation model from {target}")
        else:
            logger.info(f"Loading base NLLB model: {target} on {self.device}")

        self.tokenizer = AutoTokenizer.from_pretrained(target)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(target).to(self.device)
        self.model.eval()

    def translate(self, text: str, source_lang: str = "en", target_lang: str = "kbo") -> str:
        """
        Translates text between English and Kalabari.
        source_lang: 'en' or 'kbo'
        target_lang: 'kbo' or 'en'
        """
        self.load_model()
        text = text.strip()
        if not text:
            return ""

        # Language mapping for NLLB
        # Kalabari uses Latin script (kbo_Latn) or fallback to closest Niger-Congo/Ijaw representation
        src_code = "eng_Latn" if source_lang in ["en", "eng"] else "kbo_Latn"
        tgt_code = "kbo_Latn" if target_lang in ["kbo", "kalabari"] else "eng_Latn"

        # If source language is not directly supported in base NLLB tokenizer vocab,
        # set source code to closest Latn language or use fallback
        try:
            if hasattr(self.tokenizer, "lang_code_to_id"):
                if src_code not in self.tokenizer.lang_code_to_id:
                    src_code = "eng_Latn" if source_lang == "en" else "ibo_Latn"
                if tgt_code not in self.tokenizer.lang_code_to_id:
                    tgt_code = "ibo_Latn" if target_lang == "kbo" else "eng_Latn"

            inputs = self.tokenizer(text, return_tensors="pt").to(self.device)
            forced_bos_token_id = (
                self.tokenizer.lang_code_to_id.get(tgt_code)
                if hasattr(self.tokenizer, "lang_code_to_id")
                else None
            )

            with torch.no_grad():
                generated_tokens = self.model.generate(
                    **inputs,
                    forced_bos_token_id=forced_bos_token_id,
                    max_length=200,
                    num_beams=3,
                    early_stopping=True,
                )

            translation = self.tokenizer.batch_decode(
                generated_tokens, skip_special_tokens=True
            )[0]
            return translation.strip()

        except Exception as e:
            logger.error(f"Translation failed: {e}")
            return f"[Translation unavailable: {e}]"
