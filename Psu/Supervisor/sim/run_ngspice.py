#!/usr/bin/env python3
"""Run an ngspice netlist headless through KiCad's bundled libngspice.

usage: run_ngspice.py netlist.cir [-- extra ngspice commands...]
Prints ngspice's console output (incl. .meas results). Netlist should contain its own
.control block or the script runs `run` itself when none is present.
"""
import ctypes
import sys
from pathlib import Path

LIB = "/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"

CM_DIR = "/Applications/KiCad/KiCad.app/Contents/PlugIns/sim/ngspice"

SendChar = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
SendStat = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
ControlledExit = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
SendData = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
SendInitData = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)
BGThreadRunning = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)


def main() -> int:
    netlist = Path(sys.argv[1]).resolve()
    lib = ctypes.CDLL(LIB)

    def on_char(msg, _id, _ud):
        text = msg.decode(errors="replace")
        if text.startswith("stdout "):
            text = text[7:]
        elif text.startswith("stderr "):
            text = text[7:]
        print(text, flush=True)
        return 0

    cbs = (
        SendChar(on_char),
        SendStat(lambda *_: 0),
        ControlledExit(lambda *_: 0),
        SendData(lambda *_: 0),
        SendInitData(lambda *_: 0),
        BGThreadRunning(lambda *_: 0),
    )
    lib.ngSpice_Init(*cbs, None)
    for cm in ("spice2poly", "analog", "digital", "xtradev", "xtraevt", "table"):
        lib.ngSpice_Command(f"codemodel {CM_DIR}/{cm}.cm".encode())
    # ngspice resolves .include/.lib relative to cwd
    import os
    os.chdir(netlist.parent)
    lib.ngSpice_Command(f"source {netlist.name}".encode())
    lib.ngSpice_Command(b"run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
