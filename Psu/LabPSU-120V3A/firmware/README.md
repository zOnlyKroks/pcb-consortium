# Front-panel firmware (AT32F415CBT7)

Status: compiles; **never run on hardware**.

## Build
    brew install arm-none-eabi-gcc dfu-util
    git clone https://github.com/ArteryTek/AT32F415_Firmware_Library
    make SDK=path/to/AT32F415_Firmware_Library
`psu.bin` here is a prebuilt copy. `include/` holds the two C headers the bare toolchain lacks.

## Flash over USB-C
Hold BOOT (SW1), tap RESET (SW2) or plug in USB, release BOOT. Then:

    dfu-util -a 0 -d 2e3c:df11 -s 0x08000000:leave -D psu.bin      (or: make flash)

SWD header J9: 1 SWCLK, 2 GND, 3 SWDIO, 4 3V3.

## Controls
* Left knob: voltage. Right knob: current limit. Push a knob to switch between fine (0.1 V / 10 mA) and coarse
  (1 V / 100 mA) steps.
* OUTPUT button: on / off, shown by the LED. The output is OFF after every power-up or reset.
* Output relay: closes before the voltage is applied, opens after it has been taken to zero.
* Protection (output goes off, relay opens, the display shows the reason): SHORT when current flows with less than
  0.5 V at the output (set-point 2 V or more); OVER when the output stays 6 V above the set-point.
  `P0` switches the short trip off (very flat batteries, some loads), `P1` on again (default).

## USB serial
| command | effect |
|---|---|
| `V12.5` | set 12.5 V (0-120) |
| `I0.5` | set current limit 0.5 A (0-3, default 0.1) |
| `ON` / `OFF` | output |
| `?` | state, measured and set values, fans, temperature |
| `F50`, `F1 50`, `F2 50` | manual fan speed in percent |
| `FA`, `F1 A` | automatic |
| `M1 3`, `M1 4` | fan 1 has 3 (or 2) pins / 4 pins; default 4 |

Fans: automatic is 30 % up to 40 C and 100 % from 70 C at the heatsink NTC (10k, B3435, on J8); without an NTC the
speed follows the output current. In 3-pin mode the 12 V is chopped at 30 Hz and the RPM reading is not valid.
`NO LINK` means the floating side does not answer (mains off); the output is switched off and stays off.

Readings are not calibrated. Settings are not saved over a reset.
The over-voltage latch is not reported to the MCU.
