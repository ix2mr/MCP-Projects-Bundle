"""Local MCP server for DPI-aware Windows window & screen capture using FastMCP."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys
import time
from pathlib import Path
from typing import Any

import mss
from PIL import Image
import pygetwindow as gw
from fastmcp import FastMCP


def _enable_dpi_awareness() -> str:
    """Enable Windows Per-Monitor V2 DPI awareness so screenshots are crisp and uncropped."""
    if sys.platform != "win32":
        return "not-windows"
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext.argtypes = [wintypes.HANDLE]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return "PER_MONITOR_AWARE_V2"
    except Exception:
        pass
    try:
        # PROCESS_PER_MONITOR_DPI_AWARE = 2
        shcore = ctypes.windll.shcore
        if shcore.SetProcessDpiAwareness(2) == 0:
            return "PER_MONITOR_DPI_AWARE"
    except Exception:
        pass
    try:
        if ctypes.windll.user32.SetProcessDPIAware():
            return "SYSTEM_DPI_AWARE"
    except Exception:
        pass
    return "UNAVAILABLE"


DPI_AWARENESS_MODE = _enable_dpi_awareness()

mcp = FastMCP(
    "window-capture",
    instructions=(
        "Local MCP server for capturing Windows application windows and full screens as PNG images "
        "with Windows DPI awareness enabled."
    ),
)


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


def _get_window_bounds(hwnd: int, use_dwm_bounds: bool = True) -> dict[str, int] | None:
    """Return accurate physical pixel bounding box for a window handle (HWND)."""
    rect = _RECT()
    if use_dwm_bounds:
        try:
            # DWMWA_EXTENDED_FRAME_BOUNDS = 9 (excludes invisible Win10/11 drop shadow)
            dwmapi = ctypes.windll.dwmapi
            res = dwmapi.DwmGetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(9),
                ctypes.byref(rect),
                ctypes.sizeof(rect),
            )
            if res == 0 and rect.right > rect.left and rect.bottom > rect.top:
                return {
                    "left": int(rect.left),
                    "top": int(rect.top),
                    "width": int(rect.right - rect.left),
                    "height": int(rect.bottom - rect.top),
                }
        except Exception:
            pass

    try:
        if ctypes.windll.user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            if rect.right > rect.left and rect.bottom > rect.top:
                return {
                    "left": int(rect.left),
                    "top": int(rect.top),
                    "width": int(rect.right - rect.left),
                    "height": int(rect.bottom - rect.top),
                }
    except Exception:
        pass
    return None


def _bring_window_to_front(win: Any) -> bool:
    """Restore if minimized and reliably bring the window to the foreground on Windows."""
    hwnd = getattr(win, "_hWnd", None)
    if not hwnd:
        try:
            if win.isMinimized:
                win.restore()
                time.sleep(0.15)
            win.activate()
            return True
        except Exception:
            return False

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    h = wintypes.HWND(hwnd)

    # Restore if minimized (SW_RESTORE = 9), otherwise ensure visible (SW_SHOW = 5)
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)
        time.sleep(0.2)
    else:
        user32.ShowWindow(h, 5)

    # Attach input threads so Windows allows SetForegroundWindow from a background MCP process
    fg_hwnd = user32.GetForegroundWindow()
    cur_tid = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
    tgt_tid = user32.GetWindowThreadProcessId(h, None)

    attached_fg = False
    attached_tgt = False
    try:
        if fg_tid and fg_tid != cur_tid:
            attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        if tgt_tid and tgt_tid != cur_tid and tgt_tid != fg_tid:
            attached_tgt = bool(user32.AttachThreadInput(cur_tid, tgt_tid, True))

        # Briefly toggle TOPMOST -> NOTOPMOST to force Z-order above the MCP client window
        # HWND_TOPMOST = -1, HWND_NOTOPMOST = -2, SWP_NOMOVE|SWP_NOSIZE|SWP_SHOWWINDOW = 0x0043
        user32.SetWindowPos(h, wintypes.HWND(-1), 0, 0, 0, 0, 0x0043)
        user32.SetWindowPos(h, wintypes.HWND(-2), 0, 0, 0, 0, 0x0043)
        user32.BringWindowToTop(h)
        user32.SetForegroundWindow(h)
    finally:
        if attached_tgt:
            user32.AttachThreadInput(cur_tid, tgt_tid, False)
        if attached_fg:
            user32.AttachThreadInput(cur_tid, fg_tid, False)

    return user32.GetForegroundWindow() == hwnd


def _capture_hwnd_printwindow(hwnd: int, output_path: str) -> dict[str, Any] | None:
    """Capture a window directly via Win32 PrintWindow (works even if occluded by another window)."""
    try:
        import win32gui
        import win32ui

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top
        if width <= 0 or height <= 0:
            return None

        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
        save_dc.SelectObject(bitmap)

        # PW_RENDERFULLCONTENT = 2 (captures DWM / DirectX / Java / WPF content)
        res = ctypes.windll.user32.PrintWindow(wintypes.HWND(hwnd), save_dc.GetSafeHdc(), 2)
        if res != 1:
            res = ctypes.windll.user32.PrintWindow(wintypes.HWND(hwnd), save_dc.GetSafeHdc(), 0)

        bmpinfo = bitmap.GetInfo()
        bmpstr = bitmap.GetBitmapBits(True)
        img = Image.frombuffer(
            "RGB",
            (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
            bmpstr,
            "raw",
            "BGRX",
            0,
            1,
        )

        win32gui.DeleteObject(bitmap.GetHandle())
        save_dc.DeleteDC()
        mfc_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)

        if res != 1:
            return None

        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(out), format="PNG")
        return {
            "output_path": str(out.resolve()),
            "width": img.width,
            "height": img.height,
            "file_size_bytes": out.stat().st_size,
            "capture_method": "PrintWindow",
        }
    except Exception:
        return None


def _save_mss_shot(shot: Any, output_path: str) -> dict[str, Any]:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    img.save(str(out), format="PNG")
    return {
        "output_path": str(out.resolve()),
        "width": img.width,
        "height": img.height,
        "file_size_bytes": out.stat().st_size,
    }


@mcp.tool()
def list_open_windows(
    include_empty: bool = False,
    include_minimized: bool = True,
) -> dict[str, Any]:
    """List all currently open desktop windows on this Windows machine.

    Args:
        include_empty: Include windows with empty titles (default: False).
        include_minimized: Include minimized windows (default: True).
    """
    windows = []
    for win in gw.getAllWindows():
        title = (win.title or "").strip()
        if not include_empty and not title:
            continue
        is_min = bool(getattr(win, "isMinimized", False))
        if not include_minimized and is_min:
            continue
        windows.append(
            {
                "title": title,
                "left": int(win.left),
                "top": int(win.top),
                "width": int(win.width),
                "height": int(win.height),
                "is_minimized": is_min,
                "is_active": bool(getattr(win, "isActive", False)),
            }
        )

    return {
        "success": True,
        "dpi_awareness": DPI_AWARENESS_MODE,
        "count": len(windows),
        "windows": windows,
    }


@mcp.tool()
def capture_window(
    window_title: str,
    output_path: str,
    bring_to_front: bool = True,
    delay_seconds: float = 0.5,
    use_dwm_bounds: bool = True,
    use_print_window: bool = False,
) -> dict[str, Any]:
    """Find an open window by partial title, bring it to the front, and capture it as a PNG.

    Automatically falls back to Win32 PrintWindow if Windows prevents bringing the window
    to the foreground, ensuring the target application itself is captured rather than an
    occluding window.

    Args:
        window_title: Full or partial window title (case-insensitive, e.g. "ArcMap", "ArcGIS Pro",
            "SNAP", "Illustrator").
        output_path: Destination PNG file path (e.g. C:\\captures\\arcmap.png).
        bring_to_front: Restore if minimized and bring window to foreground before capture (default: True).
        delay_seconds: Seconds to wait after focusing the window so it repaints cleanly (default: 0.5).
        use_dwm_bounds: Use Windows DWM extended frame bounds to exclude invisible window drop shadows (default: True).
        use_print_window: Force direct PrintWindow capture without relying on screen z-order (default: False).
    """
    needle = window_title.strip().lower()
    if not needle:
        return {"success": False, "error": "window_title must not be empty."}

    matches = [
        w for w in gw.getAllWindows()
        if (w.title or "").strip() and needle in w.title.lower()
    ]
    if not matches:
        open_titles = [
            w.title.strip() for w in gw.getAllWindows() if (w.title or "").strip()
        ]
        return {
            "success": False,
            "error": f"No open window found matching '{window_title}'.",
            "available_windows": open_titles,
        }

    # Prefer exact match, then non-minimized, then largest area
    matches.sort(
        key=lambda w: (
            w.title.strip().lower() != needle,
            bool(getattr(w, "isMinimized", False)),
            -(max(w.width, 0) * max(w.height, 0)),
        )
    )
    target = matches[0]
    hwnd = getattr(target, "_hWnd", None)

    brought_to_front = False
    if bring_to_front:
        brought_to_front = _bring_window_to_front(target)
        if delay_seconds > 0:
            time.sleep(delay_seconds)

    bounds = _get_window_bounds(hwnd, use_dwm_bounds=use_dwm_bounds) if hwnd else None
    if bounds is None:
        bounds = {
            "left": int(target.left),
            "top": int(target.top),
            "width": int(target.width),
            "height": int(target.height),
        }

    if bounds["width"] <= 0 or bounds["height"] <= 0:
        return {
            "success": False,
            "error": f"Window '{target.title}' has invalid capture dimensions: {bounds}",
        }

    # Use PrintWindow directly if requested OR if Windows refused to bring the window to front
    if hwnd and (use_print_window or (bring_to_front and not brought_to_front)):
        pw_saved = _capture_hwnd_printwindow(hwnd, output_path)
        if pw_saved is not None:
            return {
                "success": True,
                "dpi_awareness": DPI_AWARENESS_MODE,
                "matched_window_title": target.title.strip(),
                "brought_to_front": brought_to_front,
                "bounds": bounds,
                **pw_saved,
            }

    with mss.MSS() as sct:
        shot = sct.grab(bounds)
        saved = _save_mss_shot(shot, output_path)

    return {
        "success": True,
        "dpi_awareness": DPI_AWARENESS_MODE,
        "matched_window_title": target.title.strip(),
        "brought_to_front": brought_to_front,
        "capture_method": "mss",
        "bounds": bounds,
        **saved,
    }


@mcp.tool()
def capture_screen(
    output_path: str,
    monitor_index: int = 1,
    all_monitors: bool = False,
) -> dict[str, Any]:
    """Capture the full screen (useful when floating dialogs like Geoprocessing or Settings are open) as PNG.

    Args:
        output_path: Destination PNG file path (e.g. C:\\captures\\screen.png).
        monitor_index: 1-based monitor index (1 = primary monitor, 2 = second monitor, etc.; default: 1).
        all_monitors: If True, captures the entire virtual desktop across all monitors (overrides monitor_index).
    """
    with mss.MSS() as sct:
        idx = 0 if all_monitors else monitor_index
        if idx < 0 or idx >= len(sct.monitors):
            return {
                "success": False,
                "error": f"Invalid monitor_index {idx}. Available monitors: 1..{len(sct.monitors) - 1} (or all_monitors=True).",
            }
        monitor = sct.monitors[idx]
        shot = sct.grab(monitor)
        saved = _save_mss_shot(shot, output_path)

    return {
        "success": True,
        "dpi_awareness": DPI_AWARENESS_MODE,
        "monitor_index": idx,
        "monitor_bounds": dict(monitor),
        **saved,
    }


if __name__ == "__main__":
    mcp.run()
