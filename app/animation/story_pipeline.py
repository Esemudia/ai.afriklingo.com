import json
import logging
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from app.animation.cartoon_renderer import HEIGHT, WIDTH, render_frame
    from app.animation.story_schema import AnimatedStory, StoryScene
    from app.animation.video_composer import VideoComposer
    from app.config.languages import LANGUAGE_MODELS
except ImportError:
    from animation.cartoon_renderer import HEIGHT, WIDTH, render_frame  # type: ignore
    from animation.story_schema import AnimatedStory, StoryScene  # type: ignore
    from animation.video_composer import VideoComposer  # type: ignore
    try:
        from config.languages import LANGUAGE_MODELS  # type: ignore
    except ImportError:
        LANGUAGE_MODELS = {}

logger = logging.getLogger("afriklingo.animation")


def estimate_speech_duration(text: str) -> float:
    """
    Estimates natural speaking duration in seconds based on word count.
    Average speech is ~2.5 - 3 words per second + pause padding.
    """
    words = len(text.strip().split()) if text else 5
    duration = max(3.5, words * 0.42 + 1.2)
    return float(round(duration, 2))


def generate_scene_audio(
    tts_model: Any,
    text: str,
    output_path: Path,
) -> bool:
    """
    Synthesizes audio using AfrikLingo TTS model.
    Returns True on success, False if TTS is unavailable or failed.
    """
    if tts_model is None:
        return False

    try:
        if hasattr(tts_model, "speak"):
            tts_model.speak(text, str(output_path))
        elif hasattr(tts_model, "tts_to_file"):
            tts_model.tts_to_file(text=text, file_path=str(output_path))
        else:
            return False

        if output_path.exists() and output_path.stat().st_size > 0:
            return True
    except Exception as e:
        logger.warning(f"TTS synthesis failed for scene text: {e}")

    return False


