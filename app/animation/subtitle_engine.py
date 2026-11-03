import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import ImageDraw, ImageFont


def format_timestamp_srt(seconds: float) -> str:
    """Format seconds into HH:MM:SS,mmm for SubRip (SRT)."""
    seconds = max(0.0, float(seconds))
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_timestamp_vtt(seconds: float) -> str:
    """Format seconds into HH:MM:SS.mmm for WebVTT."""
    seconds = max(0.0, float(seconds))
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


class WordTiming:
    """Represents an individual word with its precise start and end timestamps."""

    def __init__(self, word: str, start_time: float, end_time: float):
        self.word = word
        self.start_time = float(start_time)
        self.end_time = float(end_time)

    def is_active(self, t: float) -> bool:
        return self.start_time <= t < self.end_time

    def is_past(self, t: float) -> bool:
        return t >= self.end_time

    def is_upcoming(self, t: float) -> bool:
        return t < self.start_time


class SubtitleChunk:
    """Represents a spoken sentence or phrase chunk synchronized with audio."""

    def __init__(
        self,
        text: str,
        speaker: Optional[str] = None,
        words: Optional[List[WordTiming]] = None,
        start_time: float = 0.0,
        end_time: float = 0.0,
    ):
        self.text = text
        self.speaker = speaker
        self.words = words or []
        self.start_time = float(start_time)
        self.end_time = float(end_time)

    @property
    def duration(self) -> float:
        return max(0.1, self.end_time - self.start_time)


class SceneSubtitleTimeline:
    """
    Builds audio-following subtitle chunks and word timings for an animated scene.
    Supports multi-sentence division, speaker badge detection, and word-level karaoke tracking.
    """

    def __init__(self, raw_text: str, scene_duration: float, default_speaker: Optional[str] = None):
        self.raw_text = (raw_text or "").strip()
        self.duration = max(0.5, float(scene_duration))
        self.default_speaker = default_speaker
        self.chunks: List[SubtitleChunk] = []
        self._build_timeline()

    def _build_timeline(self):
        clean = self.raw_text
        if not clean:
            return

        # Detect speaker prefix like "Ijapa: ..." or "Akuko: ..."
        speaker = self.default_speaker
        speaker_match = re.match(r"^([A-Za-z\u00C0-\u024F]+(?:\s+[A-Za-z\u00C0-\u024F]+)?):\s*(.*)", clean, re.DOTALL)
        if speaker_match:
            speaker = speaker_match.group(1).strip()
            clean = speaker_match.group(2).strip()

        # Split into sentences or clauses
        # Delimiters: . ! ? or newlines
        sentence_parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", clean) if s.strip()]
        if not sentence_parts:
            sentence_parts = [clean]

        # Break any sentence that is longer than 12 words into natural clause chunks
        raw_chunks: List[str] = []
        for part in sentence_parts:
            words = part.split()
            if len(words) <= 12:
                raw_chunks.append(part)
            else:
                # Split at comma / semicolon or chunk of 8 words
                sub_parts = [sp.strip() for sp in re.split(r"(?<=[,;])\s+", part) if sp.strip()]
                current_sub: List[str] = []
                for sp in sub_parts:
                    sp_words = sp.split()
                    if len(current_sub) + len(sp_words) <= 10:
                        current_sub.extend(sp_words)
                    else:
                        if current_sub:
                            raw_chunks.append(" ".join(current_sub))
                        current_sub = sp_words
                if current_sub:
                    raw_chunks.append(" ".join(current_sub))

        if not raw_chunks:
            raw_chunks = [clean]

        total_word_count = sum(len(c.split()) for c in raw_chunks)
        if total_word_count == 0:
            return

        # Allocate durations proportionally to word counts, with brief 0.15s pause buffer
        pause_buffer = 0.15 if len(raw_chunks) > 1 else 0.0
        available_time = max(0.2, self.duration - pause_buffer * (len(raw_chunks) - 1))
        time_per_word = available_time / total_word_count

        current_t = 0.0
        for idx, chunk_text in enumerate(raw_chunks):
            c_words = chunk_text.split()
            chunk_word_count = len(c_words)
            chunk_dur = chunk_word_count * time_per_word
            c_start = current_t
            c_end = current_t + chunk_dur

            # Compute individual word timings within chunk
            words_timing: List[WordTiming] = []
            word_t = c_start
            for w in c_words:
                w_start = word_t
                w_end = word_t + time_per_word
                words_timing.append(WordTiming(w, w_start, w_end))
                word_t = w_end

            self.chunks.append(
                SubtitleChunk(
                    text=chunk_text,
                    speaker=speaker,
                    words=words_timing,
                    start_time=c_start,
                    end_time=c_end,
                )
            )

            current_t = c_end + pause_buffer

    def get_active_chunk(self, time_seconds: float) -> Optional[SubtitleChunk]:
        """Returns the subtitle chunk active at time_seconds."""
        if not self.chunks:
            return None

        t = max(0.0, float(time_seconds))
        if t <= self.chunks[0].start_time:
            return self.chunks[0]
        if t >= self.chunks[-1].end_time:
            return self.chunks[-1]

        for chunk in self.chunks:
            if chunk.start_time <= t <= chunk.end_time:
                return chunk

        return self.chunks[-1]


