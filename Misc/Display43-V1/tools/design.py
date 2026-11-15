"""Display43-V1 design truth: pin -> net for every part (checked against the schematic netlist).

FPC = pinout of the RGB_FPC connector on LCSC C7380512 (LCKFB 4.3in RGB screen module), read from LCKFB's
OSHWHub schematic "RGB_800X480" (user screenshot 2026-11-13). Straight FFC: our pin N = module pin N.
"""

FPC = {1: "CT_SDA", 2: "CT_SCL", 3: "CT_INT", 4: "CT_RST", 5: "MOSI", 6: "MISO", 7: "SCK", 8: "CS",
       9: "DE", 10: "VSYNC", 11: "HSYNC", 12: "PCLK", 13: "B7", 14: "B6", 15: "B5", 16: "B4", 17: "B3",
       18: "GND", 19: "GND", 20: "GND", 21: "G7", 22: "G6", 23: "G5", 24: "G4", 25: "G3", 26: "G2",
       27: "GND", 28: "GND", 29: "R7", 30: "R6", 31: "R5", 32: "R4", 33: "R3",
       34: "GND", 35: "GND", 36: "GND", 37: "GND", 38: "BLK", 39: "GND", 40: "5V"}

# FPC signal -> net name on our board, and the ESP32-S3 GPIO that drives it.
SIG = {"CT_SDA": ("TP_SDA", 4), "CT_SCL": ("TP_SCL", 5), "CT_INT": ("TP_INT", 6), "CT_RST": ("TP_RST", 7),
       "DE": ("LCD_DE", 15), "VSYNC": ("LCD_VSYNC", 16), "HSYNC": ("LCD_HSYNC", 17), "PCLK": ("LCD_PCLK", 18),
       "B7": ("LCD_B7", 8), "B6": ("LCD_B6", 9), "B5": ("LCD_B5", 10), "B4": ("LCD_B4", 11), "B3": ("LCD_B3", 12),
       "G7": ("LCD_G7", 13), "G6": ("LCD_G6", 14), "G5": ("LCD_G5", 21), "G4": ("LCD_G4", 47), "G3": ("LCD_G3", 48),
       "G2": ("LCD_G2", 38),
       "R7": ("LCD_R7", 39), "R6": ("LCD_R6", 40), "R5": ("LCD_R5", 41), "R4": ("LCD_R4", 42), "R3": ("LCD_R3", 2),
       "BLK": ("LCD_BLK", 1)}
# ESP32-S3-WROOM-1 pin number of each GPIO (KiCad RF_Module symbol)
PIN = {4: "4", 5: "5", 6: "6", 7: "7", 15: "8", 16: "9", 17: "10", 18: "11", 8: "12", 9: "17", 10: "18", 11: "19",
       12: "20", 13: "21", 14: "22", 21: "23", 47: "24", 48: "25", 38: "31", 39: "32", 40: "33", 41: "34",
       42: "35", 2: "38", 1: "39"}

NETS = {
    "J1": {"A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USB_DP",
           "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN", "A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND",
           "SH": "GND"},
    "R1": {"1": "CC1", "2": "GND"}, "R2": {"1": "CC2", "2": "GND"},
    "C1": {"1": "VBUS", "2": "GND"}, "C2": {"1": "VBUS", "2": "GND"},
    "U2": {"3": "VBUS", "1": "GND", "2": "+3V3"},
    "C3": {"1": "+3V3", "2": "GND"}, "C4": {"1": "+3V3", "2": "GND"}, "C5": {"1": "+3V3", "2": "GND"},
    "D1": {"2": "LED_A", "1": "GND"}, "R4": {"1": "+3V3", "2": "LED_A"},
    "U1": {"2": "+3V3", "1": "GND", "40": "GND", "41": "GND", "3": "EN", "27": "IO0", "13": "USB_DN", "14": "USB_DP"},
    "R3": {"1": "+3V3", "2": "EN"}, "C7": {"1": "EN", "2": "GND"},
    "SW1": {"1": "GND", "2": "GND", "3": "EN", "4": "EN"},
    "SW2": {"1": "GND", "2": "GND", "3": "IO0", "4": "IO0"},
    "C6": {"1": "+3V3", "2": "GND"}, "C8": {"1": "+3V3", "2": "GND"}, "C9": {"1": "VBUS", "2": "GND"},
    "J2": {str(p): ("GND" if n == "GND" else "VBUS" if n == "5V" else SIG[n][0] if n in SIG else f"NC_{n}")
           for p, n in FPC.items()},
}
NETS["J2"]["41"] = "GND"
NETS["J2"]["42"] = "GND"
for sig, (net, gpio) in SIG.items():
    NETS["U1"][PIN[gpio]] = net
