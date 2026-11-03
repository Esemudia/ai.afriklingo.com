import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import FileResponse

from app.animation.cartoon_renderer import (
    BACKGROUND_RENDERERS,
    CHARACTER_RENDERERS,
    render_frame,
)
from app.animation.story_pipeline import (
    create_animated_story,
    create_animated_story_from_content,
    generate_dynamic_story,
    get_sample_story,
)
from app.animation.story_schema import (
    AnimatedStory,
    StoryFromTextRequest,
    StoryGenerationPromptRequest,
    StoryPreviewRequest,
)
from app.config.languages import LANGUAGE_MODELS
from app.services.model_manager import model_manager


router = APIRouter(
    prefix="/animation",
    tags=["Animation & Story Studio"],
)

STORIES_DIR = Path("video/stories").resolve()


def _get_formatted_languages() -> List[Dict[str, Any]]:
    """Returns the list of formatted languages from configuration."""
    return [
        {
            "code": code,
            "name": info.get("name", code.title()),
            "providers": [p.get("engine") for p in info.get("providers", [])],
            "stt_model": info.get("stt_model"),
        }
        for code, info in LANGUAGE_MODELS.items()
    ]


def _read_story_metadata(story_dir: Path) -> Optional[Dict[str, Any]]:
    """Reads and parses metadata.json from a story directory."""
    meta_file = story_dir / "metadata.json"
    if meta_file.is_file():
        try:
            return json.loads(meta_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return None


def _find_story_dir(story_id: str, language: Optional[str] = None) -> Optional[Path]:
    """
    Locates the story directory inside the language subfolder,
    with fallback search across all language subdirectories.
    """
    if language:
        direct_path = STORIES_DIR / language / story_id
        if direct_path.is_dir():
            return direct_path

    if STORIES_DIR.exists():
        for lang_dir in STORIES_DIR.iterdir():
            if lang_dir.is_dir():
                candidate = lang_dir / story_id
                if candidate.is_dir() and (candidate / "metadata.json").is_file():
                    return candidate

        legacy_path = STORIES_DIR / story_id
        if legacy_path.is_dir() and (legacy_path / "metadata.json").is_file():
            return legacy_path

    return None


def _get_story_media(
    story_id: str,
    filename: str,
    media_type: str,
    language: Optional[str] = None,
) -> FileResponse:
    """Helper to serve a file (video or thumbnail) from a story directory."""
    story_dir = _find_story_dir(story_id, language=language)
    if not story_dir:
        lang_msg = f" in language '{language}'" if language else ""
        raise HTTPException(status_code=404, detail=f"Story '{story_id}'{lang_msg} not found.")

    target_file = story_dir / filename
    if not target_file.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"File '{filename}' not found for story '{story_id}'.",
        )

    return FileResponse(path=str(target_file), media_type=media_type, filename=target_file.name)


# ==============================================================================
# DISCOVERY & PREVIEW ENDPOINTS
# ==============================================================================

@router.get("/languages")
def get_languages():
    """Returns all supported languages configured in app/config/languages.py."""
    languages = _get_formatted_languages()
    return {"total": len(languages), "languages": languages}


@router.get("/options")
def get_animation_options():
    """
    Returns available backgrounds, characters, actions, and languages for building animated stories.
    """
    return {
        "backgrounds": list(BACKGROUND_RENDERERS.keys()),
        "characters": list(CHARACTER_RENDERERS.keys()),
        "actions": [
            "talk",
            "wave",
            "walk",
            "dance",
            "jump",
            "think",
            "point",
            "idle",
        ],
        "suggested_topics": [
            "clever tortoise and rooster folklore",
            "savanna safari and simba",
            "vibrant market day",
            "village festival and drumming",
            "friendship and kindness",
            "classroom and learning",
        ],
        "languages": _get_formatted_languages(),
    }


