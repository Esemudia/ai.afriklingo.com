from typing import Optional
from fastapi import APIRouter, Query

from app.models.schemas import TextRequest, DeleteAudioRequest
from app.services.tts_service import TTSService

router = APIRouter(
    prefix="/tts",
    tags=["Text To Speech"]
)

tts = TTSService()


@router.post("/")
async def generate(request: TextRequest):

   return tts.generate(
        request.language,
        request.course,
        request.module,
        request.lesson,
        request.filename,
        request.text,
        translate=request.translate,
    )


@router.delete("/")
async def delete_audio(
    language: Optional[str] = Query(None, description="Language folder (e.g. 'yo', 'sw')"),
    course: Optional[str] = Query(None, description="Course folder (e.g. 'alphabets')"),
    module: Optional[str] = Query(None, description="Module folder"),
    lesson: Optional[str] = Query(None, description="Lesson folder"),
    filename: Optional[str] = Query(None, description="Audio file name (with or without .wav)"),
    audio_path: Optional[str] = Query(None, description="Relative path within audio/"),
    delete_all: bool = Query(False, description="Set to true to delete all audio contents"),
):
    return tts.delete(
        language=language,
        course=course,
        module=module,
        lesson=lesson,
        filename=filename,
        audio_path=audio_path,
        delete_all=delete_all,
    )


@router.post("/delete")
async def delete_audio_post(request: DeleteAudioRequest):
    return tts.delete(
        language=request.language,
        course=request.course,
        module=request.module,
        lesson=request.lesson,
        filename=request.filename,
        audio_path=request.audio_path,
        delete_all=request.delete_all,
    )