import os, sys, time
import tkinter as tk
from tkinter import ttk
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
sys.path.append(os.path.dirname(HERE)) 
from history import load_sessions, HISTORY_PATH
from live_tab import fmt_time
from theme import setup_style, card, button, CARD, TEXT, MUTED, BLUE, LIGHT, FONT

LIMIT = 20 # sessions shown

# table columns: (key, heading, width)
COLUMNS = [
    ("date", "Date", 120),
    ("name", "Name", 80),
    ("length", "Length", 90),
    ("clicks", "Clicks", 60),
    ("drags", "Drags", 60),
    ("scrolls", "Scrolls", 65),
    ("voice", "Voice", 60),
    ("fps", "FPS", 50),
    ("click_ms", "Click delay", 85),
]

# summary numbers at the top: (key, title)
STATS = [
    ("sessions", "Sessions"),
    ("time", "Time used"),
    ("clicks", "Clicks"),
    ("voice", "Voice commands"),
]

def row_values(s):
    click_ms = s.get("click_ms")
    return (
        time.strftime("%d %b, %H:%M", time.localtime(s.get("start", 0))),
        s.get("name") or "-",
        fmt_time(s.get("secs", 0)),
        s.get("clicks", 0),
        s.get("drags", 0),
        s.get("scrolls", 0),
        s.get("voice", 0),
        s.get("avg_fps", "-"),
        f"{click_ms} ms" if click_ms is not None else "-",
    )

class HistoryTab:
    def __init__(self, parent):
        self.parent = parent
        self.file_time = None
        self.build()
        self.check_file()

    def build(self):
        # summary card
        outer, body = card(self.parent, f"Summary (last {LIMIT} sessions)")
        outer.pack(fill="x", padx=6, pady=6)
        self.stats = {}
        for i, (key, title) in enumerate(STATS):
            box = tk.Frame(body, bg=CARD)
            box.grid(row=0, column=i, sticky="w")
            tk.Label(box, text=title, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w")
            lbl = tk.Label(box, text="-", bg=CARD, fg=BLUE, font=(FONT, 16, "bold"))
            lbl.pack(anchor="w")
            self.stats[key] = lbl
            body.columnconfigure(i, weight=1)

        # sessions card
        outer, body = card(self.parent, "Sessions")
        outer.pack(fill="both", expand=True, padx=6, pady=6)
        top = tk.Frame(body, bg=CARD)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Newest first. Counts start from the last F8 reset. Only numbers are saved, no video or audio.",
        bg=CARD, fg=MUTED, font=(FONT, 9)).pack(side="left")
        button(top, "Refresh", self.reload, LIGHT, TEXT).pack(side="right")

        frame = tk.Frame(body, bg=CARD)
        frame.pack(fill="both", expand=True)
        self.table = ttk.Treeview(frame, columns=[c[0] for c in COLUMNS], show="headings", height=10)
        for key, heading, width in COLUMNS:
            self.table.heading(key, text=heading)
            left = key in ("date", "name", "length")
            self.table.column(key, width=width, anchor="w" if left else "center", stretch=(key == "date"))
        self.table.tag_configure("odd", background="#F8FAFC")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        self.table.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

        # shown on top of the table when there are no sessions
        self.empty = tk.Label(body, text="No sessions yet. Press Start, use the app, then Stop. The session will show here.",
        bg=CARD, fg=MUTED, font=(FONT, 10))
        self.empty_in = frame

    def reload(self):
        sessions = load_sessions(LIMIT)
        self.table.delete(*self.table.get_children())
        for i, s in enumerate(sessions):
            self.table.insert("", "end", values=row_values(s), tags=("odd" if i % 2 else "even",))

        self.stats["sessions"].config(text=str(len(sessions)))
        total_secs = sum(s.get("secs", 0) for s in sessions)
        self.stats["time"].config(text=fmt_time(total_secs) if sessions else "-")
        self.stats["clicks"].config(text=str(sum(s.get("clicks", 0) for s in sessions)))
        self.stats["voice"].config(text=str(sum(s.get("voice", 0) for s in sessions)))

        if sessions:
            self.empty.place_forget()
        else:
            self.empty.place(in_=self.empty_in, relx=0.5, rely=0.5, anchor="center")

    def check_file(self):
        try:
            t = os.path.getmtime(HISTORY_PATH)
        except OSError:
            t = 0 # no history file yet
        if t != self.file_time:
            self.file_time = t
            self.reload()
        self.parent.after(1000, self.check_file)

if __name__ == "__main__":
    root = tk.Tk()
    root.title("History tab test")
    root.geometry("760x560")
    setup_style(root)
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    HistoryTab(frame)
    root.mainloop()