#!/usr/bin/env python3
"""Startet ein Programm auf einem eigenen, unsichtbaren Windows-Desktop.

Fenster eines Prozesses gehoeren zu genau einem Desktop. Auf einem zweiten Desktop (CreateDesktop) erscheinen sie
weder auf dem Bildschirm noch in der Taskleiste des Benutzers und koennen ihm den Fokus nicht nehmen. So kann Godot
mit echtem Renderer laufen (Screenshots), ohne dass man etwas davon sieht.

Aufruf: hidden_run.py [--timeout=120] <programm> [argumente...]
Rueckgabe: Exit-Code des Programms, 124 bei Zeitueberschreitung, 3 wenn der Desktop nicht angelegt werden konnte
(dann wird NICHTS gestartet, damit nie ein Fenster beim Benutzer aufgeht).
"""
import ctypes, subprocess, sys
from ctypes import wintypes

DESKTOP = "WatchItHidden"
GENERIC_ALL = 0x10000000
CREATE_NO_WINDOW = 0x08000000
WAIT_TIMEOUT = 0x102


class STARTUPINFO(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD), ("dwXCountChars", wintypes.DWORD),
                ("dwYCountChars", wintypes.DWORD), ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD), ("lpReserved2", ctypes.c_void_p),
                ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]


def main():
    args = sys.argv[1:]
    timeout_s = 120.0
    if args and args[0].startswith("--timeout="):
        timeout_s = float(args.pop(0).split("=", 1)[1])
    if not args:
        sys.exit(__doc__)
    if sys.platform != "win32":
        sys.exit("hidden_run.py gibt es nur fuer Windows (unter Linux: xvfb-run).")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    kernel32.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
                                        wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(STARTUPINFO),
                                        ctypes.POINTER(PROCESS_INFORMATION)]
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]

    desktop = user32.CreateDesktopW(DESKTOP, None, None, 0, GENERIC_ALL, None)
    if not desktop:
        print(f"Unsichtbarer Desktop liess sich nicht anlegen (Fehler {ctypes.get_last_error()}), nichts gestartet.", file=sys.stderr)
        sys.exit(3)
    try:
        si = STARTUPINFO()
        si.cb = ctypes.sizeof(si)
        si.lpDesktop = DESKTOP
        pi = PROCESS_INFORMATION()
        cmd = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
        if not kernel32.CreateProcessW(None, cmd, None, None, False, CREATE_NO_WINDOW, None, None, ctypes.byref(si), ctypes.byref(pi)):
            print(f"Start fehlgeschlagen (Fehler {ctypes.get_last_error()}): {args[0]}", file=sys.stderr)
            sys.exit(2)
        code = wintypes.DWORD(0)
        if kernel32.WaitForSingleObject(pi.hProcess, int(timeout_s * 1000)) == WAIT_TIMEOUT:
            kernel32.TerminateProcess(pi.hProcess, 124)
            kernel32.WaitForSingleObject(pi.hProcess, 5000)
            code.value = 124
        else:
            kernel32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
        kernel32.CloseHandle(pi.hThread)
        kernel32.CloseHandle(pi.hProcess)
        sys.exit(code.value)
    finally:
        user32.CloseDesktop(desktop)


if __name__ == "__main__":
    main()
