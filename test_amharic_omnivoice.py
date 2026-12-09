
import torch
import soundfile as sf
from omnivoice import OmniVoice, OmniVoiceGenerationConfig

MODEL_ID = "gheero-Leyu/amharic-omnivoice-tts"

print("Loading OmniVoice...")

# Your current PyTorch installation is CPU-only.
model = OmniVoice.from_pretrained(
    MODEL_ID,
    device_map="cpu",
    dtype=torch.float32,
)

print("Model loaded successfully.")

text = "ሰላም፣ እንኳን ደህና መጣችሁ። ይህ የአማርኛ ንግግር ሙከራ ነው።"

print("Generating Amharic speech...")

audio = model.generate(
    text=text,
    language="Amharic",
    generation_config=OmniVoiceGenerationConfig(
        num_step=32,
        guidance_scale=2.0,
    ),
)

sf.write("amharic_test.wav", audio[0], 24000)

print("Speech saved to amharic_test.wav")
