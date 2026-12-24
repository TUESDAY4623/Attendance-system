"""Attendance System — Tkinter desktop GUI."""
from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from attendance.database import AttendanceDB, VALID_STATUSES

APP_TITLE = "Attendance System"
COLORS = {
    "bg": "#0f172a", "panel": "#1e293b", "panel2": "#273449",
    "accent": "#38bdf8", "accent2": "#0ea5e9", "text": "#e2e8f0",
    "muted": "#94a3b8", "ok": "#22c55e", "bad": "#ef4444",
    "warn": "#f59e0b", "excused": "#a78bfa",
}
STATUS_COLORS = {
    "Present": COLORS["ok"], "Absent": COLORS["bad"],
    "Late": COLORS["warn"], "Excused": COLORS["excused"],
}


def apply_theme(root: tk.Misc) -> None:
    root.configure(bg=COLORS["bg"])
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", background=COLORS["panel"], foreground=COLORS["text"],
                    fieldbackground=COLORS["panel2"], bordercolor=COLORS["panel2"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["panel"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"],
                    font=("Segoe UI", 10))
    style.configure("Card.TLabel", background=COLORS["panel"], foreground=COLORS["text"],
                    font=("Segoe UI", 10))
    style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["accent"],
                    font=("Segoe UI", 18, "bold"))
    style.configure("Sub.TLabel", background=COLORS["bg"], foreground=COLORS["muted"],
                    font=("Segoe UI", 9))
    style.configure("TButton", background=COLORS["panel2"], foreground=COLORS["text"],
                    padding=(12, 7), font=("Segoe UI", 10, "bold"), borderwidth=0)
    style.map("TButton", background=[("active", COLORS["accent2"])],
              foreground=[("active", "#ffffff")])
    style.configure("Accent.TButton", background=COLORS["accent"], foreground="#0b1220")
    style.map("Accent.TButton", background=[("active", COLORS["accent2"])])
    style.configure("TEntry", fieldbackground=COLORS["panel2"], foreground=COLORS["text"],
                    insertcolor=COLORS["text"], padding=5)
    style.configure("TCombobox", fieldbackground=COLORS["panel2"], background=COLORS["panel2"],
                    foreground=COLORS["text"], arrowcolor=COLORS["accent"], padding=4)
    style.configure("Treeview", background=COLORS["panel"], fieldbackground=COLORS["panel"],
                    foreground=COLORS["text"], rowheight=28, font=("Consolas", 10), borderwidth=0)
    style.configure("Treeview.Heading", background=COLORS["panel2"],
                    foreground=COLORS["accent"], font=("Segoe UI", 10, "bold"), relief="flat")
    style.map("Treeview", background=[("selected", COLORS["accent2"])],
              foreground=[("selected", "#ffffff")])
    style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
    style.configure("TNotebook.Tab", background=COLORS["panel"], foreground=COLORS["muted"],
                    padding=(18, 8), font=("Segoe UI", 10, "bold"))
    style.map("TNotebook.Tab", background=[("selected", COLORS["accent"])],
              foreground=[("selected", "#0b1220")])


class LoginWindow(tk.Tk):
    """Sign-in screen; on success opens the main window."""

    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_TITLE} - Sign In")
        self.geometry("430x360")
        self.resizable(False, False)
        apply_theme(self)
        self.db = AttendanceDB()
        self._build()

    def _build(self) -> None:
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=APP_TITLE, style="Title.TLabel").pack(pady=(6, 2))
        ttk.Label(outer, text="Sign in to continue", style="Sub.TLabel").pack(pady=(0, 18))
        form = ttk.Frame(outer, style="Card.TFrame", padding=18)
        form.pack(fill="x")
        ttk.Label(form, text="Username", style="Card.TLabel").pack(anchor="w")
        self.user_entry = ttk.Entry(form, width=32)
        self.user_entry.pack(fill="x", pady=(4, 12))
        self.user_entry.insert(0, "admin")
        ttk.Label(form, text="Password", style="Card.TLabel").pack(anchor="w")
        self.pass_entry = ttk.Entry(form, width=32, show="*")
        self.pass_entry.pack(fill="x", pady=(4, 6))
        self.pass_entry.bind("<Return>", lambda _e: self.login())
        ttk.Button(outer, text="Sign In", style="Accent.TButton",
                   command=self.login).pack(pady=(16, 0))
        ttk.Label(outer, text="Default login: admin / admin123",
                  style="Sub.TLabel").pack(pady=(12, 0))
        self.user_entry.focus_set()

    def login(self) -> None:
        user = self.user_entry.get().strip()
        pwd = self.pass_entry.get()
        if not user or not pwd:
            messagebox.showwarning(APP_TITLE, "Enter username and password.", parent=self)
            return
        if not self.db.verify_user(user, pwd):
            messagebox.showerror(APP_TITLE, "Invalid username or password.", parent=self)
            return
        self.destroy()
        MainWindow(self.db, user).mainloop()


