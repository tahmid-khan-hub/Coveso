import os, sys, time
import tkinter as tk
from tkinter import ttk
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE) 
sys.path.append(os.path.dirname(HERE)) 
from live_status import read_status
from theme import setup_style, card, pill, CARD, TEXT, MUTED, BLUE, GREY, FONT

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
    outer, body = card(parent, "What each gesture does")
    outer.pack(fill="x", padx=6, pady=6)

    top = tk.Frame(body, bg=CARD)
    top.pack(fill="x", pady=(0, 8))
    tk.Label(top, text="Current mode:", bg=CARD, fg=TEXT, font=(FONT, 10)).pack(side="left")
    cur = tk.Label(top, font=(FONT, 10, "bold"), pady=2)
    cur.pack(side="left", padx=8)
    pill(cur, "app not running", GREY)

    cols = ("gesture", "browser", "slides", "video")
    table = ttk.Treeview(body, columns=cols, show="headings", height=len(ROWS))
    for c, w in zip(cols, (170, 150, 150, 150)):
        table.heading(c, text=c.capitalize())
        table.column(c, width=w, anchor="w")
    for i, r in enumerate(ROWS):
        table.insert("", "end", values=r, tags=("odd" if i % 2 else "even",))
    table.tag_configure("odd", background="#F8FAFC")
    table.pack(fill="x")

    outer2, body2 = card(parent, "How to use")
    outer2.pack(fill="x", padx=6, pady=6)
    for n in NOTES:
        tk.Label(body2, text="•  " + n, bg=CARD, fg=TEXT, font=(FONT, 10), wraplength=660, justify="left").pack(anchor="w", pady=2)

    def refresh():
        # mark the mode the app is in right now
        s = read_status()
        if s and time.time() - s.get("time", 0) <= 2:
            mode = s.get("mode", "-")
            pill(cur, mode.capitalize(), BLUE)
            for m in MODES:
                table.heading(m, text=f"▶ {m.capitalize()}" if m == mode else m.capitalize())
        else:
            pill(cur, "app not running", GREY)
            for m in MODES:
                table.heading(m, text=m.capitalize())
        parent.after(500, refresh)

    refresh()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Gestures tab test")
    root.geometry("760x560")
    setup_style(root)
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    build_gestures_tab(frame)
    root.mainloop()