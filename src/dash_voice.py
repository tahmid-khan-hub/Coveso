import os, sys
import tkinter as tk
from tkinter import ttk
sys.path.append(os.path.dirname(__file__))
from settings import load_settings, save_settings
from commands import COMMANDS

ALWAYS_ON = {"stop listening"} # the user must always be able to stop the microphone
COLUMNS = 3

def build_voice_tab(parent):
    ttk.Label(parent, text="Voice commands (untick to turn off)",  font=("Segoe UI", 12, "bold")).pack(anchor="w")
    ttk.Label(parent, text="A turned-off command is heard but not run.").pack(anchor="w", pady=(2, 8))

    box = ttk.Frame(parent)
    box.pack(fill="x")
    disabled = set(load_settings()["disabled_commands"])
    vars_ = {}
    for i, cmd in enumerate(COMMANDS):
        var = tk.BooleanVar(value=cmd not in disabled)
        vars_[cmd] = var
        cb = ttk.Checkbutton(box, text=cmd, variable=var)
        if cmd in ALWAYS_ON:
            var.set(True)
            cb.state(["disabled"]) # greyed out, always on
        cb.grid(row=i // COLUMNS, column=i % COLUMNS, sticky="w", padx=4, pady=1)

    msg = ttk.Label(parent, text="")

    def save():
        s = load_settings() 
        s["disabled_commands"] = [c for c, v in vars_.items() if not v.get() and c not in ALWAYS_ON]
        ok = save_settings(s)
        n = len(s["disabled_commands"])
        msg.config(text=f"Saved. {n} command(s) turned off." if ok else "Could not save, try again.")

    def all_on():
        for v in vars_.values():
            v.set(True)
        save()

    buttons = ttk.Frame(parent)
    buttons.pack(anchor="w", pady=10)
    ttk.Button(buttons, text="Save", command=save).pack(side="left")
    ttk.Button(buttons, text="Turn all on", command=all_on).pack(side="left", padx=8)
    msg.pack(anchor="w")


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Voice tab test")
    root.geometry("520x480")
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    build_voice_tab(frame)
    root.mainloop()