# WK-4: digital-voice PMR446 walkie-talkie

## Architecture

```mermaid
flowchart LR
    subgraph PWR[Power]
        USB[USB-C J1<br/>VBUS] <-- CC1/CC2 --> PD[CH224A U8<br/>USB-PD sink, asks 9 V]
        USB --> BUCK[TPS562201 U9<br/>buck +3V3]
        BUCK --> LDO_FB[Ferrite<br/>+3V3_RF]
        USB --> PAVDD[Ferrite<br/>PA_VDD = VBUS<br/>9 V with PD, 5 V without]
        USB --> LOAD[Keep-alive load<br/>4x 1k + 2N7002 Q2]
    end

    subgraph MCU[Control and audio]
        ESP[ESP32-S3-MINI-1 U4<br/>Codec2]
        BTN[Buttons<br/>PTT, CH, VOL+, VOL-, BOOT, RST] --> ESP
        MIC[T3902 PDM mic MK1] -- PDM --> ESP
        ESP -- I2S --> AMP[NS4168 U5<br/>class-D amp] --> SPK[FS-3013 speaker J3]
        ESP -- I2C --> OLED[OLED header J4]
    end

    subgraph RF[Radio and RF chain]
        SI[Si4463 U3<br/>2GFSK 446 MHz<br/>30 MHz crystal Y1]
        SI -- TX --> MATCH[AN648 class-E match<br/>+ 2-section LPF]
        MATCH --> PA[AFT05MS004NT1 Q1<br/>LDMOS PA, ~5 W at 9 V<br/>gate bias from TXRAMP, R4 trim]
        PA --> LPF7[7-pole LPF<br/>air-core 0908SQ coils]
        LPF7 --> SW[BAP64-03 D3/D4<br/>PIN-diode T/R switch<br/>bias Q3/Q4 ~40 mA]
        SW <--> PI[3-pole pi LPF]
        PI <--> ANT[SMA J2<br/>antenna]
        SW -- quarter-wave arm --> LNA[PSA4-5043+ U7<br/>LNA, NF 0.65 dB]
        LNA --> BALUN[AN648 RX balun]
        BALUN -- RXp/RXn --> SI
        SI -- TX_STATE --> SW
    end

    ESP -- SPI + IRQ/SDN --> SI
    SI -- TX_STATE --> ESP
    ESP -- LOAD_EN --> LOAD
    PD -- PD_GOOD --> ESP
    BUCK --> ESP
    BUCK --> AMP
    LDO_FB --> SI
    PAVDD --> PA
```

## Antenna
The antenna is the cheapest range upgrade: the 2 km link budget (~9 dB margin) assumes -3 dBi stubbies at both ends. Going to a ~+1 dBi whip gains ~4 dB per radio on both TX and RX, ~8 dB per link, about **1.6x the range** at ground level. The AFT05 PA on a USB-PD 9 V supply gives ~+36 dBm (~4 W) at the SMA, ~6 dB over the old RFM01U7P/PE4259 chain; without PD (5 V) expect roughly a third of that. A better antenna still adds ~8 dB per link on top.

**Connector:** J2 is SMA-KWE (C7498154), an **SMA female jack** (socket in the middle). Buy **SMA-male** antennas (pin in the middle; the "Yaesu/Kenwood" variant). The "SMA-Female for Baofeng" versions do **not** fit.

| Tier | Antenna | Length | Realistic gain at 446 MHz | Price each (Dec 2026, approx.) |
|---|---|---|---|---|
| Cheapest | HJ Tech 434 MHz flexible whip, LCSC **C2831497** (add it to the LCSC order) | 17 cm (~1/4 wave) | ~-1..0 dBi on this small board | $1.10-1.80 |
| **Recommended** | Nagoya **NA-771 SMA-male** (or Abbree AR-771 / clones, SMA-male) | 39 cm dual band 2 m / 70 cm | ~+1..2 dBi | clones $5-12 (AliExpress/eBay); genuine $20-25 |
| Brand | Diamond **SRH77CA** (SMA-male) | 38 cm dual band | ~+2 dBi (UHF reviews mixed) | $23-35 |

- For 5 radios: ~$7-9 (LCSC whips), ~$30-60 (NA-771 clones), ~$100-125 (genuine NA-771), ~$115-175 (SRH77CA).
- C2831497 is tuned for 434 MHz; 446 MHz is 3 % higher, fine for a whip. Its listing doesn't state the connector gender: check it's SMA-male before ordering. Not on the board BOM.
- Hold the radio upright: a vertical antenna at head height beats waist height by several dB (doubling the height at one end gains ~6 dB at ground level).
- Gain figures above are realistic estimates for a handheld, not the sellers' "+6 dB" claims (Diamond quotes gain relative to a stock rubber duck).
- Do not transmit without an antenna: at ~1 W the reflected power goes back into the PE4259/PA.
