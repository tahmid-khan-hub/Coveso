import json, os

HISTORY_PATH = "history/sessions.jsonl" 

def add_session(record):
    os.makedirs(os.path.dirname(HISTORY_PATH), exist_ok=True)
    try:
        with open(HISTORY_PATH, "a") as f:
            f.write(json.dumps(record) + "\n")
        return True
    except OSError:
        return False

def load_sessions(limit=20):
    try:
        with open(HISTORY_PATH) as f:
            lines = f.readlines()
    except OSError:
        return []
    sessions = []
    for line in reversed(lines):
        try:
            sessions.append(json.loads(line))
        except json.JSONDecodeError:
            continue
        if limit and len(sessions) >= limit:
            break
    return sessions