"""Add 3D models to the project's custom footprints (library + the copies on the board) without moving anything.

Models come from LCSC/EasyEDA (easyeda2kicad --full, STEP + WRL), copied into lib/Display43V1.3dshapes and referenced
as ${KIPRJMOD}/lib/Display43V1.3dshapes/<name>.step.  The rotations are the ones easyeda2kicad generated for each part.
The script records every footprint's position / orientation / side before and after and aborts without saving if any changed.
Usage (KiCad's python):  add_3d.py <dir with the easyeda2kicad outputs, one folder per LCSC id: <id>/lib.3dshapes>
"""
import os, shutil, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_pcb as m

LIB3D = os.path.join(m.PRJ, "lib", "Display43V1.3dshapes")
FPD = os.path.join(m.PRJ, "lib", "Display43V1.pretty")
# footprint name -> (LCSC id, source model basename, our model name, rotation z in degrees)
MODELS = {
    "DFN-4_1.5x1.5mm_P0.8mm_SHT40": ("C54946589", "DFN-4_L1.5-W1.5-P0.80-TL-EP", "SHT40_DFN-4", 0),
    "WSOF-6_2.6x1.6mm_P0.5mm_BH1750": ("C78960", "WSOF-6_L1.6-W2.6-H0.8-P0.50", "BH1750_WSOF-6", 0),
    "LGA-10_2x2mm_P0.5mm_BMP581": ("C5362283", "LGA-10_L2.0-W2.0-P0.50-TL_BMP581", "BMP581_LGA-10", 0),
    "LGA-12_2x2mm_P0.5mm_LIS2DW12": ("C189624", "LGA-12_L2.0-W2.0-H1.0-P0.50", "LIS2DW12_LGA-12", 270),
    "SOIC-8_3.9x4.9mm_P1.27mm_DS3231M": ("C722467", "SOIC-8_L4.9-W3.9-H1.7-LS6.0-P1.27", "DS3231M_SOIC-8", 0),
    "BatteryHolder_CR1220_XDCR-1220-006": ("C7498147", "BAT-SMD_CR1220-2", "CR1220_XDCR-1220-006", 180),
    "Buzzer_SEA-1295Y-0520_D12_P6.5": ("C2687681", "BUZ-TH_BD12.0-H8.5-P6.5", "Buzzer_SEA-1295Y", 270),
    "FPC-40P-0.5mm-MLD-FPC-0.5RG-H20": ("C54525347", "FPC-SMD_MLD-FPC-0.5RG-H20-40P", "FPC-40P_MLD-FPC-0.5RG-H20", 0),
}


def model_path(name):
    return "${KIPRJMOD}/lib/Display43V1.3dshapes/" + name + ".step"


def snapshot(b):
    out = {}
    for f in b.GetFootprints():
        p = f.GetPosition()
        out[f.GetReference()] = (p.x, p.y, round(f.GetOrientationDegrees(), 3), f.IsFlipped())
    return out


def main():
    src = sys.argv[1]
    os.makedirs(LIB3D, exist_ok=True)
    # 1. model files + library footprints
    for fp, (lcsc, base, name, rz) in MODELS.items():
        for ext in (".step", ".wrl"):
            shutil.copy2(os.path.join(src, lcsc, "lib.3dshapes", base + ext), os.path.join(LIB3D, name + ext))
        path = os.path.join(FPD, fp + ".kicad_mod")
        t = open(path, encoding="utf-8").read()
        if "(model " not in t:
            i = t.rstrip().rfind(")")
            blk = (f'\t(model "{model_path(name)}"\n\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n'
                   f'\t\t(rotate (xyz 0 0 {rz}))\n\t)\n')
            t = t[:i] + blk + t[i:]
            open(path, "w", encoding="utf-8").write(t)
    # 2. the board's copies
    b = pcbnew.LoadBoard(m.PCB)
    before = snapshot(b)
    n = 0
    for f in b.GetFootprints():
        lib, _, name = f.GetFPIDAsString().partition(":")
        if lib != "Display43V1" or name not in MODELS or len(f.Models()) > 0:
            continue
        _, _, mname, rz = MODELS[name]
        md = pcbnew.FP_3DMODEL()
        md.m_Filename = model_path(mname)
        md.m_Offset = pcbnew.VECTOR3D(0, 0, 0)
        md.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
        md.m_Rotation = pcbnew.VECTOR3D(0, 0, rz)
        md.m_Show = True
        f.Models().push_back(md)
        n += 1
        print("model added to", f.GetReference(), name)
    if snapshot(b) != before:
        sys.exit("a footprint moved, not saving")
    pcbnew.SaveBoard(m.PCB, b)
    after = snapshot(pcbnew.LoadBoard(m.PCB))
    if after != before:
        sys.exit("placement differs after saving: " + str([k for k in before if before[k] != after.get(k)]))
    print(f"{n} board footprints got a model; placement of all {len(before)} footprints unchanged")


if __name__ == "__main__":
    main()