@router.post("/preview-frame")
def preview_frame(request: StoryPreviewRequest):
    """Renders a single still cartoon frame as PNG for real-time preview."""
    try:
        frame_img = render_frame(
            request.scene,
            time_seconds=request.timestamp,
            duration=4.0,
        )
        buffer = io.BytesIO()
        frame_img.save(buffer, format="PNG")
        buffer.seek(0)
        return Response(content=buffer.getvalue(), media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to render preview frame: {e}")


# ==============================================================================
# STORY GENERATION ENDPOINTS
# ==============================================================================

@router.post("/create")
def create_story(story: AnimatedStory):
    """Generates a full animated cartoon story MP4 with voice narration and audio-following subtitles."""
    try:
        metadata = create_animated_story(
            story=story,
            model_manager=model_manager,
            output_dir=str(STORIES_DIR),
        )
        return {
            "success": True,
            "message": f"Story '{story.title}' created successfully!",
            "story": metadata,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Story generation failed: {e}")


@router.post("/generate")
def generate_story_from_prompt(request: StoryGenerationPromptRequest):
    """
    Dynamically generates a full multi-scene animated cartoon story from a topic/prompt,
    localized in the requested African language with dynamic scenes, characters, and audio-following subtitles.
    """
    try:
        story = generate_dynamic_story(request)
        metadata = create_animated_story(
            story=story,
            model_manager=model_manager,
            output_dir=str(STORIES_DIR),
        )
        lang_name = LANGUAGE_MODELS.get(story.language, {}).get("name", story.language)
        return {
            "success": True,
            "message": f"Story '{story.title}' dynamically created in {lang_name}!",
            "story": metadata,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dynamic story generation failed: {e}")


@router.post("/from-text")
def create_story_from_text(request: StoryFromTextRequest):
    """
    Generates a full multi-scene animated cartoon story directly from raw text content.
    Automatically parses scenes, infers backgrounds, characters, actions, and educational vocabulary badges.
    """
    try:
        metadata = create_animated_story_from_content(
            content=request.content,
            language=request.language,
            title=request.title,
            character=request.character,
            story_id=request.story_id,
            model_manager=model_manager,
            output_dir=str(STORIES_DIR),
            fps=request.fps,
            width=request.width,
            height=request.height,
            theme=request.theme,
            background_music=request.background_music,
            music_volume=request.music_volume,
        )
        return {
            "success": True,
            "message": f"Story created successfully from text in '{request.language}'!",
            "story": metadata,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate story from text: {e}")


@router.post("/sample")
def create_sample(
    language: str = Query("sw", description="Language code from config/languages.py (e.g. sw, yo, ha, zu, ig, am, en)"),
    topic: Optional[str] = Query(None, description="Optional story topic (e.g. 'clever tortoise', 'market day', 'savanna')"),
):
    """Instantly creates a dynamic sample animated story in the chosen language."""
    lang_code = language.strip().lower()
    if lang_code not in LANGUAGE_MODELS:
        valid_keys = ", ".join(sorted(LANGUAGE_MODELS.keys()))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language '{language}'. Supported languages: {valid_keys}",
        )

    try:
        sample_story = get_sample_story(lang_code, topic=topic)
        metadata = create_animated_story(
            story=sample_story,
            model_manager=model_manager,
            output_dir=str(STORIES_DIR),
        )
        lang_name = LANGUAGE_MODELS[lang_code].get("name", lang_code)
        return {
            "success": True,
            "message": f"Sample story created successfully in '{lang_name}' ({lang_code})!",
            "story": metadata,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sample story creation failed: {e}")



# ==============================================================================
# STORY QUERY & MEDIA STREAMING ENDPOINTS
# ==============================================================================

@router.get("/stories")
def list_stories(
    language: Optional[str] = Query(None, description="Filter stories by language code (e.g. 'sw', 'yo', 'en')")
):
    """Lists all generated animated stories, with optional filtering by language."""
    if not STORIES_DIR.exists():
        return {"stories": []}

    results = []
    target_dirs = [STORIES_DIR / language] if language else [d for d in STORIES_DIR.iterdir() if d.is_dir()]

    for folder in target_dirs:
        if not folder.is_dir():
            continue
        # Direct story folder
        meta = _read_story_metadata(folder)
        if meta:
            results.append(meta)
        else:
            # Language subfolder containing story folders
            for sub_folder in folder.iterdir():
                if sub_folder.is_dir():
                    sub_meta = _read_story_metadata(sub_folder)
                    if sub_meta:
                        results.append(sub_meta)

    return {"language": language, "stories": results} if language else {"stories": results}


@router.get("/stories/{story_id}/video")
@router.get("/stories/{language}/{story_id}/video")
def get_story_video(story_id: str, language: Optional[str] = None):
    """Streams the animated story MP4 video file directly."""
    return _get_story_media(story_id, "story.mp4", "video/mp4", language=language)


@router.get("/stories/{story_id}/thumbnail")
@router.get("/stories/{language}/{story_id}/thumbnail")
def get_story_thumbnail(story_id: str, language: Optional[str] = None):
    """Serves the story thumbnail PNG image."""
    return _get_story_media(story_id, "thumbnail.png", "image/png", language=language)


@router.get("/stories/{story_id}/subtitles.vtt")
@router.get("/stories/{language}/{story_id}/subtitles.vtt")
def get_story_vtt_subtitles(story_id: str, language: Optional[str] = None):
    """Streams the WebVTT subtitle track file for video players."""
    return _get_story_media(story_id, "subtitles.vtt", "text/vtt", language=language)


@router.get("/stories/{story_id}/subtitles.srt")
@router.get("/stories/{language}/{story_id}/subtitles.srt")
def get_story_srt_subtitles(story_id: str, language: Optional[str] = None):
    """Streams the SubRip (SRT) subtitle file for video players."""
    return _get_story_media(story_id, "subtitles.srt", "text/plain", language=language)


@router.get("/stories/{story_id}")
@router.get("/stories/{language}/{story_id}")
def get_story(story_id: str, language: Optional[str] = None):
    """Retrieves full metadata for a specific story ID."""
    story_dir = _find_story_dir(story_id, language=language)
    if not story_dir:
        lang_msg = f" in language '{language}'" if language else ""
        raise HTTPException(status_code=404, detail=f"Story '{story_id}'{lang_msg} not found.")

    meta = _read_story_metadata(story_dir)
    if not meta:
        raise HTTPException(status_code=500, detail=f"Error reading metadata for story '{story_id}'.")

    return meta