class MainWindow(tk.Tk):
    def __init__(self, db: AttendanceDB, username: str) -> None:
        super().__init__()
        self.db = db
        self.username = username
        self._mark_states: dict[str, str] = {}
        self.title(f"{APP_TITLE} - {username}")
        self.geometry("1100x720")
        self.minsize(920, 620)
        apply_theme(self)
        self._build()

    def _build(self) -> None:
        header = ttk.Frame(self, padding=(20, 14, 20, 6))
        header.pack(fill="x")
        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").pack(side="left")
        ttk.Label(header, text=f"Signed in as {self.username}",
                  style="Sub.TLabel").pack(side="right")
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.tab_mark = ttk.Frame(self.notebook, padding=14)
        self.tab_students = ttk.Frame(self.notebook, padding=14)
        self.tab_reports = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(self.tab_mark, text="Take Attendance")
        self.notebook.add(self.tab_students, text="Students")
        self.notebook.add(self.tab_reports, text="Reports")
        self._build_mark_tab()
        self._build_students_tab()
        self._build_reports_tab()
        self.refresh_students()
        self.refresh_mark_tab()

    # -- take attendance ----------------------------------------------------
    def _build_mark_tab(self) -> None:
        tab = self.tab_mark
        bar = ttk.Frame(tab, style="Card.TFrame", padding=12)
        bar.pack(fill="x", pady=(0, 12))
        ttk.Label(bar, text="Date (YYYY-MM-DD):", style="Card.TLabel").pack(side="left")
        self.date_entry = ttk.Entry(bar, width=14)
        self.date_entry.pack(side="left", padx=8)
        self.date_entry.insert(0, date.today().isoformat())
        ttk.Button(bar, text="Load", command=self.refresh_mark_tab).pack(side="left", padx=4)
        ttk.Button(bar, text="All Present",
                   command=lambda: self._set_all("Present")).pack(side="left", padx=4)
        ttk.Button(bar, text="All Absent",
                   command=lambda: self._set_all("Absent")).pack(side="left", padx=4)
        ttk.Button(bar, text="Save Attendance", style="Accent.TButton",
                   command=self.save_attendance).pack(side="right")
        wrap = ttk.Frame(tab, style="Card.TFrame")
        wrap.pack(fill="both", expand=True)
        cols = ("roll", "name", "class", "status", "note")
        self.mark_tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        for col, title, width in (("roll", "Roll No", 110), ("name", "Name", 240),
                                  ("class", "Class", 110), ("status", "Status", 140),
                                  ("note", "Note", 300)):
            self.mark_tree.heading(col, text=title)
            self.mark_tree.column(col, width=width, anchor="w")
        self.mark_tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.mark_tree.yview)
        self.mark_tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.mark_tree.bind("<Double-1>", self._cycle_status)
        ttk.Label(tab, text="Double-click a row to cycle status: Present > Absent > Late > Excused",
                  style="Sub.TLabel").pack(anchor="w", pady=(8, 0))
        self.status_hint = ttk.Label(tab, text="", style="Sub.TLabel")
        self.status_hint.pack(anchor="w")

    def _date_value(self) -> str:
        value = self.date_entry.get().strip()
        try:
            date.fromisoformat(value)
        except ValueError:
            messagebox.showerror(APP_TITLE, "Enter a valid date in YYYY-MM-DD format.", parent=self)
            return ""
        return value

    def refresh_mark_tab(self) -> None:
        day = self._date_value()
        if not day:
            return
        self.mark_tree.delete(*self.mark_tree.get_children())
        existing = {r.student_id: r.status for r in self.db.attendance_for_date(day)}
        self._mark_states = {}
        students = self.db.list_students(active_only=True)
        for s in students:
            status = existing.get(s.student_id, "Present")
            self.mark_tree.insert("", "end", iid=str(s.student_id),
                                  values=(s.roll_no, s.name, s.class_name, status, ""),
                                  tags=(status,))
            self._mark_states[str(s.student_id)] = status
        for tag, color in STATUS_COLORS.items():
            self.mark_tree.tag_configure(tag, foreground=color)
        self.status_hint.config(text=f"{len(students)} active student(s) on {day}")

    def _cycle_status(self, _event=None) -> None:
        sel = self.mark_tree.selection()
        if not sel:
            return
        iid = sel[0]
        current = self._mark_states.get(iid, "Present")
        nxt = VALID_STATUSES[(VALID_STATUSES.index(current) + 1) % len(VALID_STATUSES)]
        self._mark_states[iid] = nxt
        vals = list(self.mark_tree.item(iid, "values"))
        vals[3] = nxt
        self.mark_tree.item(iid, values=vals, tags=(nxt,))

    def _set_all(self, status: str) -> None:
        for iid in self.mark_tree.get_children():
            self._mark_states[iid] = status
            vals = list(self.mark_tree.item(iid, "values"))
            vals[3] = status
            self.mark_tree.item(iid, values=vals, tags=(status,))

    def save_attendance(self) -> None:
        day = self._date_value()
        if not day:
            return
        children = self.mark_tree.get_children()
        if not children:
            messagebox.showinfo(APP_TITLE, "No students to mark. Add students first.", parent=self)
            return
        entries = {int(iid): self._mark_states.get(iid, "Present") for iid in children}
        self.db.mark_bulk(day, entries)
        self.status_hint.config(text=f"Saved attendance for {day}: {len(entries)} student(s).")
        messagebox.showinfo(APP_TITLE, f"Attendance saved for {day}.", parent=self)

    # -- students -----------------------------------------------------------
    def _build_students_tab(self) -> None:
        tab = self.tab_students
        bar = ttk.Frame(tab, style="Card.TFrame", padding=12)
        bar.pack(fill="x", pady=(0, 12))
        ttk.Label(bar, text="Roll No:", style="Card.TLabel").pack(side="left")
        self.s_roll = ttk.Entry(bar, width=10)
        self.s_roll.pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Name:", style="Card.TLabel").pack(side="left")
        self.s_name = ttk.Entry(bar, width=18)
        self.s_name.pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Class:", style="Card.TLabel").pack(side="left")
        self.s_class = ttk.Entry(bar, width=10)
        self.s_class.pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Email:", style="Card.TLabel").pack(side="left")
        self.s_email = ttk.Entry(bar, width=18)
        self.s_email.pack(side="left", padx=(4, 10))
        ttk.Button(bar, text="Add", style="Accent.TButton",
                   command=self.add_student).pack(side="left")
        actions = ttk.Frame(tab)
        actions.pack(fill="x", pady=(0, 8))
        ttk.Button(actions, text="Update Selected", command=self.update_student).pack(side="left")
        ttk.Button(actions, text="Deactivate Selected",
                   command=self.deactivate_student).pack(side="left", padx=6)
        ttk.Button(actions, text="Delete Selected", command=self.delete_student).pack(side="left")
        wrap = ttk.Frame(tab, style="Card.TFrame")
        wrap.pack(fill="both", expand=True)
        cols = ("id", "roll", "name", "class", "email", "active")
        self.stu_tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        for col, title, width in (("id", "ID", 50), ("roll", "Roll No", 100),
                                  ("name", "Name", 200), ("class", "Class", 100),
                                  ("email", "Email", 230), ("active", "Active", 70)):
            self.stu_tree.heading(col, text=title)
            self.stu_tree.column(col, width=width, anchor="w")
        self.stu_tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.stu_tree.yview)
        self.stu_tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.stu_tree.bind("<<TreeviewSelect>>", self._on_student_select)

    def _on_student_select(self, _event=None) -> None:
        sel = self.stu_tree.selection()
        if not sel:
            return
        vals = self.stu_tree.item(sel[0], "values")
        for entry, value in ((self.s_roll, vals[1]), (self.s_name, vals[2]),
                             (self.s_class, vals[3]), (self.s_email, vals[4])):
            entry.delete(0, "end")
            entry.insert(0, value)

    def refresh_students(self) -> None:
        self.stu_tree.delete(*self.stu_tree.get_children())
        for s in self.db.list_students(active_only=False):
            self.stu_tree.insert("", "end", iid=str(s.student_id),
                                 values=(s.student_id, s.roll_no, s.name, s.class_name,
                                         s.email, "Yes" if s.active else "No"))

    def add_student(self) -> None:
        roll, name = self.s_roll.get().strip(), self.s_name.get().strip()
        if not roll or not name:
            messagebox.showwarning(APP_TITLE, "Roll number and name are required.", parent=self)
            return
        try:
            self.db.add_student(roll, name, self.s_class.get(), self.s_email.get())
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Could not add student: {exc}", parent=self)
            return
        self._clear_student_fields()
        self.refresh_students()
        self.refresh_mark_tab()

    def update_student(self) -> None:
        sel = self.stu_tree.selection()
        if not sel:
            messagebox.showinfo(APP_TITLE, "Select a student to update.", parent=self)
            return
        sid = int(sel[0])
        roll, name = self.s_roll.get().strip(), self.s_name.get().strip()
        if not roll or not name:
            messagebox.showwarning(APP_TITLE, "Roll number and name are required.", parent=self)
            return
        if not self.db.update_student(sid, roll, name, self.s_class.get(), self.s_email.get()):
            messagebox.showerror(APP_TITLE, "Update failed.", parent=self)
            return
        self.refresh_students()
        self.refresh_mark_tab()

    def deactivate_student(self) -> None:
        sel = self.stu_tree.selection()
        if not sel:
            messagebox.showinfo(APP_TITLE, "Select a student to deactivate.", parent=self)
            return
        sid = int(sel[0])
        stu = self.db.get_student(sid)
        if stu and messagebox.askyesno(APP_TITLE, f"Deactivate {stu.name}?", parent=self):
            self.db.set_student_active(sid, False)
            self.refresh_students()
            self.refresh_mark_tab()

    def delete_student(self) -> None:
        sel = self.stu_tree.selection()
        if not sel:
            messagebox.showinfo(APP_TITLE, "Select a student to delete.", parent=self)
            return
        sid = int(sel[0])
        stu = self.db.get_student(sid)
        if stu and messagebox.askyesno(
                APP_TITLE, f"Delete {stu.name} and all their attendance?", parent=self):
            self.db.delete_student(sid)
            self.refresh_students()
            self.refresh_mark_tab()

    def _clear_student_fields(self) -> None:
        for e in (self.s_roll, self.s_name, self.s_class, self.s_email):
            e.delete(0, "end")

    # -- reports ------------------------------------------------------------
    def _build_reports_tab(self) -> None:
        tab = self.tab_reports
        bar = ttk.Frame(tab, style="Card.TFrame", padding=12)
        bar.pack(fill="x", pady=(0, 12))
        ttk.Label(bar, text="From:", style="Card.TLabel").pack(side="left")
        self.from_entry = ttk.Entry(bar, width=12)
        self.from_entry.pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="To:", style="Card.TLabel").pack(side="left")
        self.to_entry = ttk.Entry(bar, width=12)
        self.to_entry.pack(side="left", padx=(4, 10))
        ttk.Button(bar, text="Generate Summary", style="Accent.TButton",
                   command=self.generate_summary).pack(side="left")
        ttk.Button(bar, text="Export CSV", command=self.export_csv).pack(side="right")
        wrap = ttk.Frame(tab, style="Card.TFrame")
        wrap.pack(fill="both", expand=True)
        cols = ("roll", "name", "class", "total", "present", "absent", "late", "excused", "pct")
        self.rep_tree = ttk.Treeview(wrap, columns=cols, show="headings")
        for col, title, width in (("roll", "Roll No", 100), ("name", "Name", 200),
                                  ("class", "Class", 90), ("total", "Total", 70),
                                  ("present", "Present", 80), ("absent", "Absent", 80),
                                  ("late", "Late", 70), ("excused", "Excused", 80),
                                  ("pct", "Attendance %", 110)):
            self.rep_tree.heading(col, text=title)
            self.rep_tree.column(col, width=width, anchor="center" if col != "name" else "w")
        self.rep_tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.rep_tree.yview)
        self.rep_tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.rep_tree.tag_configure("low", foreground=COLORS["warn"])

    def _range(self) -> tuple[Optional[str], Optional[str]]:
        start, end = self.from_entry.get().strip(), self.to_entry.get().strip()
        for label, value in (("From", start), ("To", end)):
            if value:
                try:
                    date.fromisoformat(value)
                except ValueError:
                    messagebox.showerror(APP_TITLE, f"{label} must be YYYY-MM-DD.", parent=self)
                    return "", ""
        if start and end and start > end:
            messagebox.showerror(APP_TITLE, "From date must be before To date.", parent=self)
            return "", ""
        return (start or None), (end or None)

    def generate_summary(self) -> None:
        start, end = self._range()
        if start == "" and end == "":
            return
        self.rep_tree.delete(*self.rep_tree.get_children())
        for row in self.db.attendance_summary(start, end):
            tags = ("low",) if row["total"] and row["percentage"] < 75 else ()
            self.rep_tree.insert("", "end", values=(
                row["roll_no"], row["name"], row["class_name"], row["total"],
                row["present"], row["absent"], row["late"], row["excused"],
                f"{row['percentage']:.1f}%"), tags=tags)

    def export_csv(self) -> None:
        start, end = self._range()
        if start == "" and end == "":
            return
        path = filedialog.asksaveasfilename(
            title="Export attendance CSV", defaultextension=".csv",
            initialfile="attendance_export.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")], parent=self)
        if not path:
            return
        try:
            n = self.db.export_csv(path, start, end)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Export failed: {exc}", parent=self)
            return
        messagebox.showinfo(APP_TITLE, f"Exported {n} record(s) to:\n{path}", parent=self)


def main() -> None:
    LoginWindow().mainloop()


if __name__ == "__main__":
    main()
