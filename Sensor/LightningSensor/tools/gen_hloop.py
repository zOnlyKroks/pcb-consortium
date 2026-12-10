from common import *

sh = new_sheet("HLOOP1", "hloop.kicad_sch", paper="A3", title="H-loop channel: INA163 + 4th-order AAF + ADS127L11 (used twice)",
               inst=[("/%s/%s" % (ROOT_UUID, SHEET_UUID["HLOOP1"]), refmap("HLOOP1", 0)),
                     ("/%s/%s" % (ROOT_UUID, SHEET_UUID["HLOOP2"]), refmap("HLOOP2", 100))])
# NOTE: schgen writes every (path, refmap) instance; power refs are per instance via PWR_OFF of the sheet key.
FP_RES, FP_CAP = R0603, C0603

# ------------------------------------------------------------------ input protection
sh.text("Loop input: SM712 TVS, 47R + BAV199 clamp to the +-5VA rails, bias to GND", 20, 40, 1.5, True)
sh.add("J201", "Connector_Generic:Conn_01x03", 20.32, 60.96, 0, "y", value="H LOOP", fp="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3_1x03_P5.00mm_Horizontal",
       lcsc="C5128849", fields="T")
sh.text("1 = loop A, 2 = shield, 3 = loop B", 8, 70, 1.0)
sh.power("GND", "J201.2", rot=90)
sh.add("D201", "Diode:SM712_SOT23", 43.18, 60.96, 270, value="SM712", fp="Package_TO_SOT_SMD:SOT-23", lcsc="C5160288", fields="R")
sh.power("GND", "D201.3", rot=270)
sh.wire("J201.1", (58.42, 58.42))
sh.wire("J201.3", (58.42, 63.5))
sh.label("LP", (35.56, 58.42), 0)
sh.label("LN", (35.56, 63.5), 0)
lab(sh, "D201.1", "LP", "U")
lab(sh, "D201.2", "LN", "D")
R(sh, "R201", "47", 60.96, 58.42, 90)
R(sh, "R202", "47", 60.96, 63.5, 90)
sh.lstub((63.5, 58.42), "IP", 2.54, 0)
sh.lstub((63.5, 63.5), "IN", 2.54, 0)

# ------------------------------------------------------------------ INA163
sh.add("U201", "easyeda:INA163UA_2K5", 111.76, 60.96, value="INA163UA", fp="easyeda:SOIC-14_L8.6-W3.8-P1.27-LS6.0-BL",
       lcsc="C962542", fields="IC")
lab(sh, "U201.5", "IP", "L")
lab(sh, "U201.4", "IN", "L")
pstub(sh, "U201.6", "-5VA", "L")
pstub(sh, "U201.11", "+5VA", "R")
for n in (2, 7, 13, 1, 14):
    sh.nc("U201.%d" % n)
sh.power("GND", "U201.10", rot=90)
sh.wire("U201.8", (125.73, 68.58), (125.73, 66.04), "U201.9")
sh.wire("U201.9", (134.62, 66.04))
lab(sh, "U201.3", "RG1", "L")
lab(sh, "U201.12", "RG2", "R")
strip(sh, "R", "R205", "62", 147.32, 45.72, "RG1", None)
strip(sh, "C", "C202", "2.2uF", 147.32, 50.8, None, "RG2")
sh.text("G = 1 + 6k/62R = 98 above 1.2 kHz (RG + 2.2u = AC gain, DC gain 1)", 130, 40, 1.0)
# front end bias + clamps
sh.add("D202", "Diode:BAV99", 73.66, 80.01, 90, value="BAV199", fp="Package_TO_SOT_SMD:SOT-23", lcsc="C25836737", fields="L")
sh.add("D203", "Diode:BAV99", 93.98, 80.01, 90, value="BAV199", fp="Package_TO_SOT_SMD:SOT-23", lcsc="C25836737", fields="L")
for d, net in (("D202", "IP"), ("D203", "IN")):
    end(sh, sh.pin(d, 2), "+5VA", "U")
    end(sh, sh.pin(d, 1), "-5VA", "D")
    lab(sh, d + ".3", net, "R")
