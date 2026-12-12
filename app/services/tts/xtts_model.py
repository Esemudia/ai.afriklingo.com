import os
import re
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf
import torch

from app.services.tts.base import BaseTTSModel


_AUDIO_EXTENSIONS = (".wav", ".mp3", ".flac", ".ogg", ".m4a")


def _resolve_device(device: str) -> str:
    if device == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    if device.startswith("cuda") and not torch.cuda.is_available():
        return "cpu"
    return device


def _find_checkpoint_file(model_dir: Path) -> Path:
    preferred = [
        model_dir / "model.pth",
        model_dir / "best_model.pth",
    ]
    for candidate in preferred:
        if candidate.is_file():
            return candidate

    ignored = {"dvae.pth", "mel_stats.pth", "speakers_xtts.pth"}
    pth_files = sorted(
        p for p in model_dir.glob("*.pth") if p.name not in ignored
    )
    if pth_files:
        return pth_files[0]

    raise FileNotFoundError(
        f"No XTTS model checkpoint (.pth) found in '{model_dir}'."
    )


def _find_reference_audio(
    model_dir: Path,
    speaker_wav: Optional[str] = None,
) -> Path:
    if speaker_wav:
        ref = Path(speaker_wav)
        if not ref.is_absolute():
            candidate = model_dir / ref
            if candidate.is_file():
                return candidate
        if ref.is_file():
            return ref
        raise FileNotFoundError(
            f"Configured XTTS speaker_wav not found: '{speaker_wav}'"
        )

    samples_dir = model_dir / "samples"
    search_dirs = [samples_dir, model_dir] if samples_dir.is_dir() else [model_dir]

    candidates = []
    for directory in search_dirs:
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.suffix.lower() in _AUDIO_EXTENSIONS:
                candidates.append(path)

    if not candidates:
        raise FileNotFoundError(
            f"No reference speaker audio found in '{model_dir}'. "
            "Provide 'speaker_wav' in the provider configuration."
        )

    # Prefer original / reference clips over generated sample outputs.
    for path in candidates:
        lower = path.name.lower()
        if "original" in lower or "ref" in lower:
            return path

    return candidates[0]


