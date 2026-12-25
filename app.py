"""English Tkinter client for Smart Parking Manager."""

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from parking import VEHICLE_TYPES, ParkingDatabase

INK = "#10233d"
SLATE = "#465971"
BLUE = "#204ed9"
BG = "#edf2f8"
WHITE = "#ffffff"


class ParkingApp(tk.Tk):
    def __init__(self, db=None):
        super().__init__()
        self.db = db or ParkingDatabase()
        self.title("Smart Parking Manager")
        self.geometry("990x640")
        self.minsize(930, 570)
        self.configure(bg=BG)
        self.option_add("*Font", "TkDefaultFont 11")
        self.protocol("WM_DELETE_WINDOW", self.close)
        head = tk.Frame(self, bg=INK, padx=25, pady=19)
        head.pack(fill="x")
        tk.Label(
            head,
            text="Smart Parking Manager",
            font=("TkDefaultFont", 18, "bold"),
            fg=WHITE,
            bg=INK,
        ).pack(side="left")
        self.capacity = tk.Label(
            head, bg=INK, fg="#bcdbff", font=("TkDefaultFont", 11, "bold")
        )
        self.capacity.pack(side="right")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=22, pady=(22, 12))
        left = tk.Frame(body, bg=WHITE, padx=20, pady=17)
        left.pack(side="left", fill="y")
        right = tk.Frame(body, bg=WHITE, padx=20, pady=17)
        right.pack(side="left", fill="both", expand=True, padx=(16, 0))
        self.label(left, "Check in", True)
        self.plate = self.field(left, "License plate")
        self.color = self.field(left, "Color")
        self.label(left, "Vehicle type")
        self.kind = ttk.Combobox(
            left,
            values=VEHICLE_TYPES,
            state="readonly",
            width=22,
            font=("TkDefaultFont", 11),
        )
        self.kind.current(0)
        self.kind.pack(fill="x", ipady=4)
        self.action(left, "Assign space", self.enter).pack(fill="x", pady=20)
        tk.Label(
            left,
            text="Matching spaces are filled first.\nSmaller vehicles can use larger\nspaces if needed.",
            justify="left",
            bg=WHITE,
            fg=SLATE,
            font=("TkDefaultFont", 10),
        ).pack(anchor="w")
        self.label(right, "Parked vehicles", True)
        self.filter = tk.StringVar()
        self.search = self.field(right, "Filter by plate, space or color", self.filter)
        area = tk.Frame(right, bg=WHITE)
        area.pack(fill="both", expand=True, pady=14)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            font=("TkDefaultFont", 10),
            rowheight=32,
            foreground=INK,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            font=("TkDefaultFont", 10, "bold"),
            background=BG,
            foreground=SLATE,
            padding=(2, 7),
            borderwidth=0,
        )
        style.map(
            "Treeview",
            background=[("selected", BLUE)],
            foreground=[("selected", WHITE)],
        )
        widths = {"Plate": 98, "Space": 94, "Type": 105, "Color": 78, "Entry time": 167}
        self.table = ttk.Treeview(
            area, columns=list(widths), show="headings", selectmode="browse", height=6
        )
        for col, w in widths.items():
            self.table.heading(col, text=col, anchor="w")
            self.table.column(col, width=w, minwidth=40)
        scroll = ttk.Scrollbar(area, orient="vertical", command=self.table.yview)
        scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(fill="both", expand=True)
        actions = tk.Frame(right, bg=WHITE)
        actions.pack(fill="x")
        self.action(actions, "Refresh", self.refresh, SLATE).pack(side="left")
        self.action(actions, "Check out selected", self.checkout).pack(side="right")
        self.status = tk.Label(
            self,
            bg=BG,
            fg=SLATE,
            anchor="w",
            justify="left",
            wraplength=880,
            text="Select a row to check out a vehicle. Fees are in tomans.",
            font=("TkDefaultFont", 10, "bold"),
        )
        self.status.pack(padx=22, pady=(0, 14), fill="x")
        self.filter.trace_add("write", lambda *_: self.refresh())
        self.refresh()
        self.plate.focus_set()
        self.color.bind("<Return>", lambda _: self.enter())

    def label(self, frame, text, title=False):
        tk.Label(
            frame,
            text=text,
            bg=WHITE,
            fg=INK if title else SLATE,
            font=("TkDefaultFont", 14 if title else 10, "bold"),
        ).pack(anchor="w", pady=(0 if title else 15, 5))

    def field(self, frame, text, var=None):
        self.label(frame, text)
        field = tk.Entry(
            frame,
            width=23,
            bd=0,
            highlightthickness=1,
            highlightbackground="#bbc9db",
            highlightcolor=BLUE,
            textvariable=var,
            fg=INK,
            bg="#f7f9fd",
            font=("TkDefaultFont", 11),
        )
        field.pack(fill="x", ipady=7)
        return field

    def action(self, frame, text, command, color=BLUE):
        return tk.Button(
            frame,
            text=text,
            command=command,
            bg=color,
            fg=WHITE,
            activebackground=INK,
            activeforeground=WHITE,
            relief="flat",
            font=("TkDefaultFont", 10, "bold"),
            padx=13,
            pady=7,
            cursor="hand2",
        )

    def refresh(self):
        total, used, free = self.db.capacity()
        self.capacity.config(
            text=f"{free} available     /     {used} parked     /     {total} total"
        )
        self.table.delete(*self.table.get_children())
        for i, r in enumerate(self.db.list_parked(self.filter.get().strip())):
            self.table.insert(
                "",
                "end",
                iid=str(r["id"]),
                values=[
                    r[k]
                    for k in (
                        "plate",
                        "spot_code",
                        "vehicle_type",
                        "color",
                        "entry_time",
                    )
                ],
                tags=("odd",) if i % 2 else (),
            )
        self.table.tag_configure("odd", background="#f5f8fd")

    def enter(self):
        try:
            spot, time = self.db.register_entry(
                self.plate.get(), self.color.get(), self.kind.get()
            )
        except (ValueError, sqlite3.Error) as e:
            self.status.config(text=str(e), fg="#a12434")
            return
        self.status.config(
            text=f"Checked in {self.plate.get().strip().upper()}  /  {spot['code']}  /  Floor {spot['floor']}  /  {time}",
            fg="#086345",
        )
        for field in (self.plate, self.color):
            field.delete(0, "end")
        self.filter.set("")
        self.plate.focus_set()

    def checkout(self):
        selected = self.table.selection()
        if not selected:
            self.status.config(text="Select a vehicle first.", fg="#a12434")
            return
        plate = self.table.set(selected[0], "Plate")
        if not messagebox.askyesno(
            "Confirm checkout", f"Check out {plate} and release its space?"
        ):
            return
        try:
            row, _, minutes, hours, cost = self.db.register_exit(plate)
        except (ValueError, sqlite3.Error) as e:
            self.status.config(text=str(e), fg="#a12434")
            self.refresh()
            return
        self.status.config(
            text=f"Checked out {plate}  /  {row['spot_code']} released  /  {minutes} min  /  {hours} billable h  /  {cost:,} tomans",
            fg="#086345",
        )
        self.refresh()

    def close(self):
        self.db.close()
        self.destroy()


if __name__ == "__main__":
    ParkingApp().mainloop()
