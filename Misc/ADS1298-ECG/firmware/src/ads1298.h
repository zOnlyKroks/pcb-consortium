// ADS1298 driver (TI SBAS459K). Internal 2.048 MHz clock (CLKSEL = 1), internal 2.4 V reference,
// AVDD 3.0 V unipolar, 500 SPS high-resolution mode, PGA gain 6.
//
// Channel map (TI ADS1298ECG-FE, SBAU171 Table 2):
//   CH1 = V6-WCT  CH2 = LA-RA (Lead I)  CH3 = LL-RA (Lead II)
//   CH4 = V2-WCT  CH5 = V3-WCT  CH6 = V4-WCT  CH7 = V5-WCT  CH8 = V1-WCT
#pragma once
#include <Arduino.h>

namespace ads {

constexpr int PIN_SCLK = 12, PIN_DIN = 11, PIN_DOUT = 13, PIN_CS = 10;
constexpr int PIN_DRDY = 9, PIN_START = 14, PIN_RESET = 8, PIN_PWDN = 7;

constexpr int FRAME_BYTES = 27;          // 3 status + 8 x 24-bit
constexpr float UV_PER_LSB = 2.4f / 8388607.0f / 6.0f * 1e6f;   // VREF / (2^23 - 1) / gain

enum class Mode : uint8_t {
    Normal,    // electrodes, RLD on, lead-off detection on
    Shorted,   // inputs shorted internally (noise self-test), RLD off
    Test,      // internal 1 Hz test square wave (gain self-test), RLD off
    Off        // conversions stopped, RLD + lead-off current sources off (USB connected)
};

bool begin(uint8_t *id_out);             // power-up sequence (datasheet Fig. 93) + ID check
void configure(Mode m);                  // stops conversions, writes all registers
void start();                            // START high + RDATAC; frames then arrive on DRDY
void stop();
void readFrame(uint8_t *raw);            // call after DRDY falls, in RDATAC mode
inline int32_t channel(const uint8_t *raw, int ch) {
    const uint8_t *p = raw + 3 + 3 * ch;
    int32_t v = (int32_t(p[0]) << 16) | (int32_t(p[1]) << 8) | p[2];
    return (v & 0x800000) ? v - 0x1000000 : v;
}
inline uint32_t status(const uint8_t *raw) { return (uint32_t(raw[0]) << 16) | (uint32_t(raw[1]) << 8) | raw[2]; }

// electrode lead-off mask from a status word. Bit order: RA LA LL V1 V2 V3 V4 V5 V6 (bit 0 = RA)
uint16_t leadOffMask(uint32_t st);
extern const char *const ELECTRODES[9];

}  // namespace ads
