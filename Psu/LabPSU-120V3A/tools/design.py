"""Lab PSU 0-120 V / 3 A: the circuit as a table.  Per sheet: (ref, lib, value, x, y, rot, {pin: net}[, footprint, lcsc]).
x/y are in units of 2.54 mm.  Net "NC" = no-connect.  Nets in RAILS become power symbols, nets listed in HIER[sheet]
get a hierarchical label, all others are wired inside the sheet.

Grounds: GND = power ground = OUT-.  CGND = floating control ground = OUT+ (sense point).  GNDD = front panel ground.
"""
R, C, CP = "Device:R", "Device:C", "Device:C_Polarized"
D, DZ, DS = "Device:D", "Device:D_Zener", "Device:D_Schottky"      # pin 1 = K, pin 2 = A
NPN, PNP, NMOS = "Transistor_BJT:Q_NPN_BCE", "Transistor_BJT:Q_PNP_BCE", "Transistor_FET:Q_NMOS_GDS"   # 1 B/G 2 C/D 3 E/S

RAILS = {  # net: (power symbol, shows below the pin)
    "GND": "GND", "CGND": "GND2", "GNDD": "GNDD", "VBUS": "+24V", "VPRE": "+36V", "+12V": "+12V", "+12F": "+12VA",
    "-12F": "-12VA", "+5F": "+5VA", "+5D": "+5V", "ISO12": "+12L",
}
FLAGS = {"mains": ["VBUS", "GND", "+12V"], "aux": ["+12F", "-12F", "CGND"], "prereg": ["VPRE"], "control": ["+3V3", "GNDD"]}
HIER = {"mains": ["BUSN"], "aux": ["SW", "VB"], "prereg": ["BUSN", "SW", "VB", "E"],
        "output": ["E", "DRV", "BLEED_A", "BLEED_K"], "control": ["E", "DRV", "BLEED_A", "BLEED_K"]}
TITLES = {"mains": "Rectifier, bulk capacitors, 12 V auxiliary", "aux": "Isolated supplies: high side, floating +/-12 V, +5 V",
          "prereg": "Pre-regulator: 100 kHz buck, holds VPRE = output + 10 V", "output": "Pass stage, shunt, down-programmer, bleeder",
          "control": "Floating CV / CC control, set-points, readback, fold-back"}


def tl(pins, net):
    return {p: net for p in pins}


