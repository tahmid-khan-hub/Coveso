import os, sys, time
import tkinter as tk
from tkinter import ttk
sys.path.append(os.path.dirname(__file__))
from live_status import read_status

MODES = ["browser", "slides", "video"]
ROWS = [
    # gesture, browser, slides, video
    ("Point", "Move pointer", "Move pointer", "Move pointer"),
    ("Pinch (short)", "Click",  "Click",  "Click"),
    ("Pinch (hold)",  "Drag",  "Drag", "Drag"),
    ("Two fingers up", "Scroll up", "Previous slide", "Volume up"),
    ("Two fingers down", "Scroll down", "Next slide",          "Volume down"),
    ("Fist", "Pointer stays still", "Pointer stays still", "Pointer stays still"),
    ("Open hand, then fist",  "-", "-", "Play / pause"),
]
NOTES = [
    "Pinch = OK sign: thumb touches index finger, the other 3 fingers open.",
    "Change mode: say \"browser mode\", \"slides mode\", \"video mode\", or press F7.",
    "Keys: F10 gestures on/off   F9 voice on/off   F8 reset counts   Ctrl+Shift+Q quit",
    "No hand for 3 seconds = sleep. Show your hand to wake up.",
]


def build_gestures_tab(parent):
    ttk.Label(parent, text="What each gesture does", font=("Segoe UI", 12, "bold")).pack(anchor="w")
    cur = tk.Label(parent, text="Current mode: -", font=("Segoe UI", 11, "bold"))
    cur.pack(anchor="w", pady=(4, 8))

    cols = ("gesture", "browser", "slides", "video")
    table = ttk.Treeview(parent, columns=cols, show="headings", height=len(ROWS))
    for c, w in zip(cols, (140, 110, 110, 110)):
        table.heading(c, text=c.capitalize())
        table.column(c, width=w, anchor="w")
    for r in ROWS:
        table.insert("", "end", values=r)
    table.pack(fill="x")

    for n in NOTES:
        ttk.Label(parent, text=n, wraplength=460, justify="left").pack(anchor="w", pady=2)

    def refresh():
        s = read_status()
        if s and time.time() - s.get("time", 0) <= 2:
            mode = s.get("mode", "-")
            cur.config(text=f"Current mode: {mode}", fg="#1a7f37")
            for m in MODES:
                table.heading(m, text=f"> {m.capitalize()} <" if m == mode else m.capitalize())
        else:
            cur.config(text="Current mode: app not running", fg="#777777")
            for m in MODES:
                table.heading(m, text=m.capitalize())
        parent.after(500, refresh)

    refresh()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Gestures tab test")
    root.geometry("520x420")
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    build_gestures_tab(frame)
    root.mainloop()