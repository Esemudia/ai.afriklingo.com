import argparse
import os
from pathlib import Path
import pandas as pd
import librosa
import soundfile as sf
import numpy as np

SAMPLE_KALABARI_CORPUS = [
    {"en": "Hello / Greetings", "kbo": "Iba", "speaker_id": "spk_01"},
    {"en": "How are you?", "kbo": "Tee mî ba?", "speaker_id": "spk_01"},
    {"en": "I am fine", "kbo": "Aribo mî boma", "speaker_id": "spk_01"},
    {"en": "Thank you", "kbo": "Mi dikiya", "speaker_id": "spk_02"},
    {"en": "Welcome", "kbo": "Boma ya", "speaker_id": "spk_02"},
    {"en": "Good morning", "kbo": "Kune boma", "speaker_id": "spk_01"},
    {"en": "Good evening", "kbo": "Dina boma", "speaker_id": "spk_02"},
    {"en": "What is your name?", "kbo": "I eré tee?", "speaker_id": "spk_01"},
    {"en": "My name is Tari", "kbo": "A eré Tari", "speaker_id": "spk_02"},
    {"en": "Where are you going?", "kbo": "I ngi bo koroma?", "speaker_id": "spk_01"},
    {"en": "Water", "kbo": "Mingi", "speaker_id": "spk_02"},
    {"en": "Food", "kbo": "Fie", "speaker_id": "spk_01"},
    {"en": "Come here", "kbo": "Bo kieni", "speaker_id": "spk_02"},
    {"en": "Go well", "kbo": "Mungu so", "speaker_id": "spk_01"},
]

def create_starter_dataset(target_dir: Path, sample_rate: int = 16000):
    """Creates a starter dataset with audio files and manifests for smoke testing."""
    target_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = target_dir / "raw_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    print(f"Creating starter Kalabari corpus at {target_dir}...")
    for idx, item in enumerate(SAMPLE_KALABARI_CORPUS):
        # Generate clean short tone/speech carrier waveform for mock testing
        duration = 1.5 + (len(item["kbo"]) * 0.08)
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        # Fundamental frequency variation to mimic human pitch range (120Hz-220Hz)
        waveform = 0.2 * np.sin(2 * np.pi * 180 * t) + 0.1 * np.sin(2 * np.pi * 360 * t)
        # Apply envelope to prevent clicks
        envelope = np.ones_like(waveform)
        fade_len = int(sample_rate * 0.05)
        envelope[:fade_len] = np.linspace(0, 1, fade_len)
        envelope[-fade_len:] = np.linspace(1, 0, fade_len)
        audio = (waveform * envelope).astype(np.float32)

        wav_path = audio_dir / f"sample_{idx:04d}.wav"
        sf.write(str(wav_path), audio, sample_rate)
        rows.append({
            "audio_path": str(wav_path.resolve()),
            "text": item["kbo"],
            "english": item["en"],
            "speaker_id": item["speaker_id"],
        })

    df = pd.DataFrame(rows)
    # Split 80/20 train/validation
    train_len = int(len(df) * 0.8)
    train_df = df.iloc[:train_len]
    val_df = df.iloc[train_len:]

    train_df.to_csv(target_dir / "train.csv", index=False)
    val_df.to_csv(target_dir / "validation.csv", index=False)
    df.to_csv(target_dir / "full_corpus.csv", index=False)
    print(f"Generated {len(train_df)} train samples and {len(val_df)} validation samples.")

def prepare_manifest(csv_path: Path, output_csv: Path, sample_rate: int):
    df = pd.read_csv(csv_path)
    if not {"audio_path", "text"}.issubset(df.columns):
        raise ValueError(f"{csv_path} must include audio_path,text")
    if "speaker_id" not in df.columns:
        df["speaker_id"] = "unknown"
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    audio_dir = output_csv.parent / (output_csv.stem + "_audio")
    audio_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, row in df.iterrows():
        src = Path(str(row["audio_path"]))
        if not src.is_absolute():
            src = csv_path.parent / src
        if not src.exists():
            print(f"Skipping missing audio: {src}")
            continue
        text = str(row["text"]).strip()
        if not text:
            continue
        try:
            audio, _ = librosa.load(str(src), sr=sample_rate, mono=True)
            dest = audio_dir / f"{i:07d}.wav"
            sf.write(dest, audio, sample_rate)
            rows.append({
                "audio_path": str(dest.resolve()),
                "text": text,
                "speaker_id": str(row["speaker_id"])
            })
        except Exception as err:
            print(f"Error processing {src}: {err}")

    pd.DataFrame(rows).to_csv(output_csv, index=False)
    print(f"Wrote {len(rows)} verified samples to {output_csv}")

def main():
    p = argparse.ArgumentParser(description="Prepare audio & manifest datasets for Kalabari AI")
    p.add_argument("--input-dir", help="Directory containing train.csv, validation.csv")
    p.add_argument("--output-dir", required=True, help="Output directory for processed audio and clean manifests")
    p.add_argument("--sample-rate", type=int, default=16000, help="Target sample rate (16000 for STT, 22050 for TTS)")
    p.add_argument("--create-starter-data", action="store_true", help="Generate initial synthetic test dataset")
    args = p.parse_args()

    out = Path(args.output_dir)
    if args.create_starter_data:
        create_starter_dataset(out, args.sample_rate)
        return

    if not args.input_dir:
        raise ValueError("Either --input-dir or --create-starter-data must be specified.")

    inp = Path(args.input_dir)
    for split in ("train", "validation", "test"):
        source = inp / f"{split}.csv"
        if source.exists():
            prepare_manifest(source, out / f"{split}.csv", args.sample_rate)

if __name__ == "__main__":
    main()
