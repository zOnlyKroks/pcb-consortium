"""HeartBlinkyV2 design truth: pin -> net map for every part (checked against the schematic netlist).

LED matrix: 30 LEDs = 5 rows (P-FET high side, ROWr) x 6 columns (GPIO sink through 330 R, Kc).
LED Dk (k = 1..30):  idx = k-1, row = idx // 6, col = idx % 6.
"""

NETS = {
    # USB-C + ESD + CC resistors
    "J1": {"A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP",
           "A7": "USB_DN", "B7": "USB_DN", "A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "SH": "GND"},
    "U2": {"1": "USB_DN", "6": "USB_DN", "3": "USB_DP", "4": "USB_DP", "5": "VBUS", "2": "GND"},
    "R1": {"1": "CC1", "2": "GND"}, "R2": {"1": "CC2", "2": "GND"},
    "C1": {"1": "VBUS", "2": "GND"},
    # charger
    "U3": {"1": "CHRG_N", "2": "GND", "3": "VBAT", "4": "VBUS", "5": "PROG"},
    "R3": {"1": "PROG", "2": "GND"},
    "R4": {"1": "VBUS", "2": "CHRG_LED"}, "D32": {"2": "CHRG_LED", "1": "CHRG_N"},
    # battery, power switch, VBUS -> VDD diode
    "J2": {"1": "VBAT", "2": "GND"},
    "C2": {"1": "VBAT", "2": "GND"},
    "SW1": {"1": "VBAT", "2": "VDD"},
    "D31": {"2": "VBUS", "1": "VDD"},
    "C3": {"1": "VDD", "2": "GND"},
    # MCU
    "U1": {"16": "VDD", "15": "GND", "17": "USB_DN", "18": "USB_DP", "20": "VBUS_DET", "19": "IO18", "4": "NRST",
           "5": "TOUCH_PIN", "6": "BTN",
           "7": "C0", "8": "C1", "9": "C2", "10": "C3", "11": "C4", "12": "C5",
           "13": "G0", "14": "G1", "1": "G2", "2": "G3", "3": "G4"},
    "C4": {"1": "VDD", "2": "GND"},
    "R5": {"1": "VDD", "2": "BOOT_R"},
    "SW2": {"1": "BOOT_R", "2": "BOOT_R", "3": "USB_DP", "4": "USB_DP"},
    "SW3": {"1": "BTN", "2": "BTN", "3": "GND", "4": "GND"},
    "R6": {"1": "TOUCH_PAD", "2": "TOUCH_PIN"}, "TP3": {"1": "TOUCH_PAD"},
    "R7": {"1": "VBUS", "2": "VBUS_DET"}, "R8": {"1": "VBUS_DET", "2": "GND"},
    "TP1": {"1": "NRST"}, "TP2": {"1": "IO18"},
}

for r in range(5):
    NETS[f"Q{r+1}"] = {"1": f"G{r}", "2": "VDD", "3": f"ROW{r}"}
for c in range(6):
    NETS[f"R{9+c}"] = {"1": f"K{c}", "2": f"C{c}"}
for k in range(1, 31):
    idx = k - 1
    NETS[f"D{k}"] = {"2": f"ROW{idx // 6}", "1": f"K{idx % 6}"}      # pin 2 = anode, pin 1 = cathode
