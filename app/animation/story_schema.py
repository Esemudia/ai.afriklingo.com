from typing import List, Optional
from pydantic import BaseModel, Field


class StoryScene(BaseModel):
    """
    Represents an individual animated scene in a story.
    The character is dynamically determined by the story if not explicitly set.
    """
    title: str
    narration: str
    subtitle: str
    background: str = "village"  # village, savanna, market, classroom, forest, night, river
    character: Optional[str] = None  # None = dynamically determined by the story content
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
    The character is determined from the story topic if not specified.
    """
    topic: str
    language: str = "sw"
    character: Optional[str] = None  # None = dynamically determined from the story topic
    level: str = "beginner"
    scene_count: int = 3


class StoryFromTextRequest(BaseModel):
    """
    Request to generate an animated story directly from raw story content text.
    The story content determines the characters, backgrounds, and pacing.
    """
    content: str
    language: str = "sw"
    title: Optional[str] = None
    character: Optional[str] = None  # None = dynamically determined from the story text
    story_id: Optional[str] = None
    fps: int = 24
    width: int = 1280
    height: int = 720
    theme: str = "vibrant"
    background_music: Optional[str] = None
    music_volume: float = 0.12