def create_animated_story(
    story: AnimatedStory,
    model_manager: Any = None,
    output_dir: str = "video/stories",
) -> Dict[str, Any]:
    """
    High-level end-to-end animation pipeline:
    1. Generates or normalizes audio per scene (with automatic cadence audio fallback).
    2. Renders cartoon frames directly into high-speed FFmpeg stdin stream.
    3. Concatenates scene audio and muxes with video into final HD MP4.
    4. Saves thumbnail and comprehensive metadata JSON.
    """
    if not story.scenes:
        raise ValueError("The story must contain at least one scene.")

    # Validate language against app.config.languages
    lang_code = story.language.strip().lower()
    if LANGUAGE_MODELS and lang_code not in LANGUAGE_MODELS:
        supported = ", ".join(sorted(LANGUAGE_MODELS.keys()))
        raise ValueError(
            f"Unsupported language code '{story.language}'. "
            f"Supported languages configured in config/languages.py: {supported}"
        )
    story.language = lang_code

    fps = getattr(story, "fps", 24) or 24
    width = getattr(story, "width", WIDTH) or WIDTH
    height = getattr(story, "height", HEIGHT) or HEIGHT
    composer = VideoComposer(fps=fps, width=width, height=height)

    output_root = Path(output_dir).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    story_dir = output_root / story.language / story.story_id
    story_dir.mkdir(parents=True, exist_ok=True)

    final_video_path = story_dir / "story.mp4"
    metadata_path = story_dir / "metadata.json"
    thumbnail_path = story_dir / "thumbnail.png"

    # Attempt to retrieve TTS model if model_manager provided
    tts_model = None
    if model_manager is not None:
        try:
            tts_model = model_manager.get_tts(story.language)
        except Exception as e:
            logger.info(f"Model manager could not load TTS for {story.language}: {e}. Cadence audio will be used.")

    normalized_audio_files: List[Path] = []
    scene_metadata: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="afriklingo_story_") as temp_dir_str:
        temp_dir = Path(temp_dir_str)

        # ------------------------------------------------------------------
        # Step 1: Generate & Prepare Audio Per Scene
        # ------------------------------------------------------------------
        for index, scene in enumerate(story.scenes):
            clean_audio = temp_dir / f"scene_{index:03d}.wav"
            narration_text = scene.narration.strip() if scene.narration else scene.subtitle.strip()

            # Check if custom audio already provided
            if scene.audio_path and Path(scene.audio_path).exists():
                composer.normalize_audio(scene.audio_path, clean_audio)
            else:
                raw_audio = temp_dir / f"scene_{index:03d}_raw.wav"
                tts_success = generate_scene_audio(tts_model, narration_text, raw_audio)

                if tts_success and raw_audio.exists():
                    composer.normalize_audio(raw_audio, clean_audio)
                else:
                    # Graceful acoustic fallback (pleasing melodic speech cadence)
                    est_dur = scene.duration or estimate_speech_duration(narration_text)
                    composer.generate_speech_cadence_audio(
                        text=narration_text,
                        duration=est_dur,
                        output_path=clean_audio,
                    )

            duration = composer.get_audio_duration(clean_audio)
            if scene.duration and scene.duration > duration:
                # Pad audio to requested duration if specified
                padded_audio = temp_dir / f"scene_{index:03d}_padded.wav"
                composer.generate_silence(scene.duration - duration, temp_dir / f"scene_{index:03d}_pad.wav")
                composer.concat_audio_clips(
                    [clean_audio, temp_dir / f"scene_{index:03d}_pad.wav"],
                    padded_audio,
                )
                clean_audio = padded_audio
                duration = scene.duration

            normalized_audio_files.append(clean_audio)
            scene_metadata.append({
                "scene": index + 1,
                "title": scene.title,
                "subtitle": scene.subtitle,
                "background": scene.background,
                "character": scene.character,
                "action": scene.action,
                "vocabulary": scene.vocabulary,
                "duration": round(duration, 2),
            })

        # ------------------------------------------------------------------
        # Step 2: Stream Cartoon Frames Directly to Silent Video
        # ------------------------------------------------------------------
        silent_video = temp_dir / "animation_silent.mp4"

        def frame_generator():
            saved_thumbnail = False
            for scene_obj, meta in zip(story.scenes, scene_metadata):
                sc_duration = meta["duration"]
                frame_count = max(1, int(sc_duration * fps))

                for frame_idx in range(frame_count):
                    t_sec = frame_idx / fps
                    frame = render_frame(scene_obj, t_sec, sc_duration)

                    if not saved_thumbnail:
                        frame.save(str(thumbnail_path), "PNG")
                        saved_thumbnail = True

                    yield frame

        composer.stream_frames_to_video(
            frame_generator=frame_generator(),
            output_path=silent_video,
            preset="veryfast",
            crf=22,
        )

        # ------------------------------------------------------------------
        # Step 3: Concatenate Audio Across All Scenes
        # ------------------------------------------------------------------
        combined_audio = temp_dir / "narration_master.wav"
        composer.concat_audio_clips(normalized_audio_files, combined_audio)

        # ------------------------------------------------------------------
        # Step 4: Final Mux (Video + Narration + Background Music)
        # ------------------------------------------------------------------
        composer.mux_video_and_audio(
            video_path=silent_video,
            audio_path=combined_audio,
            output_path=final_video_path,
            bg_music_path=story.background_music,
            music_volume=story.music_volume,
        )

    # ------------------------------------------------------------------
    # Step 5: Save Rich Metadata JSON
    # ------------------------------------------------------------------
    total_duration = sum(s["duration"] for s in scene_metadata)
    metadata = {
        "story_id": story.story_id,
        "title": story.title,
        "language": story.language,
        "video_url": f"/video/stories/{story.language}/{story.story_id}/story.mp4",
        "video_path": str(final_video_path),
        "thumbnail_url": f"/video/stories/{story.language}/{story.story_id}/thumbnail.png",
        "total_duration": round(total_duration, 2),
        "fps": fps,
        "resolution": f"{width}x{height}",
        "scenes_count": len(story.scenes),
        "scenes": scene_metadata,
    }

    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return metadata


