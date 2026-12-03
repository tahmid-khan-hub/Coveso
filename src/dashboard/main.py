import sys, os, time, subprocess
import tkinter as tk
from tkinter import ttk, messagebox
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))
from live_status import read_status
from app_control import send_request, clear_requests
from live_tab import LiveTab
from settings_tab import SettingsTab
from gestures_tab import build_gestures_tab
from voice_tab import build_voice_tab
from history_tab import HistoryTab
from theme import setup_style, pill, NAVY, GREEN, RED, AMBER, GREY, FONT

REFRESH_MS = 200  # update the Live tab 5 times a second
ROOT = os.path.dirname(os.path.dirname(HERE)) # the Coveso folder (src/dashboard -> src -> Coveso)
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

class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Coveso Dashboard")
        self.geometry("780x760")
        self.minsize(720, 700)
        # not "always on top": a pinch-click over the dashboard would click it
        setup_style(self)
        self.proc = None # the app, if this dashboard started it
        self.app_state, self.state_time = "stopped", 0

        self.build_header()
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=(10, 12))
        live_tab = ttk.Frame(tabs, padding=10)
        settings_tab = ttk.Frame(tabs, padding=10)
        gestures_tab = ttk.Frame(tabs, padding=10)
        voice_tab = ttk.Frame(tabs, padding=10)
        history_tab = ttk.Frame(tabs, padding=10)
        tabs.add(live_tab, text="  Live  ")
        tabs.add(settings_tab, text="  Settings  ")
        tabs.add(gestures_tab, text="  Gestures  ")
        tabs.add(voice_tab, text="  Voice  ")
        tabs.add(history_tab, text="  History  ")

        self.live = LiveTab(live_tab)
        self.settings = SettingsTab(settings_tab, self)
        build_gestures_tab(gestures_tab)
        build_voice_tab(voice_tab)
        self.history = HistoryTab(history_tab)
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

    def status_running(self):
        s = read_status()
        return s is not None and time.time() - s.get("time", 0) <= 2

    def on_app_button(self):
        if self.app_state == "stopped":
            self.start_app()
        elif self.app_state == "running":
            self.stop_app()

    def start_app(self):
        if self.settings.scanning: 
            messagebox.showinfo("Coveso", "Still looking for cameras. Try again in a few seconds.")
            return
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

    # every 0.2 s: read the app status, update the header and the Live tab
    def refresh(self):
        try:
            s = read_status()
            running = s is not None and time.time() - s.get("time", 0) <= 2
            self.update_app_state(running)
            self.live.update(s, running)
        except Exception as e:
            print("Live tab error:", e)   # never stop refreshing
        self.after(REFRESH_MS, self.refresh)

if __name__ == "__main__":
    Dashboard().mainloop()