import json
import logging
import math
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from app.animation.cartoon_renderer import HEIGHT, WIDTH, render_frame, CHARACTER_RENDERERS, BACKGROUND_RENDERERS
    from app.animation.story_schema import AnimatedStory, StoryScene, StoryGenerationPromptRequest
    from app.animation.subtitle_engine import generate_subtitles_files
    from app.animation.video_composer import VideoComposer
    from app.config.languages import LANGUAGE_MODELS
except ImportError:
    from animation.cartoon_renderer import HEIGHT, WIDTH, render_frame, CHARACTER_RENDERERS, BACKGROUND_RENDERERS  # type: ignore
    from animation.story_schema import AnimatedStory, StoryScene, StoryGenerationPromptRequest  # type: ignore
    from animation.subtitle_engine import generate_subtitles_files  # type: ignore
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


# ==============================================================================
# DYNAMIC INFERENCE & OPTIMIZATION ENGINES
# ==============================================================================

# Multi-lingual character keyword definitions covering 7 major African languages + English
CHARACTER_KEYWORDS: Dict[str, List[str]] = {
    "tortoise": [
        "tortoise", "turtle", "ijapa", "awun", "alabaun", "kobe", "mbe",
        "kunkuru", "ufudu", "ufudwana", "terrapin", "clever tortoise", "ኤሊ",
    ],
    "rooster": [
        "rooster", "cock", "cockerel", "chicken", "hen", "fowl", "akuko",
        "adire", "oke-okuko", "jogoo", "kuku", "okuko", "zakara", "kaza",
        "iqhude", "inkukhu", "inkuku", "አውራ ዶሮ", "ዶሮ",
    ],
    "lion": [
        "lion", "lioness", "simba", "kiniun", "zaki", "odum", "ingonyama",
        "ibhubesi", "cub", "king of the jungle", "king of the beasts", "አንበሳ",
    ],
    "elephant": [
        "elephant", "tembo", "ndovu", "erin", "ajanaku", "enyi", "giwa",
        "indlovu", "tusker", "ዝሆን",
    ],
    "elder": [
        "elder", "babu", "mzee", "bibi", "tsoho", "tsohuwa", "agba", "agbalagba",
        "iya-agba", "baba-agba", "baba", "arugbo", "wise man", "wiseman", "grandmother",
        "grandfather", "grandpa", "grandma", "old man", "old woman", "storyteller",
        "okenye", "nna-ochie", "nne-ochie", "umdala", "ugogo", "umkhulu", "ichie",
        "አዛውንት", "ሽማግሌ",
    ],
    "amina": [
        "amina", "zola", "girl", "daughter", "sister", "princess", "queen",
        "msichana", "binti", "omoge", "omobirin", "arewa", "yarinya", "gimbiya",
        "ada", "agbogho", "intombazane", "inkosazana", "chiamaka", "ልጃገረድ",
    ],
    "juma": [
        "juma", "kofi", "boy", "son", "brother", "prince", "king", "warrior", "hero",
        "kijana", "mvulana", "omokunrin", "omode", "jagunjagun", "yaro", "jarumi",
        "nwa-nwoke", "dike", "umfana", "iqhawe", "ወንድ ልጅ", "ጀግና",
    ],
}


def detect_story_characters(
    title: str = "",
    content: str = "",
    default_fallback: Optional[str] = None,
) -> List[str]:
    """
    Analyzes the entire story (title, narration, dialogue lines) to determine the cast of characters.
    The story determines the characters:
    - Scans for dialogue speakers (e.g. 'Akuko:', 'Ijapa:', 'Simba:', 'Tembo:')
    - Scans title and text for character mentions across all supported African languages.
    - Preserves cast order and frequency.
    """
    full_text = f"{title} {content}".lower()
    detected: List[str] = []

    # 1. Dialogue speaker detection: lines like "Akuko: ..." or "Ijapa: ..."
    for line in f"{title}\n{content}".splitlines():
        line = line.strip()
        speaker_match = re.match(r"^([A-Za-z\u00C0-\u024F]+(?:\s+[A-Za-z\u00C0-\u024F]+)?):\s*", line)
        if speaker_match:
            sp = speaker_match.group(1).lower()
            for char_key, kw_list in CHARACTER_KEYWORDS.items():
                if any(k in sp for k in kw_list):
                    if char_key not in detected:
                        detected.append(char_key)
                    break

    # 2. Key character mentions in title and text
    char_scores: Dict[str, int] = {}
    for char_key, kw_list in CHARACTER_KEYWORDS.items():
        score = 0
        for kw in kw_list:
            pattern = r'\b' + re.escape(kw) + r'\b'
            matches = len(re.findall(pattern, full_text))
            score += matches
        if score > 0:
            char_scores[char_key] = score

    # Sort characters by frequency of mention in the story
    sorted_by_score = sorted(char_scores.keys(), key=lambda c: char_scores[c], reverse=True)
    for c in sorted_by_score:
        if c not in detected:
            detected.append(c)

    # 3. Fallback logic:
    if not detected:
        if default_fallback and default_fallback.lower() not in ["string", "none", "null", "character", ""]:
            fb = default_fallback.lower()
            for char_key, kw_list in CHARACTER_KEYWORDS.items():
                if fb == char_key or fb in kw_list:
                    return [char_key]
            return [fb]
        return ["juma", "amina"]

    return detected


