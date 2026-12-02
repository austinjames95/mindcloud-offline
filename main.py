import soundfile as sf
from kokoro_onnx import Kokoro

kokoro = Kokoro("models/kokoro-v1.0.onnx", "models/voices-v1.0.bin")
samples, sample_rate = kokoro.create(
    "Hello! This is Kokoro running fully offline.",
    voice="af_heart", speed=1.0, lang="en-us",
)
sf.write("out.wav", samples, sample_rate)