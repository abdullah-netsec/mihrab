"""Cross-platform OS helpers for Windows, macOS, and Linux."""

from __future__ import annotations

import ctypes
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

APP_NAME = "Mihrab"
APP_ID = "com.mihrab.app"
APP_VERSION = "1.0.2"

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")
IS_FROZEN = bool(getattr(sys, "frozen", False))

WIN_STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
WIN_STARTUP_APP_NAME = "Mihrab"
WIN_LEGACY_STARTUP_NAME = "WindowsPrayerWidget"
WIN_MUTEX_NAME = "Global\\WindowsPrayerWidgetMutex_v1"


def get_resource_dir() -> Path:
    """Return directory holding bundled static assets (e.g. assets/adhan.mp3)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if IS_FROZEN and meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent


def get_resource_path(*parts: str) -> Path:
    """Resolve a path inside the application resource directory."""
    return get_resource_dir().joinpath(*parts)


def get_data_dir() -> Path:
    """Return writable per-user config/cache/state directory when frozen, else source dir."""
    if not IS_FROZEN:
        return Path(__file__).resolve().parent

    if IS_WINDOWS:
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        data_dir = base / APP_NAME
    elif IS_MACOS:
        data_dir = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
        data_dir = base / "mihrab"

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def subprocess_creationflags() -> int:
    """Return CREATE_NO_WINDOW on Windows and 0 on POSIX."""
    if not IS_WINDOWS:
        return 0
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))


def subprocess_extra_kwargs() -> dict[str, int]:
    """Return extra subprocess kwargs safe for the current OS."""
    if IS_WINDOWS:
        return {"creationflags": subprocess_creationflags()}
    return {}


def acquire_single_instance_lock() -> Optional[object]:
    """Prevent multiple simultaneous instances across Windows, macOS, and Linux."""
    if IS_WINDOWS:
        kernel32 = ctypes.windll.kernel32
        mutex = kernel32.CreateMutexW(None, False, WIN_MUTEX_NAME)
        last_err = kernel32.GetLastError()
        if last_err == 183:  # ERROR_ALREADY_EXISTS
            return None
        return mutex

    import fcntl

    lock_path = get_data_dir() / "mihrab.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    fh.seek(0)
    fh.truncate()
    fh.write(f"{os.getpid()}\n")
    fh.flush()
    return fh


def show_already_running_notice() -> None:
    """Notify the user when an instance of Mihrab is already running."""
    msg = "Mihrab Prayer Widget is already running."
    if IS_WINDOWS:
        ctypes.windll.user32.MessageBoxW(0, msg, APP_NAME, 0x40)
        return

    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(APP_NAME, msg, parent=root)
        root.destroy()
    except Exception:
        sys.stderr.write(f"{msg}\n")


def startup_label() -> str:
    """Return the OS-appropriate label for the login autostart checkbox."""
    if IS_WINDOWS:
        return "Start with Windows"
    if IS_MACOS:
        return "Start at Login"
    return "Start on Login"


def _macos_launch_agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{APP_ID}.plist"


def _linux_autostart_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "autostart" / "mihrab.desktop"


def is_autostart_enabled() -> bool:
    """Check whether login autostart is enabled for the current OS."""
    if IS_WINDOWS:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
                for val_name in (WIN_STARTUP_APP_NAME, WIN_LEGACY_STARTUP_NAME):
                    try:
                        winreg.QueryValueEx(key, val_name)
                        return True
                    except FileNotFoundError:
                        continue
        except OSError:
            return False
        return False

    if IS_MACOS:
        return _macos_launch_agent_path().exists()

    return _linux_autostart_path().exists()


def set_autostart(enabled: bool, script_path: Optional[Path] = None) -> None:
    """Enable or disable login autostart for Windows, macOS, or Linux."""
    resolved_script = (script_path or get_resource_path("main.py")).resolve()

    if IS_WINDOWS:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_STARTUP_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    if IS_FROZEN:
                        cmd = f'"{Path(sys.executable).resolve()}"'
                    else:
                        pythonw = Path(sys.executable).with_name("pythonw.exe")
                        exe = str(pythonw if pythonw.exists() else sys.executable)
                        cmd = f'"{exe}" "{resolved_script}"'
                    winreg.SetValueEx(key, WIN_STARTUP_APP_NAME, 0, winreg.REG_SZ, cmd)
                else:
                    for val_name in (WIN_STARTUP_APP_NAME, WIN_LEGACY_STARTUP_NAME):
                        try:
                            winreg.DeleteValue(key, val_name)
                        except FileNotFoundError:
                            pass
                    return

                # Clean up legacy key when enabling new key
                try:
                    winreg.DeleteValue(key, WIN_LEGACY_STARTUP_NAME)
                except FileNotFoundError:
                    pass
        except OSError:
            pass
        return

    if IS_MACOS:
        plist_path = _macos_launch_agent_path()
        if not enabled:
            try:
                plist_path.unlink(missing_ok=True)
            except OSError:
                pass
            return

        if IS_FROZEN:
            args = [str(Path(sys.executable).resolve())]
        else:
            args = [str(Path(sys.executable).resolve()), str(resolved_script)]

        payload = {
            "Label": APP_ID,
            "ProgramArguments": args,
            "RunAtLoad": True,
            "KeepAlive": False,
        }
        try:
            plist_path.parent.mkdir(parents=True, exist_ok=True)
            with open(plist_path, "wb") as fh:
                plistlib.dump(payload, fh)
        except OSError:
            pass
        return

    desktop_path = _linux_autostart_path()
    if not enabled:
        try:
            desktop_path.unlink(missing_ok=True)
        except OSError:
            pass
        return

    appimage = os.environ.get("APPIMAGE")
    if appimage:
        exec_cmd = f'"{Path(appimage).resolve()}"'
    elif IS_FROZEN:
        exec_cmd = f'"{Path(sys.executable).resolve()}"'
    else:
        exec_cmd = f'"{Path(sys.executable).resolve()}" "{resolved_script}"'

    icon_path = get_resource_path("assets", "mihrab.png")
    icon_line = f"Icon={icon_path}\n" if icon_path.exists() else ""
    desktop_content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        f"Name={APP_NAME}\n"
        "Comment=Prayer Times, Iqama Reminders & Live Quran Radio\n"
        f"Exec={exec_cmd}\n"
        f"{icon_line}"
        "Terminal=false\n"
        "Categories=Utility;\n"
        "X-GNOME-Autostart-enabled=true\n"
    )
    try:
        desktop_path.parent.mkdir(parents=True, exist_ok=True)
        desktop_path.write_text(desktop_content, encoding="utf-8")
    except OSError:
        pass


def create_desktop_shortcut(
    script_path: Optional[Path] = None,
    target_exe: Optional[Path] = None,
) -> tuple[bool, str]:
    """Create a Desktop icon (and Start Menu / app menu launcher) for Mihrab."""
    resolved_script = (script_path or get_resource_path("main.py")).resolve()

    if IS_WINDOWS:
        if target_exe is not None:
            exe_path = Path(target_exe).resolve()
            args = ""
            work_dir = exe_path.parent
        elif IS_FROZEN:
            exe_path = Path(sys.executable).resolve()
            args = ""
            work_dir = exe_path.parent
        else:
            pythonw = Path(sys.executable).with_name("pythonw.exe")
            exe_path = (pythonw if pythonw.exists() else Path(sys.executable)).resolve()
            args = f'"{resolved_script}"'
            work_dir = resolved_script.parent

        ico_candidate = work_dir / "mihrab.ico"
        if not ico_candidate.is_file():
            ico_candidate = get_resource_path("assets", "mihrab.ico")
        if ico_candidate.is_file() and (target_exe is None and not IS_FROZEN):
            icon_loc = f"{ico_candidate},0"
        elif ico_candidate.is_file() and (work_dir / "mihrab.ico").is_file():
            icon_loc = f"{work_dir / 'mihrab.ico'},0"
        else:
            icon_loc = f"{exe_path},0"

        def _ps_q(val: str) -> str:
            return val.replace("'", "''")

        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "$ws = New-Object -ComObject WScript.Shell; "
            "$desktop = [Environment]::GetFolderPath('Desktop'); "
            "$programs = [Environment]::GetFolderPath('Programs'); "
            "$targets = @((Join-Path $desktop 'Mihrab.lnk'), (Join-Path $programs 'Mihrab.lnk')); "
            "foreach ($lnkPath in $targets) { "
            "  $sc = $ws.CreateShortcut($lnkPath); "
            f"  $sc.TargetPath = '{_ps_q(str(exe_path))}'; "
            f"  $sc.Arguments = '{_ps_q(args)}'; "
            f"  $sc.WorkingDirectory = '{_ps_q(str(work_dir))}'; "
            f"  $sc.IconLocation = '{_ps_q(icon_loc)}'; "
            "  $sc.Description = 'Mihrab - Prayer Times & Holy Quran Radio'; "
            "  $sc.Save() "
            "}; "
            "Write-Output (Join-Path $desktop 'Mihrab.lnk')"
        )
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
                **subprocess_extra_kwargs(),
            )
            if res.returncode == 0:
                created = res.stdout.strip() or "Desktop\\Mihrab.lnk"
                return True, f"Created Desktop & Start Menu shortcuts ({created})"
            err = (res.stderr or res.stdout).strip() or "PowerShell shortcut creation failed"
            return False, err
        except Exception as exc:
            return False, str(exc)

    if IS_MACOS:
        return True, "Drag Mihrab.app to Applications from the DMG."

    appimage = os.environ.get("APPIMAGE")
    if appimage:
        exec_cmd = f'"{Path(appimage).resolve()}"'
    elif IS_FROZEN:
        exec_cmd = f'"{Path(sys.executable).resolve()}"'
    else:
        exec_cmd = f'"{Path(sys.executable).resolve()}" "{resolved_script}"'

    icon_dest = Path.home() / ".local" / "share" / "icons" / "hicolor" / "512x512" / "apps" / "mihrab.png"
    icon_src = get_resource_path("assets", "mihrab.png")
    try:
        if icon_src.is_file():
            icon_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(icon_src, icon_dest)
    except OSError:
        pass

    desktop_entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        f"Name={APP_NAME}\n"
        "Comment=Prayer Times, Iqama Reminders & Live Quran Radio\n"
        f"Exec={exec_cmd}\n"
        f"Icon={icon_dest if icon_dest.is_file() else 'mihrab'}\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
        "StartupWMClass=Mihrab\n"
    )

    try:
        apps_dir = Path.home() / ".local" / "share" / "applications"
        apps_dir.mkdir(parents=True, exist_ok=True)
        app_file = apps_dir / "mihrab.desktop"
        app_file.write_text(desktop_entry, encoding="utf-8", newline="\n")

        user_desktop = Path.home() / "Desktop"
        if user_desktop.is_dir():
            desk_file = user_desktop / "Mihrab.desktop"
            desk_file.write_text(desktop_entry, encoding="utf-8", newline="\n")
            desk_file.chmod(0o755)
            return True, f"Created Desktop & application launcher ({desk_file})"
        return True, f"Created application launcher ({app_file})"
    except OSError as exc:
        return False, str(exc)