def infer_scene_character(
    text: str,
    default_char: Optional[str] = None,
    story_cast: Optional[List[str]] = None,
    scene_index: int = 0,
    prev_char: Optional[str] = None,
) -> str:
    """
    Infers the most appropriate cartoon character for an individual scene.
    Determined by:
    1. Dialogue speaker prefix in the scene (e.g. 'Akuko: ...' -> rooster, 'Ijapa: ...' -> tortoise).
    2. Character explicitly mentioned in the scene's narration text.
    3. If no character is explicitly mentioned, alternates through the story's detected character cast.
    4. Never defaults to an unrelated character (e.g., Juma in an animal folklore story).
    """
    t_lower = text.lower()

    # 1. Speaker prefix matching: "Ijapa: ..." or "Akuko: ..."
    speaker_match = re.match(r"^([A-Za-z\u00C0-\u024F]+(?:\s+[A-Za-z\u00C0-\u024F]+)?):\s*", text)
    if speaker_match:
        sp = speaker_match.group(1).lower()
        for char_key, kw_list in CHARACTER_KEYWORDS.items():
            if any(k in sp for k in kw_list):
                return char_key

    # 2. Key character mentions in narration text
    # Prioritize characters from the story cast
    priority_order = list(story_cast) if story_cast else list(CHARACTER_KEYWORDS.keys())
    for char_key in priority_order:
        kw_list = CHARACTER_KEYWORDS.get(char_key, [])
        for kw in kw_list:
            pattern = r'\b' + re.escape(kw) + r'\b'
            if re.search(pattern, t_lower):
                return char_key

    # Check remaining characters
    for char_key, kw_list in CHARACTER_KEYWORDS.items():
        if char_key not in priority_order:
            for kw in kw_list:
                pattern = r'\b' + re.escape(kw) + r'\b'
                if re.search(pattern, t_lower):
                    return char_key

    # 3. If scene has no explicit character name, use the story cast!
    if story_cast:
        if prev_char and len(story_cast) > 1:
            other_chars = [c for c in story_cast if c != prev_char]
            if other_chars:
                return other_chars[scene_index % len(other_chars)]
        return story_cast[scene_index % len(story_cast)]

    # 4. Fallback if story_cast is empty
    if default_char and default_char.lower() not in ["string", "none", "null", "character", ""]:
        return default_char.lower()

    return "juma"



def infer_scene_background(text: str, prev_bg: Optional[str] = None) -> str:
    """
    Infers the most appropriate cartoon background from scene narration text,
    supporting multi-lingual keywords (Swahili, Yoruba, Hausa, Zulu, Igbo, Amharic, English).
    """
    t = text.lower()

    # Market: buying, selling, fruits, market stalls
    if any(k in t for k in [
        "soko", "oja", "market", "kasuwa", "ahia", "fruit", "matunda", "eso",
        "duka", "buy", "sell", "marikethe", "embe", "banana", "ndizi", "food",
        "ounje", "agbado", "corn", "maize", "hatsi", "oka", "ummbila", "ገበያ"
    ]):
        return "market"

    # Savanna: plains, mountains, safari, sunset, wild animals
    if any(k in t for k in [
        "savana", "mlima", "kilimanjaro", "mountain", "safari", "pori", "sunset",
        "jua", "plains", "simba", "lion", "tembo", "elephant", "grass", "wild",
        "ithafa", "daji"
    ]):
        return "savanna"

    # Classroom: school, books, teacher, lesson, learning
    if any(k in t for k in [
        "darasa", "school", "shule", "class", "soma", "jifunze", "kitabu",
        "book", "mwalimu", "teacher", "lesson", "abc", "learn", "ile-iwe", "karatu"
    ]):
        return "classroom"

    # Forest: trees, jungle, woodland, leaves, nature
    if any(k in t for k in [
        "msitu", "forest", "jungle", "mti", "miti", "tree", "leaves", "rainforest",
        "nature", "flora", "igbo", "aginju", "daji", "ohia", "wood", "ihlathi"
    ]):
        return "forest"

    # Night: stars, moon, camp, sleep, campfire
    if any(k in t for k in [
        "usiku", "night", "nyota", "star", "mwezi", "moon", "moto", "fire",
        "camp", "sleep", "lala", "evening", "ale", "dare", "abalbali", "ubusuku"
    ]):
        return "night"

    # River: water, stream, lake, bridge, swimming, fish
    if any(k in t for k in [
        "mto", "river", "water", "maji", "lake", "ziwa", "stream", "bridge",
        "flow", "swim", "fish", "odo", "mmiri", "ruwa", "umfula"
    ]):
        return "river"

    # Village: home, huts, community, family, gathering
    if any(k in t for k in [
        "kijiji", "village", "nyumba", "home", "house", "ilu", "abule", "kauye",
        "obodo", "boma", "hut", "family", "umzane", "gida"
    ]):
        return "village"

    # Default to dynamic alternating cycle
    cycle = ["village", "savanna", "forest", "market", "river", "night"]
    if prev_bg and prev_bg in cycle:
        return cycle[(cycle.index(prev_bg) + 1) % len(cycle)]
    return "village"


