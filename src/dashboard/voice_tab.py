import os, sys
import tkinter as tk
from tkinter import ttk
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
sys.path.append(os.path.dirname(HERE)) 
from settings import load_settings, save_settings
from commands import COMMANDS
from theme import setup_style, card, button, BG, CARD, TEXT, MUTED, GREEN, RED, LIGHT, FONT

ALWAYS_ON = {"stop listening"} # the user must always be able to stop the microphone
COLUMNS = 3

def build_voice_tab(parent):
    outer, body = card(parent, "Voice commands")
    outer.pack(fill="x", padx=6, pady=6)
    tk.Label(body, text="Untick a command to turn it off. A turned-off command is heard but not run.",
    bg=CARD, fg=MUTED, font=(FONT, 9)).grid(row=0, column=0, columnspan=COLUMNS, sticky="w", pady=(0, 8))

    disabled = set(load_settings()["disabled_commands"])
    vars_ = {}
    for i, cmd in enumerate(COMMANDS):
        var = tk.BooleanVar(value=cmd not in disabled)
        vars_[cmd] = var
        cb = tk.Checkbutton(body, text=cmd, variable=var, bg=CARD, activebackground=CARD, fg=TEXT, font=(FONT, 10), anchor="w", cursor="hand2")
        if cmd in ALWAYS_ON:
            var.set(True)
            cb.config(state="disabled") # greyed out, always on
        cb.grid(row=1 + i // COLUMNS, column=i % COLUMNS, sticky="w", padx=4, pady=1)
    for c in range(COLUMNS):
        body.columnconfigure(c, weight=1)

    bar = tk.Frame(parent, bg=BG)
    bar.pack(fill="x", padx=6, pady=(10, 0))
    msg = tk.Label(bar, text="", bg=BG, fg=GREEN, font=(FONT, 10, "bold"))

    def save():
        s = load_settings() # load fresh, so other settings are not overwritten
        s["disabled_commands"] = [c for c, v in vars_.items() if not v.get() and c not in ALWAYS_ON]
        ok = save_settings(s)
        n = len(s["disabled_commands"])
        msg.config(text=f"Saved. {n} command(s) turned off." if ok else "Could not save, try again.", fg=GREEN if ok else RED)
        parent.after(3000, lambda: msg.config(text=""))

    def all_on():
        for v in vars_.values():
            v.set(True)
        save()

    button(bar, "Save", save, GREEN).pack(side="left")
    button(bar, "Turn all on", all_on, LIGHT, TEXT).pack(side="left", padx=10)
    msg.pack(side="left", padx=6)


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Voice tab test")
    root.geometry("760x560")
    setup_style(root)
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    build_voice_tab(frame)
    root.mainloop()