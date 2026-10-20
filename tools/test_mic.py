import sounddevice as sd, numpy as np

for dev in (1, 2):
    print(f"Device {dev}: speak now for 3 seconds...")
    audio = sd.rec(int(3 * 16000), samplerate=16000, channels=1,
                   dtype="int16", device=dev)
    sd.wait()
    print("  loudness:", int(np.abs(audio).mean()))