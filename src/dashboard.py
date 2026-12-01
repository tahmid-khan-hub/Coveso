import sys, os, time, subprocess
import tkinter as tk
from tkinter import ttk, messagebox
sys.path.append(os.path.dirname(__file__))
from settings import load_settings, save_settings, DEFAULTS
from live_status import read_status
from app_control import send_request, clear_requests
from dash_gestures import build_gestures_tab
from dash_voice import build_voice_tab
from dash_theme import (setup_style, card, button, pill, Switch, BG, CARD, TEXT, MUTED, NAVY, BLUE, GREEN, RED, AMBER, GREY, LIGHT, FONT)

REFRESH_MS = 200  # update the Live tab 5 times a second
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_PATH = os.path.join(ROOT, "src", "app.py")
START_TIMEOUT = 20 # loading the models 
STOP_TIMEOUT = 5 # after this, force the app to close

# app state - (badge text, badge color, button text, button color, can click)
APP_LOOK = {
    "stopped":  ("NOT RUNNING", RED,   "▶  Start", GREEN, True),
    "starting": ("STARTING", AMBER, "Starting...", GREY,  False),
    "running":  ("RUNNING", GREEN, "■  Stop", RED, True),
    "stopping": ("STOPPING", AMBER, "Stopping...", GREY, False),
}

# Settings tab: (key, name, low, high, step, help text)
SLIDERS = [
    ("min_conf", "Confidence limit", 0.5, 0.95, 0.05, "Higher = fewer wrong clicks, more missed gestures"),
    ("click_wait", "Click wait (s)", 0.2, 1.0, 0.05, "Time between two clicks"),
    ("drag_time", "Drag time (s)", 0.2, 0.8, 0.05, "Hold the pinch this long to start a drag"),
    ("scroll_gain", "Scroll speed", 500, 3000, 100, "Bigger = faster scroll"),
    ("dead_px", "Pointer dead zone (px)", 0, 6, 1, "Ignore tiny hand moves, stops shaking"),
    ("sleep_after", "Sleep after (s)", 1, 10, 0.5, "No hand this long = sleep"),
]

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

