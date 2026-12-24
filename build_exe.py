#!/usr/bin/env python3
"""Build a standalone Windows .exe for the Attendance System with PyInstaller."""
from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "AttendanceSystem"


def main() -> int:
    if sys.platform != "win32":
        print("This build script targets Windows (PyInstaller onefile .exe).")
    entry = os.path.join(ROOT, "main.py")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile", "--windowed", "--noconfirm", "--clean",
        "--name", NAME,
        "--distpath", os.path.join(ROOT, "dist"),
        "--workpath", os.path.join(ROOT, "build"),
        "--specpath", os.path.join(ROOT, "build"),
        "--paths", ROOT,
        entry,
    ]
    print("Running:", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=ROOT)
    if proc.returncode != 0:
        print("Build FAILED")
        return proc.returncode
    exe = os.path.join(ROOT, "dist", NAME + ".exe")
    if os.path.exists(exe):
        print("SUCCESS:", exe, f"({os.path.getsize(exe) / (1024 * 1024):.1f} MB)")
    else:
        print("Build finished but exe not found at", exe)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
