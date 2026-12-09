# PyInstaller spec for the packaged build (ADR 0006). Run it through
# `just package` (packaging/build.py), which also smoke-tests and archives it.
#
# It builds two folders from one analysis of the app:
#   dist/MetaEditorSafetensors  the packaged build that ships (a .app on macOS)
#   dist/smoke                  packaging/smoke.py, with the same libraries and
#                               data files, run in CI and never shipped
import sys
from importlib.metadata import version
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

ROOT = Path(SPECPATH).parent  # noqa: F821 (SPECPATH is set by PyInstaller)
NAME = "MetaEditorSafetensors"
DISPLAY_NAME = "MetaEditor Safetensors"
VERSION = version("metaeditor_safetensors")

# Files the app reads from beside its package, and the package metadata its
# About dialog reads the version from.
DATAS = [
    (str(ROOT / "metaeditor_safetensors" / "models.yaml"), "metaeditor_safetensors"),
    (str(ROOT / "metaeditor_safetensors" / "themes"), "metaeditor_safetensors/themes"),
    *copy_metadata("metaeditor_safetensors"),
]

# Linux libraries arrive with their debug symbols (libpython alone is 31 MiB);
# stripping them elsewhere would break macOS signatures and is not done on
# Windows.
STRIP = sys.platform.startswith("linux")

EXCLUDES = [
    "tkinter",
    "unittest",
    "pydoc",
    # The app makes no network connections; PySide6's package lists QtNetwork
    # among its modules, so the analysis finds it unless told otherwise.
    "PySide6.QtNetwork",
    # Present because the dev tools are installed beside the app. pydantic
    # imports rich only for a debug printer, and ships a mypy plugin.
    "rich",
    "mypy",
    "pydantic.mypy",
    "pydantic.v1.mypy",
]

# Qt parts the app never uses, as paths under PySide6/ (Windows) or
# PySide6/Qt/ (macOS, Linux). A folder drops everything in it.
TRIM_QT = [
    "opengl32sw.dll",  # software OpenGL fallback; the app draws only widgets
    "plugins/platforms/qdirect2d.dll",  # an alternative to the default qwindows
    "plugins/tls",  # the app makes no network connections
    "plugins/networkinformation",
    "plugins/generic",  # TUIO touch over the network, and evdev for kiosks
    "lib/QtNetwork.framework",  # macOS; linked only by the plugins above
    "translations",  # Qt's own interface translations; the app is English only
]
# Files dropped wherever the build places them: Qt's network library, linked
# only by the plugins above, and Qt's own OpenSSL, for its TLS plugin. Python's
# libcrypto-3.dll and libssl-3.dll stay for hashlib and ssl.
TRIM_FILES = [
    "Qt6Network.dll",
    "libQt6Network.so.6",
    "libcrypto-3-x64.dll",
    "libssl-3-x64.dll",
]


def is_trimmed(dest):
    dest = dest.replace("\\", "/")
    if dest.rsplit("/", 1)[-1] in TRIM_FILES:
        return True
    for base in ("PySide6/", "PySide6/Qt/"):
        if dest.startswith(base):
            rel = dest[len(base) :]
            if any(rel == part or rel.startswith(part + "/") for part in TRIM_QT):
                return True
    return False


def trim(toc):
    kept = [entry for entry in toc if not is_trimmed(entry[0])]
    print(f"trim: dropped {len(toc) - len(kept)} of {len(toc)} files")
    return kept


def analyse(script):
    return Analysis(  # noqa: F821
        [str(script)],
        pathex=[str(ROOT)],
        datas=DATAS,
        excludes=EXCLUDES,
        noarchive=False,
    )


app = analyse(ROOT / "main.py")
smoke = analyse(ROOT / "packaging" / "smoke.py")

# The smoke stands in for the shipped app only if it runs nothing the app
# lacks: its own modules (the UI driver under tests/) and QtTest aside, every
# module and library it loads must be one the app bundles too.
app_modules = {entry[0] for entry in app.pure}
smoke_only = {
    name
    for name in (entry[0] for entry in smoke.pure)
    if name not in app_modules and name.split(".")[0] not in ("tests", "smoke")
}
# QtTest's files: its libraries, and on macOS its framework's symlinks, which
# PyInstaller lists with the data files.
app_files = {entry[0] for entry in app.binaries + app.datas}
smoke_extra = [
    entry for entry in smoke.binaries + smoke.datas if entry[0] not in app_files
]
not_test = [entry[0] for entry in smoke_extra if "Test" not in entry[0]]
if smoke_only or not_test:
    raise SystemExit(
        f"the smoke loads what the app does not bundle: {sorted(smoke_only) + not_test}"
    )

binaries = trim(app.binaries)
datas = trim(app.datas)

app_exe = EXE(  # noqa: F821
    PYZ(app.pure),  # noqa: F821
    app.scripts,
    exclude_binaries=True,
    name=NAME,
    console=False,
    upx=False,
    strip=STRIP,
    icon=str(ROOT / "assets" / "icon.ico") if sys.platform == "win32" else None,
)
app_dir = COLLECT(app_exe, binaries, datas, name=NAME, upx=False, strip=STRIP)  # noqa: F821

if sys.platform == "darwin":
    BUNDLE(  # noqa: F821
        app_dir,
        name=f"{NAME}.app",
        bundle_identifier="io.github.kpandak.metaeditor-safetensors",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": DISPLAY_NAME,
            "CFBundleName": DISPLAY_NAME,
            "NSHighResolutionCapable": True,
        },
    )

smoke_exe = EXE(  # noqa: F821
    PYZ(smoke.pure),  # noqa: F821
    smoke.scripts,
    exclude_binaries=True,
    name="smoke",
    console=True,
    upx=False,
    strip=STRIP,
)
COLLECT(  # noqa: F821
    smoke_exe, binaries + smoke_extra, datas, name="smoke", upx=False, strip=STRIP
)
