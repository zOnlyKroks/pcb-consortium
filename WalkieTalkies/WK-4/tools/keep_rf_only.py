"""Take the autorouted board and keep only RF-section routing (hand-routed locked tracks + autorouted RF/bias nets); digital/power left as ratsnest."""
import os, sys, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "route", "WK4.autorouted.kicad_pcb")
DST = os.path.join(HERE, "..", "WK4.kicad_pcb")
KEEP = {"/RXN", "/RXP", "/RX_ANT", "Net-(C33-Pad2)", "Net-(U2-RF2)", "PA_VDD", "+3V3_RF", "Net-(C15-Pad1)", "/TXRAMP",
        "Net-(Q1-D)", "Net-(U3-TX)", "Net-(U3-XIN)", "Net-(U3-XOUT)", "Net-(C14-Pad2)", "Net-(Q1-G)"}
b = pcbnew.LoadBoard(SRC)
for r in ("U6", "L15", "D2", "C41", "C42", "C43", "C44", "C45", "R14", "R15", "FB2"):     # PA supply boost (not VBUS / GND)
    f = b.FindFootprintByReference(r)
    if f:
        KEEP.update(p.GetNetname() for p in f.Pads() if p.GetNetname() not in ("GND", "VBUS", ""))
rm = [t for t in b.GetTracks() if not t.IsLocked() and t.GetNetname() not in KEEP]
for t in rm:
    b.Remove(t)
pcbnew.SaveBoard(DST, b)
print("removed", len(rm))
