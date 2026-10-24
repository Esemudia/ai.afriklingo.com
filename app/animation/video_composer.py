import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Union
import numpy as np

try:
    import soundfile as sf
except ImportError:
    sf = None

try:
    from PIL import Image
except ImportError:
    Image = None


def run_command(command: List[str], check: bool = True) -> subprocess.CompletedProcess:
    """
    Executes a shell command via subprocess safely.
    """
    str_cmd = [str(c) for c in command]
    result = subprocess.run(
        str_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if check and result.returncode != 0:
        err_msg = result.stderr[-3000:] if result.stderr else result.stdout[-1000:]
        raise RuntimeError(
            f"Command failed with exit code {result.returncode}:\n{' '.join(str_cmd)}\n{err_msg}"
        )

    return result


class VideoComposer:
    """
    High-performance video and audio composition engine for AfrikLingo animations.
    Uses FFmpeg stdin streaming for direct zero-disk frame piping.
    """

    def __init__(self, fps: int = 24, width: int = 1280, height: int = 720):
        self.fps = fps
        self.width = width
        self.height = height

    @staticmethod
    def get_audio_duration(audio_path: Union[str, Path]) -> float:
        """
        Determines audio duration accurately in seconds using ffprobe or soundfile.
        """
        path = Path(audio_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        try:
            result = run_command([
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ])
            val = result.stdout.strip()
            if val:
                return max(0.5, float(val))
        except Exception as e:
            print(f"[VideoComposer] ffprobe check failed ({e}), falling back to soundfile...")

        if sf is not None:
            try:
                info = sf.info(str(path))
                return max(0.5, float(info.duration))
            except Exception as e2:
                print(f"[VideoComposer] soundfile info failed: {e2}")

        # Fallback default duration
        return 4.0

    @staticmethod
    def normalize_audio(
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        sample_rate: int = 44100,
    ) -> Path:
        """
        Standardizes audio format to 16-bit PCM WAV at 44.1kHz stereo.
        """
        in_p = Path(input_path).resolve()
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)

        run_command([
            "ffmpeg", "-y",
            "-i", str(in_p),
            "-vn",
            "-ac", "2",
            "-ar", str(sample_rate),
            "-c:a", "pcm_s16le",
            str(out_p),
        ])
        return out_p

    @staticmethod
    def generate_silence(
        duration: float,
        output_path: Union[str, Path],
        sample_rate: int = 44100,
    ) -> Path:
        """
        Generates a silent audio WAV file of exact duration using FFmpeg.
        """
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        dur = max(0.5, duration)

        run_command([
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"anullsrc=r={sample_rate}:cl=stereo",
            "-t", f"{dur:.3f}",
            "-c:a", "pcm_s16le",
            str(out_p),
        ])
        return out_p

    @staticmethod
    def generate_speech_cadence_audio(
        text: str,
        duration: float,
        output_path: Union[str, Path],
        sample_rate: int = 44100,
    ) -> Path:
        """
        Synthesizes a pleasant marimba / speech-cadence acoustic guide audio
        when local TTS weights are not downloaded yet, ensuring video rendering never fails.
        """
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        dur = max(1.0, duration)
        num_samples = int(dur * sample_rate)

        # Word-based melodic note sequence (African pentatonic scale notes: C4, D4, E4, G4, A4)
        pentatonic_freqs = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]
        words = text.split() if text else ["juma", "habari", "asante"]
        word_count = max(len(words), 3)

        audio = np.zeros(num_samples, dtype=np.float32)
        note_duration = dur / word_count

        for i, word in enumerate(words):
            start_t = i * note_duration
            start_idx = int(start_t * sample_rate)
            note_len = int(min(note_duration * 0.85, 0.4) * sample_rate)
            if start_idx + note_len > num_samples:
                note_len = num_samples - start_idx
            if note_len <= 0:
                continue

            freq = pentatonic_freqs[hash(word) % len(pentatonic_freqs)]
            t_vec = np.arange(note_len) / sample_rate

            # Smooth marimba-like acoustic envelope (percussive attack, exponential decay)
            envelope = np.exp(-t_vec * 7.0)
            tone = (
                0.7 * np.sin(2 * np.pi * freq * t_vec)
                + 0.25 * np.sin(2 * np.pi * freq * 2 * t_vec)
                + 0.1 * np.sin(2 * np.pi * freq * 3 * t_vec)
            ) * envelope

            audio[start_idx:start_idx + note_len] += (tone * 0.4).astype(np.float32)

        # Ensure stereo 2D array
        stereo_audio = np.column_stack((audio, audio))

        if sf is not None:
            sf.write(str(out_p), stereo_audio, sample_rate, subtype="PCM_16")
        else:
            # Fallback to silence via ffmpeg
            return VideoComposer.generate_silence(duration, out_p, sample_rate)

        return out_p

    def stream_frames_to_video(
        self,
        frame_generator: Iterable,
        output_path: Union[str, Path],
        total_frames: Optional[int] = None,
        crf: int = 22,
        preset: str = "veryfast",
    ) -> Path:
        """
        Directly streams PIL Image objects into an FFmpeg stdin pipe to encode
        an H.264 MP4. Highly performant with minimal RAM and zero intermediate image files.
        """
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{self.width}x{self.height}",
            "-pix_fmt", "rgb24",
            "-r", str(self.fps),
            "-i", "-",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", preset,
            "-crf", str(crf),
            "-movflags", "+faststart",
            str(out_p),
        ]

        process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        frames_written = 0
        try:
            for frame in frame_generator:
                if frame is None:
                    continue
                # Ensure RGB format
                if hasattr(frame, "mode") and frame.mode != "RGB":
                    frame = frame.convert("RGB")
                raw_bytes = frame.tobytes("raw", "RGB")
                process.stdin.write(raw_bytes)
                frames_written += 1
        except Exception as e:
            process.kill()
            raise RuntimeError(f"Error streaming frames to FFmpeg: {e}")
        finally:
            if process.stdin:
                process.stdin.close()

        stdout_data, stderr_data = process.communicate()
        if process.returncode != 0:
            err = stderr_data.decode("utf-8", errors="replace")[-3000:]
            raise RuntimeError(f"FFmpeg video encoding failed (exit {process.returncode}):\n{err}")

        return out_p

    @staticmethod
    def concat_audio_clips(
        audio_paths: List[Union[str, Path]],
        output_path: Union[str, Path],
    ) -> Path:
        """
        Combines multiple audio clips in order into a single continuous soundtrack.
        Uses FFmpeg filter_complex concat for reliable cross-platform audio muxing.
        """
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)

        if not audio_paths:
            raise ValueError("No audio clips provided for concatenation.")

        if len(audio_paths) == 1:
            return VideoComposer.normalize_audio(audio_paths[0], out_p)

        cmd = ["ffmpeg", "-y"]
        filter_inputs = []
        for i, a_path in enumerate(audio_paths):
            cmd.extend(["-i", str(Path(a_path).resolve())])
            filter_inputs.append(f"[{i}:a]")

        concat_filter = f"{''.join(filter_inputs)}concat=n={len(audio_paths)}:v=0:a=1[outa]"
        cmd.extend([
            "-filter_complex", concat_filter,
            "-map", "[outa]",
            "-c:a", "pcm_s16le",
            str(out_p),
        ])

        run_command(cmd)
        return out_p

    @staticmethod
    def mux_video_and_audio(
        video_path: Union[str, Path],
        audio_path: Union[str, Path],
        output_path: Union[str, Path],
        bg_music_path: Optional[Union[str, Path]] = None,
        music_volume: float = 0.12,
    ) -> Path:
        """
        Merges silent video and audio narration into final playable MP4 with AAC audio.
        Supports optional background music bed mixed below the narration.
        """
        vid_p = Path(video_path).resolve()
        aud_p = Path(audio_path).resolve()
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)

        if bg_music_path and Path(bg_music_path).exists():
            bg_p = Path(bg_music_path).resolve()
            # Mix narration [1:a] and background music [2:a]
            filter_str = (
                f"[2:a]volume={music_volume:.2f},aloop=loop=-1:size=2e+09[bg];"
                f"[1:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            cmd = [
                "ffmpeg", "-y",
                "-i", str(vid_p),
                "-i", str(aud_p),
                "-i", str(bg_p),
                "-filter_complex", filter_str,
                "-map", "0:v:0",
                "-map", "[aout]",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_p),
            ]
        else:
            cmd = [
                "ffmpeg", "-y",
                "-i", str(vid_p),
                "-i", str(aud_p),
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_p),
            ]

        run_command(cmd)
        return out_p
