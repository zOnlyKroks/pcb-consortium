"""Re-place WK4 on the 100 x 40 mm outline (west: USB + ESP32 + audio, east: RF chain; SMA on the east edge).
Run:  python make_pcb2.py   (writes ../WK4.kicad_pcb, no tracks)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import make_pcb as M
from make_pcb import put, V, TM, FM, build_board, export_netlist, place_row, finish_board, PCB

M.X0, M.Y0, M.W, M.H = 79.99, 40.11, 100.23, 40.39
X0, Y0, W, H = M.X0, M.Y0, M.W, M.H
EDGE = X0 + W
PITCH = M.PITCH
Y1, Y2 = 52.5, 68.5


def main():
    import gen_sch as G
    G.build()
    b = build_board(export_netlist())
    M.outline(b)
    j2 = put(b, "J2", EDGE, Y1, 0)
    right = max(TM(p.GetBoundingBox().GetRight()) for p in j2.Pads())
    jx = EDGE - (right - EDGE) - 0.25
    j2.SetPosition(V(jx, Y1))
    x = jx - 2.2
    x, pos = place_row(b, [("p", "C31"), ("s", "L12"), ("p", "C30"), ("s", "C29")], x, Y1, -1, -1)
    u2x = x - 2.5
    put(b, "U2", u2x, Y1, 0)
    x = u2x - 2.2
    pre = [("s", "C23"), ("p", "C22"), ("s", "L11"), ("p", "C21"), ("s", "L10"), ("p", "C20"), ("s", "L9"),
           ("p", "C19"), ("s", "C18"), ("p", "C17"), ("s", "L8")]
    x, pos = place_row(b, pre, x, Y1 - 0.65, -1, -1)
    qx = x - 1.5 - 1.0
    put(b, "Q1", qx, Y1 - 0.65 - 1.95, 90)
    put(b, "L7", qx + 1.5, Y1 + 5.0, 90)
    put(b, "FB2", qx + 7.0, Y1 + 6.5, 0)
    put(b, "C24", qx + 11.5, Y1 + 9.0, 0)
    put(b, "C25", qx + 8.0, Y1 + 9.0, 0)
    put(b, "C26", qx + 4.5, Y1 + 9.0, 0)
    gx = qx - 1.5
    put(b, "R3", gx - 3.0, Y1 + 5.5, 90)
    put(b, "C14", gx - 3.0, Y1 + 8.5, 90)
    row2 = [("s", "L5"), ("p", "C13"), ("s", "C12"), ("s", "L4"), ("p", "C11"), ("s", "L3"), ("p", "C10"), ("s", "L2"), ("s", "C9")]
    x, pos2 = place_row(b, row2, gx, Y2, 1, 1, 180)
    u3x, u3y = x + 3.2, Y2 - 0.5
    put(b, "U3", u3x, u3y, 0)
    put(b, "L1", x - 1.0, Y2 - 4.5, 90)
    put(b, "C8", x - 4.0, Y2 - 4.5, 90)
    put(b, "Y1", u3x + 6.5, u3y - 6.0, 0)
    put(b, "C6", u3x - 4.0, u3y + 8.0, 90)
    put(b, "C7", u3x - 1.0, u3y + 8.0, 90)
    put(b, "L6", gx - 6.5, Y2 + 4.0, 90)
    put(b, "R4", gx - 9.5, Y2 + 6.0, 90)
    put(b, "R5", gx - 12.5, Y2 + 6.0, 90)
    put(b, "C15", gx - 9.5, Y2 + 9.5, 90)
    put(b, "C16", gx - 12.5, Y2 + 9.5, 90)
    put(b, "C27", u2x - 2.5, Y1 + 4.0, 90)
    put(b, "C34", u3x - 4.0, Y2 - 9.0, 0)
    put(b, "C33", u3x - 6.5, Y2 - 12.0, 0)
    put(b, "L14", u3x - 6.5, Y2 - 14.5, 0)
    put(b, "L13", u3x - 9.5, Y2 - 13.5, 90)
    put(b, "C32", u3x - 12.0, Y2 - 13.5, 90)
    put(b, "C28", u2x + 3.2, Y1 + 3.0, 90)
    put(b, "FB1", u3x + 6.0, u3y + 6.5, 0)
    put(b, "C5", u3x + 9.5, u3y + 8.0, 90)
    print("RF: jx=%.1f u2x=%.1f qx=%.1f gx=%.1f u3x=%.1f" % (jx, u2x, qx, gx, u3x))
    rf_left = gx - 14.0

    # ---- boost 5 V -> 8.4 V, west of the PA, below the button row
    put(b, "L15", 112.5, 50.0, 0)
    put(b, "U6", 118.0, 50.0, 0)
    put(b, "D2", 124.8, 50.0, 180)
    put(b, "C41", 114.5, 54.5, 90)
    put(b, "C42", 117.5, 54.5, 90)
    put(b, "R14", 120.5, 54.5, 90)
    put(b, "R15", 123.0, 54.5, 90)
    put(b, "C43", 117.5, 58.0, 0)
    put(b, "C44", 121.0, 58.0, 0)
    put(b, "C45", 124.5, 58.0, 0)

    # ---- west part: USB, ESP32, audio, buttons
    put(b, "J1", X0 + 3.5, 62.0, -90)
    put(b, "R1", 90.5, 57.5, 0)
    put(b, "R2", 90.5, 66.5, 0)
    put(b, "U1", 85.0, 51.0, 0)
    put(b, "C1", 89.0, 49.5, 90)
    put(b, "C2", 91.5, 49.5, 90)
    put(b, "C3", 82.5, 54.5, 90)
    put(b, "C4", 90.0, 53.5, 90)
    put(b, "U4", 103.0, 61.0, 0)
    put(b, "C35", 92.0, 60.0, 90)
    put(b, "C36", 92.0, 63.0, 90)
    put(b, "R6", 96.5, 77.5, 90)
    put(b, "C37", 96.5, 74.0, 90)
    for i, ref in enumerate(("SW1", "SW2", "SW3", "SW4", "SW5", "SW6")):
        put(b, ref, 85.0 + 7.4 * i, 43.3, 0)
    put(b, "U5", 115.5, 64.0, 0)
    put(b, "C38", 120.0, 60.5, 0)
    put(b, "C39", 120.0, 64.0, 0)
    put(b, "R13", 112.0, 60.0, 0)
    put(b, "J3", 115.5, 75.0, 0)
    put(b, "MK1", 100.0, 77.0, 0)
    put(b, "C40", 104.0, 77.5, 90)
    put(b, "R7", 132.0, 44.0, 0)
    put(b, "D1", 128.5, 44.0, 0)
    for i, ref in enumerate(("R8", "R9", "R10", "R11")):
        put(b, ref, 83.0 + 3.2 * i, 73.5, 90)
    put(b, "Q2", 85.5, 78.0, 0)
    put(b, "R12", 89.0, 77.5, 90)
    finish_board(b)
    pcbnew.SaveBoard(PCB, b)
    print("wrote", PCB)


if __name__ == "__main__":
    main()
