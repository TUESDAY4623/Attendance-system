# Attendance System

A desktop attendance tracker built with **Python + Tkinter + SQLite**.  
Records students, marks daily attendance, produces per-student reports, exports CSV, and ships as a standalone Windows executable.

## Features

- **Sign-in** — PBKDF2-SHA256 hashed passwords; a default admin account is seeded on first run (`admin` / `admin123`).
- **Take Attendance** — pick a date (YYYY-MM-DD), mark each student `Present`, `Absent`, `Late` or `Excused` (double-click a row to cycle the status), "All Present"/"All Absent" shortcuts, then save.
- **Students** — add, update, deactivate (soft delete) or delete students; roll numbers are unique.
- **Reports** — per-student counts for each status plus an attendance percentage (Present + Late count as attended) for an optional date range; students under 75% are highlighted.
- **Export CSV** — exports the attendance log (optionally date-filtered) to a `.csv` file.
- **Persistence** — everything is stored in `data/attendance.db` (SQLite), so data survives restarts.

## Run from source

```bash
python main.py
```

Only the Python standard library is needed (tkinter + sqlite3).

## Build the Windows executable

```bash
pip install pyinstaller
python build_exe.py
```

The standalone executable is written to `dist/AttendanceSystem.exe`.  
It has no external runtime dependencies — double-click to start. The SQLite database is created in a `data/` folder **next to the exe** on first launch.

## Tests

```bash
python -m pytest tests/ -v
```

## Project layout

```
attendance/
  __init__.py      package metadata
  database.py      SQLite layer (auth, students, attendance, summary, CSV export)
  app.py           Tkinter GUI (login + main window with 3 tabs)
main.py            application entry point
build_exe.py       PyInstaller build script
tests/
  test_database.py unit tests for the data layer
```
