# Coveso dashboard: Live, Settings, Gestures and Voice tabs.
# Run from the project root:  python src/dashboard.py
# Works with the real app (python src/app.py) or with python tools/fake_status.py
import sys, os, time
import tkinter as tk
from tkinter import ttk
sys.path.append(os.path.dirname(__file__))
from settings import load_settings, save_settings, DEFAULTS
from live_status import read_status
from dash_gestures import build_gestures_tab
from dash_voice import build_voice_tab

REFRESH_MS = 200  # update the Live tab 5 times a second
GREEN, RED, GREY, BLACK = "#1a7f37", "#c62828", "#777777", "#000000"

# Settings tab: (key, name, low, high, step, help text)
SLIDERS = [
    ("min_conf", "Confidence limit", 0.5, 0.95, 0.05, "Higher = fewer wrong clicks, more missed gestures"),
    ("click_wait", "Click wait (s)", 0.2, 1.0, 0.05, "Time between two clicks"),
    ("drag_time", "Drag time (s)", 0.2, 0.8, 0.05, "Hold the pinch this long to start a drag"),
    ("scroll_gain", "Scroll speed", 500, 3000, 100, "Bigger = faster scroll"),
    ("dead_px", "Pointer dead zone (px)", 0, 6, 1, "Ignore tiny hand moves, stops shaking"),
    ("sleep_after", "Sleep after (s)", 1, 10, 0.5, "No hand this long = sleep"),
]


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Coveso Dashboard")
        self.geometry("540x560")
        # not "always on top": a pinch-click over the dashboard would click it
        self.vars = {}  # settings key -> tkinter variable
        self.min_conf = load_settings()["min_conf"]  # read once, updated on Save

        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True)
        self.live_tab = ttk.Frame(tabs, padding=12)
        self.settings_tab = ttk.Frame(tabs, padding=12)
        self.gestures_tab = ttk.Frame(tabs, padding=12)
        self.voice_tab = ttk.Frame(tabs, padding=12)
        tabs.add(self.live_tab, text="Live")
        tabs.add(self.settings_tab, text="Settings")
        tabs.add(self.gestures_tab, text="Gestures")
        tabs.add(self.voice_tab, text="Voice")

        self.build_live()
        self.build_settings()
        build_gestures_tab(self.gestures_tab)
        build_voice_tab(self.voice_tab)
        self.refresh()

    # ---------- Live tab ----------
    def build_live(self):
        rows = [
            ("app", "App"),
            ("control_on", "Gesture control"),
            ("mode", "Mode"),
            ("gesture", "Gesture"),
            ("listening", "Voice"),
            ("last_command", "Last command"),
            ("sleeping", "Sleep"),
            ("fps", "FPS"),
            ("counts", "Clicks / drags / scrolls"),
        ]
        self.live = {}
        for i, (key, name) in enumerate(rows):
            tk.Label(self.live_tab, text=name + ":", font=("Segoe UI", 12)).grid(
                row=i, column=0, sticky="w", pady=5)
            lbl = tk.Label(self.live_tab, text="-", font=("Segoe UI", 12, "bold"))
            lbl.grid(row=i, column=1, sticky="w", padx=12, pady=5)
            self.live[key] = lbl
        tk.Label(self.live_tab, text="F10 gestures   F9 voice   F7 mode   Ctrl+Shift+Q quit",
                 fg=GREY).grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=(15, 0))

    def show(self, key, text, color=BLACK):
        self.live[key].config(text=text, fg=color)

    def refresh(self):
        try:
            self.update_live()
        except Exception as e:
            print("Live tab error:", e)   # never stop refreshing
        self.after(REFRESH_MS, self.refresh)

    def update_live(self):
        s = read_status()
        if s is None or time.time() - s.get("time", 0) > 2:
            self.show("app", "NOT RUNNING", RED)
            for key in self.live:
                if key != "app":
                    self.show(key, "-", GREY)
            return
        self.show("app", "RUNNING", GREEN)
        on = s.get("control_on", False)
        self.show("control_on", "ON" if on else "OFF (press F10)", GREEN if on else RED)
        self.show("mode", s.get("mode", "-"))
        conf = s.get("conf") or 0
        self.show("gesture", f'{s.get("gesture", "-")}   {conf:.2f}',
                  GREEN if conf >= self.min_conf else RED)
        lis = s.get("listening", False)
        self.show("listening", "LISTENING" if lis else "OFF (press F9)", GREEN if lis else GREY)
        self.show("last_command", s.get("last_command") or "-")
        slp = s.get("sleeping", False)
        self.show("sleeping", "SLEEPING" if slp else "awake", GREY if slp else GREEN)
        self.show("fps", str(s.get("fps", "-")))
        self.show("counts", f'{s.get("clicks", 0)} / {s.get("drags", 0)} / {s.get("scrolls", 0)}')

    # ---------- Settings tab ----------
    def build_settings(self):
        current = load_settings()
        row = 0
        for key, name, lo, hi, step, help_text in SLIDERS:
            self.add_slider(key, name, lo, hi, step, row, current[key])
            ttk.Label(self.settings_tab, text=help_text, foreground=GREY).grid(
                row=row + 1, column=0, columnspan=3, sticky="w", pady=(0, 6))
            row += 2

        self.vars["sleep_enabled"] = tk.BooleanVar(value=current["sleep_enabled"])
        ttk.Checkbutton(self.settings_tab, text="Sleep mode on",
                        variable=self.vars["sleep_enabled"]).grid(row=row, column=0, sticky="w", pady=6)
        row += 1

        ttk.Button(self.settings_tab, text="Save", command=self.save).grid(
            row=row, column=0, pady=12, sticky="w")
        ttk.Button(self.settings_tab, text="Reset to defaults", command=self.reset).grid(
            row=row, column=1, pady=12, sticky="w")
        self.saved_lbl = ttk.Label(self.settings_tab, text="")
        self.saved_lbl.grid(row=row + 1, column=0, columnspan=3, sticky="w")
        ttk.Label(self.settings_tab, text="The app uses new settings within 1 second, no restart.",
                  foreground=GREY).grid(row=row + 2, column=0, columnspan=3, sticky="w")

    def add_slider(self, key, name, lo, hi, step, row, value):
        var = tk.DoubleVar(value=value)
        self.vars[key] = var
        ttk.Label(self.settings_tab, text=name).grid(row=row, column=0, sticky="w")
        value_lbl = ttk.Label(self.settings_tab, text=f"{var.get():g}", width=6)
        value_lbl.grid(row=row, column=2, padx=5)
        var.trace_add("write", lambda *a: value_lbl.config(text=f"{var.get():g}"))

        def on_move(v):  # snap to the step (0.05, 1, 100 ...)
            var.set(round(round(float(v) / step) * step, 3))
        ttk.Scale(self.settings_tab, from_=lo, to=hi, variable=var,
                  command=on_move, length=220).grid(row=row, column=1, padx=5)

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
        self.saved_lbl.config(text="Saved." if ok else "Could not save, try again.")

    def reset(self):
        for key, var in self.vars.items():
            var.set(DEFAULTS[key])
        self.save()


if __name__ == "__main__":
    Dashboard().mainloop()