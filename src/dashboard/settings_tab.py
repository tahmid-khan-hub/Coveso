import threading
import tkinter as tk
from tkinter import ttk
from settings import load_settings, save_settings, DEFAULTS
from devices import list_cameras, list_mics
from theme import card, button, BG, CARD, TEXT, MUTED, BLUE, GREEN, RED, AMBER, LIGHT, FONT

# Settings tab: (key, name, low, high, step, help text)
SLIDERS = [
    ("min_conf", "Confidence limit", 0.5, 0.95, 0.05, "Higher = fewer wrong clicks, more missed gestures"),
    ("click_wait", "Click wait (s)", 0.2, 1.0, 0.05, "Time between two clicks"),
    ("drag_time", "Drag time (s)", 0.2, 0.8, 0.05, "Hold the pinch this long to start a drag"),
    ("scroll_gain", "Scroll speed", 500, 3000, 100, "Bigger = faster scroll"),
    ("dead_px", "Pointer dead zone (px)", 0, 6, 1, "Ignore tiny hand moves, stops shaking"),
    ("sleep_after", "Sleep after (s)", 1, 10, 0.5, "No hand this long = sleep"),
]

def cam_label(i, missing):
    text = f"Camera {i + 1}" + ("  (default)" if i == 0 else "")
    return text + ("  (not found)" if missing else "")

def mic_label(name, missing):
    text = name or "Windows default microphone"
    return text + ("  (not found)" if missing else "")

class SettingsTab:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app 
        self.vars = {} 
        self.scanning, self.scanned, self.scan_result = False, False, None
        self.build_devices()
        self.build_sliders()

    # camera and microphone card
    def build_devices(self):
        current = load_settings()
        self.want_camera, self.want_mic = current["camera"], current["mic_name"]
        self.cameras, self.mics = [], []  # filled by the scan

        outer, body = card(self.parent, "Camera and microphone")
        outer.pack(fill="x", padx=6, pady=6)
        tk.Label(body, text="Camera", bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).grid(row=0, column=0, sticky="w")
        self.camera_box = ttk.Combobox(body, state="readonly", width=20, font=(FONT, 10))
        self.camera_box.grid(row=0, column=1, sticky="w", padx=(8, 0))
        tk.Label(body, text="Microphone", bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).grid(row=0, column=2, sticky="w", padx=(20, 0))
        self.mic_box = ttk.Combobox(body, state="readonly", width=30, font=(FONT, 10))
        self.mic_box.grid(row=0, column=3, sticky="ew", padx=(8, 0))
        self.scan_btn = button(body, "Scan again", self.scan_devices, LIGHT, TEXT)
        self.scan_btn.grid(row=0, column=4, padx=(12, 0))
        self.device_lbl = tk.Label(body, text="", bg=CARD, fg=MUTED, font=(FONT, 9), anchor="w")
        self.device_lbl.grid(row=1, column=0, columnspan=5, sticky="w", pady=(8, 0))
        body.columnconfigure(3, weight=1)

        self.camera_box.bind("<<ComboboxSelected>>", self.on_device_pick)
        self.mic_box.bind("<<ComboboxSelected>>", self.on_device_pick)
        self.fill_devices()
        self.scan_devices()

    def fill_devices(self):
        # saved choice stays in the list even if it was not found
        self.camera_values = sorted(set(self.cameras) | {self.want_camera})
        self.camera_box["values"] = [cam_label(i, self.scanned and i not in self.cameras) for i in self.camera_values]
        self.camera_box.current(self.camera_values.index(self.want_camera))

        self.mic_values = [""] + self.mics
        if self.want_mic not in self.mic_values:
            self.mic_values.append(self.want_mic)
        self.mic_box["values"] = [mic_label(m, self.scanned and m != "" and m not in self.mics) for m in self.mic_values]
        self.mic_box.current(self.mic_values.index(self.want_mic))

    def on_device_pick(self, event=None):
        self.want_camera = self.camera_values[self.camera_box.current()]
        self.want_mic = self.mic_values[self.mic_box.current()]

    def scan_devices(self):
        if self.scanning:
            return
        if self.app.app_state != "stopped" or self.app.status_running():
            self.device_lbl.config(text="Stop the app to scan. It is using the camera now.", fg=AMBER)
            return
        self.scanning, self.scan_result = True, None
        self.scan_btn.config(state="disabled", text="Scanning...", cursor="arrow")
        self.device_lbl.config(text="Looking for cameras and microphones...", fg=MUTED)
        threading.Thread(target=self.scan_worker, daemon=True).start()
        self.parent.after(100, self.scan_done)

    def scan_worker(self):
        # runs in the background so the window does not freeze
        self.scan_result = (list_cameras(), list_mics())

    def scan_done(self):
        if self.scan_result is None:
            self.parent.after(100, self.scan_done)
            return
        self.cameras, self.mics = self.scan_result
        self.scanning, self.scanned = False, True
        self.fill_devices()
        self.scan_btn.config(state="normal", text="Scan again", cursor="hand2")
        self.device_lbl.config(text=f"Found {len(self.cameras)} camera(s) and {len(self.mics)} microphone(s). "
        "Changes are used the next time you press Start.", fg=MUTED)

    # gesture and pointer card
    def build_sliders(self):
        current = load_settings()
        outer, body = card(self.parent, "Gesture and pointer settings")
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

        bar = tk.Frame(self.parent, bg=BG)
        bar.pack(fill="x", padx=6, pady=(10, 0))
        button(bar, "Save", self.save, GREEN).pack(side="left")
        button(bar, "Reset to defaults", self.reset, LIGHT, TEXT).pack(side="left", padx=10)
        self.saved_lbl = tk.Label(bar, text="", bg=BG, fg=GREEN, font=(FONT, 10, "bold"))
        self.saved_lbl.pack(side="left", padx=6)
        tk.Label(self.parent, text="The app uses new gesture settings within 1 second, no restart.", bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", padx=8, pady=(8, 0))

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

    # save and reset
    def save(self):
        s = load_settings()  
        for key, var in self.vars.items():
            v = var.get()
            if isinstance(DEFAULTS[key], bool):
                s[key] = bool(v)
            elif isinstance(DEFAULTS[key], int):
                s[key] = int(round(v))
            else:
                s[key] = round(float(v), 3)
        device_changed = (s["camera"], s["mic_name"]) != (self.want_camera, self.want_mic)
        s["camera"], s["mic_name"] = self.want_camera, self.want_mic
        ok = save_settings(s)
        self.app.live.min_conf = s["min_conf"] # the Live tab colors the gesture with this
        if not ok:
            msg, color = "Could not save, try again", RED
        elif device_changed and self.app.app_state == "running":
            msg, color = "Saved. Press Stop, then Start to use the new camera or mic.", AMBER
        else:
            msg, color = "Saved", GREEN
        self.saved_lbl.config(text=msg, fg=color)
        self.parent.after(4000, lambda: self.saved_lbl.config(text=""))

    def reset(self):
        for key, var in self.vars.items():
            var.set(DEFAULTS[key])
        self.want_camera, self.want_mic = DEFAULTS["camera"], DEFAULTS["mic_name"]
        self.fill_devices()
        self.save()