def infer_scene_action(text: str, prev_action: Optional[str] = None) -> str:
    """
    Infers character animation action from narration text.
    """
    t = text.lower()

    if any(k in t for k in [
        "hujambo", "habari", "sannu", "bawo", "sawubona", "nnoo", "hello",
        "hi", "salimia", "greet", "welcome", "karibu", "kaabo", "barka", "ሰላም"
    ]):
        return "wave"
    if any(k in t for k in [
        "cheza", "dance", "furaha", "happy", "sherehe", "celebrat", "sing",
        "imba", "ngoma", "joy", "smile", "orin", "biki", "egwu", "umnyango", "intokozo"
    ]):
        return "dance"
    if any(k in t for k in [
        "tembea", "walk", "safari", "enda", "go", "travel", "guzo", "ije",
        "run", "kimbia", "arrive", "fika", "trip", "rin", "tafiya", "hamba"
    ]):
        return "walk"
    if any(k in t for k in [
        "tazama", "angalia", "look", "see", "ona", "point", "there", "behold",
        "onyesha", "watch", "wo", "duba", "lee", "bheka"
    ]):
        return "point"
    if any(k in t for k in [
        "fikiri", "think", "wonder", "why", "kwanini", "swali", "question",
        "kumbuka", "ronu", "tunani", "eche", "cabanga", "plan"
    ]):
        return "think"
    if any(k in t for k in ["ruka", "jump", "leapt", "cheer", "be", "tashi", "tsidi"]):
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
        "yetu", "yangu", "langu", "lake", "leo", "kisha", "pia", "sana",
        "won", "sugbon", "lati", "awon", "gbogbo", "pelu"
    }
    words = [w.strip(".,!?:;\"'()[]{}") for w in text.split()]
    salient = [w.title() for w in words if len(w) >= 4 and w.lower() not in stopwords]
    return salient[:2] if salient else []


def dynamically_enhance_scenes(
    scenes: List[StoryScene],
    default_character: Optional[str] = None,
    story_title: str = "",
) -> List[StoryScene]:
    """
    Ensures story animation creation is dynamic and determined by the story:
    1. Determines the character cast directly from the story title, text, and dialogue.
    2. Overrides generic placeholder defaults (e.g. 'juma', 'string') if the story is about other characters.
    3. If a single monolithic scene with long text is provided, splits it into paced narrative scenes.
    4. Dynamically infers and alternates characters across scenes based on the story cast.
    5. Dynamically varies backgrounds (village, savanna, forest, market, river, night).
    6. Dynamically assigns character actions (wave, walk, talk, point, think, jump, dance).
    7. Extracts vocabulary badges and formats subtitle speakers.
    """
    if not scenes:
        return scenes

    # Detect full character cast from the entire story (title + all scene contents)
    all_story_text = " ".join(
        [story_title] + [f"{sc.title} {sc.narration} {sc.subtitle}" for sc in scenes]
    )
    story_cast = detect_story_characters(
        title=story_title,
        content=all_story_text,
        default_fallback=default_character,
    )

    # Case 1: Single monolithic scene with a long story or paragraphs
    if len(scenes) == 1:
        single = scenes[0]
        raw_text = single.narration.strip() or single.subtitle.strip()
        word_count = len(raw_text.split())

        # If it has multiple sentences, newlines, or > 18 words, dynamically split into scenes
        if word_count > 18 or "\n" in raw_text or len(re.split(r'(?<=[.!?])\s+', raw_text)) > 1:
            split_scenes = split_content_into_scenes(
                raw_text,
                character=single.character or default_character,
                title=story_title or single.title,
            )
            # If the user specified a custom background or audio for the single scene, preserve on scene 1
            if single.background and single.background != "village":
                split_scenes[0].background = single.background
            if single.audio_path:
                split_scenes[0].audio_path = single.audio_path
            return split_scenes

    # Case 2: Multi-scene story enhancement
    enhanced_scenes: List[StoryScene] = []
    prev_bg: Optional[str] = None
    prev_action: Optional[str] = None
    prev_char: Optional[str] = None

    for idx, sc in enumerate(scenes):
        sc_text = sc.narration.strip() or sc.subtitle.strip()

        # The story determines the character:
        # Check if user passed a placeholder or if story specifies a character
        char = sc.character
        is_placeholder = (
            not char
            or char.lower() in ["string", "character", "none", "null", ""]
            or (char.lower() == "juma" and "juma" not in [c.lower() for c in story_cast] and story_cast)
        )

        if is_placeholder:
            char = infer_scene_character(
                sc_text,
                story_cast=story_cast,
                scene_index=idx,
                prev_char=prev_char,
                default_char=default_character,
            )
        else:
            # Even if a character was explicitly provided on the scene,
            # if this scene has a dialogue speaker prefix (e.g. "Akuko: ..."), the speaker takes precedence
            speaker_match = re.match(r"^([A-Za-z\u00C0-\u024F]+(?:\s+[A-Za-z\u00C0-\u024F]+)?):\s*", sc_text)
            if speaker_match:
                sp_char = infer_scene_character(sc_text, default_char=char, story_cast=story_cast, scene_index=idx)
                if sp_char:
                    char = sp_char

        char = char.lower() if char else "juma"

        # Infer background if left default "village" or to avoid repetitive backdrops
        bg = sc.background
        if not bg or bg == "village":
            bg = infer_scene_background(sc_text, prev_bg=prev_bg)

        # Infer action if left default "talk" or "idle"
        act = sc.action
        if not act or act in ["talk", "idle"]:
            act = infer_scene_action(sc_text, prev_action=prev_action)

        # Extract vocabulary badges if empty
        vocab = sc.vocabulary
        if not vocab:
            vocab = extract_scene_vocabulary(sc_text)

        # Ensure subtitle has speaker badge prefix if speaker is identified
        subtitle = sc.subtitle.strip()
        if not subtitle:
            subtitle = f"{char.title()}: {sc_text}"
        elif not re.match(r"^[A-Za-z\u00C0-\u024F]+:\s*", subtitle):
            subtitle = f"{char.title()}: {subtitle}"

        # Clean title
        title = sc.title.strip()
        if not title or title.lower().startswith("string") or title == f"Scene {idx + 1}":
            words = sc_text.split()
            snippet = " ".join(words[:4]).rstrip(".,!?;:")
            title = f"Scene {idx + 1}: {snippet}" if words else f"Scene {idx + 1}"

        enhanced_scenes.append(
            StoryScene(
                title=title,
                narration=sc.narration.strip() or sc_text,
                subtitle=subtitle,
                background=bg,
                character=char,
                action=act,
                vocabulary=vocab,
                audio_path=sc.audio_path,
                duration=sc.duration,
            )
        )
        prev_bg = bg
        prev_action = act
        prev_char = char

    return enhanced_scenes


