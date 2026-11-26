"""Write BTBox-V2.kicad_pro (JLC standard tier rules from the TRNG-V1 template) + lib tables.  Leaves existing files alone unless --force."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
TEMPLATE = os.path.normpath(os.path.join(TOP, "..", "TRNG-V1", "TRNG-V1.kicad_pro"))
NAME = "BTBox-V2"
out = os.path.join(TOP, NAME + ".kicad_pro")
if os.path.exists(out) and "--force" not in sys.argv:
    print("exists:", out)
else:
    d = json.load(open(TEMPLATE, encoding="utf-8"))
    d["meta"]["filename"] = NAME + ".kicad_pro"
    d["sheets"] = []
    ds = d["board"]["design_settings"]
    ds["rules"].update({"min_clearance": 0.1, "min_copper_edge_clearance": 0.2, "min_hole_clearance": 0.2,
                        "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.2, "min_via_diameter": 0.7,
                        "min_track_width": 0.1, "min_text_height": 1.0, "min_text_thickness": 0.15})
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.7, "drill": 0.3}]
    ds["track_widths"] = [0.0, 0.15, 0.2, 0.3, 0.5, 0.8, 1.2]
    for nc in d["net_settings"]["classes"]:
        if nc.get("name") == "Default":
            nc.update({"clearance": 0.15, "track_width": 0.2, "via_diameter": 0.7, "via_drill": 0.3})
    d["net_settings"]["netclass_patterns"] = []
    d["net_settings"]["netclass_assignments"] = None
    json.dump(d, open(out, "w", encoding="utf-8"), indent=2)
    print("wrote", out)
open(os.path.join(TOP, "sym-lib-table"), "w").write("(sym_lib_table\n  (version 7)\n)\n")
open(os.path.join(TOP, "fp-lib-table"), "w").write(
    '(fp_lib_table\n  (version 7)\n  (lib (name "BTBoxV2")(type "KiCad")(uri "${KIPRJMOD}/lib/BTBoxV2.pretty")(options "")(descr ""))\n)\n')
