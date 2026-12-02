"""Özellik paketlerinden bağımsız, yeniden kullanılabilir Tk bileşenleri."""

import tkinter as tk


def create_styled_label(parent, text, is_header=False, **kwargs):
    renk = kwargs.pop("fg", "#70C4FF" if is_header else "#e8f1f8")
    agirlik = "bold" if is_header else "normal"
    boyut = 11 if is_header else 10
    bg = kwargs.pop("bg", "#101d2c")
    font = kwargs.pop("font", ("Segoe UI", boyut, agirlik))
    return tk.Label(
        parent,
        text=text,
        bg=bg,
        fg=renk,
        font=font,
        **kwargs,
    )


def create_styled_entry(parent, textvariable, width):
    return tk.Entry(
        parent,
        textvariable=textvariable,
        width=width,
        bg="#21364a",
        fg="white",
        insertbackground="white",
        font=("Segoe UI", 10),
        relief="flat",
        bd=0,
        highlightthickness=0,
    )


def create_horizontal_separator(parent, row, columnspan):
    ayirici = tk.Frame(parent, bg="#1e2c3a", height=1)
    ayirici.grid(
        row=row,
        column=0,
        columnspan=columnspan,
        sticky="ew",
        pady=12,
    )
    return ayirici


def create_animated_action_button(parent, text, command, type="normal"):
    renkler = {
        "primary": ("#0284c7", "#0ea5e9"),
        "danger": ("#e11d48", "#f43f5e"),
        "red": ("#e11d48", "#f43f5e"),
        "blue": ("#0284c7", "#0ea5e9"),
        "purple": ("#7e22ce", "#9333ea"),
        "green": ("#059669", "#10b981"),
        "normal": ("#0284c7", "#0ea5e9"),
        "cancel": ("#334155", "#475569"),
    }
    normal_renk, vurgu_renk = renkler.get(type, renkler["normal"])
    dugme = tk.Button(
        parent,
        text=text,
        command=command,
        font=("Segoe UI", 10, "bold"),
        bg=normal_renk,
        fg="white",
        activebackground=vurgu_renk,
        activeforeground="white",
        cursor="hand2",
        relief="flat",
        padx=14,
        pady=7,
        bd=0,
        highlightthickness=0,
        takefocus=False,
    )
    dugme.bind("<Enter>", lambda _event: dugme.configure(bg=vurgu_renk))
    dugme.bind("<Leave>", lambda _event: dugme.configure(bg=normal_renk))
    return dugme
