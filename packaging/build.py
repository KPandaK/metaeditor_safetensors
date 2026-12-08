"""Build the packaged build for this OS (ADR 0006): freeze, smoke-test, archive.

Run with `just package`. Writes the archive to build/release/ and prints its
size, unpacked and archived; in GitHub Actions the sizes also go to the job
summary.
"""

import os
import platform
import shutil
import subprocess
import sys
import tarfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
DIST = BUILD / "dist"
RELEASE = BUILD / "release"
NAME = "MetaEditorSafetensors"
STARTUP_SECONDS = 8

OS = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
ARCH = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(
    platform.machine().lower(), platform.machine().lower()
)


def say(line: str) -> None:
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def offscreen() -> dict:
    return dict(os.environ, QT_QPA_PLATFORM="offscreen")


def check_version() -> None:
    """On a release tag, the installed version must be the tag's."""
    if os.environ.get("GITHUB_REF_TYPE") != "tag":
        return
    tag = os.environ["GITHUB_REF_NAME"].removeprefix("v")
    installed = version("metaeditor_safetensors")
    if installed != tag:
        raise SystemExit(f"installed version {installed} is not the tag's {tag}")


def freeze() -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(DIST),
            "--workpath",
            str(BUILD / "work"),
            str(ROOT / "packaging" / "metaeditor.spec"),
        ],
        check=True,
    )


def shipped() -> Path:
    """The folder (or macOS app) that goes into the archive."""
    return DIST / f"{NAME}.app" if OS == "macos" else DIST / NAME


def executable() -> Path:
    if OS == "macos":
        return shipped() / "Contents" / "MacOS" / NAME
    return shipped() / (f"{NAME}.exe" if OS == "windows" else NAME)


def smoke_test() -> None:
    say("smoke: open, edit and save a model file in the packaged libraries")
    smoke = DIST / "smoke" / ("smoke.exe" if OS == "windows" else "smoke")
    subprocess.run([str(smoke)], env=offscreen(), check=True, timeout=300)


def startup_test() -> None:
    say(f"startup: the shipped app must still be running after {STARTUP_SECONDS} s")
    process = subprocess.Popen([str(executable())], env=offscreen())
    try:
        code = process.wait(timeout=STARTUP_SECONDS)
    except subprocess.TimeoutExpired:
        return
    finally:
        process.kill()
        process.wait()
    raise SystemExit(f"the shipped app exited during startup with code {code}")


def archive() -> Path:
    RELEASE.mkdir(parents=True, exist_ok=True)
    base = RELEASE / f"{NAME}-{version('metaeditor_safetensors')}-{OS}-{ARCH}"
    if OS == "windows":
        return Path(shutil.make_archive(str(base), "zip", DIST, shipped().name))
    if OS == "macos":
        # ditto keeps the app's symlinks and its ad-hoc code signature.
        target = base.with_name(base.name + ".zip")
        subprocess.run(
            ["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent"]
            + [str(shipped()), str(target)],
            check=True,
        )
        return target
    target = base.with_name(base.name + ".tar.gz")
    with tarfile.open(target, "w:gz") as tar:
        tar.add(shipped(), arcname=shipped().name)
    return target


def unpacked_bytes(folder: Path) -> int:
    return sum(
        path.stat().st_size
        for path in folder.rglob("*")
        if path.is_file() and not path.is_symlink()
    )


def megabytes(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB ({size / 2**20:.1f} MiB)"


def report(target: Path) -> None:
    lines = [
        f"### Packaged build: {OS}-{ARCH}",
        f"- archive: `{target.name}`",
        f"- unpacked: {megabytes(unpacked_bytes(shipped()))}",
        f"- archived: {megabytes(target.stat().st_size)}",
    ]
    say("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def main() -> None:
    check_version()
    freeze()
    smoke_test()
    startup_test()
    report(archive())


if __name__ == "__main__":
    main()
