import os
import sys

# Every test runs on Qt's offscreen platform, so no window opens on the desktop
# and steals focus. Set QT_QPA_PLATFORM yourself to watch a run on screen.
# This runs before any test module creates the QApplication.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Qt's offscreen platform ships no fonts on Windows; without these, text in
# screenshots renders as empty boxes.
if sys.platform == "win32":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    )
