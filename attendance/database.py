"""SQLite data layer for the Attendance System."""
from __future__ import annotations

import csv
import hashlib
import os
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional

VALID_STATUSES = ("Present", "Absent", "Late", "Excused")


def default_db_path() -> str:
    """Database path next to the application (persists next to the exe)."""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base, "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "attendance.db")


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    if salt is None:
        salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), 120_000)
    return digest.hex(), salt


@dataclass
class Student:
    student_id: int
    roll_no: str
    name: str
    class_name: str
    email: str = ""
    active: bool = True


@dataclass
class AttendanceRecord:
    record_id: int
    student_id: int
    roll_no: str
    name: str
    attendance_date: str
    status: str
    note: str = ""


class AttendanceDB:
    """Encapsulates all database operations."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or default_db_path()
        if self.db_path != ":memory:":
            parent = os.path.dirname(os.path.abspath(self.db_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._create_schema()

    def close(self) -> None:
        self.conn.close()

    # ── schema ─────────────────────────────────────────────────────────────
    def _create_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                class_name TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                attendance_date TEXT NOT NULL,
                status TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE(student_id, attendance_date)
            );
            CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(attendance_date);
            """
        )
        self.conn.commit()
        if self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            self.create_user("admin", "admin123", role="admin")

    # ── auth ───────────────────────────────────────────────────────────────
    def create_user(self, username: str, password: str, role: str = "admin") -> int:
        pwd_hash, salt = hash_password(password)
        cur = self.conn.execute(
            "INSERT INTO users (username, password_hash, salt, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (username, pwd_hash, salt, role, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def verify_user(self, username: str, password: str) -> bool:
        row = self.conn.execute(
            "SELECT password_hash, salt FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not row:
            return False
        digest, _ = hash_password(password, row["salt"])
        return digest == row["password_hash"]

    def change_password(self, username: str, new_password: str) -> bool:
        if not self.conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            return False
        pwd_hash, salt = hash_password(new_password)
        self.conn.execute(
            "UPDATE users SET password_hash = ?, salt = ? WHERE username = ?",
            (pwd_hash, salt, username),
        )
        self.conn.commit()
        return True

    # ── students ───────────────────────────────────────────────────────────
    def add_student(self, roll_no: str, name: str, class_name: str = "", email: str = "") -> int:
        roll_no = roll_no.strip()
        name = name.strip()
        if not roll_no or not name:
            raise ValueError("Roll number and name are required")
        cur = self.conn.execute(
            "INSERT INTO students (roll_no, name, class_name, email, created_at) VALUES (?, ?, ?, ?, ?)",
            (roll_no, name, class_name.strip(), email.strip(),
             datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update_student(self, student_id: int, roll_no: str, name: str,
                       class_name: str, email: str = "") -> bool:
        cur = self.conn.execute(
            "UPDATE students SET roll_no = ?, name = ?, class_name = ?, email = ? WHERE id = ?",
            (roll_no.strip(), name.strip(), class_name.strip(), email.strip(), student_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def set_student_active(self, student_id: int, active: bool) -> bool:
        cur = self.conn.execute(
            "UPDATE students SET active = ? WHERE id = ?", (1 if active else 0, student_id)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def delete_student(self, student_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def list_students(self, active_only: bool = True) -> list[Student]:
        sql = "SELECT * FROM students" + (" WHERE active = 1" if active_only else "") + " ORDER BY roll_no"
        rows = self.conn.execute(sql).fetchall()
        return [Student(r["id"], r["roll_no"], r["name"], r["class_name"], r["email"], bool(r["active"]))
                for r in rows]

    def get_student(self, student_id: int) -> Optional[Student]:
        r = self.conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not r:
            return None
        return Student(r["id"], r["roll_no"], r["name"], r["class_name"], r["email"], bool(r["active"]))

    def student_by_roll(self, roll_no: str) -> Optional[Student]:
        r = self.conn.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no,)).fetchone()
        if not r:
            return None
        return Student(r["id"], r["roll_no"], r["name"], r["class_name"], r["email"], bool(r["active"]))

    # ── attendance ─────────────────────────────────────────────────────────
    @staticmethod
    def _validate_date(value: str) -> str:
        date.fromisoformat(value)  # raises ValueError if invalid
        return value

    def mark_attendance(self, student_id: int, attendance_date: str, status: str, note: str = "") -> int:
        """Insert or update (upsert) one attendance record."""
        self._validate_date(attendance_date)
        if status not in VALID_STATUSES:
            raise ValueError(f"Status must be one of {VALID_STATUSES}")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.conn.execute(
            """
            INSERT INTO attendance (student_id, attendance_date, status, note, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(student_id, attendance_date)
            DO UPDATE SET status = excluded.status, note = excluded.note
            """,
            (student_id, attendance_date, status, note.strip(), now),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT id FROM attendance WHERE student_id = ? AND attendance_date = ?",
            (student_id, attendance_date),
        ).fetchone()
        return int(row["id"])

    def mark_bulk(self, attendance_date: str, entries: dict[int, str]) -> int:
        """Mark attendance for many students at once. entries: {student_id: status}."""
        count = 0
        for student_id, status in entries.items():
            self.mark_attendance(student_id, attendance_date, status)
            count += 1
        return count

    def attendance_for_date(self, attendance_date: str) -> list[AttendanceRecord]:
        rows = self.conn.execute(
            """
            SELECT a.id, a.student_id, s.roll_no, s.name, a.attendance_date, a.status, a.note
            FROM attendance a JOIN students s ON s.id = a.student_id
            WHERE a.attendance_date = ?
            ORDER BY s.roll_no
            """,
            (attendance_date,),
        ).fetchall()
        return [AttendanceRecord(r["id"], r["student_id"], r["roll_no"], r["name"],
                                 r["attendance_date"], r["status"], r["note"]) for r in rows]

    def attendance_for_student(self, student_id: int, start: Optional[str] = None,
                               end: Optional[str] = None) -> list[AttendanceRecord]:
        sql = """
            SELECT a.id, a.student_id, s.roll_no, s.name, a.attendance_date, a.status, a.note
            FROM attendance a JOIN students s ON s.id = a.student_id
            WHERE a.student_id = ?
        """
        params: list = [student_id]
        if start:
            sql += " AND a.attendance_date >= ?"
            params.append(self._validate_date(start))
        if end:
            sql += " AND a.attendance_date <= ?"
            params.append(self._validate_date(end))
        sql += " ORDER BY a.attendance_date DESC"
        rows = self.conn.execute(sql, params).fetchall()
        return [AttendanceRecord(r["id"], r["student_id"], r["roll_no"], r["name"],
                                 r["attendance_date"], r["status"], r["note"]) for r in rows]

    def attendance_summary(self, start: Optional[str] = None, end: Optional[str] = None) -> list[dict]:
        """Per-student status counts and attendance percentage (Present + Late count as attended)."""
        if start:
            self._validate_date(start)
        if end:
            self._validate_date(end)
        sql = """
            SELECT s.id AS student_id, s.roll_no, s.name, s.class_name,
                   COUNT(a.id) AS total,
                   COALESCE(SUM(CASE WHEN a.status = 'Present' THEN 1 ELSE 0 END), 0) AS present,
                   COALESCE(SUM(CASE WHEN a.status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent,
                   COALESCE(SUM(CASE WHEN a.status = 'Late' THEN 1 ELSE 0 END), 0) AS late,
                   COALESCE(SUM(CASE WHEN a.status = 'Excused' THEN 1 ELSE 0 END), 0) AS excused
            FROM students s
            LEFT JOIN attendance a ON a.student_id = s.id
                AND (? IS NULL OR a.attendance_date >= ?)
                AND (? IS NULL OR a.attendance_date <= ?)
            WHERE s.active = 1
            GROUP BY s.id
            ORDER BY s.roll_no
        """
        out = []
        for r in self.conn.execute(sql, [start, start, end, end]).fetchall():
            total = r["total"]
            attended = r["present"] + r["late"]
            pct = round(attended * 100.0 / total, 1) if total else 0.0
            out.append({
                "student_id": r["student_id"], "roll_no": r["roll_no"], "name": r["name"],
                "class_name": r["class_name"], "total": total,
                "present": r["present"], "absent": r["absent"],
                "late": r["late"], "excused": r["excused"],
                "percentage": pct,
            })
        return out

    def dates_recorded(self) -> list[str]:
        return [r["attendance_date"] for r in self.conn.execute(
            "SELECT DISTINCT attendance_date FROM attendance ORDER BY attendance_date DESC").fetchall()]

    def export_csv(self, path: str, start: Optional[str] = None, end: Optional[str] = None) -> int:
        """Export attendance rows to CSV; returns number of rows written."""
        sql = """
            SELECT a.attendance_date, s.roll_no, s.name, s.class_name, a.status, a.note
            FROM attendance a JOIN students s ON s.id = a.student_id
        """
        params: list = []
        clauses = []
        if start:
            clauses.append("a.attendance_date >= ?")
            params.append(self._validate_date(start))
        if end:
            clauses.append("a.attendance_date <= ?")
            params.append(self._validate_date(end))
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY a.attendance_date, s.roll_no"
        rows = self.conn.execute(sql, params).fetchall()
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["Date", "Roll No", "Name", "Class", "Status", "Note"])
            for r in rows:
                writer.writerow([r["attendance_date"], r["roll_no"], r["name"],
                                 r["class_name"], r["status"], r["note"]])
        return len(rows)
