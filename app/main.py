import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.routers import animation, pronunciation, speech, stt, tts

app = FastAPI(
    title="AfrikLingo AI",
    description="African Languages AI API with Speech Synthesis, Pronunciation & Animated Stories",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "Content-Length"],
    max_age=600,
)

# Ensure media folders exist and mount static access
os.makedirs("video", exist_ok=True)
os.makedirs("audio", exist_ok=True)
app.mount("/video", StaticFiles(directory="video"), name="video")
app.mount("/audio", StaticFiles(directory="audio"), name="audio")

# Include Routers
app.include_router(tts.router)
app.include_router(stt.router)
app.include_router(pronunciation.router)
app.include_router(animation.router)
app.include_router(speech.router)


@app.get("/")
async def root():
    return {
        "status": "running",
        "message": "AfrikLingo AI is ready 🚀",
        "features": [
            "Text to Speech (TTS)",
            "Speech to Text (STT)",
            "Pronunciation Assessment",
            "Story Animation Studio",
        ],
    }
