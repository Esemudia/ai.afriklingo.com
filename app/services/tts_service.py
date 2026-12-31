
import os
import shutil
from typing import Optional

import soundfile as sf
import numpy as np

from app.services.model_manager import model_manager
from app.services.translation_service import (
    looks_like_english,
    translation_service,
)


def clean_and_normalize_audio(
    y: np.ndarray,
    sr: int
) -> np.ndarray:
    """
    Apply gentle audio cleanup without damaging speech pronunciation.
    """

    if y is None or len(y) == 0:
        raise ValueError("Generated audio is empty.")

    y = np.asarray(y, dtype=np.float32)

    if not np.isfinite(y).all():
        raise ValueError("Generated audio contains invalid values.")

    # Remove DC offset.
    y = y - np.mean(y)

    # Gentle peak normalization.
    peak = np.max(np.abs(y))

    if peak > 0:
        y = (y / peak) * 0.95

    return y


class TTSService:

    def generate(
        self,
        language,
        course,
        module,
        lesson,
        filename,
        text,
        translate: Optional[bool] = None,
    ):

        if not text or not text.strip():
            raise ValueError("TTS text cannot be empty.")

        spoken_text = text.strip()
        lang_lower = language.strip().lower()
        should_translate = (
            translate
            if translate is not None
            else (lang_lower != "en" and looks_like_english(spoken_text))
        )
        if should_translate and lang_lower != "en":
            try:
                translated = translation_service.translate_from_english(
                    spoken_text,
                    lang_lower,
                )
                if translated and translated.strip():
                    print(
                        f"Auto-translated ({lang_lower}): "
                        f"{spoken_text!r} -> {translated!r}"
                    )
                    spoken_text = translated.strip()
            except Exception as tr_err:
                print(
                    f"Auto-translation skipped for {lang_lower}: {tr_err}"
                )

        if lang_lower == "yo":
            try:
                restored = translation_service.restore_yoruba_diacritics(
                    spoken_text
                )
                if restored and restored != spoken_text:
                    print(
                        f"Restored Yoruba tones: "
                        f"{spoken_text!r} -> {restored!r}"
                    )
                    spoken_text = restored
            except Exception as adr_err:
                print(
                    f"Yoruba diacritic restoration skipped: {adr_err}"
                )

        folder = os.path.join(
            "audio",
            language,
            course,
            module,
            lesson
        )

        os.makedirs(folder, exist_ok=True)

        output = os.path.join(
            folder,
            filename + ".wav"
        )

        try:

            # Generate actual speech (with automatic runtime provider fallback).
            model = model_manager.speak(
                language,
                spoken_text,
                output
            )

            # Verify that the model created an audio file.
            if not os.path.isfile(output):
                raise RuntimeError(
                    "TTS provider did not create an audio file."
                )

            if os.path.getsize(output) < 100:
                raise RuntimeError(
                    "Generated audio file is empty or invalid."
                )

            # Read generated audio without resampling.
            audio, sample_rate = sf.read(
                output,
                dtype="float32",
                always_2d=False
            )

            if audio is None or audio.size == 0:
                raise RuntimeError(
                    "Generated audio contains no samples."
                )

            # Convert stereo to mono only if necessary.
            if audio.ndim == 2:
                audio = np.mean(audio, axis=1)

            # Validate and gently normalize.
            audio = clean_and_normalize_audio(
                audio,
                sample_rate
            )

            # Save the validated audio.
            sf.write(
                output,
                audio,
                sample_rate,
                subtype="PCM_16"
            )

            # Final file verification.
            info = sf.info(output)

            if info.frames <= 0 or info.samplerate <= 0:
                raise RuntimeError(
                    "Final audio file failed validation."
                )

            return {
                "success": True,
                "audio": output,
                "text": spoken_text,
                "sample_rate": info.samplerate,
                "duration": round(info.duration, 2),
                "format": "wav",
                "language": language,
                "model": getattr(model, "model_name", type(model).__name__),
            }

        except Exception as e:

            # Remove incomplete output rather than keeping a bad WAV.
            if os.path.exists(output):
                try:
                    os.remove(output)
                except OSError:
                    pass

            print(f"TTS generation failed: {e}")

            raise RuntimeError(
                f"Speech generation failed for {language}: {str(e)}"
            ) from e

    def delete(
        self,
        language: Optional[str] = None,
        course: Optional[str] = None,
        module: Optional[str] = None,
        lesson: Optional[str] = None,
        filename: Optional[str] = None,
        audio_path: Optional[str] = None,
        delete_all: bool = False,
    ) -> dict:

        """
        Deletes a specific audio file or directory.

        All deletions are restricted to the audio directory.
        """

        try:

            base_dir = os.path.abspath("audio")

            if not os.path.exists(base_dir):
                return {
                    "success": False,
                    "message": "Audio directory does not exist.",
                    "deleted_path": None,
                }

            # Delete all contents inside audio/.
            if delete_all:

                deleted_items = 0

                for item in os.listdir(base_dir):

                    item_path = os.path.join(
                        base_dir,
                        item
                    )

                    if os.path.isdir(item_path):
                        shutil.rmtree(item_path)
                    elif os.path.isfile(item_path):
                        os.remove(item_path)

                    deleted_items += 1

                return {
                    "success": True,
                    "message": (
                        f"Successfully cleared audio directory "
                        f"({deleted_items} items removed)."
                    ),
                    "deleted_path": "audio",
                }

            # Resolve deletion target.
            if audio_path and audio_path.strip():

                clean_path = audio_path.strip()

                if os.path.isabs(clean_path):
                    target = os.path.abspath(clean_path)
                else:
                    norm = os.path.normpath(clean_path)

                    parts = norm.split(os.sep)

                    if parts and parts[0] == "audio":
                        target = os.path.abspath(norm)
                    else:
                        target = os.path.abspath(
                            os.path.join("audio", norm)
                        )

            else:

                parts = [
                    p.strip()
                    for p in [
                        language,
                        course,
                        module,
                        lesson
                    ]
                    if p and p.strip()
                ]

                clean_filename = (
                    filename.strip()
                    if filename and filename.strip()
                    else None
                )

                if not parts and not clean_filename:
                    return {
                        "success": False,
                        "message": (
                            "No file, folder, or language specified. "
                            "Use delete_all=True to clear everything."
                        ),
                        "deleted_path": None,
                    }

                if clean_filename:

                    if not clean_filename.endswith(".wav"):
                        clean_filename += ".wav"

                    target = os.path.abspath(
                        os.path.join(
                            "audio",
                            *parts,
                            clean_filename
                        )
                    )

                else:

                    target = os.path.abspath(
                        os.path.join("audio", *parts)
                    )

            # Security validation.
            try:

                common = os.path.commonpath([
                    base_dir,
                    target
                ])

            except ValueError:

                return {
                    "success": False,
                    "message": "Invalid path outside audio directory.",
                    "deleted_path": None,
                }

            if common != base_dir or target == base_dir:

                return {
                    "success": False,
                    "message": (
                        "Invalid path: cannot delete outside "
                        "the audio directory."
                    ),
                    "deleted_path": None,
                }

            # Check whether target exists.
            if not os.path.exists(target):

                if (
                    not target.endswith(".wav")
                    and os.path.isfile(target + ".wav")
                ):
                    target += ".wav"

                else:

                    rel_target = os.path.relpath(
                        target,
                        os.getcwd()
                    )

                    return {
                        "success": False,
                        "message": f"Target does not exist: {rel_target}",
                        "deleted_path": rel_target,
                    }

            rel_path = os.path.relpath(
                target,
                os.getcwd()
            )

            # Delete file.
            if os.path.isfile(target):

                os.remove(target)

                return {
                    "success": True,
                    "message": f"Successfully deleted audio file: {rel_path}",
                    "deleted_path": rel_path,
                }

            # Delete directory.
            if os.path.isdir(target):

                shutil.rmtree(target)

                return {
                    "success": True,
                    "message": f"Successfully deleted directory: {rel_path}",
                    "deleted_path": rel_path,
                }

            return {
                "success": False,
                "message": "Target is neither a file nor directory.",
                "deleted_path": rel_path,
            }

        except Exception as e:

            return {
                "success": False,
                "message": f"Error deleting target: {e}",
                "deleted_path": None,
            }