# ==============================================================================
# ANIMATION COMPILATION PIPELINE
# ==============================================================================

def create_animated_story(
    story: AnimatedStory,
    model_manager: Any = None,
    output_dir: str = "video/stories",
) -> Dict[str, Any]:
    """
    High-level end-to-end animation pipeline:
    1. Dynamically optimizes and paces scenes, characters, and backgrounds.
    2. Generates or normalizes audio per scene (with automatic cadence audio fallback).
    3. Renders cartoon frames directly into high-speed FFmpeg stdin stream with audio-following subtitles.
    4. Concatenates scene audio and muxes with video into final HD MP4.
    5. Generates SubRip (.srt) and WebVTT (.vtt) audio-synchronized subtitle files.
    6. Saves thumbnail and rich metadata JSON.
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

    # Dynamically optimize and pace scenes, letting the story determine characters
    story.scenes = dynamically_enhance_scenes(story.scenes, default_character=None, story_title=story.title)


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
                "narration": narration_text,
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
    # Step 5: Save Synchronized Subtitles (.srt and .vtt) & Metadata JSON
    # ------------------------------------------------------------------
    srt_file, vtt_file = generate_subtitles_files(scene_metadata, story_dir)

    total_duration = sum(s["duration"] for s in scene_metadata)
    metadata = {
        "story_id": story.story_id,
        "title": story.title,
        "language": story.language,
        "video_url": f"/video/stories/{story.language}/{story.story_id}/story.mp4",
        "video_path": str(final_video_path),
        "thumbnail_url": f"/video/stories/{story.language}/{story.story_id}/thumbnail.png",
        "subtitles_vtt_url": f"/video/stories/{story.language}/{story.story_id}/subtitles.vtt",
        "subtitles_srt_url": f"/video/stories/{story.language}/{story.story_id}/subtitles.srt",
        "subtitles_vtt_path": str(vtt_file),
        "subtitles_srt_path": str(srt_file),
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


# ==============================================================================
# DYNAMIC STORY GENERATION FROM PROMPT OR TOPIC
# ==============================================================================

def generate_dynamic_story(
    request: StoryGenerationPromptRequest,
) -> AnimatedStory:
    """
    Dynamically generates an animated cartoon story from a prompt / topic in any supported language.
    Produces authentic African stories with varied characters, changing backgrounds,
    active character actions, and educational vocabulary badges.
    """
    lang_code = request.language.strip().lower()
    if LANGUAGE_MODELS and lang_code not in LANGUAGE_MODELS:
        supported = ", ".join(sorted(LANGUAGE_MODELS.keys()))
        raise ValueError(f"Unsupported language '{request.language}'. Supported: {supported}")

    lang_name = LANGUAGE_MODELS.get(lang_code, {}).get("name", lang_code.upper())
    topic_clean = request.topic.strip().lower()
    char_req = (request.character or "").lower().strip()
    if char_req in ["string", "none", "null", "character"]:
        char_req = ""

    # The story topic determines the character cast!
    topic_cast = detect_story_characters(title=request.topic, content=request.topic, default_fallback=char_req)

    # Determine core theme based on detected characters and topic keywords
    is_tortoise = any(k in topic_clean for k in ["tortoise", "ijapa", "kobe", "mbe", "kunkuru", "clever", "fool"]) or any(c in topic_cast for c in ["tortoise", "rooster"])
    is_market = any(k in topic_clean for k in ["market", "soko", "oja", "kasuwa", "ahia", "fruit", "shopping", "food"])
    is_savanna = any(k in topic_clean for k in ["savanna", "safari", "lion", "simba", "wild", "elephant", "tembo", "animal"]) or any(c in topic_cast for c in ["lion", "elephant"])
    is_elder = any(k in topic_clean for k in ["elder", "babu", "mzee", "tsoho", "agba", "okenye", "wisdom", "storyteller", "grandfather", "grandmother"]) or "elder" in topic_cast
    is_festival = any(k in topic_clean for k in ["festival", "dance", "celebrat", "music", "drum", "ngoma", "party", "sherehe"])

    scenes: List[StoryScene] = []

    # 1. CLEVER TORTOISE & ROOSTER FOLKLORE
    if is_tortoise or char_req in ["tortoise", "ijapa", "rooster", "akuko"]:

        if lang_code == "yo":
            title = "Ijapa ati Akuko ninu Abule"
            scenes = [
                StoryScene(
                    title="Scene 1: Abule Oloko Alaafia",
                    narration="Ni igba kan ri, ni abule kan ti won n pe ni Oloko Alaafia, eranko kan wa ti oruko re n je Ijapa.",
                    subtitle="Ijapa: E kaaro eyin ore mi! Ebi n pa mi gidigidi loni.",
                    background="village",
                    character="tortoise",
                    action="wave",
                    vocabulary=["Ijapa (Tortoise)", "Ore (Friend)"],
                ),
                StoryScene(
                    title="Scene 2: Akuko pelu Agbado",
                    narration="Akuko nla de pelu agbado didun pupo. Ijapa bere ounje lowo Akuko pelu ogbon.",
                    subtitle="Akuko: Mo ni agbado pupo, sugbon o gbodo se adehun lati so oto.",
                    background="market",
                    character="rooster",
                    action="talk",
                    vocabulary=["Akuko (Rooster)", "Agbado (Corn)"],
                ),
                StoryScene(
                    title="Scene 3: Irin-ajo ninu Igbo",
                    narration="Ijapa ronu ninu igbo, o si pe Akuko wa si ile re fun ase nla.",
                    subtitle="Ijapa: Wa ba mi lo si ile mi loni, a o pin gbogbo ounje papo.",
                    background="forest",
                    character="tortoise",
                    action="think",
                    vocabulary=["Igbo (Forest)", "Ogbon (Wisdom)"],
                ),
                StoryScene(
                    title="Scene 4: Ayeye ati Orin Ayo",
                    narration="Gbogbo awon eranko gburo orin na, won si bere si jo pelu ayo nla.",
                    subtitle="Akuko: E je ki a jo, e je ki a ko orin ayo papo ninu abule!",
                    background="village",
                    character="rooster",
                    action="dance",
                    vocabulary=["Ayo (Joy)", "Orin (Song)"],
                ),
            ]
        elif lang_code == "sw":
            title = "Kobe Mwenye Busara na Jogoo"
            scenes = [
                StoryScene(
                    title="Scene 1: Kijiji Chenye Amani",
                    narration="Hapo zamani za kale katika kijiji kizuri, aliishi mzee Kobe mwenye hekima na busara.",
                    subtitle="Kobe: Habari zenu marafiki zangu! Leo ni siku mpya ya amani.",
                    background="village",
                    character="tortoise",
                    action="wave",
                    vocabulary=["Kobe (Tortoise)", "Amani (Peace)"],
                ),
                StoryScene(
                    title="Scene 2: Jogoo Sokoni",
                    narration="Jogoo mwenye rangi nzuri alifika sokoni akiwa na nafaka nyingi na matunda matamu.",
                    subtitle="Jogoo: Karibuni sokoni, nina nafaka tamu za kushiriki nanyi wote!",
                    background="market",
                    character="rooster",
                    action="talk",
                    vocabulary=["Jogoo (Rooster)", "Soko (Market)"],
                ),
                StoryScene(
                    title="Scene 3: Busara ya Kobe",
                    narration="Kobe akasimama chini ya mti wa mbuyu akafikiri kuhusu umuhimu wa kusaidiana.",
                    subtitle="Kobe: Busara ya kweli ni kusaidiana na kuishi kwa upendo na umoja.",
                    background="forest",
                    character="tortoise",
                    action="think",
                    vocabulary=["Hekima (Wisdom)", "Umoja (Unity)"],
                ),
                StoryScene(
                    title="Scene 4: Sherehe ya Kijiji",
                    narration="Wanyama wote walifurahi sana, wakaimba na kucheza ngoma ya furaha kijijini.",
                    subtitle="Jogoo: Tusherehekee sote kwa ngoma na shangwe za furaha!",
                    background="village",
                    character="rooster",
                    action="dance",
                    vocabulary=["Ngoma (Drum/Dance)", "Furaha (Joy)"],
                ),
            ]
        elif lang_code == "ha":
            title = "Kunkuru da Zakara a Kauye"
            scenes = [
                StoryScene(
                    title="Scene 1: Zaman Kauye",
                    narration="A wani kauye mai albarka, Kunkuru yana zaune cikin lumana da hikima mai yawa.",
                    subtitle="Kunkuru: Sannunku abokaina! Yau rana ce mai cike da albarka.",
                    background="village",
                    character="tortoise",
                    action="wave",
                    vocabulary=["Kunkuru (Tortoise)", "Kauye (Village)"],
                ),
                StoryScene(
                    title="Scene 2: Zakara a Kasuwa",
                    narration="Zakara ya zo kasuwa yana kiran mutane da muryarsa mai dadi domin sayar da hatsi.",
                    subtitle="Zakara: Barka da kasuwa, ga hatsi mai dadi da abinci mai kyau!",
                    background="market",
                    character="rooster",
                    action="talk",
                    vocabulary=["Zakara (Rooster)", "Kasuwa (Market)"],
                ),
                StoryScene(
                    title="Scene 3: Hikimar Kunkuru",
                    narration="Kunkuru ya yi tunani sosai game da muhimmancin taimakon juna a rayuwa.",
                    subtitle="Kunkuru: Hikima ta fi karfi, bari mu taimaka wa juna a kowane lokaci.",
                    background="savanna",
                    character="tortoise",
                    action="think",
                    vocabulary=["Hikima (Wisdom)", "Aboki (Friend)"],
                ),
                StoryScene(
                    title="Scene 4: Bikin Murna",
                    narration="Dukkan dabbobin kauye suka taru suka yi rawa da murna cikin farin ciki.",
                    subtitle="Zakara: Mu yi murna tare, abokantaka tana kawo zaman lafiya!",
                    background="village",
                    character="rooster",
                    action="dance",
                    vocabulary=["Murna (Joy)", "Zaman Lafiya (Peace)"],
                ),
            ]
        elif lang_code == "ig":
            title = "Mbe na Okuko n'Obodo"
            scenes = [
                StoryScene(
                    title="Scene 1: Obodo Mara Mma",
                    narration="N'otu oge n'obodo mara mma, Mbe omee-uche bi n'udo na amamihe di uku.",
                    subtitle="Mbe: Nnoo umunne m! Taa bu ubochi oma maka anyi nile n'obodo.",
                    background="village",
                    character="tortoise",
                    action="wave",
                    vocabulary=["Mbe (Tortoise)", "Obodo (Village)"],
                ),
                StoryScene(
                    title="Scene 2: Okuko n'Ahia",
                    narration="Okuko mara mma biara n'ahia ma na-akpo oku maka oka di uto.",
                    subtitle="Okuko: Biakwutenum n'ahia, anyi nwere oka na nri oma ga-ezu onye obula!",
                    background="market",
                    character="rooster",
                    action="talk",
                    vocabulary=["Okuko (Rooster)", "Ahia (Market)"],
                ),
                StoryScene(
                    title="Scene 3: Echiche Mbe",
                    narration="Mbe guzoro n'okpuru osisi n'ohia ma chee echiche banyere imekota ihe.",
                    subtitle="Mbe: Amamihe di oke mkpa karia ike nile mgbe anyi na-enyere onwe anyi aka.",
                    background="forest",
                    character="tortoise",
                    action="think",
                    vocabulary=["Amamihe (Wisdom)", "Ohia (Forest)"],
                ),
                StoryScene(
                    title="Scene 4: Emume na Egwu",
                    narration="Umu anumanu nile gbakoro ma gbaa egwu anuri na ntiwapu obi uto.",
                    subtitle="Okuko: Ka anyi gbaa egwu ma kwee ukwe anuri n'etiti anyi nile!",
                    background="village",
                    character="rooster",
                    action="dance",
                    vocabulary=["Anuri (Joy)", "Egwu (Song/Dance)"],
                ),
            ]
        else:
            title = f"The Clever Tortoise and the Rooster in {lang_name}"
            scenes = [
                StoryScene(
                    title="Scene 1: Peaceful Village",
                    narration=f"Once upon a time in a peaceful African village, the clever Tortoise went out to greet his friends.",
                    subtitle="Tortoise: Hello everyone! Welcome to our beautiful community.",
                    background="village",
                    character="tortoise",
                    action="wave",
                    vocabulary=["Tortoise (Wise One)", "Village (Home)"],
                ),
                StoryScene(
                    title="Scene 2: Market Gathering",
                    narration="The proud Rooster arrived at the marketplace carrying baskets of golden corn.",
                    subtitle="Rooster: Welcome to the marketplace! Let us share the fruits of our labor.",
                    background="market",
                    character="rooster",
                    action="talk",
                    vocabulary=["Rooster (Proud Bird)", "Market (Trade)"],
                ),
                StoryScene(
                    title="Scene 3: Wisdom of the Forest",
                    narration="Tortoise rested under the cool shade of the baobab tree to reflect on unity and kindness.",
                    subtitle="Tortoise: True wisdom teaches us that friendship and truth bring lasting happiness.",
                    background="forest",
                    character="tortoise",
                    action="think",
                    vocabulary=["Wisdom (Insight)", "Friendship (Bond)"],
                ),
                StoryScene(
                    title="Scene 4: Joyful Celebration",
                    narration="All the animals gathered to sing, dance, and celebrate together in harmony.",
                    subtitle="Rooster: Let us dance and celebrate the joy of friendship and peace!",
                    background="village",
                    character="rooster",
                    action="dance",
                    vocabulary=["Celebration (Joy)", "Harmony (Unity)"],
                ),
            ]

    # 2. SAVANNA SAFARI & SIMBA
    elif is_savanna or char_req in ["lion", "simba", "elephant", "tembo"]:
        title = f"Savanna Safari Adventure ({lang_name})"
        scenes = [
            StoryScene(
                title="Scene 1: Savanna Sunrise",
                narration="The golden African sun rises across the endless savanna plains of Mount Kilimanjaro.",
                subtitle="Simba: Look at the golden morning light touching the green plains!",
                background="savanna",
                character="lion",
                action="wave",
                vocabulary=["Savanna (Grasslands)", "Simba (Lion)"],
            ),
            StoryScene(
                title="Scene 2: Journey by the River",
                narration="Tembo the gentle elephant walks alongside the sparkling blue river waters.",
                subtitle="Tembo: The cool waters quench our thirst after the long safari journey.",
                background="river",
                character="elephant",
                action="walk",
                vocabulary=["River (Water Source)", "Elephant (Giant)"],
            ),
            StoryScene(
                title="Scene 3: Starry Night Camp",
                narration="Under a canopy of brilliant African stars, the animal friends rest in peace.",
                subtitle="Simba: The night stars remind us of the great stories told by our ancestors.",
                background="night",
                character="lion",
                action="think",
                vocabulary=["Stars (Night Sky)", "Peace (Tranquility)"],
            ),
        ]

    # 3. MARKET ADVENTURE
    elif is_market:
        title = f"Vibrant Market Day ({lang_name})"
        scenes = [
            StoryScene(
                title="Scene 1: Heading to Market",
                narration="Morning arrives and the village comes alive as everyone prepares for the great open market.",
                subtitle="Juma: Good morning! Let us walk together to the lively market stalls.",
                background="village",
                character="juma",
                action="wave",
                vocabulary=["Market (Soko/Oja)", "Morning (Greeting)"],
            ),
            StoryScene(
                title="Scene 2: Colors and Fruits",
                narration="The colorful fabric awnings are filled with ripe yellow bananas, sweet mangoes, and spices.",
                subtitle="Amina: Look at all the fresh fruits and bright fabrics on display today!",
                background="market",
                character="amina",
                action="point",
                vocabulary=["Fruits (Produce)", "Trade (Commerce)"],
            ),
            StoryScene(
                title="Scene 3: Village Celebration",
                narration="Returning home with fresh food and joy, the friends celebrate a wonderful successful day.",
                subtitle="Juma: We celebrate our harvest together with music and laughter!",
                background="village",
                character="juma",
                action="dance",
                vocabulary=["Harvest (Abundance)", "Joy (Celebration)"],
            ),
        ]

    # 4. GENERAL CULTURE / FREEFORM TOPIC
    else:
        title = f"{request.topic.title()} in {lang_name}"
        c1 = topic_cast[0] if topic_cast else "juma"
        c2 = topic_cast[1 % len(topic_cast)] if len(topic_cast) > 1 else ("amina" if c1 != "amina" else "elder")
        c3 = topic_cast[2 % len(topic_cast)] if len(topic_cast) > 2 else c1

        scenes = [
            StoryScene(
                title="Scene 1: The Gathering",
                narration=f"In our friendly village, we gather to explore and learn about {request.topic}.",
                subtitle=f"{c1.title()}: Welcome friends! Today we discover the beauty of {request.topic}.",
                background="village",
                character=c1,
                action="wave",
                vocabulary=["Welcome (Karibu/E Kaabo)", "Friendship (Unity)"],
            ),
            StoryScene(
                title="Scene 2: Exploring Together",
                narration=f"We journey together through the scenic African landscape, learning new words and stories.",
                subtitle=f"{c2.title()}: Every step of our journey teaches us respect, curiosity, and wonder.",
                background="savanna" if is_savanna else "forest",
                character=c2,
                action="walk",
                vocabulary=["Journey (Adventure)", "Learning (Knowledge)"],
            ),
            StoryScene(
                title="Scene 3: Celebration of Culture",
                narration=f"We return to celebrate our heritage with drumming, dance, and grateful hearts.",
                subtitle=f"{c3.title()}: Let us celebrate our language, culture, and friendship together!",
                background="village",
                character=c3,
                action="dance",
                vocabulary=["Culture (Heritage)", "Joy (Happiness)"],
            ),
        ]


    # Adjust scene count to match requested count if specified
    if request.scene_count and request.scene_count > 0:
        if len(scenes) > request.scene_count:
            scenes = scenes[:request.scene_count]

    ts = int(time.time()) % 100000
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", title.lower()).strip("_")[:20]
    story_id = f"{slug or 'story'}_{ts}_{lang_code}"

    return AnimatedStory(
        story_id=story_id,
        title=title,
        language=lang_code,
        scenes=scenes,
        fps=24,
        width=WIDTH,
        height=HEIGHT,
        theme="vibrant",
    )


def get_sample_story(language: str = "sw", topic: Optional[str] = None) -> AnimatedStory:
    """
    Dynamically generates an authentic, multi-scene animated cartoon story
    tailored to the chosen language with dynamic characters, backgrounds, and subtitles.
    """
    req = StoryGenerationPromptRequest(
        topic=topic or "clever tortoise and rooster folklore",
        language=language,
        character="tortoise",
        level="beginner",
        scene_count=4,
    )
    return generate_dynamic_story(req)


# ==============================================================================
# CONTENT TEXT TO ANIMATION ENGINE
# ==============================================================================

def split_content_into_scenes(
    content: str,
    character: Optional[str] = None,
    title: Optional[str] = None,
) -> List[StoryScene]:
    """
    Parses unstructured story text/content into animated StoryScenes with inferred
    backgrounds, character actions, subtitles, and educational vocabulary badges.
    The story determines the characters across all scenes.
    """
    clean_text = content.strip()
    if not clean_text:
        raise ValueError("Content text cannot be empty.")

    # The story determines the character cast!
    story_cast = detect_story_characters(
        title=title or "",
        content=clean_text,
        default_fallback=character,
    )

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
    prev_char: Optional[str] = None

    for idx, scene_text in enumerate(raw_scenes):
        bg = infer_scene_background(scene_text, prev_bg=prev_bg)
        action = infer_scene_action(scene_text, prev_action=prev_action)
        vocab = extract_scene_vocabulary(scene_text)

        # Character determined by the scene and story cast
        sc_char = infer_scene_character(
            scene_text,
            default_char=character,
            story_cast=story_cast,
            scene_index=idx,
            prev_char=prev_char,
        )

        # Detect dialogue speaker prefix e.g. "Ijapa: ..."
        speaker_match = re.match(r'^([A-Za-z\u00C0-\u024F]+(?:\s+[A-Za-z\u00C0-\u024F]+)?):\s*(.*)', scene_text)
        if speaker_match:
            spoken_text = speaker_match.group(2).strip()
            narration_text = spoken_text or scene_text
            subtitle = scene_text
        else:
            subtitle = f"{sc_char.title()}: {scene_text}"
            narration_text = scene_text

        clean_snippet = re.sub(r'^[A-Za-z\u00C0-\u024F]+:\s*', '', scene_text)
        words = clean_snippet.split()
        snippet = " ".join(words[:4]).rstrip(".,!?;:")
        title_str = f"Scene {idx + 1}: {snippet}" if words else f"Scene {idx + 1}"

        scenes.append(
            StoryScene(
                title=title_str,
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
        prev_char = sc_char

    return scenes


def story_from_content(
    content: str,
    language: str = "sw",
    title: Optional[str] = None,
    character: Optional[str] = None,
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
    The story determines the characters, backgrounds, and pacing.
    The language is dynamic and validated against app/config/languages.py.
    """
    lang_code = language.strip().lower()
    if LANGUAGE_MODELS and lang_code not in LANGUAGE_MODELS:
        supported = ", ".join(sorted(LANGUAGE_MODELS.keys()))
        raise ValueError(
            f"Unsupported language code '{language}'. "
            f"Supported languages configured in config/languages.py: {supported}"
        )

    scenes = split_content_into_scenes(content, character=character, title=title)

    if not title:
        first_words = " ".join(content.strip().split()[:4]).rstrip(".,!?;:")
        lang_name = LANGUAGE_MODELS.get(lang_code, {}).get("name", lang_code.upper())
        title = f"{first_words.title()} ({lang_name})"

    if not story_id:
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
    character: Optional[str] = None,
    story_id: Optional[str] = None,
    model_manager: Any = None,
    output_dir: str = "video/stories",
    **kwargs,
) -> Dict[str, Any]:
    """
    End-to-end convenience method: parses content text into an AnimatedStory
    and generates the animation video in the dynamic language folder.
    Characters, scenes, and subtitles are determined by the story.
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