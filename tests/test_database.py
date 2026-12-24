"""Tests for attendance.database — AttendanceDB."""
from __future__ import annotations

import csv
import os
import sqlite3
import tempfile
import unittest

from attendance.database import (
    AttendanceDB,
    AttendanceRecord,
    Student,
    VALID_STATUSES,
    hash_password,
)


class DBTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        self.db = AttendanceDB(self.db_path)
        self.s1 = self.db.add_student("R001", "Alice", "CS-1", "alice@example.com")
        self.s2 = self.db.add_student("R002", "Bob", "CS-1")
        self.s3 = self.db.add_student("R003", "Cara", "CS-2")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()


class TestAuth(DBTestCase):
    def test_seeded_admin_exists(self):
        self.assertTrue(self.db.verify_user("admin", "admin123"))

    def test_wrong_password_rejected(self):
        self.assertFalse(self.db.verify_user("admin", "wrong"))

    def test_unknown_user_rejected(self):
        self.assertFalse(self.db.verify_user("nobody", "admin123"))

    def test_create_user_and_login(self):
        self.db.create_user("teacher", "pw12345", role="editor")
        self.assertTrue(self.db.verify_user("teacher", "pw12345"))
        self.assertFalse(self.db.verify_user("teacher", "bad"))

    def test_duplicate_username_fails(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.create_user("admin", "x")

    def test_change_password(self):
        self.assertTrue(self.db.change_password("admin", "newpass"))
        self.assertTrue(self.db.verify_user("admin", "newpass"))
        self.assertFalse(self.db.verify_user("admin", "admin123"))

    def test_change_password_missing_user(self):
        self.assertFalse(self.db.change_password("ghost", "newpass"))

    def test_hash_password_salted(self):
        h1, salt1 = hash_password("pw")
        h2, salt2 = hash_password("pw")
        self.assertNotEqual(salt1, salt2)
        self.assertNotEqual(h1, h2)
        h3, _ = hash_password("pw", salt1)
        self.assertEqual(h1, h3)


class TestStudents(DBTestCase):
    def test_add_and_list(self):
        students = self.db.list_students()
        self.assertEqual([s.roll_no for s in students], ["R001", "R002", "R003"])
        self.assertEqual(students[0].name, "Alice")
        self.assertEqual(students[0].class_name, "CS-1")
        self.assertEqual(students[0].email, "alice@example.com")

    def test_add_student_blank_roll_rejected(self):
        with self.assertRaises(ValueError):
            self.db.add_student("   ", "No Roll")

    def test_add_student_blank_name_rejected(self):
        with self.assertRaises(ValueError):
            self.db.add_student("R999", "   ")

    def test_duplicate_roll_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.add_student("R001", "Duplicate")

    def test_strips_whitespace(self):
        sid = self.db.add_student("  R010  ", "  Dan  ", "  CS-3  ", "  dan@x.com  ")
        st = self.db.get_student(sid)
        self.assertEqual((st.roll_no, st.name, st.class_name, st.email),
                         ("R010", "Dan", "CS-3", "dan@x.com"))

    def test_get_student_missing(self):
        self.assertIsNone(self.db.get_student(9999))

    def test_student_by_roll(self):
        st = self.db.student_by_roll("R002")
        self.assertEqual(st.name, "Bob")
        self.assertIsNone(self.db.student_by_roll("NOPE"))

    def test_update_student(self):
        self.assertTrue(self.db.update_student(self.s1, "R001", "Alice B", "CS-9", "a@b.c"))
        st = self.db.get_student(self.s1)
        self.assertEqual(st.name, "Alice B")
        self.assertEqual(st.class_name, "CS-9")
        self.assertEqual(st.email, "a@b.c")

    def test_update_student_missing(self):
        self.assertFalse(self.db.update_student(9999, "R", "N", "C"))

    def test_deactivate_hides_from_active_list(self):
        self.assertTrue(self.db.set_student_active(self.s2, False))
        active = self.db.list_students(active_only=True)
        self.assertEqual([s.roll_no for s in active], ["R001", "R003"])
        all_students = self.db.list_students(active_only=False)
        self.assertEqual(len(all_students), 3)

    def test_reactivate_student(self):
        self.db.set_student_active(self.s2, False)
        self.db.set_student_active(self.s2, True)
        self.assertEqual(len(self.db.list_students()), 3)

    def test_delete_student(self):
        self.assertTrue(self.db.delete_student(self.s3))
        self.assertIsNone(self.db.get_student(self.s3))
        self.assertEqual(len(self.db.list_students()), 2)

    def test_delete_missing_student(self):
        self.assertFalse(self.db.delete_student(9999))

    def test_delete_student_cascades_attendance(self):
        self.db.mark_attendance(self.s3, "2026-01-05", "Present")
        self.assertEqual(len(self.db.attendance_for_date("2026-01-05")), 1)
        self.db.delete_student(self.s3)
        self.assertEqual(self.db.attendance_for_date("2026-01-05"), [])


class TestAttendance(DBTestCase):
    def test_mark_and_fetch_date(self):
        self.db.mark_attendance(self.s1, "2026-01-05", "Present")
        self.db.mark_attendance(self.s2, "2026-01-05", "Absent", "sick")
        recs = self.db.attendance_for_date("2026-01-05")
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0].roll_no, "R001")
        self.assertEqual(recs[0].status, "Present")
        self.assertEqual(recs[1].note, "sick")
        self.assertIsInstance(recs[0], AttendanceRecord)

    def test_mark_upserts_same_day(self):
        self.db.mark_attendance(self.s1, "2026-01-05", "Absent")
        self.db.mark_attendance(self.s1, "2026-01-05", "Present")
        recs = self.db.attendance_for_date("2026-01-05")
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0].status, "Present")

    def test_invalid_status_rejected(self):
        with self.assertRaises(ValueError):
            self.db.mark_attendance(self.s1, "2026-01-05", "Sleeping")
        self.assertEqual(VALID_STATUSES, ("Present", "Absent", "Late", "Excused"))

    def test_invalid_date_rejected(self):
        with self.assertRaises(ValueError):
            self.db.mark_attendance(self.s1, "05-01-2026", "Present")

    def test_mark_bulk(self):
        n = self.db.mark_bulk("2026-01-06", {
            self.s1: "Present", self.s2: "Late", self.s3: "Excused",
        })
        self.assertEqual(n, 3)
        self.assertEqual(len(self.db.attendance_for_date("2026-01-06")), 3)

    def test_attendance_for_missing_date(self):
        self.assertEqual(self.db.attendance_for_date("2030-12-31"), [])

    def test_attendance_for_student_with_range(self):
        self.db.mark_attendance(self.s1, "2026-01-01", "Present")
        self.db.mark_attendance(self.s1, "2026-01-10", "Absent")
        self.db.mark_attendance(self.s1, "2026-01-20", "Present")
        self.db.mark_attendance(self.s2, "2026-01-10", "Present")
        recs = self.db.attendance_for_student(self.s1, "2026-01-05", "2026-01-15")
        self.assertEqual([r.attendance_date for r in recs], ["2026-01-10"])
        all_s1 = self.db.attendance_for_student(self.s1)
        self.assertEqual(len(all_s1), 3)

    def test_attendance_for_student_bad_range_date(self):
        with self.assertRaises(ValueError):
            self.db.attendance_for_student(self.s1, start="nope")

    def test_summary_empty(self):
        rows = self.db.attendance_summary()
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["total"] == 0 and r["percentage"] == 0.0 for r in rows))

    def test_summary_counts_and_percentage(self):
        self.db.mark_bulk("2026-01-01", {self.s1: "Present", self.s2: "Absent"})
        self.db.mark_bulk("2026-01-02", {self.s1: "Late", self.s2: "Present"})
        self.db.mark_bulk("2026-01-03", {self.s1: "Excused", self.s2: "Present"})
        rows = {r["student_id"]: r for r in self.db.attendance_summary()}
        r1 = rows[self.s1]
        self.assertEqual((r1["total"], r1["present"], r1["late"], r1["excused"]), (3, 1, 1, 1))
        self.assertEqual(r1["percentage"], 66.7)  # Present + Late = 2/3
        r2 = rows[self.s2]
        self.assertEqual((r2["total"], r2["present"], r2["absent"]), (3, 2, 1))
        self.assertEqual(r2["percentage"], 66.7)
        r3 = rows[self.s3]
        self.assertEqual((r3["total"], r3["percentage"]), (0, 0.0))

    def test_summary_date_range(self):
        self.db.mark_bulk("2026-01-01", {self.s1: "Absent"})
        self.db.mark_bulk("2026-02-01", {self.s1: "Present"})
        rows = {r["student_id"]: r for r in self.db.attendance_summary(start="2026-01-15")}
        self.assertEqual(rows[self.s1]["total"], 1)
        self.assertEqual(rows[self.s1]["present"], 1)
        self.assertEqual(rows[self.s1]["percentage"], 100.0)

    def test_summary_excludes_inactive(self):
        self.db.set_student_active(self.s3, False)
        ids = [r["student_id"] for r in self.db.attendance_summary()]
        self.assertNotIn(self.s3, ids)
        self.assertIn(self.s1, ids)

    def test_summary_bad_date_rejected(self):
        with self.assertRaises(ValueError):
            self.db.attendance_summary(start="bad")

    def test_dates_recorded(self):
        self.db.mark_attendance(self.s1, "2026-01-01", "Present")
        self.db.mark_attendance(self.s2, "2026-01-01", "Present")
        self.db.mark_attendance(self.s1, "2026-01-05", "Present")
        self.assertEqual(self.db.dates_recorded(), ["2026-01-05", "2026-01-01"])


