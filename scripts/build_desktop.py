"""Cross-platform PyInstaller build and release packager for Windows, macOS, and Linux."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
DIST_DIR = ROOT_DIR / "dist"
BUILD_DIR = ROOT_DIR / "build"
RELEASE_DIR = ROOT_DIR / "release"

LINUX_DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Version=1.0
Name=Mihrab
GenericName=Prayer Times & Quran Radio
Comment=Islamic prayer times, Iqama check-in reminders, and live Holy Quran Radio
Exec=mihrab
Icon=mihrab
Terminal=false
Categories=Utility;
StartupWMClass=Mihrab
"""

LINUX_INSTALL_SH = """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${HOME}/.local"
mkdir -p "${PREFIX}/bin" "${PREFIX}/share/applications" "${PREFIX}/share/icons/hicolor/512x512/apps"
install -m 755 "${SCRIPT_DIR}/mihrab" "${PREFIX}/bin/mihrab"
install -m 644 "${SCRIPT_DIR}/mihrab.png" "${PREFIX}/share/icons/hicolor/512x512/apps/mihrab.png"
sed "s|^Exec=.*|Exec=${PREFIX}/bin/mihrab|" "${SCRIPT_DIR}/mihrab.desktop" > "${PREFIX}/share/applications/mihrab.desktop"
chmod 644 "${PREFIX}/share/applications/mihrab.desktop"
if [ -d "${HOME}/Desktop" ]; then
  cp "${PREFIX}/share/applications/mihrab.desktop" "${HOME}/Desktop/Mihrab.desktop"
  chmod 755 "${HOME}/Desktop/Mihrab.desktop"
fi
echo "Installed Mihrab to ${PREFIX}/bin/mihrab"
"""


def run_cmd(cmd: list[str], env: dict[str, str] | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT_DIR), env=env, check=True)


def ensure_icons() -> None:
    required = [ASSETS_DIR / "mihrab.ico", ASSETS_DIR / "mihrab.png", ASSETS_DIR / "mihrab.icns"]
    if not all(p.is_file() for p in required):
        run_cmd([sys.executable, str(ROOT_DIR / "scripts" / "generate_icons.py")])


def build_macos_icns_with_iconutil() -> None:
    iconutil = shutil.which("iconutil")
    png_src = ASSETS_DIR / "mihrab.png"
    if not iconutil or not png_src.is_file():
        return
    try:
        from PIL import Image
    except ImportError:
        return

    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "mihrab.iconset"
        iconset.mkdir()
        img = Image.open(png_src).convert("RGBA")
        specs = [
            ("icon_16x16.png", 16),
            ("icon_16x16@2x.png", 32),
            ("icon_32x32.png", 32),
            ("icon_32x32@2x.png", 64),
            ("icon_128x128.png", 128),
            ("icon_128x128@2x.png", 256),
            ("icon_256x256.png", 256),
            ("icon_256x256@2x.png", 512),
            ("icon_512x512.png", 512),
            ("icon_512x512@2x.png", 1024),
        ]
        for fname, px in specs:
            img.resize((px, px), Image.Resampling.LANCZOS).save(iconset / fname, format="PNG")
        run_cmd([iconutil, "-c", "icns", str(iconset), "-o", str(ASSETS_DIR / "mihrab.icns")])