strip(sh, "R", "R203", "10k", 104.14, 77.47, "IP", "GND")
strip(sh, "R", "R204", "10k", 111.76, 77.47, "IN", "GND")
strip(sh, "C", "C201", "1nF", 119.38, 77.47, "IP", "IN")

# ------------------------------------------------------------------ AAF: two Sallen-Key stages (same values as the E chain)
sh.text("Sallen-Key 1 (G 1.15) and 2 (G 2.24), 1k/1k/1n/1n", 134, 40.5 + 0, 1.0)
R(sh, "R206", "1k", 137.16, 66.04, 90)
sh.wire((139.7, 66.04), (144.78, 66.04))
R(sh, "R207", "1k", 147.32, 66.04, 90)
C(sh, "C203", "1nF", 142.24, 68.58)
sh.lstub((142.24, 71.12), "S1_OUT", 0, 2.54)
vcap(sh, "C204", "1nF", 165.1, 66.04, top=None)
sh.add("U202", "lcsc_imported:OPA1641AIDR", 190.5, 63.5, value="OPA1641", fp="lcsc_footprints:C2057597_SOIC-8_L4_9-W3_9-P1_27-LS5_9-BL",
       lcsc="C2057597", fields="IC")
opamp_nc(sh, "U202", 200, 100)
sh.wire((149.86, 66.04), "U202.3")
pstub(sh, "U202.7", "+5VA", "U")
pstub(sh, "U202.4", "-5VA", "D")
lab(sh, "U202.2", "S1_FB", "L")
sh.wire("U202.6", (205.74, 63.5))
sh.label("S1_OUT", (205.74, 63.5), 0)
strip(sh, "R", "R208", "1.5k", 180.34, 73.66, "S1_OUT", "S1_FB")
strip(sh, "R", "R209", "10k", 187.96, 73.66, "S1_FB", "GND")

sh.wire((205.74, 63.5), (205.74, 66.04), (210.82, 66.04))
R(sh, "R210", "1k", 213.36, 66.04, 90)
sh.wire((215.9, 66.04), (220.98, 66.04))
R(sh, "R211", "1k", 223.52, 66.04, 90)
C(sh, "C205", "1nF", 218.44, 68.58)
sh.lstub((218.44, 71.12), "S2_OUT", 0, 2.54)
vcap(sh, "C206", "1nF", 238.76, 66.04, top=None)
sh.add("U203", "lcsc_imported:OPA1641AIDR", 264.16, 63.5, value="OPA1641", fp="lcsc_footprints:C2057597_SOIC-8_L4_9-W3_9-P1_27-LS5_9-BL",
       lcsc="C2057597", fields="IC")
opamp_nc(sh, "U203", 274, 100)
sh.wire((226.06, 66.04), "U203.3")
pstub(sh, "U203.7", "+5VA", "U")
pstub(sh, "U203.4", "-5VA", "D")
lab(sh, "U203.2", "S2_FB", "L")
sh.wire("U203.6", (279.4, 63.5))
sh.label("S2_OUT", (279.4, 63.5), 0)
strip(sh, "R", "R212", "12.4k", 254.0, 73.66, "S2_OUT", "S2_FB")
strip(sh, "R", "R213", "10k", 261.62, 73.66, "S2_FB", "GND")

# ------------------------------------------------------------------ AC coupling to the ADC input
C(sh, "C207", "1uF", 287.02, 63.5, 90)
sh.wire((279.4, 63.5), (284.48, 63.5))
sh.wire((289.56, 63.5), (297.18, 63.5))
strip(sh, "R", "R214", "10k", 292.1, 63.5, None, "VCM_L")
R(sh, "R215", "220", 299.72, 63.5, 90)
C(sh, "C208", "2.2nF", 307.34, 95.25)
sh.power("GND", (307.34, 97.79), rot=0)
sh.text("DC bias from the ADC's own VCM buffer (AVDD1/2)", 270, 52, 1.0)

