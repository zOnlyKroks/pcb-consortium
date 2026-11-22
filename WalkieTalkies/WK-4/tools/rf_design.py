"""WK-4 RF design truth (values + where they come from).  Frequency 446.1 MHz (PMR446), Vdd 3.3 V.

SOURCES
  AN648 rev 0.6 Table 5 "Class-E Match, Switched TX/RX Board", 460 MHz row, VDD = 3.3 V, wire-wound inductors.
  Used unchanged at 446 MHz (3 % lower frequency; verify in ngspice, tune on the first board).
  Topology = AN648 Figure 3 (read from the PDF):
     TX pin -- Lchoke -- VDD;  TX -- C0 -- L0 -- A(CM shunt) -- LM1 -- B(CM1 shunt) -- LM2 -- CC3 -> PA
     RX: antenna side -- CC1 -- N;  N -- CR2 -- RXp;  N -- LR2 -- RXn;  RXp -- LR1 -- RXn;  RXn -- CR1 -- GND
  AN648 4.x: the RF switch sits in the middle of the low-pass filter: half before, half after (3rd-order TEE + 3rd-order PI).

  RFM01U7P: Toshiba datasheet 2014-03-01 test fixture (520 MHz, 50 ohm both sides) scaled by 520/446 = 1.166
  (same reactances at 446 MHz).  Curves in the datasheet: Po ~0.5 W at Vds 4.5 V (Pi 0.1 W).
"""

# --- Si4463 TX network (AN648 Table 5, 460 MHz) ---
TX = dict(Lchoke="220n", L0="30n", C0="8.2p", CM="13p", LM1="27n", CM1="9.1p", LM2="22n")
# --- Si4463 RX balun (AN648 Table 5, 460 MHz) ---
RX = dict(LR1="56n", LR2="51n", CR1="3.9p", CR2="2.2p")
# --- PA input network (fixture C5 C1 C2 L1, scaled x1.166) ---
# fixture: C5 -> (C1 || C2 = 25 pF shunt at one node) -> L1 series -> gate.  25 pF * 1.166 = 29 pF -> 27 pF
PA_IN = dict(CIN_DC="1n", C1="27p", L1="6.8n")
# --- PA gate bias / stabilisation (fixture L3 R1 C7 C8 R2 C11; TXRAMP -> divider) ---
PA_BIAS = dict(Rtop="2.2k", Rbot="2.7k", L3="100n", Cb1="10n", Cb2="100p", R2="51", C11="1n")
# --- PA drain (fixture L4 C9 C10 L2 C3 C4 C6, scaled) ---
# fixture: drain -> L2 series -> (C3 || C4 = 15 pF shunt) -> C6.  15 pF * 1.166 = 17.5 pF -> 18 pF
PA_OUT = dict(L4="270n", C9="10u", C10="10n", L2="6.8n", C3="18p", C6="1n")
# --- harmonic filter before the switch: 7th-order Chebyshev 0.1 dB, fc 500 MHz, 50 ohm (C-L-C-L-C-L-C) ---
LPF_PRE = dict(C1="7.5p", L2="22n", C3="13p", L4="24n", C5="13p", L6="22n", C7="7.5p")
# --- after the switch (AN648: re-generated switch harmonics): 3rd-order PI Chebyshev 0.1 dB, fc 500 MHz ---
LPF_POST = dict(C1="6.8p", L2="18n", C3="6.8p")
# DC blocks around the PE4259 (all RF pins need them)
CBLOCK = "100p"
