from gtts import gTTS
import os

os.makedirs("real", exist_ok=True)
os.makedirs("fake", exist_ok=True)

for i, text in enumerate(["hello how are you today", "my name is john smith", "good morning everyone here"]):
    tts = gTTS(text)
    tts.save(f"real/human_{i}.mp3")
    print(f"Created real/human_{i}.mp3")

for i, text in enumerate(["this is an ai voice sample", "machine learning audio test", "synthetic voice generation test"]):
    tts = gTTS(text)
    tts.save(f"fake/ai_{i}.mp3")
    print(f"Created fake/ai_{i}.mp3")

print("\nDone! 6 files created.")