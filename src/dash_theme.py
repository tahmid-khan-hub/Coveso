import tkinter as tk
from tkinter import ttk

BG = "#F3F5F9" # window background
CARD = "#FFFFFF" # card background
BORDER = "#E2E6EE" # card border
TEXT = "#1F2937"    
MUTED = "#6B7280" # small grey text
NAVY = "#1F2A44" # header
BLUE = "#2563EB"
GREEN = "#16A34A"
RED = "#DC2626"
AMBER = "#D97706"
GREY = "#9CA3AF"
LIGHT = "#E5E9F0" # secondary buttons, slider track
FONT = "Segoe UI"


def setup_style(root):
    root.configure(bg=BG)
    st = ttk.Style(root)
    st.theme_use("clam") # the only built-in theme that lets us change colors
    st.configure("TFrame", background=BG)
    st.configure("TNotebook", background=BG, borderwidth=0)
    st.configure("TNotebook.Tab", font=(FONT, 11), padding=(18, 8), background=LIGHT, foreground=TEXT, borderwidth=0)
    st.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", BLUE)])
    st.configure("Horizontal.TScale", background=CARD, troughcolor=LIGHT)
    st.configure("Treeview", font=(FONT, 10), rowheight=30, background=CARD, fieldbackground=CARD, foreground=TEXT, borderwidth=0)
    st.configure("Treeview.Heading", font=(FONT, 10, "bold"), background="#EEF2F8", foreground=TEXT, relief="flat", padding=6)
    st.map("Treeview.Heading", background=[("active", "#E2E8F2")])


def card(parent, title=None):
    outer = tk.Frame(parent, bg=BORDER)
    inner = tk.Frame(outer, bg=CARD, padx=16, pady=12)
    inner.pack(fill="both", expand=True, padx=1, pady=1)
    if title:
        tk.Label(inner, text=title.upper(), bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(0, 6))
    body = tk.Frame(inner, bg=CARD)
    body.pack(fill="both", expand=True)
    return outer, body


def button(parent, text, command, color=BLUE, fg="white"):
    return tk.Button(parent, text=text, command=command, bg=color, fg=fg, activebackground=color, activeforeground=fg, relief="flat", bd=0, font=(FONT, 10, "bold"), padx=16, pady=7, cursor="hand2")


def pill(label, text, color):
    label.config(text=f"  {text}  ", bg=color, fg="white")