def _clean_generated_waveform(
    waveform: np.ndarray,
    sample_rate: int,
    raw_text: str,
) -> np.ndarray:
    """
    Remove leading/trailing dead air and, for single-word inputs, truncate
    trailing XTTS hallucination bursts that occur after a clear silence gap.
    """
    import librosa

    wav = np.asarray(waveform, dtype=np.float32).squeeze()
    if wav.ndim != 1 or wav.size == 0:
        return wav

    # 1. Trim leading and trailing silence first.
    trimmed, _ = librosa.effects.trim(wav, top_db=28)
    if trimmed.size > 0:
        wav = trimmed

    # 2. For single-word inputs (no internal whitespace or sentence punctuation),
    #    remove any hallucinated extra speech/noise after a clear pause (>=200ms).
    stripped = raw_text.strip()
    is_single_word = (
        len(stripped.split()) == 1
        and not any(ch in stripped[:-1] for ch in ",.;:!?")
    )

    if is_single_word and wav.size > int(sample_rate * 0.4):
        frame_len = int(sample_rate * 0.02)  # 20ms frames
        num_frames = wav.size // frame_len
        if num_frames >= 20:
            frames = wav[: num_frames * frame_len].reshape(num_frames, frame_len)
            rms = np.sqrt(np.mean(frames ** 2, axis=1))
            peak_rms = float(np.max(rms))

            if peak_rms > 1e-4:
                threshold = max(0.012, peak_rms * 0.10)
                active = rms >= threshold

                # Find the start of the first genuine speech burst (>= 80ms).
                speech_start = None
                run = 0
                for idx, is_active in enumerate(active):
                    if is_active:
                        run += 1
                        if run >= 4:
                            speech_start = idx - run + 1
                            break
                    else:
                        run = 0

                if speech_start is not None:
                    # Walk forward from speech_start; stop at first silence gap >= 200ms (10 frames)
                    # once we've captured at least 160ms (8 frames) of speech.
                    silence_run = 0
                    cut_frame = None
                    min_end_frame = speech_start + 8
                    for idx in range(speech_start, num_frames):
                        if active[idx]:
                            silence_run = 0
                        else:
                            silence_run += 1
                            if idx >= min_end_frame and silence_run >= 10:
                                cut_frame = idx - silence_run + 1
                                break

                    if cut_frame is not None:
                        # Keep 60ms natural decay tail after the word ends.
                        end_sample = min(
                            wav.size,
                            (cut_frame + 3) * frame_len,
                        )
                        start_sample = max(0, (speech_start - 1) * frame_len)
                        candidate = wav[start_sample:end_sample]
                        if candidate.size >= int(sample_rate * 0.12):
                            wav = candidate

    # 3. Apply a short fade-in / fade-out and 40ms clean padding to avoid clicks.
    fade_in = min(int(sample_rate * 0.015), wav.size // 4)
    fade_out = min(int(sample_rate * 0.030), wav.size // 4)
    wav = wav.copy()
    if fade_in > 1:
        wav[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    if fade_out > 1:
        wav[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    pad = np.zeros(int(sample_rate * 0.04), dtype=np.float32)
    return np.concatenate([pad, wav, pad])


class XTTSModel(BaseTTSModel):

    SAMPLE_RATE = 24000

    def __init__(
        self,
        model_name: str,
        language: str = "en",
        speaker_wav: Optional[str] = None,
        device: str = "auto",
        temperature: float = 0.3,
        length_penalty: float = 1.0,
        repetition_penalty: float = 5.0,
        top_k: int = 30,
        top_p: float = 0.85,
    ):
        os.environ["COQUI_TOS_AGREED"] = "1"

        self.model_name = model_name
        self.language = language
        self.speaker_wav = speaker_wav
        self.device = _resolve_device(device)
        self.temperature = float(temperature)
        self.length_penalty = float(length_penalty)
        self.repetition_penalty = float(repetition_penalty)
        self.top_k = int(top_k)
        self.top_p = float(top_p)

        self.tts = None
        self.model = None
        self.gpt_cond_latent = None
        self.speaker_embedding = None

        if model_name.startswith("tts_models/"):
            self._load_coqui_registry_model(model_name)
        else:
            self._load_hf_or_local_xtts(model_name)

    def _load_coqui_registry_model(self, model_name: str) -> None:
        from TTS.api import TTS

        print(f"Loading Coqui registry XTTS model: {model_name}")
        self.tts = TTS(model_name)
        if hasattr(self.tts, "to"):
            self.tts.to(self.device)
        print(f"Coqui XTTS model loaded: {model_name}")

    def _load_hf_or_local_xtts(self, model_name: str) -> None:
        from huggingface_hub import snapshot_download
        from TTS.tts.configs.xtts_config import XttsConfig
        from TTS.tts.models.xtts import Xtts

        print(f"Loading Hugging Face XTTS-v2 model: {model_name}")

        local_path = Path(model_name)
        if local_path.is_dir():
            model_dir = local_path
        else:
            model_dir = Path(snapshot_download(repo_id=model_name))

        config_path = model_dir / "config.json"
        if not config_path.is_file():
            raise FileNotFoundError(
                f"XTTS config.json not found in '{model_dir}'."
            )

        checkpoint_path = _find_checkpoint_file(model_dir)
        vocab_path = model_dir / "vocab.json"
        if not vocab_path.is_file():
            raise FileNotFoundError(
                f"XTTS vocab.json not found in '{model_dir}'."
            )

        config = XttsConfig()
        config.load_json(str(config_path))

        model = Xtts(config)
        model.load_checkpoint(
            config,
            checkpoint_dir=str(model_dir),
            checkpoint_path=str(checkpoint_path),
            vocab_path=str(vocab_path),
            eval=True,
            use_deepspeed=False,
        )
        model.to(self.device)
        model.eval()

        # Coqui's built-in VoiceBpeTokenizer.preprocess_text only whitelists
        # XTTS-v2's original 17 languages. Fine-tuned checkpoints with custom
        # language tags (e.g. [ig] for Igbo) need a text-cleaner fallback.
        orig_preprocess = model.tokenizer.preprocess_text

        def _safe_preprocess_text(txt, lang):
            try:
                return orig_preprocess(txt, lang)
            except NotImplementedError:
                return re.sub(r"\s+", " ", txt.lower()).strip()

        model.tokenizer.preprocess_text = _safe_preprocess_text
        model.tokenizer.char_limits.setdefault(self.language, 250)

        ref_audio = _find_reference_audio(model_dir, self.speaker_wav)
        gpt_cond_latent, speaker_embedding = self._compute_conditioning_latents(
            model,
            ref_audio,
        )

        self.model = model
        self.gpt_cond_latent = gpt_cond_latent
        self.speaker_embedding = speaker_embedding

        print(
            f"XTTS-v2 model loaded: {model_name} "
            f"(lang={self.language}, device={self.device}, ref={ref_audio.name})"
        )

    def _compute_conditioning_latents(self, model, ref_audio: Path):
        load_sr = 22050
        try:
            import librosa

            wav_np, _ = librosa.load(str(ref_audio), sr=load_sr, mono=True)
            if wav_np is None or wav_np.size == 0:
                raise RuntimeError(
                    f"Reference audio '{ref_audio}' is empty."
                )

            wav_np = np.clip(wav_np.astype(np.float32), -1.0, 1.0)
            audio = torch.from_numpy(wav_np).unsqueeze(0)
            audio = audio[:, : load_sr * 30].to(model.device)

            speaker_embedding = model.get_speaker_embedding(audio, load_sr)
            gpt_cond_latent = model.get_gpt_cond_latents(
                audio,
                load_sr,
                length=30,
                chunk_length=6,
            )
            return gpt_cond_latent, speaker_embedding
        except Exception:
            return model.get_conditioning_latents(
                audio_path=str(ref_audio),
                gpt_cond_len=30,
                max_ref_length=30,
                sound_norm_refs=False,
            )

    def speak(self, text, output_path):

        if not text or not text.strip():
            raise ValueError("TTS text cannot be empty.")

        os.makedirs(
            os.path.dirname(os.path.abspath(output_path)),
            exist_ok=True,
        )

        if self.tts is not None:
            kwargs = {"text": text, "file_path": output_path}
            if self.speaker_wav:
                kwargs["speaker_wav"] = self.speaker_wav
            if self.language:
                kwargs["language"] = self.language
            self.tts.tts_to_file(**kwargs)
            return

        if self.model is None:
            raise RuntimeError(
                f"XTTS model '{self.model_name}' is not initialized."
            )

        with torch.no_grad():
            out = self.model.inference(
                text=text.strip(),
                language=self.language,
                gpt_cond_latent=self.gpt_cond_latent,
                speaker_embedding=self.speaker_embedding,
                temperature=self.temperature,
                length_penalty=self.length_penalty,
                repetition_penalty=self.repetition_penalty,
                top_k=self.top_k,
                top_p=self.top_p,
            )

        waveform = out.get("wav") if isinstance(out, dict) else out
        if hasattr(waveform, "detach"):
            waveform = waveform.detach().cpu().numpy()

        waveform = _clean_generated_waveform(
            waveform,
            sample_rate=self.SAMPLE_RATE,
            raw_text=text,
        )

        if waveform.ndim != 1 or waveform.size == 0:
            raise RuntimeError("XTTS returned an empty or invalid waveform.")

        if not np.isfinite(waveform).all():
            raise RuntimeError("XTTS generated non-finite audio values.")

        if np.max(np.abs(waveform)) == 0:
            raise RuntimeError("XTTS generated silent audio.")

        sf.write(
            output_path,
            waveform,
            self.SAMPLE_RATE,
            subtype="PCM_16",
        )