SHEETS = {
    "mains": [
        ("J1", "Connector:Screw_Terminal_01x02", "XFMR 2x55V series", 10, 20, 180, {1: "AC1_IN", 2: "AC2"}),
        ("F1", "Device:Fuse", "T8A", 22, 15, 90, {1: "AC1_IN", 2: "AC1"}),
        ("BR1", "Device:D_Bridge_+AA-", "GBJ2510", 38, 22, 0, {1: "VBUS", 2: "AC1", 3: "AC2", 4: "BUSN"}, "", "C20754751"),
        ("C1", CP, "2200uF/200V", 54, 22, 0, {1: "VBUS", 2: "BUSN"}),
        ("C2", CP, "2200uF/200V", 64, 22, 0, {1: "VBUS", 2: "BUSN"}),
        ("R1", R, "47k 3W", 74, 22, 0, {1: "VBUS", 2: "BUSN"}),
        ("R2", R, "47k 3W", 82, 22, 0, {1: "VBUS", 2: "BUSN"}),
        ("J2", "Connector:Screw_Terminal_01x02", "MAINS L/N", 10, 56, 180, {1: "MAINS_L", 2: "MAINS_N"}),
        ("F2", "Device:Fuse", "T500mA", 22, 51, 90, {1: "MAINS_L", 2: "L_FUSED"}),
        ("RV1", "Device:Varistor", "10D471K", 32, 56, 0, {1: "L_FUSED", 2: "MAINS_N"}),
        ("PS1", "LabPSU:HLK-PM12", "HLK-PM12", 50, 56, 0, {1: "L_FUSED", 2: "MAINS_N", 3: "GND", 4: "+12V"}, "", "C209905"),
        ("C3", CP, "220uF/25V", 66, 56, 0, {1: "+12V", 2: "GND"}),
    ],
    "aux": [
        ("PS2", "LabPSU:B1212S", "B1212S-1W", 28, 22, 0, {1: "GND", 2: "+12V", 3: "SW", 4: "VB"}, "", "C22387945"),
        ("C4", C, "4.7uF/25V", 14, 22, 0, {1: "+12V", 2: "GND"}),
        ("C5", C, "4.7uF/25V", 44, 22, 0, {1: "VB", 2: "SW"}),
        ("R69", R, "1.5k", 52, 22, 0, {1: "VB", 2: "SW"}, "Resistor_SMD:R_1206_3216Metric"),
        ("D12", DZ, "18V", 60, 40, 270, {1: "+12F", 2: "PG_Z"}),
        ("R70", R, "1k", 60, 50, 0, {1: "PG_Z", 2: "PG_A"}),
        ("R72", R, "2.2k", 80, 50, 0, {1: "DTC", 2: "DTC_OPT"}),
        ("U11", "Isolator:PC817", "PC817C", 70, 50, 0, {1: "PG_A", 2: "-12F", 3: "GND", 4: "DTC_OPT"},
         "Package_DIP:DIP-4_W7.62mm", "C52098316"),
        ("PS3", "LabPSU:A1212S", "A1212S-2W", 28, 48, 0, {1: "+12V", 2: "GND", 4: "-12F", 5: "CGND", 6: "+12F"}, "", "C22749794"),
        ("C6", C, "2.2uF/25V", 14, 48, 0, {1: "+12V", 2: "GND"}),
        ("C7", C, "1uF/25V", 44, 44, 0, {1: "+12F", 2: "CGND"}),
        ("C8", C, "1uF/25V", 44, 54, 0, {1: "CGND", 2: "-12F"}),
        ("U1", "Regulator_Linear:L78L05_SOT89", "78L05", 68, 48, 0, {3: "+12F", 2: "CGND", 1: "+5F"}),
        ("C9", C, "330nF", 58, 54, 0, {1: "+12F", 2: "CGND"}),
        ("C10", C, "10uF/16V", 80, 54, 0, {1: "+5F", 2: "CGND"}),
    ],
    "prereg": [
        ("U2", "Regulator_Controller:TL494", "TL494", 42, 62, 0,
         {1: "VSNS", 2: "RSNS", 3: "FB", 4: "DTC", 5: "CT", 6: "RT", 7: "GND", 8: "+12V", 9: "PWM", 10: "PWM", 11: "+12V",
          12: "+12V", 13: "GND", 14: "REF", 15: "OCN", 16: "GND"}, "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm"),
        ("R3", R, "10k", 20, 80, 0, {1: "RT", 2: "GND"}),
        ("C11", C, "1nF C0G", 28, 80, 0, {1: "CT", 2: "GND"}),
        ("R4", R, "1k", 60, 72, 0, {1: "PWM", 2: "GND"}),
        ("C12", C, "100nF", 12, 62, 0, {1: "REF", 2: "GND"}),
        ("C13", C, "2.2uF", 22, 66, 0, {1: "REF", 2: "DTC"}),
        ("R5", R, "100k", 22, 73, 0, {1: "REF", 2: "DTC"}),
        ("C14", C, "100nF", 60, 56, 0, {1: "+12V", 2: "GND"}),
        # sense: VPRE and output (E) through 487k / 10k, 243k from REF -> VPRE - E = 10 V
        ("R6", R, "243k 0.1%", 10, 10, 0, {1: "VPRE", 2: "VS1"}),
        ("R7", R, "243k 0.1%", 10, 18, 0, {1: "VS1", 2: "VSNS"}),
        ("R8", R, "10k 0.1%", 10, 28, 0, {1: "VSNS", 2: "GND"}),
        ("C15", C, "1nF/250V", 18, 14, 0, {1: "VPRE", 2: "VSNS"}),
        ("R9", R, "243k 0.1%", 30, 10, 0, {1: "E", 2: "VS2"}),
        ("R10", R, "243k 0.1%", 30, 18, 0, {1: "VS2", 2: "RSNS"}),
        ("R11", R, "10k 0.1%", 30, 28, 0, {1: "RSNS", 2: "GND"}),
        ("C16", C, "1nF/250V", 38, 14, 0, {1: "E", 2: "RSNS"}),
        ("R12", R, "243k 0.1%", 24, 36, 0, {1: "REF", 2: "RSNS"}),
        ("R71", R, "243k 0.1%", 10, 36, 0, {1: "VSNS", 2: "GND"}),     # matches R12 loading: equal dividers
        # compensation
        ("C17", C, "22nF", 32, 44, 90, {1: "RSNS", 2: "COMP1"}),
        ("R13", R, "18k", 44, 44, 90, {1: "COMP1", 2: "FB"}),
        ("C18", C, "2.2nF", 44, 38, 90, {1: "COMP1", 2: "FB"}),
        # cycle-by-cycle current limit (~5.6 A) from the shunt in the bus return
        ("R14", R, "0.05R 3W", 20, 92, 90, {1: "BUSN", 2: "GND"}),
        ("R15", R, "1k", 12, 50, 0, {1: "OCN", 2: "BUSN"}),
        ("R16", R, "18k", 20, 50, 0, {1: "REF", 2: "OCN"}),
        # gate driver, switch, diode, filter
        ("U3", "Driver_FET:UCC27714D", "UCC27714", 80, 40, 0,
         {1: "PWM", 2: "GND", 3: "GND", 4: "NC", 5: "GND", 6: "NC", 7: "+12V", 8: "NC", 9: "NC", 10: "NC", 11: "SW", 12: "HO",
          13: "VB", 14: "NC"}, "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", "C473332"),
        ("C19", C, "1uF/25V", 72, 22, 0, {1: "+12V", 2: "GND"}),
        ("C20", C, "1uF/25V", 90, 26, 0, {1: "VB", 2: "SW"}),
        ("R17", R, "10R", 100, 34, 90, {1: "HO", 2: "GATE"}),
        ("R18", R, "10k", 108, 40, 0, {1: "GATE", 2: "SW"}),
        ("Q1", NMOS, "IRFP4229", 118, 34, 0, {1: "GATE", 2: "VBUS", 3: "SW"}, "Package_TO_SOT_THT:TO-247-3_Vertical", "C386339"),
        ("D1", DS, "SiC 650V 10A", 118, 56, 270, {1: "SW", 2: "GND"}, "Package_TO_SOT_THT:TO-220-2_Vertical", "C7435068"),
        ("R19", R, "10R 5W", 106, 52, 0, {1: "SW", 2: "SNUB"}),
        ("C21", C, "1nF/630V", 106, 62, 0, {1: "SNUB", 2: "GND"}),
        ("L1", "Device:L", "470uH/6A", 132, 42, 90, {1: "SW", 2: "VPRE"}),
        ("C22", CP, "470uF/250V", 144, 52, 0, {1: "VPRE", 2: "GND"}),
        ("C23", C, "100nF/630V", 152, 52, 0, {1: "VBUS", 2: "GND"}),
    ],
    "output": [
        ("Q2", NPN, "MJE15032", 30, 20, 0, {1: "DRV", 2: "VPRE", 3: "DRVE"}, "Package_TO_SOT_THT:TO-220-3_Vertical"),
        ("R20", R, "4.7R", 44, 28, 90, {1: "DRVE", 2: "PB1"}),
        ("Q3", NPN, "MJL4281A", 54, 28, 0, {1: "PB1", 2: "VPRE", 3: "PE1"}, "", "C223587"),
        ("R21", R, "0.22R 3W", 55, 36, 0, {1: "PE1", 2: "E"}),
        ("R22", R, "4.7R", 64, 28, 90, {1: "DRVE", 2: "PB2"}),
        ("Q4", NPN, "MJL4281A", 74, 28, 0, {1: "PB2", 2: "VPRE", 3: "PE2"}, "", "C223587"),
        ("R23", R, "0.22R 3W", 75, 36, 0, {1: "PE2", 2: "E"}),
        ("R24", R, "4.7R", 84, 28, 90, {1: "DRVE", 2: "PB3"}),
        ("Q5", NPN, "MJL4281A", 94, 28, 0, {1: "PB3", 2: "VPRE", 3: "PE3"}, "", "C223587"),
        ("R25", R, "0.22R 3W", 95, 36, 0, {1: "PE3", 2: "E"}),
        ("R26", R, "4.7R", 104, 28, 90, {1: "DRVE", 2: "PB4"}),
        ("Q6", NPN, "MJL4281A", 114, 28, 0, {1: "PB4", 2: "VPRE", 3: "PE4"}, "", "C223587"),
        ("R27", R, "0.22R 3W", 115, 36, 0, {1: "PE4", 2: "E"}),
        ("R28", R, "100R", 30, 34, 0, {1: "DRVE", 2: "E"}),
        ("D2", D, "1N4007", 20, 34, 270, {1: "DRVE", 2: "E"}),
        ("R29", R, "0.1R 5W 5%", 128, 46, 90, {1: "E", 2: "CGND"}),
        ("C24", CP, "100uF/250V", 138, 56, 0, {1: "CGND", 2: "GND"}),
        ("D3", D, "UF5408", 146, 56, 270, {1: "CGND", 2: "GND"}),
        ("J3", "LabPSU:Output_Terminals", "OUTPUT + / -", 158, 56, 0, {1: "CGND", 2: "GND"}),
        # down-programmer: conducts when the control loop pulls DRV below ground
        ("R30", R, "68R", 24, 54, 0, {1: "CGND", 2: "DP_E"}),
        ("Q7", PNP, "MJE15033", 24, 66, 180, {1: "DP_B", 3: "DP_E", 2: "DP_C"}, "Package_TO_SOT_THT:TO-220-3_Vertical"),
        ("R31", R, "100R", 36, 66, 90, {1: "DP_K", 2: "DRV"}),
        ("D13", D, "1N4148W", 30, 66, 0, {1: "DP_K", 2: "DP_B"}),
        ("R32", R, "470R 10W", 24, 78, 0, {1: "DP_C", 2: "GND"}),
        # switched bleeder on VPRE, driven across isolation by the fold-back comparator
        ("R33", R, "1k 10W", 80, 56, 0, {1: "VPRE", 2: "BLD"}),
        ("Q8", NMOS, "IRFP4229", 79, 68, 0, {1: "BG", 2: "BLD", 3: "GND"}, "Package_TO_SOT_THT:TO-247-3_Vertical", "C386339"),
        ("R34", R, "10k", 68, 76, 0, {1: "BG", 2: "GND"}),
        ("D4", DZ, "15V", 60, 76, 270, {1: "BG", 2: "GND"}),
        ("U4", "Isolator:PC817", "PC817C", 52, 66, 0, {1: "BLEED_A", 2: "BLEED_K", 3: "BG", 4: "OPTO_C"},
         "Package_DIP:DIP-4_W7.62mm", "C52098316"),
        ("R35", R, "4.7k", 62, 56, 0, {1: "+12V", 2: "OPTO_C"}),
    ],
    "control": [
        # error amplifiers (diode OR onto DRV) and base current source
        ("U5", "LabPSU:Dual_OpAmp", "OPA2192", 56, 28, 0,
         {1: "CV_O", 2: "CV_M", 3: "CV_SUM", 4: "-12F", 5: "ISET", 6: "CC_M", 7: "CC_O", 8: "+12F"},
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "C110074"),
        ("R36", R, "19.6k 0.1%", 34, 16, 90, {1: "VSET", 2: "CV_SUM"}),
        ("R37", R, "120k 0.1%", 10, 24, 0, {1: "GND", 2: "FB1"}),
        ("R38", R, "120k 0.1%", 10, 33, 0, {1: "FB1", 2: "FB2"}),
        ("R39", R, "120k 0.1%", 18, 24, 0, {1: "FB2", 2: "FB3"}),
        ("R40", R, "120k 0.1%", 18, 33, 0, {1: "FB3", 2: "CV_SUM"}),
        ("R41", R, "1k", 38, 26, 0, {1: "CV_M", 2: "CGND"}),
        ("C25", C, "220pF", 46, 16, 90, {1: "DRV", 2: "CV_M"}),
        ("C37", C, "220pF/250V", 22, 30, 0, {1: "CV_SUM", 2: "GND"}),     # lead across the 480k sense chain
        ("D5", D, "1N4148W", 74, 22, 0, {1: "CV_K", 2: "DRV"}),
        ("R42", R, "1k", 68, 18, 90, {1: "CV_O", 2: "CV_K"}),
        ("R43", R, "154k 0.1%", 30, 44, 90, {1: "ISET_D", 2: "ISET"}),
        ("R44", R, "10k 0.1%", 38, 50, 0, {1: "ISET", 2: "CGND"}),
        ("R45", R, "1k", 46, 44, 90, {1: "E", 2: "CC_M"}),
        ("C26", C, "1nF", 56, 44, 90, {1: "DRV", 2: "CC_M"}),
        ("D6", D, "1N4148W", 74, 36, 0, {1: "CC_K", 2: "DRV"}),
        ("R46", R, "1k", 68, 40, 90, {1: "CC_O", 2: "CC_K"}),
        ("Q9", "Transistor_BJT:Q_PNP_BEC", "MMBT5401", 92, 16, 180, {1: "IB", 2: "IE", 3: "DRV"}, "Package_TO_SOT_SMD:SOT-23"),
        ("R47", R, "220R", 90, 6, 0, {1: "+12F", 2: "IE"}),
        ("D7", D, "1N4148W", 102, 6, 270, {2: "+12F", 1: "IB_M"}),
        ("D8", D, "1N4148W", 102, 15, 270, {2: "IB_M", 1: "IB"}),
        ("R48", R, "10k", 102, 26, 0, {1: "IB", 2: "CGND"}),
        ("D9", DZ, "4.7V", 90, 32, 270, {1: "CGND", 2: "CLAMP"}),
        ("D10", D, "1N4148W", 90, 42, 270, {2: "CLAMP", 1: "DRV"}),
        ("C27", C, "100nF", 108, 36, 0, {1: "+12F", 2: "CGND"}),
        ("C28", C, "100nF", 116, 36, 0, {1: "CGND", 2: "-12F"}),
        # DAC
        ("U6", "Analog_DAC:DAC80502", "DAC80502", 24, 66, 0,
         {1: "+5F", 2: "VSET", 3: "CGND", 4: "CGND", 5: "+5F", 6: "SCL_F", 7: "CGND", 8: "SDA_F", 9: "ISET_D", 10: "DREF"},
         "Package_SON:Texas_DRX_WSON-10_2.5x2.5mm_P0.5mm", "C1880990"),
        ("C29", C, "150nF", 40, 64, 0, {1: "DREF", 2: "CGND"}),
        ("C30", C, "100nF", 10, 56, 0, {1: "+5F", 2: "CGND"}),
        # readback
        ("U7", "LabPSU:Dual_OpAmp", "OPA2192", 76, 70, 0,
         {1: "VMON", 2: "VM_N", 3: "CGND", 4: "-12F", 5: "E", 6: "IM_N", 7: "IMON", 8: "+12F"},
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "C110074"),
        ("R49", R, "120k 0.1%", 52, 60, 0, {1: "GND", 2: "VM1"}),
        ("R50", R, "120k 0.1%", 52, 69, 0, {1: "VM1", 2: "VM2"}),
        ("R51", R, "120k 0.1%", 60, 60, 0, {1: "VM2", 2: "VM3"}),
        ("R52", R, "120k 0.1%", 60, 69, 0, {1: "VM3", 2: "VM_N"}),
        ("R53", R, "10k 0.1%", 74, 58, 90, {1: "VM_N", 2: "VMON"}),
        ("R54", R, "1k 0.1%", 66, 82, 0, {1: "IM_N", 2: "CGND"}),
        ("R55", R, "7.5k 0.1%", 78, 84, 90, {1: "IM_N", 2: "IMON"}),
        ("R56", R, "1k", 92, 64, 90, {1: "VMON", 2: "AIN0"}),
        ("R57", R, "1k", 92, 74, 90, {1: "IMON", 2: "AIN1"}),
        ("C31", C, "100nF", 108, 56, 0, {1: "+12F", 2: "CGND"}),
        ("C32", C, "100nF", 116, 56, 0, {1: "CGND", 2: "-12F"}),
        ("U8", "Analog_ADC:ADS1115IDGS", "ADS1115", 110, 72, 0,
         {1: "+5F", 2: "NC", 3: "CGND", 4: "AIN0", 5: "AIN1", 6: "VPS", 7: "CGND", 8: "+5F", 9: "SDA_F", 10: "SCL_F"},
         "Package_SO:TSSOP-10_3x3mm_P0.5mm", "C37593"),
        ("C33", C, "100nF", 124, 62, 0, {1: "+5F", 2: "CGND"}),
        # fold-back: pass voltage above ~20 V pulls the current set-point to 1/3 and switches the bleeder on
        ("R58", R, "100k", 10, 86, 0, {1: "VPRE", 2: "VPM"}),
        ("R59", R, "100k", 10, 95, 0, {1: "VPM", 2: "VPS"}),
        ("R60", R, "10k", 10, 106, 0, {1: "VPS", 2: "CGND"}),
        ("D11", DZ, "5.1V", 18, 106, 270, {1: "VPS", 2: "CGND"}),
        ("R61", R, "43k", 28, 92, 0, {1: "+5F", 2: "VREF20"}),
        ("R62", R, "10k", 28, 102, 0, {1: "VREF20", 2: "CGND"}),
        ("U9", "LabPSU:Dual_Comparator", "LM393", 48, 98, 0,
         {1: "FOLD", 2: "VPS", 3: "VREF60", 4: "CGND", 5: "VREF20", 6: "VPS", 7: "BLEED_K", 8: "+5F"},
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "C7955"),
        ("R73", R, "7.5k", 36, 92, 0, {1: "+5F", 2: "VREF60"}),     # fold-back above ~60 V across the pass stage
        ("R74", R, "10k", 36, 102, 0, {1: "VREF60", 2: "CGND"}),
        ("R63", R, "4.3k", 66, 94, 90, {1: "FOLD", 2: "ISET"}),
        ("R64", R, "1k", 66, 104, 0, {1: "+5F", 2: "BLEED_A"}),
        ("C34", C, "100nF", 38, 108, 0, {1: "+5F", 2: "CGND"}),
        # isolated I2C to the front panel
        ("U10", "Isolator:ISO1540", "ISO1540", 136, 96, 0,
         {1: "+5F", 2: "SDA_F", 3: "SCL_F", 4: "CGND", 5: "GNDD", 6: "SCL_M", 7: "SDA_M", 8: "+5D"},
         "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "C179739"),
        ("R65", R, "4.7k", 120, 86, 0, {1: "+5F", 2: "SDA_F"}),
        ("R66", R, "4.7k", 126, 86, 0, {1: "+5F", 2: "SCL_F"}),
        ("R67", R, "4.7k", 146, 86, 0, {1: "+5D", 2: "SDA_M"}),
        ("R68", R, "4.7k", 152, 86, 0, {1: "+5D", 2: "SCL_M"}),
        ("C35", C, "100nF", 126, 110, 0, {1: "+5F", 2: "CGND"}),
        ("C36", C, "100nF", 146, 110, 0, {1: "+5D", 2: "GNDD"}),
        # front panel: isolated 5 V, CH552G, USB-C, OLED
        ("PS4", "LabPSU:B1212S", "B1212S-1W", 10, 150, 0, {1: "GND", 2: "+12V", 3: "GNDD", 4: "ISO12"}),
        ("C38", C, "4.7uF/25V", 20, 150, 0, {1: "+12V", 2: "GND"}),
        ("C39", C, "2.2uF/25V", 30, 150, 0, {1: "ISO12", 2: "GNDD"}),
        ("R75", R, "1.5k", 40, 150, 0, {1: "ISO12", 2: "GNDD"}, "Resistor_SMD:R_1206_3216Metric"),
        ("U12", "Regulator_Linear:L78L05_SOT89", "78L05", 50, 150, 0, {3: "ISO12", 2: "GNDD", 1: "REG5"}),
        ("C40", C, "10uF/16V", 60, 150, 0, {1: "REG5", 2: "GNDD"}),
        ("D14", DS, "SS14", 70, 150, 180, {2: "REG5", 1: "+5D"}),
        ("D15", DS, "SS14", 70, 160, 180, {2: "VUSB", 1: "+5D"}),
        ("J5", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", 10, 170, 0,
         {"A4": "VUSB", "A9": "VUSB", "B4": "VUSB", "B9": "VUSB", "A1": "GNDD", "A12": "GNDD", "B1": "GNDD",
          "B12": "GNDD", "SH": "GNDD", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP",
          "A7": "USB_DM", "B7": "USB_DM", "A8": "NC", "B8": "NC"}),
        ("R76", R, "5.1k", 30, 170, 0, {1: "CC1", 2: "GNDD"}),
        ("R77", R, "5.1k", 36, 170, 0, {1: "CC2", 2: "GNDD"}),
        ("U13", "LabPSU:CH552G", "CH552G", 60, 175, 0,
         {1: "NC", 2: "NC", 3: "NC", 4: "NC", 5: "NC", 6: "NC", 7: "NC", 8: "NC", 9: "NC", 10: "SCL_M", 11: "SDA_M",
          12: "USB_DP", 13: "USB_DM", 14: "GNDD", 15: "+5D", 16: "V33"}),
        ("C41", C, "10uF/16V", 80, 170, 0, {1: "+5D", 2: "GNDD"}),
        ("C42", C, "100nF", 86, 170, 0, {1: "+5D", 2: "GNDD"}),
        ("C43", C, "100nF", 92, 170, 0, {1: "V33", 2: "GNDD"}),
        ("R78", R, "10k", 80, 185, 0, {1: "V33", 2: "BOOT"}),
        ("SW1", "Switch:SW_Push", "BOOT", 90, 185, 0, {1: "BOOT", 2: "USB_DP"}),
        ("J4", "LabPSU:OLED_Header", "OLED GND VCC SCL SDA", 110, 175, 0,
         {1: "GNDD", 2: "+5D", 3: "SCL_M", 4: "SDA_M"}, "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"),
    ],
}


# ------------------------------------------------------------------ one function per sheet
def _refs(spec):
    out = []
    for item in spec.split():
        if "-" in item:
            a, b = item.split("-")
            p = a.rstrip("0123456789")
            out += ["%s%d" % (p, i) for i in range(int(a[len(p):]), int(b[len(p):]) + 1)]
        else:
            out.append(item)
    return out


# sheet: (title, parts, position tweaks {ref: (dx, dy)})
_GROUPS = {
    "mains": ("Mains: rectifier and bulk capacitors", "J1 F1 BR1 C1 C2 R1 R2", {}),
    "supplies": ("Auxiliary and isolated supplies", "J2 F2 RV1 PS1 C3 PS2 C4-C8 PS3 U1 C9 C10 R69 D12 R70 R72 U11",
                 {r: (0, 20) for r in ("J2", "F2", "RV1", "PS1", "C3")}),
    "prereg_control": ("Pre-regulator control: TL494, sense, compensation, current limit", "U2 R3-R16 R71 C11-C18", {}),
    "prereg_power": ("Pre-regulator power stage: driver, MOSFET, diode, LC", "U3 C19-C23 R17-R19 Q1 D1 L1", {}),
    "pass_stage": ("Linear pass stage and current shunt", "Q2-Q6 R20-R29 D2", {}),
    "output": ("Output: terminals, down-programmer, VPRE bleeder", "C24 D3 J3 R30-R35 Q7 Q8 D4 U4 D13",
               {r: (-40, 0) for r in ("C24", "D3", "J3")}),
    "cv_cc": ("Analog CV / CC loops and base current source", "U5 R36-R48 C25-C28 C37 D5-D10 Q9", {}),
    "foldback": ("Fold-back and bleeder trigger", "R58-R64 R73 R74 D11 U9 C34", {}),
    "digital": ("Set-point DAC, readback, ADC, isolated I2C", "U6 U7 U8 U10 C29-C33 C35 C36 R49-R57 R65-R68", {}),
    "panel": ("Front panel: isolated 5 V, CH552G, USB-C, OLED", "PS4 U12 U13 J4 J5 C38-C43 D14 D15 R75-R78 SW1", {}),
}
_all = {p[0]: p for parts in SHEETS.values() for p in parts}
assert sorted(_all) == sorted(r for _, spec, _t in _GROUPS.values() for r in _refs(spec)), "every part on exactly one sheet"

TITLES, SHEETS = {}, {}
for _name, (_title, _spec, _tweak) in _GROUPS.items():
    TITLES[_name] = _title
    _parts = []
    for _r in _refs(_spec):
        p = list(_all[_r])
        dx, dy = _tweak.get(_r, (0, 0))
        p[3], p[4] = p[3] + dx, p[4] + dy
        _parts.append(p)
    _mx, _my = min(p[3] for p in _parts), min(p[4] for p in _parts)
    for p in _parts:
        p[3], p[4] = p[3] - _mx + 8, p[4] - _my + 6
    SHEETS[_name] = [tuple(p) for p in _parts]

# a signal used on more than one sheet is a sheet pin
_use = {}
for _name, _parts in SHEETS.items():
    for p in _parts:
        for _net in p[6].values():
            if _net != "NC" and _net not in RAILS:
                _use.setdefault(_net, set()).add(_name)
HIER = {n: [net for net, s in _use.items() if n in s and len(s) > 1] for n in SHEETS}
FLAGS = {"mains": ["VBUS"], "supplies": ["GND", "+12V", "+12F", "-12F", "CGND"], "prereg_power": ["VPRE"],
         "panel": ["+5D", "GNDD", "ISO12"]}