def get_sample_story(language: str = "sw") -> AnimatedStory:
    """
    Dynamically generates a story from content text for the specified language.
    Eliminates hardcoded dummy templates and builds the story dynamically.
    """
    lang_code = language.strip().lower()
    if LANGUAGE_MODELS and lang_code not in LANGUAGE_MODELS:
        supported = ", ".join(sorted(LANGUAGE_MODELS.keys()))
        raise ValueError(
            f"Unsupported language code '{language}'. "
            f"Supported languages configured in config/languages.py: {supported}"
        )

    lang_name = LANGUAGE_MODELS.get(lang_code, {}).get("name", lang_code.upper())
    sample_content = (
        f"Welcome! Let us learn and explore {lang_name} together.\n"
        f"Look at the savanna plains and vibrant marketplace.\n"
        f"We celebrate and dance together with our friends!"
    )
    return story_from_content(
        content=sample_content,
        language=lang_code,
        title=f"Learning {lang_name}",
        character="juma",
    )


# ==============================================================================
# CONTENT TEXT TO ANIMATION ENGINE
# ==============================================================================

def infer_scene_background(text: str, prev_bg: Optional[str] = None) -> str:
    """
    Infers the most appropriate cartoon background from scene narration text,
    supporting multi-lingual keywords (Swahili, Yoruba, Hausa, Zulu, Igbo, Amharic, English).
    """
    t = text.lower()

    if any(k in t for k in ["soko", "oja", "market", "kasuwa", "ahia", "fruit", "matunda", "eso", "duka", "buy", "sell", "marikethe", "embe", "banana", "ndizi", "ገበያ"]):
        return "market"
    if any(k in t for k in ["savana", "mlima", "kilimanjaro", "mountain", "safari", "pori", "sunset", "jua", "plains", "simba", "lion", "tembo", "elephant", "grass", "wild"]):
        return "savanna"
    if any(k in t for k in ["darasa", "school", "shule", "class", "soma", "jifunze", "kitabu", "book", "mwalimu", "teacher", "lesson", "abc", "learn"]):
        return "classroom"
    if any(k in t for k in ["msitu", "forest", "jungle", "mti", "miti", "tree", "leaves", "rainforest", "nature", "flora"]):
        return "forest"
    if any(k in t for k in ["usiku", "night", "nyota", "star", "mwezi", "moon", "moto", "fire", "camp", "sleep", "lala", "evening"]):
        return "night"
    if any(k in t for k in ["mto", "river", "water", "maji", "lake", "ziwa", "stream", "bridge", "flow", "swim", "fish"]):
        return "river"
    if any(k in t for k in ["kijiji", "village", "nyumba", "home", "house", "ilu", "kauye", "obodo", "boma", "hut", "family"]):
        return "village"

    # Default to alternating cycle to keep animation visually dynamic
    cycle = ["village", "savanna", "market", "classroom", "forest"]
    if prev_bg and prev_bg in cycle:
        return cycle[(cycle.index(prev_bg) + 1) % len(cycle)]
    return "village"


