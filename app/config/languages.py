
TRANSLATION_MODEL = "facebook/nllb-200-distilled-600M"

WHISPER = "large-v3"
MMS_ASR = "facebook/mms-1b-all"

LANGUAGE_MODELS = {
    "en": {
        "name": "English",
        "providers": [
            {
                "engine": "coqui",
                "model": "tts_models/en/ljspeech/tacotron2-DDC",
            }
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "en",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "eng_Latn",
    },

    "sw": {
        "name": "Swahili",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-swh"}
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "sw",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "swh_Latn",
    },

    "am": {
        "name": "Amharic",
        "providers": [
            {
                "engine": "edge",
                "model": "am-ET-MekdesNeural",
            },
            {
                "engine": "huggingface",
                "model": "facebook/mms-tts-amh",
                "fallback": True,
            },
            {
                "engine": "omnivoice",
                "model": "gheero-Leyu/amharic-omnivoice-tts",
                "language": "Amharic",
                "device_map": "auto",
                "num_step": 32,
                "guidance_scale": 2.0,
                "fallback": True,
            },
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "am",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "amh_Ethi",
    },


    "yo": {
        "name": "Yoruba",
        "providers": [
            {
                "engine": "huggingface",
                "model": "facebook/mms-tts-yor",
                "speaking_rate": 0.85,
            }
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "yo",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "yor_Latn",
    },

    "ha": {
        "name": "Hausa",
        "providers": [
            {"engine": "huggingface", "model": "openai/whisper-large-v3-turbo"}
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "ha",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "hau_Latn",
    },

    "zu": {
        "name": "Zulu",
        "providers": [
            {
                "engine": "edge",
                "model": "zu-ZA-ThandoNeural",
            },
            {
                "engine": "azure",
                "model": "zu-ZA-ThandoNeural",
                "fallback": True,
            },
            {
                "engine": "omnivoice",
                "model": "k2-fsa/OmniVoice",
                "language": "Zulu",
                "device_map": "auto",
                "num_step": 32,
                "guidance_scale": 2.0,
                "fallback": True,
            },
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "zul",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "zul_Latn",
    },

    "xh": {
        "name": "Xhosa",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-xho"}
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "xho",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "xho_Latn",
    },

    "ig": {
        "name": "Igbo",
        "providers": [
            {
                "engine": "xtts",
                "model": "samuelolubukun/xtts-v2-igbo-openbible-conversational",
                "language": "ig",
                "speaker_wav": "samples/sample5_ref.wav",
                "device": "auto",
            },
            {
                "engine": "omnivoice",
                "model": "k2-fsa/OmniVoice",
                "language": "Igbo",
                "device_map": "auto",
                "num_step": 32,
                "guidance_scale": 2.0,
                "fallback": True,
            },
            {
                "engine": "huggingface",
                "model": "nexusbert/igbo-mms-tts",
                "fallback": True,
            },
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "ibo",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "ibo_Latn",
    },


    "so": {
        "name": "Somali",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-som"}
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "so",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "som_Latn",
    },

    "rw": {
        "name": "Kinyarwanda",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-kin"}
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "kin",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "kin_Latn",
    },

    "lg": {
        "name": "Luganda",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-lug"}
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "lug",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "lug_Latn",
    },

    "sn": {
        "name": "Shona",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-sna"}
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "sn",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "sna_Latn",
    },

    "tw": {
        "name": "Twi",
        "providers": [
            {
                "engine": "huggingface",
                "model": "PrinceAlhassanNasamu/tekyerema-tts-twi",
            },
            {
                "engine": "huggingface",
                "model": "rnjema-unima/mms-tts-asante-twi-bibletts",
                "fallback": True,
            },
            {
                "engine": "huggingface",
                "model": "facebook/mms-tts-aka",
                "fallback": True,
            },
            {
                "engine": "huggingface",
                "model": "UBC-NLP/Simba-TTS-twi-asanti",
                "fallback": True,
            },
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "twi",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "twi_Latn",
    },

    "ee": {
        "name": "Ewe",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-ewe"}
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "ewe",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "ewe_Latn",
    },

    "wo": {
        "name": "Wolof",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-wol"}
        ],
        "stt_engine": "mms",
        "stt_model": MMS_ASR,
        "stt_language": "wol",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "wol_Latn",
    },

    "ln": {
        "name": "Lingala",
        "providers": [
            {"engine": "huggingface", "model": "facebook/mms-tts-lin"}
        ],
        "stt_engine": "whisper",
        "stt_model": WHISPER,
        "stt_language": "ln",
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "lin_Latn",
    },

    "pcm": {
        "name": "Nigerian Pidgin",
        "providers": [
            {
                "engine": "edge",
                "model": "en-NG-AbeoNeural",
            },
            {
                "engine": "spark_tts",
                "model": "9jaLingo/9jaLingo-TTS-African-ckpt-25k",
                "device": "auto",
                "speaker_id": "PP1F3",
                "gender": "female",
                "pitch": "moderate",
                "speed": "moderate",
                "fallback": True,
            },
        ],
        "stt_engine": "eko_stt",
        "stt_model": "munasco/eko-stt-v1",
        "stt_language": "pcm",
        "stt_fallback": {
            "engine": "peft_whisper",
            "model": "Axiveri/NaijaVox-2.0",
            "base_model": "openai/whisper-large-v3",
            "language": "pcm",
        },
        "translation_model": None,
        "translation_language": None,
        "translation_status": "CUSTOM_MODEL_REQUIRED",
    },

    "pidgin": {
        "name": "Nigerian Pidgin",
        "alias_of": "pcm",
        "providers": [
            {
                "engine": "edge",
                "model": "en-NG-AbeoNeural",
            },
            {
                "engine": "spark_tts",
                "model": "9jaLingo/9jaLingo-TTS-African-ckpt-25k",
                "device": "auto",
                "speaker_id": "PP1F3",
                "gender": "female",
                "pitch": "moderate",
                "speed": "moderate",
                "fallback": True,
            },
        ],
        "stt_engine": "eko_stt",
        "stt_model": "munasco/eko-stt-v1",
        "stt_language": "pcm",
        "stt_fallback": {
            "engine": "peft_whisper",
            "model": "Axiveri/NaijaVox-2.0",
            "base_model": "openai/whisper-large-v3",
            "language": "pcm",
        },
        "translation_model": None,
        "translation_language": None,
        "translation_status": "CUSTOM_MODEL_REQUIRED",
    },

    "kbo": {
        "name": "Kalabari",
        "providers": [
            {
                "engine": "custom",
                "model": "models/kalabari_tts",
            },
            {
                "engine": "huggingface",
                "model": "facebook/mms-tts-ijo",
                "fallback": True,
            },
        ],
        "stt_engine": "custom",
        "stt_model": "models/kalabari_stt",
        "stt_language": None,
        "stt_fallback": {
            "engine": "whisper",
            "model": "small",
            "language": None,
        },
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "kbo_Latn",
    },

    "kalabari": {
        "name": "Kalabari",
        "alias_of": "kbo",
        "providers": [
            {
                "engine": "custom",
                "model": "models/kalabari_tts",
            },
            {
                "engine": "huggingface",
                "model": "facebook/mms-tts-ijo",
                "fallback": True,
            },
        ],
        "stt_engine": "custom",
        "stt_model": "models/kalabari_stt",
        "stt_language": None,
        "stt_fallback": {
            "engine": "whisper",
            "model": "small",
            "language": None,
        },
        "translation_model": TRANSLATION_MODEL,
        "translation_language": "kbo_Latn",
    },
}

