from typing import List, Optional
from pydantic import BaseModel, Field


class StoryScene(BaseModel):
    """
    Represents an individual animated scene in a story.
    """
    title: str
    narration: str
    subtitle: str
    background: str = "village"  # village, savanna, market, classroom, forest, night, river
    character: str = "juma"      # juma, amina, kofi, zola, elder, lion, elephant, bird
    action: str = "talk"         # talk, wave, walk, dance, jump, think, point, idle
    vocabulary: List[str] = Field(default_factory=list)
    audio_path: Optional[str] = None
    duration: Optional[float] = None


class AnimatedStory(BaseModel):
    """
    Represents a full multi-scene animated story with audio narration and subtitles.
    """
    story_id: str
    title: str
    language: str
    scenes: List[StoryScene]
    fps: int = 24
    width: int = 1280
    height: int = 720
    theme: str = "vibrant"
    background_music: Optional[str] = None
    music_volume: float = 0.12


class StoryPreviewRequest(BaseModel):
    """
    Request to preview a single still frame of a scene.
    """
    scene: StoryScene
    timestamp: float = 1.0


class StoryGenerationPromptRequest(BaseModel):
    """
    Request to generate a story from a prompt / topic.
    """
    topic: str
    language: str = "sw"
    character: str = "juma"
    level: str = "beginner"
    scene_count: int = 3


class StoryFromTextRequest(BaseModel):
    """
    Request to generate an animated story directly from raw story content text.
    The language is dynamic and validated against app/config/languages.py.
    """
    content: str
    language: str = "sw"
    title: Optional[str] = None
    character: str = "juma"
    story_id: Optional[str] = None
    fps: int = 24
    width: int = 1280
    height: int = 720
    theme: str = "vibrant"
    background_music: Optional[str] = None
    music_volume: float = 0.12