import sounddevice as sd

def _mme_inputs():
    # (number, name) of each microphone in the MME list.
    try:
        apis = sd.query_hostapis()
        mme = next((i for i, a in enumerate(apis) if a["name"] == "MME"), 0)
        return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
            if d["hostapi"] == mme and d["max_input_channels"] > 0 and "Sound Mapper" not in d["name"]]
    except Exception:
        return []

def list_mics():
    # names of mics that can record the way voice.py records
    try:  
        sd._terminate()
        sd._initialize()
    except Exception:
        pass
    names = []
    for i, name in _mme_inputs():
        try:
            sd.check_input_settings(device=i, channels=1, samplerate=16000, dtype="int16")
        except Exception:
            continue  
        names.append(name)
    return names

def find_mic(name):
    # device number for a saved mic name
    for i, n in _mme_inputs():
        if n == name:
            return i
    return None

def list_cameras(max_check=4):
    # camera numbers that open and give a picture
    import cv2
    found = []
    for i in range(max_check):
        cap = cv2.VideoCapture(i)
        ok = cap.isOpened() and cap.read()[0]
        cap.release()
        if ok:
            found.append(i)
    return found