"""Floating pairing panel (Tk, X11). Hidden by default; shown when the service says so. Needs DISPLAY."""
from __future__ import annotations
import json
import os
import tkinter as tk
import urllib.request
from remote.discovery.qr import qr_matrix

API = f"http://127.0.0.1:{os.environ.get('LK_REMOTE_PORT', '8080')}"
BG, FG, DIM, OK = "#101820", "#ffffff", "#b8c5cf", "#77e0b5"


class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("LibreKiosk Remote")
        self.root.overrideredirect(True)
        self.root.configure(bg=BG)
        self.root.geometry("+30+30")
        self.root.withdraw()
        self.body = tk.Frame(self.root, bg=BG, padx=16, pady=12)
        self.body.pack()
        self.visible, self.last = False, None
        self.poll()
        self.root.mainloop()

    def fetch(self, path):
        with urllib.request.urlopen(API + path, timeout=2) as r:
            return json.loads(r.read().decode())

    def poll(self):
        try:
            want = self.fetch("/api/overlay-state")["visible"]
            if want:
                info = self.fetch("/api/overlay-info")
                if json.dumps(info, sort_keys=True) != self.last:   # IP change, new PIN, expiry
                    self.render(info)
                    self.last = json.dumps(info, sort_keys=True)
                self.root.deiconify()
                self.root.attributes("-topmost", True)
                self.root.lift()   # override-redirect windows are not restacked by Openbox: re-raise above Brave
            elif self.visible:
                self.root.withdraw()
            self.visible = want
        except Exception:
            pass   # service restarting: keep the current state and retry
        self.root.after(1200, self.poll)

    def label(self, text, fg=FG, size=10, bold=False):
        tk.Label(self.body, text=text, fg=fg, bg=BG, font=("Sans", size, "bold" if bold else "normal"),
                 wraplength=420, justify="left").pack(anchor="w", pady=2)

    def render(self, info):
        for c in self.body.winfo_children():
            c.destroy()
        self.label("LIBREKIOSK · REMOTE", size=15, bold=True)
        if not info["urls"]:
            self.label("No active local network address found")
        row = tk.Frame(self.body, bg=BG)
        row.pack(anchor="w")
        for item in info["urls"][:2]:
            col = tk.Frame(row, bg=BG, padx=5)
            col.pack(side="left")
            if info["qr"]:
                m, px = qr_matrix(item["url"]), 4
                cv = tk.Canvas(col, width=len(m) * px, height=len(m) * px, bg="white", highlightthickness=0)
                for y, line in enumerate(m):
                    for x, dark in enumerate(line):
                        if dark:
                            cv.create_rectangle(x * px, y * px, (x + 1) * px, (y + 1) * px, fill="black", width=0)
                cv.pack()
                tk.Label(col, text=f"{item['interface']} · {item['ip']}", fg=FG, bg=BG).pack()
            else:
                tk.Label(col, text=item["url"], fg=FG, bg=BG, wraplength=420, justify="left").pack()
        if info["mdns"]:
            self.label(info["mdns"], fg="#d9e7ef")
        if info["pin"]:
            self.label(f"PIN: {info['pin']}", fg=OK, size=14, bold=True)
        self.label("Scan from a phone on the same network. Code valid for a few minutes.", fg=DIM, size=9)


if __name__ == "__main__":
    Overlay()
