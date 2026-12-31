from typing import Optional
from pydantic import BaseModel


class TextRequest(BaseModel):

    language: str

    course: str

    module: str

    lesson: str

    filename: str

    text: str

    translate: Optional[bool] = None


class PronunciationRequest(BaseModel):

    language: str

    expected: str

    audioPath: str


class DeleteAudioRequest(BaseModel):

    language: Optional[str] = None

    course: Optional[str] = None

    module: Optional[str] = None

    lesson: Optional[str] = None

    filename: Optional[str] = None

    audio_path: Optional[str] = None

    delete_all: bool = False