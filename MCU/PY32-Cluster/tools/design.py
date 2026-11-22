"""PY32 cluster design tables: pin maps (checked against the Puya datasheets), parts, connector pinout.

Node   PY32F002BF15U6TR  QFN-20 3x3 P0.4  (datasheet table 3-2, QFN20 column; EP not in the pin table -> GND)
Ctrl   PY32F030K28U6TR   QFN-32 5x5 P0.5  (datasheet table 4-2, "QFN32 K2" column: pin 1 VCC, 16 VSS, 17 PB2)
Host   PY32F072C1BT6     LQFP-48          (datasheet pin table, "LQFP48 C1" column)
"""

# ------------------------------------------------------------------ chips: number -> (pin name, electrical type)
IO = "bidirectional"
PWR = "power_in"

NODE_CHIP = {
    1: ("PC0/NRST", IO), 2: ("PC1", IO), 3: ("PB7", IO), 4: ("VSS", PWR), 5: ("PB6/SWDIO", IO), 6: ("VCC", PWR),
    7: ("PB5", IO), 8: ("PB4/SDA", IO), 9: ("PB3/SCL", IO), 10: ("PB2", IO), 11: ("PB1", IO), 12: ("PB0", IO),
    13: ("PA0", IO), 14: ("PA1", IO), 15: ("PA2/SWCLK", IO), 16: ("PA3", IO), 17: ("PA4", IO), 18: ("PA5", IO),
    19: ("PA6", IO), 20: ("PA7", IO), 21: ("EP", "passive"),
}
CTRL_CHIP = {
    1: ("VCC", PWR), 2: ("PF0", IO), 3: ("PF1", IO), 4: ("PF2/NRST", IO), 5: ("PF3", IO), 6: ("PA0", IO),
    7: ("PA1", IO), 8: ("PA2", IO), 9: ("PA3", IO), 10: ("PA4/SPI_NSS", IO), 11: ("PA5/SPI_SCK", IO),
    12: ("PA6/SPI_MISO", IO), 13: ("PA7/SPI_MOSI", IO), 14: ("PB0", IO), 15: ("PB1", IO), 16: ("VSS", PWR),
    17: ("PB2", IO), 18: ("PA8", IO), 19: ("PA9", IO), 20: ("PA10", IO), 21: ("PA11", IO), 22: ("PA12", IO),
    23: ("PA13/SWDIO", IO), 24: ("PA14/SWCLK", IO), 25: ("PA15", IO), 26: ("PB3", IO), 27: ("PB4", IO),
    28: ("PB5", IO), 29: ("PB6/I2C_SCL", IO), 30: ("PB7/I2C_SDA", IO), 31: ("PF4/BOOT0", IO), 32: ("PB8", IO),
    33: ("EP", "passive"),
}
HOST_CHIP = {
    1: ("PF9", IO), 2: ("PC13", IO), 3: ("PC14", IO), 4: ("PC15", IO), 5: ("PF0/OSC_IN", IO),
    6: ("PF1/OSC_OUT", IO), 7: ("PF2/NRST", IO), 8: ("VSSA", PWR), 9: ("VCCA", PWR), 10: ("PA0", IO),
    11: ("PA1", IO), 12: ("PA2", IO), 13: ("PA3", IO), 14: ("PA4", IO), 15: ("PA5/SPI1_SCK", IO),
    16: ("PA6/SPI1_MISO", IO), 17: ("PA7/SPI1_MOSI", IO), 18: ("PB0", IO), 19: ("PB1", IO), 20: ("PB2", IO),
    21: ("PB10", IO), 22: ("PB11", IO), 23: ("VSS", PWR), 24: ("VCC", PWR), 25: ("PB12", IO), 26: ("PB13", IO),
    27: ("PB14", IO), 28: ("PB15", IO), 29: ("PA8", IO), 30: ("PA9/USART1_TX", IO), 31: ("PA10/USART1_RX", IO),
    32: ("PA11/USB_DM", IO), 33: ("PA12/USB_DP", IO), 34: ("PA13/SWDIO", IO), 35: ("PF5", IO), 36: ("PF6", IO),
    37: ("PA14/SWCLK", IO), 38: ("PA15", IO), 39: ("PB3", IO), 40: ("PB4", IO), 41: ("PB5", IO), 42: ("PB6", IO),
    43: ("PB7", IO), 44: ("PF8/BOOT0", IO), 45: ("PB8", IO), 46: ("PB9", IO), 47: ("VSS", PWR), 48: ("VCC", PWR),
}

# ------------------------------------------------------------------ net assignment
# node (one instance of node.kicad_sch); N/E/S/W are the 4x4 torus mesh links
NODE_NET = {1: "NRST", 5: "SWDIO", 15: "SWCLK", 7: "SYNC", 8: "SDA", 9: "SCL", 13: "N", 14: "E", 16: "S", 17: "W",
            18: "LED", 6: "+3V3", 4: "GND", 21: "GND"}
NODE_NC = [2, 3, 10, 11, 12, 19, 20]

# card controller: 16 SWDIO lines in node order 0..15 (node k = row k//4, column k%4)
CTRL_SWDIO = [2, 3, 5, 6, 7, 8, 9, 17, 19, 20, 21, 22, 25, 26, 27, 28]
CTRL_NET = {1: "+3V3", 16: "GND", 33: "GND", 4: "C_NRST", 23: "C_SWDIO", 24: "C_SWCLK",
            10: "CS#", 11: "SCK", 12: "MISO_C", 13: "MOSI", 14: "SYNC", 15: "CLED", 18: "N_SWCLK", 32: "N_NRST",
            29: "SCL", 30: "SDA", 31: "BOOT0"}
CTRL_NET.update({p: "SWDIO%d" % k for k, p in enumerate(CTRL_SWDIO)})

# card <-> backplane connector, 2x6 2.54 mm.  Pin k and 13-k are the two ends of a 180-degree turn: power maps onto
# power (5V<->5V, GND<->GND) if a card is ever plugged in reversed.
SLOT = {1: "+5V", 2: "GND", 3: "SCK", 4: "CS#", 5: "MISO", 6: "C_NRST", 7: "GND", 8: "C_SWDIO", 9: "C_SWCLK",
        10: "MOSI", 11: "GND", 12: "+5V"}

# backplane host
HOST_SWDIO = [18, 19, 20, 21, 22, 25, 26, 27, 28, 39, 40, 41, 42, 43, 45, 46]      # slot 0..15
HOST_NET = {24: "+3V3", 48: "+3V3", 9: "+3V3", 23: "GND", 47: "GND", 8: "GND",
            5: "OSC_IN", 6: "OSC_OUT", 7: "NRST", 44: "BOOT0", 32: "USB_DM", 33: "USB_DP", 38: "USB_PU",
            34: "H_SWDIO", 37: "H_SWCLK", 30: "H_TX", 31: "H_RX", 2: "CARD_NRST", 3: "HLED",
            10: "A0", 11: "A1", 12: "A2", 13: "A3", 14: "CS_EN#", 15: "SCK_H", 16: "MISO", 17: "MOSI_H",
            29: "C_SWCLK_H"}
HOST_NET.update({p: "C_SWDIO%d" % k for k, p in enumerate(HOST_SWDIO)})
HOST_NC = [1, 4, 35, 36]