def infer_scene_action(text: str, prev_action: Optional[str] = None) -> str:
    """
    Infers character animation action from narration text.
    """
    t = text.lower()

    if any(k in t for k in ["hujambo", "habari", "sannu", "bawo", "sawubona", "nnoo", "hello", "hi", "salimia", "greet", "welcome", "karibu", "kaabo", "ሰላም"]):
        return "wave"
    if any(k in t for k in ["cheza", "dance", "furaha", "happy", "sherehe", "celebrat", "sing", "imba", "ngoma", "joy", "smile"]):
        return "dance"
    if any(k in t for k in ["tembea", "walk", "safari", "enda", "go", "travel", "guzo", "ije", "run", "kimbia", "arrive", "fika", "trip"]):
        return "walk"
    if any(k in t for k in ["tazama", "angalia", "look", "see", "ona", "point", "there", "behold", "onyesha", "watch"]):
        return "point"
    if any(k in t for k in ["fikiri", "think", "wonder", "why", "kwanini", "swali", "question", "kumbuka"]):
        return "think"
    if any(k in t for k in ["ruka", "jump", "leapt", "cheer"]):
        return "jump"

    return "talk" if prev_action != "talk" else "idle"


def extract_scene_vocabulary(text: str) -> List[str]:
    """
    Extracts educational target vocabulary pairs or salient words from scene text.
    """
    # 1. Matches: "Hujambo (Hello)" or "Neno - Meaning"
    explicit_matches = re.findall(
        r'([A-Za-z\u00C0-\u024F\u1200-\u137F\'-]+(?:\s+[A-Za-z\u00C0-\u024F\u1200-\u137F\'-]+)?)\s*(?:\(([^)]+)\)|[-–—]\s*([A-Za-z\u00C0-\u024F\u1200-\u137F\'-]+))',
        text,
    )
    if explicit_matches:
        results = []
        for word, m1, m2 in explicit_matches[:2]:
            meaning = m1.strip() if m1 else m2.strip()
            results.append(f"{word.strip()} ({meaning})")
        if results:
            return results

    # 2. Extract prominent content words
    stopwords = {
        "na", "ya", "wa", "za", "ni", "la", "cha", "kwa", "katika",
        "the", "and", "a", "is", "in", "to", "of", "it", "ti", "si",
        "da", "di", "kuwa", "kila", "hii", "huyu", "yake", "wetu",
        "yetu", "yangu", "langu", "lake", "leo", "kisha", "pia", "sana"
    }
    words = [w.strip(".,!?:;\"'()[]{}") for w in text.split()]
    salient = [w.title() for w in words if len(w) >= 4 and w.lower() not in stopwords]
    return salient[:2] if salient else []


def split_content_into_scenes(content: str, character: str = "juma") -> List[StoryScene]:
    """
    Parses unstructured story text/content into animated StoryScenes with inferred
    backgrounds, character actions, subtitles, and educational vocabulary badges.
    Supports paragraph-delimited, line-delimited, and sentence-delimited text.
    """
    clean_text = content.strip()
    if not clean_text:
        raise ValueError("Content text cannot be empty.")

    # 1. Paragraph-based splitting
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n+', clean_text) if p.strip()]

    if len(paragraphs) > 1:
        raw_scenes = paragraphs
    else:
        # Check single linebreaks
        lines = [line.strip() for line in clean_text.splitlines() if line.strip()]
        if len(lines) > 1:
            raw_scenes = lines
        else:
            # 2. Sentence-based splitting
            single_block = lines[0] if lines else clean_text
            sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', single_block) if s.strip()]

            if len(sentences) <= 1:
                raw_scenes = [single_block]
            elif len(sentences) <= 3:
                raw_scenes = sentences
            else:
                chunk_size = 2 if len(sentences) > 4 else 1
                raw_scenes = [
                    " ".join(sentences[i:i + chunk_size])
                    for i in range(0, len(sentences), chunk_size)
                ]

    scenes: List[StoryScene] = []
    prev_bg: Optional[str] = None
    prev_action: Optional[str] = None

    for idx, scene_text in enumerate(raw_scenes):
        bg = infer_scene_background(scene_text, prev_bg=prev_bg)
        action = infer_scene_action(scene_text, prev_action=prev_action)
        vocab = extract_scene_vocabulary(scene_text)

        # Detect character and dialog
        speaker_match = re.match(r'^([A-Za-z\u00C0-\u024F]+):\s*(.*)', scene_text)
        if speaker_match:
            speaker_name = speaker_match.group(1).lower()
            spoken_text = speaker_match.group(2).strip()
            sc_char = speaker_name if speaker_name in ["juma", "amina", "kofi", "zola", "elder", "babu", "lion", "simba"] else character
            narration_text = spoken_text or scene_text
            subtitle = scene_text
        else:
            # Infer character if mentioned and default was used
            t_lower = scene_text.lower()
            if character == "juma":
                if any(k in t_lower for k in ["amina", "msichana", "zola"]):
                    sc_char = "amina"
                elif any(k in t_lower for k in ["simba", "lion"]):
                    sc_char = "lion"
                elif any(k in t_lower for k in ["babu", "elder", "mzee"]):
                    sc_char = "elder"
                else:
                    sc_char = character
            else:
                sc_char = character

            subtitle = f"{sc_char.title()}: {scene_text}"
            narration_text = scene_text

        clean_snippet = re.sub(r'^[A-Za-z\u00C0-\u024F]+:\s*', '', scene_text)
        words = clean_snippet.split()
        snippet = " ".join(words[:4]).rstrip(".,!?;:")
        title = f"Scene {idx + 1}: {snippet}" if words else f"Scene {idx + 1}"

        scenes.append(
            StoryScene(
                title=title,
                narration=narration_text,
                subtitle=subtitle,
                background=bg,
                character=sc_char,
                action=action,
                vocabulary=vocab,
            )
        )
        prev_bg = bg
        prev_action = action

    return scenes


