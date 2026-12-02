import time
import tkinter as tk
from settings import load_settings
from app_control import send_request
from theme import card, Switch, CARD, TEXT, BLUE, GREEN, RED, AMBER, GREY, LIGHT, FONT

# Live tab cards- shown in 2 columns
LIVE_CARDS = [
    ("control_on", "Gesture control"),
    ("listening", "Voice"),
    ("mode", "Mode"),
    ("sleeping", "Sleep"),
    ("gesture", "Gesture"),
    ("last_command", "Last voice command"),
    ("fps", "FPS"),
    ("counts", "Clicks / drags / scrolls"),
    ("uptime", "Running for"),
    ("rates", "Per minute (clicks / scrolls)"),
]

# live cards with an on/off switch: card key -> name used in requests.txt
SWITCHES = {"control_on": "gesture", "listening": "voice"}

# live tab shortcut card
HOTKEYS = [
    ("F10", "Gesture control on / off"),
    ("F9", "Voice on / off"),
    ("F7", "Next mode"),
    ("F8", "Reset counts"),
    ("Ctrl+Shift+Q", "Quit the app"),
]

def fmt_time(secs):
    secs = int(secs)
    h, rest = divmod(secs, 3600)
    m, sec = divmod(rest, 60)
    if h:
        return f"{h} h {m} min"
    if m:
        return f"{m} min {sec} s"
    return f"{sec} s"

class LiveTab:
    def __init__(self, parent):
        self.parent = parent
        self.min_conf = load_settings()["min_conf"] # the Settings tab updates it on Save
        self.run_start = None # when the dashboard first saw the app running
        self.rate_start = None # start time for the per-minute numbers
        self.base_counts = (0, 0) # clicks, scrolls at rate_start
        self.labels = {} # card key -> big value label
        self.switches = {} # card key -> Switch
        self.pending = {} # card key -> (value, time) clicked
        self.build()

    def build(self):
        for i, (key, title) in enumerate(LIVE_CARDS):
            outer, body = card(self.parent, title)
            outer.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            row = tk.Frame(body, bg=CARD)
            row.pack(fill="x")
            lbl = tk.Label(row, text="-", bg=CARD, fg=TEXT, font=(FONT, 16, "bold"))
            lbl.pack(side="left")
            if key in SWITCHES:
                sw = Switch(row, lambda on, k=key: self.on_switch(k, on))
                sw.pack(side="right")
                self.switches[key] = sw
            self.labels[key] = lbl
        self.parent.columnconfigure(0, weight=1)
        self.parent.columnconfigure(1, weight=1)

        # keyboard shortcuts card
        outer, body = card(self.parent, "Keyboard shortcuts")
        outer.grid(row=(len(LIVE_CARDS) + 1) // 2, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        for i, (key, what) in enumerate(HOTKEYS):
            r, c = i // 2, (i % 2) * 2
            tk.Label(body, text=f" {key} ", bg=LIGHT, fg=TEXT, font=(FONT, 10, "bold")).grid(row=r, column=c, sticky="w", padx=(0, 8), pady=3)
            tk.Label(body, text=what, bg=CARD, fg=TEXT, font=(FONT, 10)).grid(row=r, column=c + 1, sticky="w", padx=(0, 30), pady=3)

    def show(self, key, text, color=TEXT):
        self.labels[key].config(text=text, fg=color)

    def on_switch(self, key, on):
        send_request(f"{SWITCHES[key]} {'on' if on else 'off'}")
        self.pending[key] = (on, time.time())
        self.switches[key].set(on)  # move the switch now, do not wait for the app

    def switch_value(self, s, key):
        # the app's value, but a fresh click wins until the app catches up
        value = s.get(key, False)
        if key in self.pending:
            want, t = self.pending[key]
            if value == want or time.time() - t > 1.5:
                del self.pending[key]
            else:
                value = want
        self.switches[key].set(value)
        return value

    def update(self, s, running):
        # called by the dashboard 5 times a second
        if not running:
            for key in self.labels:
                self.show(key, "-", GREY)
            for sw in self.switches.values():
                sw.set(False, enabled=False)  # grey, cannot click
            self.pending.clear()
            self.run_start = None
            return
        now = time.time()
        clicks, scrolls = s.get("clicks", 0), s.get("scrolls", 0)
        if self.run_start is None: # app just started 
            self.run_start = self.rate_start = now
            self.base_counts = (clicks, scrolls)
        if clicks < self.base_counts[0] or scrolls < self.base_counts[1]: # F8 reset the counts
            self.rate_start = now
            self.base_counts = (clicks, scrolls)

        on = self.switch_value(s, "control_on")
        self.show("control_on", "ON" if on else "OFF", GREEN if on else RED)
        lis = self.switch_value(s, "listening")
        self.show("listening", "LISTENING" if lis else "OFF", GREEN if lis else GREY)
        self.show("mode", s.get("mode", "-").capitalize(), BLUE)
        slp = s.get("sleeping", False)
        self.show("sleeping", "SLEEPING" if slp else "Awake", GREY if slp else GREEN)
        conf = s.get("conf") or 0
        self.show("gesture", f'{s.get("gesture", "-")}   {conf:.2f}', GREEN if conf >= self.min_conf else AMBER)
        self.show("last_command", s.get("last_command") or "-")
        fps = s.get("fps", 0) or 0
        self.show("fps", str(fps), GREEN if fps >= 20 else AMBER)
        self.show("counts", f'{clicks}  /  {s.get("drags", 0)}  /  {scrolls}')
        self.show("uptime", fmt_time(now - self.run_start), BLUE)
        mins = (now - self.rate_start) / 60
        if mins < 0.25:# wait 15s so the numbers make sense
            self.show("rates", "measuring...", GREY)
        else:
            c = (clicks - self.base_counts[0]) / mins
            sc = (scrolls - self.base_counts[1]) / mins
            self.show("rates", f"{c:.1f}  /  {sc:.1f}")