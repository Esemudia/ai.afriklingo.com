import os
import tempfile
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Optional

from app.services.kalabari_stt import KalabariSTT
from app.services.kalabari_tts import KalabariTTS
from app.services.kalabari_translation import KalabariTranslationService

router = APIRouter(prefix="/speech/kalabari", tags=["Kalabari AI (STT, TTS, Translation)"])

_stt = None
_tts = None
_translation = None

def get_stt() -> KalabariSTT:
    global _stt
    if _stt is None:
        _stt = KalabariSTT()
    return _stt

def get_tts() -> KalabariTTS:
    global _tts
    if _tts is None:
        _tts = KalabariTTS(os.getenv("KALABARI_TTS_MODEL"))
    return _tts

def get_translation() -> KalabariTranslationService:
    global _translation
    if _translation is None:
        _translation = KalabariTranslationService(os.getenv("KALABARI_TRANSLATION_MODEL"))
    return _translation

class TTSRequest(BaseModel):
    text: str = Field(..., description="Kalabari text to synthesize into spoken audio")

class TranslationRequest(BaseModel):
    text: str = Field(..., description="Text to translate")
    source_lang: str = Field("en", description="Source language code ('en' or 'kbo')")
    target_lang: str = Field("kbo", description="Target language code ('kbo' or 'en')")

@router.get("/status")
async def kalabari_status():
    """Returns status and configuration for Kalabari AI models."""
    return {
        "language": "Kalabari",
        "iso_code": "kbo",
        "stt": {
            "configured_model": os.getenv("KALABARI_STT_MODEL", "models/kalabari_stt"),
            "device": os.getenv("STT_DEVICE", "cpu"),
            "compute_type": os.getenv("STT_COMPUTE_TYPE", "int8"),
        },
        "tts": {
            "configured_model": os.getenv("KALABARI_TTS_MODEL", "models/kalabari_tts"),
            "device": os.getenv("TTS_DEVICE", "cpu"),
        },
        "translation": {
            "configured_model": os.getenv("KALABARI_TRANSLATION_MODEL", "facebook/nllb-200-distilled-600M"),
            "device": os.getenv("TRANSLATION_DEVICE", "cpu"),
        },
    }

@router.post("/stt")
async def transcribe(audio: UploadFile = File(...)):
    """Transcribes Kalabari speech audio to text."""
    suffix = os.path.splitext(audio.filename or "upload.wav")[1] or ".wav"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await audio.read())
            temp_path = tmp.name
        text = get_stt().transcribe_file(temp_path)
        return {
            "success": True,
            "language": "kalabari",
            "iso_code": "kbo",
            "text": text,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Kalabari STT failed: {exc}")
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

@router.post("/tts")
async def synthesize(request: TTSRequest):
    """Synthesizes Kalabari text to spoken audio (WAV)."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="text is required")
    output = tempfile.mktemp(suffix=".wav")
    try:
        get_tts().synthesize(request.text, output)
        return FileResponse(output, media_type="audio/wav", filename="kalabari.wav")
    except NotImplementedError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Kalabari TTS failed: {exc}")

@router.post("/translate")
async def translate(request: TranslationRequest):
    """Translates text between English and Kalabari."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="text is required")
    try:
        translated_text = get_translation().translate(
            text=request.text,
            source_lang=request.source_lang,
            target_lang=request.target_lang,
        )
        return {
            "success": True,
            "source_lang": request.source_lang,
            "target_lang": request.target_lang,
            "input_text": request.text,
            "translated_text": translated_text,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Kalabari translation failed: {exc}")
