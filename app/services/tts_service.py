import os
import shutil
from typing import Optional
import soundfile as sf
import librosa
import numpy as np
import scipy.signal

try:
    import noisereduce as nr
except ImportError:
    nr = None

from app.services.model_manager import model_manager


def clean_and_normalize_audio(y: np.ndarray, sr: int) -> np.ndarray:
    """
    Cleans background noise, removes DC/rumble, trims silence, and normalizes audio cleanly.
    """
    if y is None or len(y) == 0:
        return y

    try:
        # 1. High-pass filter at 70Hz (eliminates DC offset and sub-bass rumble)
        if sr > 140:
            sos = scipy.signal.butter(4, 70.0, btype="highpass", fs=sr, output="sos")
            y = np.asarray(scipy.signal.sosfilt(sos, y))

        # 2. Spectral noise reduction (moderate strength to preserve speech clarity)
        if nr is not None and len(y) > int(sr * 0.1):
            y = nr.reduce_noise(y=y, sr=sr, prop_decrease=0.75, stationary=True)

        # 3. Trim noisy leading & trailing silence (below 35 dB)
        y_trimmed, _ = librosa.effects.trim(y, top_db=35)
        if len(y_trimmed) > 0:
            y = y_trimmed

        # 4. Clean Peak Normalization to -0.5 dBFS (0.95)
        # Avoids non-linear distortion and prevents boosting the noise floor
        max_amp = np.max(np.abs(y))
        if max_amp > 0:
            y = (y / max_amp) * 0.95

    except Exception as err:
        print(f"Audio cleanup warning: {err}")

    return y


class TTSService:

    def generate(
        self,
        language,
        course,
        module,
        lesson,
        filename,
        text
    ):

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

        model = model_manager.get_tts(language)

        model.speak(
            text,
            output
        )

        try:
            y, sr = librosa.load(output, sr=None, mono=True)
            if y is not None and len(y) > 0:
                y_clean = clean_and_normalize_audio(y, int(sr))
                sf.write(output, y_clean, int(sr))
        except Exception as e:
            print(f"Error processing audio: {e}")

        return {

            "success": True,

            "audio": output

        }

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
        Deletes a specific audio file, a lesson/module/course folder, an entire language folder,
        or all contents inside the audio/ directory.

        Security: Strictly confines deletion to the audio/ directory.
        """
        try:
            base_dir = os.path.abspath("audio")
            if not os.path.exists(base_dir):
                return {
                    "success": False,
                    "message": "Audio directory does not exist.",
                    "deleted_path": None,
                }

            # 1. Delete entire audio directory contents if requested
            if delete_all:
                deleted_items = 0
                for item in os.listdir(base_dir):
                    item_path = os.path.join(base_dir, item)
                    if os.path.isdir(item_path):
                        shutil.rmtree(item_path)
                        deleted_items += 1
                    elif os.path.isfile(item_path):
                        os.remove(item_path)
                        deleted_items += 1
                return {
                    "success": True,
                    "message": f"Successfully cleared audio directory ({deleted_items} items removed).",
                    "deleted_path": "audio",
                }

            # 2. Determine target path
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
                        target = os.path.abspath(os.path.join("audio", norm))
            else:
                parts = [p.strip() for p in [language, course, module, lesson] if p and p.strip()]
                clean_filename = filename.strip() if filename and filename.strip() else None

                if not parts and not clean_filename:
                    return {
                        "success": False,
                        "message": "No file, folder, or language specified for deletion. Use delete_all=True to delete everything.",
                        "deleted_path": None,
                    }

                if clean_filename:
                    if not clean_filename.endswith(".wav"):
                        clean_filename += ".wav"
                    target = os.path.abspath(os.path.join("audio", *parts, clean_filename))
                else:
                    target = os.path.abspath(os.path.join("audio", *parts))

            # 3. Security check: Ensure target is strictly inside base_dir
            try:
                common = os.path.commonpath([base_dir, target])
            except ValueError:
                return {
                    "success": False,
                    "message": "Invalid path: outside of audio directory.",
                    "deleted_path": None,
                }

            if common != base_dir or target == base_dir:
                return {
                    "success": False,
                    "message": "Invalid path: cannot delete directory outside or directly targeting base audio directory without delete_all=True.",
                    "deleted_path": None,
                }

            # 4. Check if target exists
            if not os.path.exists(target):
                if not target.endswith(".wav") and os.path.isfile(target + ".wav"):
                    target = target + ".wav"
                else:
                    rel_target = os.path.relpath(target, os.getcwd())
                    return {
                        "success": False,
                        "message": f"Target does not exist: {rel_target}",
                        "deleted_path": rel_target,
                    }

            # 5. Delete file or directory
            rel_path = os.path.relpath(target, os.getcwd())
            if os.path.isfile(target):
                os.remove(target)
                return {
                    "success": True,
                    "message": f"Successfully deleted audio file: {rel_path}",
                    "deleted_path": rel_path,
                }
            elif os.path.isdir(target):
                shutil.rmtree(target)
                return {
                    "success": True,
                    "message": f"Successfully deleted directory: {rel_path}",
                    "deleted_path": rel_path,
                }
            else:
                return {
                    "success": False,
                    "message": f"Target is neither a regular file nor a directory: {rel_path}",
                    "deleted_path": rel_path,
                }

        except Exception as e:
            return {
                "success": False,
                "message": f"Error deleting target: {e}",
                "deleted_path": None,
            }