def get_character_emoji(character_name: str) -> str:
    """Returns a fun, culturally authentic mascot emoji for the speaker badge."""
    c = (character_name or "").lower()
    if any(k in c for k in ["tortoise", "ijapa", "kobe"]):
        return "🐢"
    if any(k in c for k in ["rooster", "akuko", "jogoo", "cock"]):
        return "🐓"
    if any(k in c for k in ["lion", "simba"]):
        return "🦁"
    if any(k in c for k in ["elephant", "tembo", "erin"]):
        return "🐘"
    if any(k in c for k in ["amina", "zola", "girl"]):
        return "👧🏽"
    if any(k in c for k in ["elder", "babu", "mzee"]):
        return "👴🏽"
    return "👦🏽"


def draw_audio_following_subtitles(
    draw: ImageDraw.ImageDraw,
    timeline: SceneSubtitleTimeline,
    time_seconds: float,
    duration: float,
    width: int = 1280,
    height: int = 720,
    font: Optional[Any] = None,
    badge_font: Optional[Any] = None,
):
    """
    Renders an audio-synchronized subtitle banner that follows audio in real-time.
    Words actively light up in vibrant African gold (#FDE047 / #F59E0B) as they are spoken,
    past words remain crisp white (#FFFFFF), and upcoming words are soft dimmed slate (#94A3B8).
    Includes a speaker badge pill and an audio timeline progress bar.
    """
    chunk = timeline.get_active_chunk(time_seconds)
    if not chunk or not chunk.words:
        return

    # Measure layout
    space_w = 12
    max_line_width = width - 240
    lines: List[List[WordTiming]] = []
    current_line: List[WordTiming] = []
    current_line_w = 0

    for wt in chunk.words:
        try:
            bbox = draw.textbbox((0, 0), wt.word, font=font)
            w_width = bbox[2] - bbox[0]
        except Exception:
            w_width = len(wt.word) * 14

        if current_line and (current_line_w + space_w + w_width > max_line_width):
            lines.append(current_line)
            current_line = [wt]
            current_line_w = w_width
        else:
            current_line.append(wt)
            current_line_w += (space_w if len(current_line) > 1 else 0) + w_width

    if current_line:
        lines.append(current_line)

    line_height = 38
    content_h = len(lines) * line_height
    has_speaker = bool(chunk.speaker)
    badge_h = 32 if has_speaker else 0
    box_padding_y = 20
    box_h = content_h + badge_h + box_padding_y * 2 + 10
    box_x1 = 70
    box_x2 = width - 70
    box_y1 = height - box_h - 22
    box_y2 = height - 22

    # 1. Elegant translucent dark obsidian container
    draw.rounded_rectangle(
        (box_x1, box_y1, box_x2, box_y2),
        radius=18,
        fill="#0F172A",
    )
    draw.rounded_rectangle(
        (box_x1, box_y1, box_x2, box_y2),
        radius=18,
        outline="#334155",
        width=2,
    )

    # 2. Speaker Badge Pill (if speaker is present)
    badge_bottom = box_y1 + box_padding_y
    if has_speaker:
        emoji = get_character_emoji(chunk.speaker or "")
        speaker_label = f"{emoji} {chunk.speaker.upper()}"
        try:
            s_bbox = draw.textbbox((0, 0), speaker_label, font=badge_font)
            badge_w = (s_bbox[2] - s_bbox[0]) + 30
        except Exception:
            badge_w = len(speaker_label) * 11 + 30

        badge_x1 = (width - badge_w) // 2
        badge_y1 = box_y1 + 12
        badge_x2 = badge_x1 + badge_w
        badge_y2 = badge_y1 + 26

        draw.rounded_rectangle((badge_x1, badge_y1, badge_x2, badge_y2), radius=10, fill="#1E293B")
        draw.rounded_rectangle((badge_x1, badge_y1, badge_x2, badge_y2), radius=10, outline="#F59E0B", width=2)
        draw.text((badge_x1 + 14, badge_y1 + 4), speaker_label, font=badge_font, fill="#FEF08A")
        badge_bottom = badge_y2 + 8

    # 3. Draw Words with Audio-Tracking Karaoke Highlighting
    y_cursor = badge_bottom + 4
    for line in lines:
        # Calculate line width to center it
        line_w = 0
        word_widths: List[int] = []
        for wt in line:
            try:
                bbox = draw.textbbox((0, 0), wt.word, font=font)
                ww = bbox[2] - bbox[0]
            except Exception:
                ww = len(wt.word) * 14
            word_widths.append(ww)
            line_w += ww

        line_w += space_w * (len(line) - 1)
        x_cursor = (width - line_w) // 2

        for wt, ww in zip(line, word_widths):
            is_active = wt.is_active(time_seconds)
            is_past = wt.is_past(time_seconds)

            if is_active:
                # Word is currently being spoken: highlight badge + bright yellow/gold
                pad_x = 5
                pad_y = 2
                draw.rounded_rectangle(
                    (x_cursor - pad_x, y_cursor - pad_y, x_cursor + ww + pad_x, y_cursor + line_height - 6),
                    radius=6,
                    fill="#78350F",
                )
                draw.rounded_rectangle(
                    (x_cursor - pad_x, y_cursor - pad_y, x_cursor + ww + pad_x, y_cursor + line_height - 6),
                    radius=6,
                    outline="#F59E0B",
                    width=2,
                )
                draw.text((x_cursor, y_cursor), wt.word, font=font, fill="#FEF08A")
            elif is_past:
                # Word already spoken
                draw.text((x_cursor, y_cursor), wt.word, font=font, fill="#FFFFFF")
            else:
                # Upcoming word
                draw.text((x_cursor, y_cursor), wt.word, font=font, fill="#94A3B8")

            x_cursor += ww + space_w

        y_cursor += line_height

    # 4. Sleek Audio Progress Bar at the bottom of the container
    bar_x1 = box_x1 + 24
    bar_x2 = box_x2 - 24
    bar_y = box_y2 - 8
    draw.line((bar_x1, bar_y, bar_x2, bar_y), fill="#1E293B", width=4)

    progress = min(1.0, max(0.0, time_seconds / duration)) if duration > 0 else 0.0
    fill_len = int((bar_x2 - bar_x1) * progress)
    if fill_len > 0:
        draw.line((bar_x1, bar_y, bar_x1 + fill_len, bar_y), fill="#F59E0B", width=4)
        # Leading progress head dot
        dot_x = bar_x1 + fill_len
        draw.ellipse((dot_x - 4, bar_y - 4, dot_x + 4, bar_y + 4), fill="#FEF08A")