def build_windows(version: str) -> None:
    pyinstaller_args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "Mihrab",
        "--icon",
        str(ASSETS_DIR / "mihrab.ico"),
        "--add-data",
        f"{ASSETS_DIR / 'adhan.mp3'};assets",
        "--add-data",
        f"{ASSETS_DIR / 'mihrab.png'};assets",
        "--add-data",
        f"{ASSETS_DIR / 'mihrab.ico'};assets",
        "--hidden-import",
        "PIL._tkinter_finder",
        str(ROOT_DIR / "main.py"),
    ]
    run_cmd(pyinstaller_args)

    exe_path = DIST_DIR / "Mihrab.exe"
    if not exe_path.is_file():
        raise FileNotFoundError(f"Expected built executable not found: {exe_path}")

    run_cmd([str(exe_path), "--smoke-test"])

    out_exe = RELEASE_DIR / f"Mihrab-{version}-windows-x64.exe"
    shutil.copy2(exe_path, out_exe)

    out_zip = RELEASE_DIR / f"Mihrab-{version}-windows-x64.zip"
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(exe_path, arcname="Mihrab.exe")
        zf.write(ROOT_DIR / "README.md", arcname="README.md")

    iscc = shutil.which("iscc") or shutil.which("ISCC.exe")
    if not iscc:
        candidate = Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")
        if candidate.is_file():
            iscc = str(candidate)
    iss_path = ROOT_DIR / "scripts" / "mihrab_installer.iss"
    if iscc and iss_path.is_file():
        app_ver = version.lstrip("v")
        run_cmd([iscc, f"/DAppVersion={app_ver}", f"/DReleaseTag={version}", str(iss_path)])
        out_setup = RELEASE_DIR / f"Mihrab-{version}-windows-x64-setup.exe"
        print(f"Windows installer ready: {out_setup}", flush=True)

    print(f"Windows artifacts ready: {out_exe}, {out_zip}", flush=True)


def build_macos(version: str) -> None:
    helper_src = ROOT_DIR / "scripts" / "macos_audio_helper.swift"
    helper_bin = ASSETS_DIR / "mihrab-audio"
    run_cmd(
        [
            "swiftc",
            "-swift-version",
            "5",
            "-O",
            "-framework",
            "AVFoundation",
            "-framework",
            "Foundation",
            str(helper_src),
            "-o",
            str(helper_bin),
        ]
    )
    helper_bin.chmod(helper_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    build_macos_icns_with_iconutil()

    pyinstaller_args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "Mihrab",
        "--osx-bundle-identifier",
        "com.mihrab.app",
        "--icon",
        str(ASSETS_DIR / "mihrab.icns"),
        "--add-data",
        f"{ASSETS_DIR / 'adhan.mp3'}:assets",
        "--add-data",
        f"{ASSETS_DIR / 'mihrab.png'}:assets",
        "--add-binary",
        f"{helper_bin}:assets",
        "--hidden-import",
        "PIL._tkinter_finder",
        str(ROOT_DIR / "main.py"),
    ]
    run_cmd(pyinstaller_args)

    app_bundle = DIST_DIR / "Mihrab.app"
    app_exec = app_bundle / "Contents" / "MacOS" / "Mihrab"
    if not app_exec.is_file():
        raise FileNotFoundError(f"Expected macOS bundle executable not found: {app_exec}")

    run_cmd([str(app_exec), "--smoke-test"])

    machine = platform.machine().lower()
    arch = "arm64" if machine in ("arm64", "aarch64") else "x86_64"

    out_zip = RELEASE_DIR / f"Mihrab-{version}-macos-{arch}.zip"
    if shutil.which("ditto"):
        run_cmd(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app_bundle), str(out_zip)])
    else:
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in app_bundle.rglob("*"):
                zf.write(item, arcname=item.relative_to(DIST_DIR))

    out_dmg = RELEASE_DIR / f"Mihrab-{version}-macos-{arch}.dmg"
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "dmg_stage"
        stage.mkdir()
        shutil.copytree(app_bundle, stage / "Mihrab.app", symlinks=True)
        os.symlink("/Applications", stage / "Applications")
        dmg_cmd = [
            "hdiutil",
            "create",
            "-volname",
            "Mihrab",
            "-srcfolder",
            str(stage),
            "-ov",
            "-format",
            "UDZO",
            str(out_dmg),
        ]
        for attempt in range(1, 4):
            try:
                run_cmd(dmg_cmd)
                break
            except subprocess.CalledProcessError:
                if attempt == 3:
                    raise
                time.sleep(2.0)

    print(f"macOS artifacts ready: {out_dmg}, {out_zip}", flush=True)


