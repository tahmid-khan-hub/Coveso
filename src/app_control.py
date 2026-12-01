import os

REQUEST_PATH = "runtime/requests.txt"

def send_request(action):
    os.makedirs(os.path.dirname(REQUEST_PATH), exist_ok=True)
    try:
        with open(REQUEST_PATH, "a") as f:
            f.write(action + "\n")
        return True
    except OSError:
        return False


def clear_requests():
    try:
        open(REQUEST_PATH, "w").close()
    except OSError:
        pass


class RequestReader:
    def __init__(self):
        try:
            self.pos = os.path.getsize(REQUEST_PATH)
        except OSError:
            self.pos = 0

    def read(self):
        try:
            if os.path.getsize(REQUEST_PATH) < self.pos:  # file was cleared
                self.pos = 0
            with open(REQUEST_PATH, "rb") as f:
                f.seek(self.pos)
                data = f.read()
        except OSError:
            return []
        end = data.rfind(b"\n") + 1
        self.pos += end
        text = data[:end].decode("utf-8", "ignore")
        return [line.strip() for line in text.splitlines() if line.strip()]