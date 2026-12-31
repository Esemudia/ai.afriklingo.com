import os
import re
from typing import Optional

from app.config.languages import LANGUAGE_MODELS, TRANSLATION_MODEL


_COMMON_ENGLISH_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "doing", "done", "for", "from", "get",
    "go", "going", "good", "got", "had", "has", "have", "he", "her", "here",
    "hers", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its",
    "just", "know", "like", "let", "love", "make", "me", "more", "morning",
    "afternoon", "evening", "night", "my", "name", "new", "no", "not", "now",
    "of", "on", "one", "or", "our", "out", "please", "really", "right", "say",
    "see", "she", "should", "so", "some", "sorry", "thank", "thanks", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "time",
    "to", "today", "tomorrow", "too", "up", "us", "very", "want", "was", "we",
    "welcome", "well", "were", "what", "when", "where", "which", "who", "why",
    "will", "with", "would", "yes", "yesterday", "you", "your", "hello", "hi",
    "bye", "goodbye", "friend", "friends", "family", "water", "food", "house",
    "home", "school", "book", "teacher", "student", "learn", "learning",
    "speak", "help", "eat", "drink", "sleep", "come", "work", "day", "happy",
}

_COMMON_ENGLISH_PHRASES = {
    "good morning", "good afternoon", "good evening", "good night",
    "thank you", "how are you", "i love you", "see you", "excuse me",
    "i am sorry", "my name is", "nice to meet you", "you are welcome",
    "what is your name", "how much", "where are you", "i am fine",
}


def looks_like_english(text: str) -> bool:
    """
    Conservatively detect whether an input string is English prose/greeting
    rather than an African-language word or phrase.
    """
    if not text or not text.strip():
        return False

    # Any non-ASCII letter (sub-dots, tone marks, Ethiopic, ɔ/ɛ, etc.)
    # indicates target-language orthography, not English.
    if any(ord(ch) > 127 and ch.isalpha() for ch in text):
        return False

    cleaned = re.sub(r"[^a-z\s']", " ", text.lower()).strip()
    if not cleaned:
        return False

    if cleaned in _COMMON_ENGLISH_PHRASES:
        return True

    words = [w.strip("'") for w in cleaned.split() if w.strip("'")]
    if not words:
        return False

    # Single-word English greetings/commands
    if len(words) == 1:
        return words[0] in {
            "hello", "hi", "goodbye", "bye", "welcome", "thanks",
            "please", "sorry", "morning", "afternoon", "evening",
            "water", "food", "school", "house", "friend", "teacher",
        }

    # Multi-word: require a clear majority of English words (>= 2 and >= 60%)
    matches = sum(1 for w in words if w in _COMMON_ENGLISH_WORDS)
    return matches >= 2 and (matches / len(words)) >= 0.6


_YORUBA_TONE_PHRASES = {
    "e karo": "Ẹ káàrọ̀",
    "e kaaro": "Ẹ káàrọ̀",
    "ekaro": "Ẹ káàrọ̀",
    "ekaaro": "Ẹ káàrọ̀",
    "e kasan": "Ẹ káàsán",
    "e kaasan": "Ẹ káàsán",
    "e kale": "Ẹ káalẹ́",
    "e kaale": "Ẹ káalẹ́",
    "e kurole": "Ẹ kúùrọ̀lẹ́",
    "o daaro": "Ó dàárọ̀",
    "odaaro": "Ó dàárọ̀",
    "o dabo": "Ó dàbọ̀",
    "odabo": "Ó dàbọ̀",
    "e kaabo": "Ẹ káàbọ̀",
    "ekaabo": "Ẹ káàbọ̀",
    "kaabo": "Káàbọ̀",
    "bawo ni": "Báwo ni",
    "bawo ni o se wa": "Báwo ni o ṣe wà",
    "se daadaa ni": "Ṣé dáadáa ni",
    "mo wa daadaa": "Mo wà dáadáa",
    "e se": "Ẹ ṣé",
    "ese": "Ẹ ṣé",
    "e se gan": "Ẹ ṣé gan-an",
    "e se gan ni": "Ẹ ṣé gan-an ni",
    "o se": "O ṣé",
    "ko tope": "Kò tọ́pẹ́",
    "e joo": "Ẹ jọ̀ọ́",
    "joo": "Jọ̀ọ́",
    "e ma binu": "Ẹ má bínú",
    "ma binu": "Má bínú",
    "oruko mi ni": "Orúkọ mi ni",
    "mo nife re": "Mo nífẹ̀ẹ́ rẹ",
}