def build_linux(version: str) -> None:
    pyinstaller_args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        "mihrab",
        "--add-data",
        f"{ASSETS_DIR / 'adhan.mp3'}:assets",
        "--add-data",
        f"{ASSETS_DIR / 'mihrab.png'}:assets",
        "--hidden-import",
        "PIL._tkinter_finder",
        str(ROOT_DIR / "main.py"),
    ]
    run_cmd(pyinstaller_args)

    bin_path = DIST_DIR / "mihrab"
    if not bin_path.is_file():
        raise FileNotFoundError(f"Expected Linux binary not found: {bin_path}")
    bin_path.chmod(bin_path.stat().st_mode | 0o755)

    run_cmd([str(bin_path), "--smoke-test"])

    machine = platform.machine().lower()
    arch = "x86_64" if machine in ("x86_64", "amd64") else machine

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        bundle_dir = tmp_path / f"Mihrab-{version}-linux-{arch}"
        bundle_dir.mkdir()
        shutil.copy2(bin_path, bundle_dir / "mihrab")
        (bundle_dir / "mihrab").chmod(0o755)
        shutil.copy2(ASSETS_DIR / "mihrab.png", bundle_dir / "mihrab.png")
        shutil.copy2(ROOT_DIR / "README.md", bundle_dir / "README.md")
        (bundle_dir / "mihrab.desktop").write_text(LINUX_DESKTOP_ENTRY, encoding="utf-8", newline="\n")
        install_sh = bundle_dir / "install.sh"
        install_sh.write_text(LINUX_INSTALL_SH, encoding="utf-8", newline="\n")
        install_sh.chmod(0o755)

        out_tar = RELEASE_DIR / f"Mihrab-{version}-linux-{arch}.tar.gz"
        with tarfile.open(out_tar, "w:gz") as tf:
            tf.add(bundle_dir, arcname=bundle_dir.name)
        print(f"Linux tarball ready: {out_tar}", flush=True)

        appimagetool = os.environ.get("APPIMAGETOOL") or shutil.which("appimagetool")
        if appimagetool:
            appdir = tmp_path / "Mihrab.AppDir"
            usr_bin = appdir / "usr" / "bin"
            usr_bin.mkdir(parents=True)
            shutil.copy2(bin_path, usr_bin / "mihrab")
            (usr_bin / "mihrab").chmod(0o755)
            shutil.copy2(ASSETS_DIR / "mihrab.png", appdir / "mihrab.png")
            shutil.copy2(ASSETS_DIR / "mihrab.png", appdir / ".DirIcon")
            (appdir / "mihrab.desktop").write_text(LINUX_DESKTOP_ENTRY, encoding="utf-8", newline="\n")
            apprun = appdir / "AppRun"
            apprun.write_text(
                '#!/usr/bin/env sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "${HERE}/usr/bin/mihrab" "$@"\n',
                encoding="utf-8",
                newline="\n",
            )
            apprun.chmod(0o755)

            out_appimage = RELEASE_DIR / f"Mihrab-{version}-linux-{arch}.AppImage"
            env = dict(os.environ)
            env["ARCH"] = arch
            env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
            run_cmd([appimagetool, "--no-appstream", str(appdir), str(out_appimage)], env=env)
            print(f"Linux AppImage ready: {out_appimage}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Mihrab desktop release artifacts")
    parser.add_argument("--version", default="v1.0.0", help="Release tag/version label (e.g. v1.0.0)")
    args = parser.parse_args()
    version = args.version if args.version.startswith("v") else f"v{args.version}"

    ensure_icons()
    for d in (DIST_DIR, BUILD_DIR):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)

    if sys.platform == "win32":
        build_windows(version)
    elif sys.platform == "darwin":
        build_macos(version)
    elif sys.platform.startswith("linux"):
        build_linux(version)
    else:
        raise RuntimeError(f"Unsupported desktop platform: {sys.platform}")


if __name__ == "__main__":
    main()
