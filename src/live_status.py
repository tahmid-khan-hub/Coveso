import json, os, time

STATUS_PATH = "runtime/live_status.json"

def write_status(d):
    # called by app.py,  d is a dictionary with the keys in the plan
    d = dict(d)
    d["time"] = time.time()
    os.makedirs(os.path.dirname(STATUS_PATH), exist_ok=True)
    tmp = STATUS_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    for _ in range(3): # Windows- the dashboard may be reading it right now
        try:
            os.replace(tmp, STATUS_PATH)
            return
        except PermissionError:
            time.sleep(0.02)


def read_status():
    # called by the dashboard, returns None if there is no status yet
    try:
        with open(STATUS_PATH) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, PermissionError):
        return None