class TestExport(DBTestCase):
    def test_export_csv(self):
        self.db.mark_bulk("2026-01-01", {self.s1: "Present", self.s2: "Absent"})
        out = os.path.join(self.tmp.name, "export.csv")
        n = self.db.export_csv(out)
        self.assertEqual(n, 2)
        with open(out, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0], ["Date", "Roll No", "Name", "Class", "Status", "Note"])
        self.assertEqual(rows[1][:3], ["2026-01-01", "R001", "Alice"])
        self.assertEqual(rows[2][4], "Absent")

    def test_export_csv_with_range(self):
        self.db.mark_bulk("2026-01-01", {self.s1: "Present"})
        self.db.mark_bulk("2026-03-01", {self.s1: "Absent"})
        out = os.path.join(self.tmp.name, "export2.csv")
        n = self.db.export_csv(out, start="2026-02-01", end="2026-04-01")
        self.assertEqual(n, 1)
        with open(out, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[1][4], "Absent")

    def test_export_csv_empty(self):
        out = os.path.join(self.tmp.name, "empty.csv")
        self.assertEqual(self.db.export_csv(out), 0)
        with open(out, newline="", encoding="utf-8") as fh:
            self.assertEqual(len(list(csv.reader(fh))), 1)


class TestPersistenceAndDefaults(unittest.TestCase):
    def test_data_survives_reopen(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            path = os.path.join(tmp.name, "persist.db")
            db = AttendanceDB(path)
            sid = db.add_student("P001", "Persistent")
            db.mark_attendance(sid, "2026-02-02", "Present")
            db.close()
            db2 = AttendanceDB(path)
            self.assertEqual(db2.get_student(sid).name, "Persistent")
            self.assertEqual(len(db2.attendance_for_date("2026-02-02")), 1)
            db2.close()
        finally:
            tmp.cleanup()

    def test_in_memory_db(self):
        db = AttendanceDB(":memory:")
        sid = db.add_student("M001", "Mem")
        self.assertEqual(db.get_student(sid).roll_no, "M001")
        db.close()

    def test_default_db_path_creates_data_dir(self):
        from attendance.database import default_db_path
        path = default_db_path()
        self.assertTrue(path.endswith("attendance.db"))
        self.assertTrue(os.path.isdir(os.path.dirname(path)))

    def test_enums_exist(self):
        st = Student(1, "R", "N", "C")
        self.assertEqual((st.roll_no, st.name, st.active), ("R", "N", True))


if __name__ == "__main__":
    unittest.main()
