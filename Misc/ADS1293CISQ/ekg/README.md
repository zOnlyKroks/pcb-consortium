# ADS1293 ECG Monitor

Real-time ECG data acquisition and visualization using ADS1293CISQ and ESP32.

## Hardware Setup

### Connections (pin 1 = square pad)

| Header | Pin | Signal | ESP32-S3 |
|---|---|---|---|
| J6 | 1 | VIn | 3V3 (**3.3 V only**: VDD and VDDIO are tied together on the board) |
| J6 | 2 | GND | GND |
| J2 | 1 | SDO | GPIO13 (MISO) |
| J2 | 2 | SDI | GPIO12 (MOSI) |
| J2 | 3 | SCLK | GPIO11 |
| J2 | 4 | ADS1293 CSB | GPIO10 |
| J2 | 5 | Flash CS# | **3V3** (no pull-up on the board; if it floats, the flash fights on SDO) |
| J7 | 1 | DRDYB | GPIO4 |
| J7 | 2 | ALARMB | GPIO5 (optional) |
| J7 | 3 | SYNCB | not connected |

### SPI Configuration
- **Mode**: SPI_MODE0 (CPOL=0, CPHA=0)
- **Speed**: 4 MHz
- **Bit Order**: MSB First

## Software Setup

### Project layout (PlatformIO)

```
ekg/
  platformio.ini     ESP32-S3 (esp32-s3-devkitc-1), Arduino core
  src/main.cpp       firmware
  tools/             Python viewer + logger (requirements.txt)
```

### 1. Firmware (PlatformIO)

Open the `ekg` folder in VS Code with the PlatformIO extension, or from a shell in `ekg/`:
```bash
pio run -t upload
pio device monitor
```
Serial goes out the DevKitC's UART ("COM") USB port. If you use the native "USB" port,
uncomment the `build_flags` in `platformio.ini`.

### 2. Windows ECG Viewer

Install Python dependencies (use the same interpreter you run the viewer with):
```bash
python3 -m pip install -r tools/requirements.txt
```

Run the viewer:
```bash
python3 tools/ekg_viewer.py
```

The application will:
- List available COM ports
- Let you select your ESP32
- Display real-time ECG waveform
- Show statistics (sample rate, min/max values)

## Firmware behaviour (src/main.cpp)

- CH1 = Lead I (IN2-IN1), CH2 = Lead II (IN3-IN1), common mode = avg(IN1..IN3)
- Right-leg drive ON by default, output to **IN5 = electrode 5 (J8 sleeve)**, which goes on the right lower belly.
  RLD on IN4 never referenced the body on this board, even though the copper path has continuity.
  Key `e` switches between IN4 and IN5. See `docs/electrode_pinout.png`.
  Needs C6 = 1.5 nF; with the originally assembled 47 pF the RLD loop is unstable.
- R2 = 5, R3 = 16 -> 320 SPS, 65 Hz bandwidth, ADCMAX = 0xC35000
- Samples are read on each DRDYB falling edge (GPIO4), CH1 + CH2 in one burst
- 0.5 Hz high-pass + 50 Hz notch on the mV columns (raw code column is untouched)
- Status line every 2 s: sample rate, Lead I p-p, ERROR_STATUS flags
  (CMOR = common mode out of range, RLDRAIL = RLD amp at a rail, CH1ERR/CH2ERR = out of range)
- Re-initializes automatically if DRDYB stops or CONFIG no longer reads 0x01

Serial commands (single character, also forwarded from the viewer window):
`r` toggle RLD, `n` toggle 50 Hz notch, `s` status now, `h` help.

## Data Format

921600 baud, one line per sample:
```
t_ms,code_ch1,leadI_mV,leadII_mV
41237,6400153,0.0123,-0.0441
```

- `code_ch1`: raw CH1 code, **offset binary** (0 V differential = ADCMAX/2 = 6,400,000), not two's complement
- `leadI_mV` / `leadII_mV`: input-referred mV after filtering
- Conversion (datasheet eq. 13): `mV = (code / 0xC35000 - 0.5) * 2 * 2400 / 3.5`  (+-686 mV full scale, +-400 mV usable input range)
- Lines starting with `#` are status messages

## Troubleshooting

- `REVID` reads 0x00/0xFF: check J2.1-J2.4, and that J2.5 (flash CS#) is tied to 3V3
- "no DRDYB edges": check J7.1 -> GPIO4
- `CMOR` / clipping: the body is not referenced. Attach the RL electrode (J1 sleeve) and keep RLD on
- Lots of 50 Hz: run the laptop on battery, keep lead wires together, check RL electrode contact

## License

Hardware schematics and PCB: See project files
Software: MIT License