# ------------------------------------------------------------------ ADS127L11
sh.add("U204", "lcsc_imported:ADS127L11IPWR", 330.2, 96.52, value="ADS127L11", fp="lcsc_footprints:C5215155_TSSOP-20_L6_5-W4_4-P0_65-LS6_4-BL",
       lcsc="C5215155", fields="IC")
sh.wire((302.26, 63.5), (307.34, 63.5), (307.34, 92.71), "U204.4")
lab(sh, "U204.1", "CAPA", "L")
pstub(sh, "U204.2", "+5V_ADC", "L")
lab(sh, "U204.3", "AVDD1", "L")
lab(sh, "U204.5", "VCM_L", "L")
lab(sh, "U204.6", "VCM_L", "L")
end(sh, "U204.8", "GND", "L") if False else sh.power("GND", "U204.8", rot=270)
sh.hlabel("VREF", sh.stub("U204.7", -2.54, 0), 180, "input")
sh.hlabel("ADC_RESET_N", sh.stub("U204.9", -2.54, 0), 180, "input")
sh.hlabel("ADC_CS_N", sh.stub("U204.10", -2.54, 0), 180, "input")
sh.hlabel("ADC_SDI", sh.stub("U204.11", 2.54, 0), 0, "input")
sh.hlabel("ADC_SCLK", sh.stub("U204.12", 2.54, 0), 0, "input")
sh.hlabel("ADC_SDO", sh.stub("U204.13", 2.54, 0), 0, "output")
sh.hlabel("ADC_DRDY_N", sh.stub("U204.14", 2.54, 0), 0, "output")
sh.hlabel("ADC_CLK", sh.stub("U204.15", 2.54, 0), 0, "input")
pstub(sh, "U204.16", "+3V3", "R")
sh.power("GND", "U204.17", rot=90)
lab(sh, "U204.18", "CAPD", "R")
sh.hlabel("ADC_START", sh.stub("U204.19", 2.54, 0), 0, "input")
sh.power("GND", "U204.20", rot=90)

# decoupling rows ---------------------------------------------------------------------------
sh.text("ADC decoupling", 258, 118, 1.5, True)
y = 122.0
xs = 258.0
row = [("C", "C209", "1uF", "+5V_ADC", "GND"), ("C", "C210", "100nF", "+5V_ADC", "GND"),
       ("R", "R216", "10", "+5V_ADC", "AVDD1"), ("C", "C211", "1uF", "AVDD1", "GND"), ("C", "C212", "100nF", "AVDD1", "GND"),
       ("C", "C213", "1uF", "CAPA", "GND"), ("C", "C214", "1uF", "CAPD", "GND"), ("C", "C215", "100nF", "VREF", "GND"),
       ("C", "C216", "1uF", "+3V3", "GND"), ("C", "C226", "100nF", "+3V3", "GND")]
for i, (k, ref, val, t, b) in enumerate(row):
    strip(sh, k, ref, val, xs + 7.62 * i, y, t, b)
sh.text("AVDD1 through 10R (datasheet: 3R) for supply noise", 258, 140, 1.0)

# supply decoupling for the analog chain ---------------------------------------------------
sh.text("Analog rail decoupling", 130, 105, 1.5, True)
dec = [("C217", "100nF", "+5VA", "GND"), ("C218", "10uF", "+5VA", "GND"), ("C219", "100nF", "GND", "-5VA"),
       ("C220", "10uF", "GND", "-5VA")]
for i, (ref, val, t, b) in enumerate(dec):
    strip(sh, "C", ref, val, 134.0 + 5.08 * i, 110.0, t, b)
dec2 = [("C221", "100nF", "+5VA", "GND"), ("C222", "100nF", "GND", "-5VA"), ("C223", "100nF", "+5VA", "GND"),
        ("C224", "100nF", "GND", "-5VA")]
for i, (ref, val, t, b) in enumerate(dec2):
    strip(sh, "C", ref, val, 160.0 + 5.08 * i, 110.0, t, b)
sh.text("INA163 (left 4), op-amps (right 4)", 134, 128, 1.0)

write(sh)
print("hloop done", len(sh.parts), "parts")