_ENGLISH_TO_LANGUAGE_PHRASES = {
    "yo": {
        "good morning": "Ẹ káàrọ̀",
        "good afternoon": "Ẹ káàsán",
        "good evening": "Ẹ káalẹ́",
        "good night": "Ó dàárọ̀",
        "hello": "Báwo ni",
        "hi": "Báwo ni",
        "how are you": "Báwo ni o ṣe wà",
        "i am fine": "Mo wà dáadáa",
        "thank you": "Ẹ ṣé",
        "thank you very much": "Ẹ ṣé púpọ̀",
        "thanks": "Ẹ ṣé",
        "you are welcome": "Kò tọ́pẹ́",
        "welcome": "Ẹ káàbọ̀",
        "goodbye": "Ó dàbọ̀",
        "bye": "Ó dàbọ̀",
        "please": "Ẹ jọ̀ọ́",
        "sorry": "Ẹ má bínú",
        "yes": "Bẹ́ẹ̀ ni",
        "no": "Rárá",
    },
}

_YORUBA_DIACRITIC_CHARS = set("ẹọṣáàéèíìóòúùńǹẸỌṢÁÀÉÈÍÌÓÒÚÙŃǸ")


def has_yoruba_diacritics(text: str) -> bool:
    return any(ch in _YORUBA_DIACRITIC_CHARS for ch in text)


class TranslationService:

    def __init__(self):
        self.models = {}
        self.tokenizers = {}

    def _get_model_and_tokenizer(self, model_name: str):
        if model_name not in self.models:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            device = os.getenv("TRANSLATION_DEVICE", "cpu")
            print(f"Loading translation model: {model_name} on {device}")
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(device)
            model.eval()
            self.tokenizers[model_name] = tokenizer
            self.models[model_name] = (model, device)
        return self.models[model_name], self.tokenizers[model_name]

    def translate_from_english(self, text: str, target_language: str) -> str:
        lang_key = target_language.strip().lower()
        cfg = LANGUAGE_MODELS.get(lang_key)
        if cfg and "alias_of" in cfg:
            lang_key = cfg["alias_of"]
            cfg = LANGUAGE_MODELS.get(lang_key)

        if not cfg:
            return text

        # Exact curated greeting/phrase overrides before neural translation.
        phrase_map = _ENGLISH_TO_LANGUAGE_PHRASES.get(lang_key)
        if phrase_map:
            cleaned = re.sub(r"\s+", " ", text).strip()
            punct = ""
            core = cleaned
            if core and core[-1] in ".!?":
                punct = core[-1]
                core = core[:-1].strip()
            norm_key = re.sub(r"[^a-z\s]", "", core.lower()).strip()
            norm_key = re.sub(r"\s+", " ", norm_key)
            if norm_key in phrase_map:
                return phrase_map[norm_key] + punct

        model_name = cfg.get("translation_model") or TRANSLATION_MODEL
        tgt_code = cfg.get("translation_language")
        if not model_name or not tgt_code or tgt_code == "eng_Latn":
            return text

        import torch

        (model, device), tokenizer = self._get_model_and_tokenizer(model_name)

        if hasattr(tokenizer, "src_lang"):
            tokenizer.src_lang = "eng_Latn"

        inputs = tokenizer(text.strip(), return_tensors="pt").to(device)

        forced_bos_token_id = None
        if hasattr(tokenizer, "lang_code_to_id") and tgt_code in tokenizer.lang_code_to_id:
            forced_bos_token_id = tokenizer.lang_code_to_id[tgt_code]
        else:
            tok_id = tokenizer.convert_tokens_to_ids(tgt_code)
            if tok_id is not None and tok_id != tokenizer.unk_token_id:
                forced_bos_token_id = tok_id

        if forced_bos_token_id is None:
            return text

        with torch.no_grad():
            generated = model.generate(
                **inputs,
                forced_bos_token_id=forced_bos_token_id,
                max_length=200,
                num_beams=3,
                early_stopping=True,
            )

        translated = tokenizer.batch_decode(
            generated, skip_special_tokens=True
        )[0].strip()
        return translated or text

    def restore_yoruba_diacritics(self, text: str) -> str:
        """
        Restore Yoruba tone marks and under-dots on plain-ASCII Yoruba text
        so MMS-TTS produces natural tonal intonation instead of flat speech.
        """
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned or has_yoruba_diacritics(cleaned):
            return cleaned

        # Fast path for common greetings/phrases (handles optional trailing punctuation).
        punct = ""
        core = cleaned
        if core and core[-1] in ".!?":
            punct = core[-1]
            core = core[:-1].strip()

        key = re.sub(r"[^a-z\s]", "", core.lower()).strip()
        key = re.sub(r"\s+", " ", key)
        if key in _YORUBA_TONE_PHRASES:
            return _YORUBA_TONE_PHRASES[key] + punct

        # General neural diacritic restoration via Yo-ByT5
        import torch

        (model, device), tokenizer = self._get_model_and_tokenizer(
            "lazymonster/yobyt5-restoration"
        )
        inputs = tokenizer(
            cleaned, return_tensors="pt", padding=True, truncation=True
        ).to(device)
        with torch.no_grad():
            generated = model.generate(
                **inputs,
                max_length=200,
                num_beams=3,
                early_stopping=True,
            )
        restored = tokenizer.decode(generated[0], skip_special_tokens=True).strip()
        return restored or cleaned


translation_service = TranslationService()