def generate_subtitles_files(
    scene_metas: List[Dict[str, Any]],
    output_dir: Path,
) -> Tuple[Path, Path]:
    """
    Generates standard SubRip (.srt) and WebVTT (.vtt) files across all scenes in a story.
    Enables external video players and web browsers to load audio-synchronized subtitles.
    """
    srt_path = output_dir / "subtitles.srt"
    vtt_path = output_dir / "subtitles.vtt"

    srt_entries: List[str] = []
    vtt_entries: List[str] = ["WEBVTT\n"]
    entry_counter = 1
    global_time = 0.0

    for scene in scene_metas:
        sc_duration = float(scene.get("duration", 4.0))
        text = scene.get("subtitle") or scene.get("narration") or ""
        char = scene.get("character")

        timeline = SceneSubtitleTimeline(text, sc_duration, default_speaker=char)
        if not timeline.chunks:
            global_time += sc_duration
            continue

        for chunk in timeline.chunks:
            start_sec = global_time + chunk.start_time
            end_sec = global_time + chunk.end_time

            # Format text
            prefix = f"{chunk.speaker}: " if chunk.speaker else ""
            display_text = f"{prefix}{chunk.text}"

            # SRT entry
            srt_entries.append(
                f"{entry_counter}\n"
                f"{format_timestamp_srt(start_sec)} --> {format_timestamp_srt(end_sec)}\n"
                f"{display_text}\n"
            )

            # VTT entry
            vtt_entries.append(
                f"{entry_counter}\n"
                f"{format_timestamp_vtt(start_sec)} --> {format_timestamp_vtt(end_sec)}\n"
                f"{display_text}\n"
            )
            entry_counter += 1

        global_time += sc_duration

    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")
    vtt_path.write_text("\n".join(vtt_entries), encoding="utf-8")

    return srt_path, vtt_path
