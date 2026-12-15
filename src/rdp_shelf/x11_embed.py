"""Небольшая X11-утилита: найти окно FreeRDP по PID для последующего XEmbed."""
from __future__ import annotations

from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_ubyte, c_ulong, c_void_p, cast


def find_process_window(pid: int) -> int | None:
    try:
        x11 = CDLL("libX11.so.6")
    except OSError:
        return None
    x11.XOpenDisplay.argtypes = [c_void_p]
    x11.XOpenDisplay.restype = c_void_p
    x11.XCloseDisplay.argtypes = [c_void_p]
    x11.XDefaultRootWindow.argtypes = [c_void_p]
    x11.XDefaultRootWindow.restype = c_ulong
    x11.XQueryTree.argtypes = [c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_ulong), POINTER(POINTER(c_ulong)), POINTER(c_int)]
    x11.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]
    x11.XInternAtom.restype = c_ulong
    x11.XGetWindowProperty.argtypes = [c_void_p, c_ulong, c_ulong, c_ulong, c_ulong, c_int, c_ulong, POINTER(c_ulong), POINTER(c_int), POINTER(c_ulong), POINTER(c_ulong), POINTER(POINTER(c_ubyte))]
    x11.XFree.argtypes = [c_void_p]
    display = x11.XOpenDisplay(None)
    if not display:
        return None
    try:
        root = x11.XDefaultRootWindow(display)
        atom = x11.XInternAtom(display, b"_NET_WM_PID", False)
        windows = _children(x11, display, root)
        for window in windows:
            if _window_pid(x11, display, window, atom) == pid:
                return int(window)
        return None
    finally:
        x11.XCloseDisplay(display)


def _children(x11, display, window: int) -> list[int]:
    root, parent = c_ulong(), c_ulong()
    children = POINTER(c_ulong)()
    count = c_int()
    if not x11.XQueryTree(display, window, byref(root), byref(parent), byref(children), byref(count)):
        return []
    try:
        return [int(children[index]) for index in range(count.value)] if children else []
    finally:
        if children:
            x11.XFree(children)


def _window_pid(x11, display, window: int, atom: int) -> int | None:
    actual_type = c_ulong()
    actual_format = c_int()
    count, remaining = c_ulong(), c_ulong()
    value = POINTER(c_ubyte)()
    result = x11.XGetWindowProperty(
        display, window, atom, 0, 1, False, 0,
        byref(actual_type), byref(actual_format), byref(count), byref(remaining), byref(value),
    )
    if result != 0 or not value or count.value != 1:
        return None
    try:
        return int(cast(value, POINTER(c_ulong))[0])
    finally:
        x11.XFree(value)