def story_from_content(
    content: str,
    language: str = "sw",
    title: Optional[str] = None,
    character: str = "juma",
    story_id: Optional[str] = None,
    fps: int = 24,
    width: int = 1280,
    height: int = 720,
    theme: str = "vibrant",
    background_music: Optional[str] = None,
    music_volume: float = 0.12,
) -> AnimatedStory:
    """
    Transforms raw content text into a fully validated AnimatedStory model.
    The language is dynamic and validated against app/config/languages.py.
    """
    lang_code = language.strip().lower()
    if LANGUAGE_MODELS and lang_code not in LANGUAGE_MODELS:
        supported = ", ".join(sorted(LANGUAGE_MODELS.keys()))
        raise ValueError(
            f"Unsupported language code '{language}'. "
            f"Supported languages configured in config/languages.py: {supported}"
        )

    scenes = split_content_into_scenes(content, character=character)

    if not title:
        first_words = " ".join(content.strip().split()[:4]).rstrip(".,!?;:")
        lang_name = LANGUAGE_MODELS.get(lang_code, {}).get("name", lang_code.upper())
        title = f"{first_words.title()} ({lang_name})"

    if not story_id:
        import time
        ts = int(time.time()) % 100000
        slug = re.sub(r'[^a-zA-Z0-9]+', '_', title.lower()).strip('_')[:20]
        story_id = f"{slug or 'story'}_{ts}_{lang_code}"

    return AnimatedStory(
        story_id=story_id,
        title=title,
        language=lang_code,
        scenes=scenes,
        fps=fps,
        width=width,
        height=height,
        theme=theme,
        background_music=background_music,
        music_volume=music_volume,
    )


def create_animated_story_from_content(
    content: str,
    language: str = "sw",
    title: Optional[str] = None,
    character: str = "juma",
    story_id: Optional[str] = None,
    model_manager: Any = None,
    output_dir: str = "video/stories",
    **kwargs,
) -> Dict[str, Any]:
    """
    End-to-end convenience method: parses content text into an AnimatedStory
    and generates the animation video in the dynamic language folder.
    """
    story = story_from_content(
        content=content,
        language=language,
        title=title,
        character=character,
        story_id=story_id,
        **kwargs,
    )
    return create_animated_story(
        story=story,
        model_manager=model_manager,
        output_dir=output_dir,
    )