# live cards with an on/off switch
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


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Coveso Dashboard")
        self.geometry("780x760")
        self.minsize(720, 700)
        # not "always on top": a pinch-click over the dashboard would click it
        setup_style(self)
        self.vars = {}  # settings key -> tkinter variable
        self.min_conf = load_settings()["min_conf"]  # read once, updated on Save
        self.run_start = None # when the dashboard first saw the app running
        self.rate_start = None # start time for the per-minute numbers
        self.base_counts = (0, 0) # clicks, scrolls at rate_start
        self.proc = None # the app, if this dashboard started it
        self.app_state, self.state_time = "stopped", 0
        self.switches = {} 
        self.pending = {}

        self.build_header()
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=(10, 12))
        self.live_tab = ttk.Frame(tabs, padding=10)
        self.settings_tab = ttk.Frame(tabs, padding=10)
        self.gestures_tab = ttk.Frame(tabs, padding=10)
        self.voice_tab = ttk.Frame(tabs, padding=10)
        tabs.add(self.live_tab, text="  Live  ")
        tabs.add(self.settings_tab, text="  Settings  ")
        tabs.add(self.gestures_tab, text="  Gestures  ")
        tabs.add(self.voice_tab, text="  Voice  ")

        self.build_live()
        self.build_settings()
        build_gestures_tab(self.gestures_tab)
        build_voice_tab(self.voice_tab)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh()

    # header 
    def build_header(self):
        header = tk.Frame(self, bg=NAVY, padx=20, pady=14)
        header.pack(fill="x")
        left = tk.Frame(header, bg=NAVY)
        left.pack(side="left")
        tk.Label(left, text="Coveso", bg=NAVY, fg="white", font=(FONT, 18, "bold")).pack(anchor="w")
        tk.Label(left, text="Hand gesture and voice control", bg=NAVY, fg="#C7D2FE", font=(FONT, 10)).pack(anchor="w")
        right = tk.Frame(header, bg=NAVY)
        right.pack(side="right")
        self.app_btn = tk.Button(right, command=self.on_app_button, relief="flat", bd=0, font=(FONT, 10, "bold"),
        padx=18, pady=7, fg="white", activeforeground="white", disabledforeground="#F3F4F6")
        self.app_btn.pack(side="right", padx=(12, 0))
        self.app_pill = tk.Label(right, font=(FONT, 10, "bold"), pady=4)
        self.app_pill.pack(side="right")
        self.set_app_state("stopped")

    # start / stop the app
    def set_app_state(self, new):
        if new != self.app_state:
            self.app_state, self.state_time = new, time.time()
        text, color, btn_text, btn_color, enabled = APP_LOOK[self.app_state]
        pill(self.app_pill, text, color)
        self.app_btn.config(text=btn_text, bg=btn_color, activebackground=btn_color,
        state="normal" if enabled else "disabled", cursor="hand2" if enabled else "arrow")

    def proc_alive(self):
        return self.proc is not None and self.proc.poll() is None

    def on_app_button(self):
        if self.app_state == "stopped":
            self.start_app()
        elif self.app_state == "running":
            self.stop_app()

    def start_app(self):
        clear_requests()  
        try:
            self.proc = subprocess.Popen([sys.executable, APP_PATH], cwd=ROOT)
        except OSError as e:
            messagebox.showerror("Coveso", f"Could not start the app:\n{e}")
            return
        self.set_app_state("starting")

    def stop_app(self):
        send_request("quit") # the app saves its results and closes itself
        self.set_app_state("stopping")

    def update_app_state(self, running):
        waited = time.time() - self.state_time
        if self.app_state == "starting":
            if running:
                self.set_app_state("running")
            elif not self.proc_alive() or waited > START_TIMEOUT:
                if self.proc_alive():
                    self.proc.terminate()
                self.proc = None
                self.set_app_state("stopped")
                messagebox.showerror("Coveso", "The app did not start.\nCheck the terminal for the error (camera, mic or model files).")
        elif self.app_state == "stopping":
            if not running and not self.proc_alive():
                self.proc = None
                self.set_app_state("stopped")
            elif waited > STOP_TIMEOUT:
                if self.proc_alive():
                    self.proc.terminate()  # it did not close by itself
                self.proc = None
                self.set_app_state("stopped")
        else:
            self.set_app_state("running" if running else "stopped")

    def on_close(self):
        # if this dashboard started the app, close the app too
        if self.proc_alive():
            send_request("quit")
            try:
                self.proc.wait(timeout=STOP_TIMEOUT)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
        self.destroy()

    # live tab
    def build_live(self):
        self.live = {}
        for i, (key, title) in enumerate(LIVE_CARDS):
            outer, body = card(self.live_tab, title)
            outer.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            row = tk.Frame(body, bg=CARD)
            row.pack(fill="x")
            lbl = tk.Label(row, text="-", bg=CARD, fg=TEXT, font=(FONT, 16, "bold"))
            lbl.pack(side="left")
            if key in SWITCHES:
                sw = Switch(row, lambda on, k=key: self.on_switch(k, on))
                sw.pack(side="right")
                self.switches[key] = sw
            self.live[key] = lbl
        self.live_tab.columnconfigure(0, weight=1)
        self.live_tab.columnconfigure(1, weight=1)

        # keyboard shortcuts card
        outer, body = card(self.live_tab, "Keyboard shortcuts")
        outer.grid(row=(len(LIVE_CARDS) + 1) // 2, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        for i, (key, what) in enumerate(HOTKEYS):
            r, c = i // 2, (i % 2) * 2
            tk.Label(body, text=f" {key} ", bg=LIGHT, fg=TEXT, font=(FONT, 10, "bold")).grid(row=r, column=c, sticky="w", padx=(0, 8), pady=3)
            tk.Label(body, text=what, bg=CARD, fg=TEXT, font=(FONT, 10)).grid(row=r, column=c + 1, sticky="w", padx=(0, 30), pady=3)

    def show(self, key, text, color=TEXT):
        self.live[key].config(text=text, fg=color)

    def on_switch(self, key, on):
        send_request(f"{SWITCHES[key]} {'on' if on else 'off'}")
        self.pending[key] = (on, time.time())
        self.switches[key].set(on)

    def switch_value(self, s, key):
        value = s.get(key, False)
        if key in self.pending:
            want, t = self.pending[key]
            if value == want or time.time() - t > 1.5:
                del self.pending[key]  
            else:
                value = want
        self.switches[key].set(value)
        return value

    def refresh(self):
        try:
            s = read_status()
            running = s is not None and time.time() - s.get("time", 0) <= 2
            self.update_app_state(running)
            self.update_live(s, running)
        except Exception as e:
            print("Live tab error:", e)   # never stop refreshing
        self.after(REFRESH_MS, self.refresh)

    def update_live(self, s, running):
        if not running:
            for key in self.live:
                self.show(key, "-", GREY)
            for sw in self.switches.values():
                sw.set(False, enabled=False)  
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

    # settings tab
    def build_settings(self):
        current = load_settings()
        outer, body = card(self.settings_tab, "Gesture and pointer settings")
        outer.pack(fill="x", padx=6, pady=6)
        row = 0
        for key, name, lo, hi, step, help_text in SLIDERS:
            self.add_slider(body, key, name, lo, hi, step, row, current[key])
            tk.Label(body, text=help_text, bg=CARD, fg=MUTED, font=(FONT, 9)).grid(
                row=row + 1, column=0, columnspan=3, sticky="w", pady=(0, 8))
            row += 2
        body.columnconfigure(1, weight=1)

        self.vars["sleep_enabled"] = tk.BooleanVar(value=current["sleep_enabled"])
        tk.Checkbutton(body, text="Sleep mode on", variable=self.vars["sleep_enabled"],  bg=CARD, activebackground=CARD, fg=TEXT, font=(FONT, 10, "bold"),
        cursor="hand2").grid(row=row, column=0, sticky="w", pady=(4, 0))

        bar = tk.Frame(self.settings_tab, bg=BG)
        bar.pack(fill="x", padx=6, pady=(10, 0))
        button(bar, "Save", self.save, GREEN).pack(side="left")
        button(bar, "Reset to defaults", self.reset, LIGHT, TEXT).pack(side="left", padx=10)
        self.saved_lbl = tk.Label(bar, text="", bg=BG, fg=GREEN, font=(FONT, 10, "bold"))
        self.saved_lbl.pack(side="left", padx=6)
        tk.Label(self.settings_tab, text="The app uses new settings within 1 second, no restart.", bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", padx=8, pady=(8, 0))

    def add_slider(self, parent, key, name, lo, hi, step, row, value):
        var = tk.DoubleVar(value=value)
        self.vars[key] = var
        tk.Label(parent, text=name, bg=CARD, fg=TEXT, font=(FONT, 10, "bold"), width=20, anchor="w").grid(row=row, column=0, sticky="w")
        value_lbl = tk.Label(parent, text=f"{var.get():g}", bg="#EEF2FF", fg=BLUE, font=(FONT, 10, "bold"), width=6)
        value_lbl.grid(row=row, column=2, padx=(10, 0))
        var.trace_add("write", lambda *a: value_lbl.config(text=f"{var.get():g}"))

        def on_move(v):  # snap to the step (0.05, 1, 100 ...)
            var.set(round(round(float(v) / step) * step, 3))
        ttk.Scale(parent, from_=lo, to=hi, variable=var, command=on_move, style="Horizontal.TScale").grid(row=row, column=1, sticky="ew", padx=5)

    def save(self):
        s = load_settings()  # load fresh, so the Voice tab choices are kept
        for key, var in self.vars.items():
            v = var.get()
            if isinstance(DEFAULTS[key], bool):
                s[key] = bool(v)
            elif isinstance(DEFAULTS[key], int):
                s[key] = int(round(v))
            else:
                s[key] = round(float(v), 3)
        ok = save_settings(s)
        self.min_conf = s["min_conf"]
        self.saved_lbl.config(text="Saved" if ok else "Could not save, try again", fg=GREEN if ok else RED)
        self.after(2500, lambda: self.saved_lbl.config(text=""))

    def reset(self):
        for key, var in self.vars.items():
            var.set(DEFAULTS[key])
        self.save()


if __name__ == "__main__":
    Dashboard().mainloop()