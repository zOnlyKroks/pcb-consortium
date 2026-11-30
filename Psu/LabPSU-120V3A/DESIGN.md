```mermaid
flowchart TB
    %% Thick arrows: power path.  Thin arrows: signals and control.  Dotted arrows: supply rails.

    MAINS(["230 V mains"]) ==> PRI["Off board<br/>fuse, 2-pole switch, soft start, earth"]
    PRI ==> XFMR["Toroid, 800 VA<br/>2 x 55 V in series"]

    subgraph POWER["Power path (GND)"]
        direction TB
        BR["J1, F1 8 A, BR1 GBJ2510<br/>bridge rectifier"]
        BULK["Bulk bank 8 x 680 uF 250 V<br/>VBUS about 145 to 180 V"]
        BUCK["Buck, 100 kHz<br/>Q1 IRFP4229, D1 SiC, L1 390 uH<br/>C22 680 uF"]
        PASS["Linear pass stage<br/>Q2 driver, Q3 to Q5 MJL4281A"]
        SHUNT["R29 current shunt, 0.1 ohm"]
        COUT["C24 output capacitor"]
        RELAY["K1 output relay<br/>in the OUT- lead"]
        OUT(["J3 output<br/>0 to 120 V, 3 A"])
        BLEED["Switched bleeder on VPRE<br/>Q8, R33"]
        DOWN["Down-programmer<br/>Q7, R32"]
    end

    XFMR ==> BR ==> BULK ==>|VBUS| BUCK ==>|VPRE| PASS ==> SHUNT ==>|OUT+| COUT ==> RELAY ==> OUT
    BUCK ==> BLEED
    COUT ==> DOWN

    subgraph PREREG["Pre-regulator control (GND)"]
        direction TB
        PWM["U2 TL494<br/>holds VPRE = VOUT + 10 V<br/>6 A cycle-by-cycle limit"]
        GATE["U3 UCC27714<br/>high-side gate driver"]
    end

    BULK -->|"input current, R14"| PWM
    PASS -->|"VPRE and VOUT sense"| PWM
    PWM -->|PWM| GATE -->|gate| BUCK

    subgraph FLOAT["Floating control (CGND = OUT+)"]
        direction TB
        DAC["U6 MCP4728 DAC<br/>VSET, ISET"]
        CVCC["U5 TPA2672<br/>analog CV and CC loops<br/>Q9 3 mA current source"]
        MON["U7 TPA2672<br/>voltage and current monitors"]
        ADC["U8 ADS1115 ADC"]
        FOLD["U9 LM393<br/>current fold-back and bleeder trigger"]
        OVP["U14 LM393 and Q10, Q11<br/>over-voltage latch"]
    end

    DAC -->|"VSET, ISET"| CVCC
    CVCC -->|DRV| PASS
    CVCC -->|DRV| DOWN
    SHUNT -->|current| CVCC
    OUT -->|"voltage sense"| CVCC
    SHUNT -->|current| MON
    OUT -->|voltage| MON
    MON -->|"VMON, IMON"| ADC
    PASS -->|"pass voltage VPS"| ADC
    PASS -->|VPS| FOLD
    FOLD -->|"lower ISET"| CVCC
    FOLD -->|"U4 opto"| BLEED
    DAC -->|VSET| OVP
    MON -->|VMON| OVP
    PASS -->|VPS| OVP
    OVP -->|"U15 opto: disable"| GATE

    ISO["U10 ISO1540<br/>I2C isolator"]
    DAC <-->|I2C| ISO
    ADC <-->|I2C| ISO

    subgraph PANEL["Front panel (GNDD, isolated)"]
        direction TB
        MCU["U16 AT32F415"]
        UI["ENC1 volts, ENC2 amps<br/>SW3 output button, D19 LED<br/>J4 OLED"]
        USB["J5 USB-C<br/>U18 ESD protection"]
        FANS["J6, J7 fans with tach and PWM<br/>J8 heatsink NTC"]
    end

    ISO <-->|I2C| MCU
    UI <--> MCU
    USB <-->|"USB data, DFU"| MCU
    MCU <-->|"switch, PWM, tach, NTC"| FANS
    MCU -->|"Q16 drives coil"| RELAY

    subgraph SUPPLY["Auxiliary supplies"]
        direction TB
        F2["F2 500 mA, RV1<br/>fed from the transformer secondary"]
        PS1["PS1 HLK-PM12<br/>+12V (GND)"]
        PS5["PS5 HLK-5M12B<br/>+12FAN (GNDD)"]
        PS2["PS2 B1212S<br/>high-side VB, on switch node"]
        PS3["PS3 A1212S<br/>+12F, -12F (CGND)"]
        U1["U1 78L05<br/>+5F (CGND)"]
        PS4["PS4 B1212S, U12 78L05<br/>isolated 5 V (GNDD)"]
        U17["+5D diode-OR with USB VBUS<br/>U17 AMS1117: +3V3D"]
        LOCK["D12, U11 opto<br/>holds the buck off until +/-12F is up"]
    end

    XFMR ==> F2
    F2 --> PS1
    F2 --> PS5
    PS1 -.-> PS2
    PS1 -.-> PS3
    PS1 -.-> PS4
    PS1 -.->|"+12V"| PWM
    PS1 -.->|"+12V"| GATE
    PS2 -.->|VB| GATE
    PS3 -.->|"+12F, -12F"| CVCC
    PS3 -.->|"+12F"| U1
    PS3 --> LOCK
    LOCK -->|DTC| PWM
    U1 -.->|"+5F"| DAC
    PS4 -.-> U17
    USB -.->|VBUS| U17
    U17 -.->|"+3V3D"| MCU
    PS5 -.->|"+12FAN"| FANS
    PS5 -.->|"+12FAN"| RELAY
```
