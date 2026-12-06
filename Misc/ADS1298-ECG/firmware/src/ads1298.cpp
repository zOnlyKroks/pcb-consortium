#include "ads1298.h"
#include <SPI.h>

namespace ads {

const char *const ELECTRODES[9] = {"RA", "LA", "LL", "V1", "V2", "V3", "V4", "V5", "V6"};

namespace {
SPIClass spi(FSPI);
// SPI mode 1 (CPOL 0, CPHA 1). Commands at 1 MHz: one byte (8 us) is longer than tSDECODE (4 tCLK = 1.96 us),
// so multi-byte opcodes need no extra gaps. Data reads at 4 MHz (no decode time needed for data).
const SPISettings CMD_SPI(1000000, MSBFIRST, SPI_MODE1);
const SPISettings DATA_SPI(4000000, MSBFIRST, SPI_MODE1);

enum : uint8_t { WAKEUP = 0x02, STANDBY = 0x04, RESET = 0x06, START = 0x08, STOP = 0x0A,
                 RDATAC = 0x10, SDATAC = 0x11, RDATA = 0x12, RREG = 0x20, WREG = 0x40 };
enum : uint8_t { ID = 0x00, CONFIG1, CONFIG2, CONFIG3, LOFF, CH1SET, CH2SET, CH3SET, CH4SET, CH5SET, CH6SET,
                 CH7SET, CH8SET, RLD_SENSP, RLD_SENSN, LOFF_SENSP, LOFF_SENSN, LOFF_FLIP, LOFF_STATP, LOFF_STATN,
                 GPIO, PACE, RESP, CONFIG4, WCT1, WCT2 };

bool refOn = false;

void sel() { digitalWrite(PIN_CS, LOW); delayMicroseconds(1); }
void desel() { delayMicroseconds(3); digitalWrite(PIN_CS, HIGH); delayMicroseconds(2); }   // tSCCS = 4 tCLK

void cmd(uint8_t c) {
    spi.beginTransaction(CMD_SPI); sel(); spi.transfer(c); desel(); spi.endTransaction();
    delayMicroseconds(10);
}
void wreg(uint8_t a, uint8_t v) {
    spi.beginTransaction(CMD_SPI); sel();
    spi.transfer(WREG | a); spi.transfer(0); spi.transfer(v);
    desel(); spi.endTransaction();
}
uint8_t rreg(uint8_t a) {
    spi.beginTransaction(CMD_SPI); sel();
    spi.transfer(RREG | a); spi.transfer(0); uint8_t v = spi.transfer(0);
    desel(); spi.endTransaction();
    return v;
}
}  // namespace

bool begin(uint8_t *id_out) {
    pinMode(PIN_CS, OUTPUT); digitalWrite(PIN_CS, HIGH);
    pinMode(PIN_START, OUTPUT); digitalWrite(PIN_START, LOW);
    pinMode(PIN_PWDN, OUTPUT); digitalWrite(PIN_PWDN, HIGH);
    pinMode(PIN_RESET, OUTPUT); digitalWrite(PIN_RESET, HIGH);
    pinMode(PIN_DRDY, INPUT);
    spi.begin(PIN_SCLK, PIN_DOUT, PIN_DIN, -1);
    // tPOR = 2^18 tCLK = 128 ms, and VCAP1 (22 uF) must exceed 1.1 V: wait generously
    delay(1000);
    digitalWrite(PIN_RESET, LOW); delayMicroseconds(20);              // tRST >= 2 tCLK
    digitalWrite(PIN_RESET, HIGH); delayMicroseconds(100);            // 18 tCLK before use
    cmd(SDATAC);                                                      // device wakes up in RDATAC
    uint8_t id = rreg(ID);
    if (id_out) *id_out = id;
    // bits 7:5 = 100 (ADS129x) or 110 (ADS129xR), bits 4:3 = 10, bits 2:0 = 010 (8 channels)
    return (id & 0x1F) == 0x12 && ((id >> 5) == 4 || (id >> 5) == 6);
}

void configure(Mode m) {
    digitalWrite(PIN_START, LOW);
    cmd(SDATAC);
    const bool rld = m == Mode::Normal, loff = m == Mode::Normal;
    // CONFIG3: PD_REFBUF=1, reserved bit6=1, VREF 2.4 V, RLDREF internal (AVDD/2), PD_RLD
    wreg(CONFIG3, rld ? 0xCC : 0xC8);
    if (!refOn) { delay(150); refOn = true; }                         // reference settling
    wreg(CONFIG1, 0x86);                                              // HR mode, 500 SPS, osc out off
    wreg(CONFIG2, m == Mode::Test ? 0x10 : 0x00);                     // internal test signal, 1x, fCLK/2^21
    wreg(LOFF, 0x03);                                                 // 95 %/5 %, current source 6 nA, DC
    const uint8_t chset = m == Mode::Shorted ? 0x01 : m == Mode::Test ? 0x05 : m == Mode::Off ? 0x81 : 0x00;
    for (uint8_t c = CH1SET; c <= CH8SET; c++) wreg(c, chset);        // gain 6
    wreg(RLD_SENSP, rld ? 0x06 : 0x00);                               // RLD from LA (2P) + LL (3P)
    wreg(RLD_SENSN, rld ? 0x02 : 0x00);                               //          and RA (2N)
    wreg(LOFF_SENSP, loff ? 0xFF : 0x00);                             // every P input
    wreg(LOFF_SENSN, loff ? 0x02 : 0x00);                             // RA (the other N inputs are WCT)
    wreg(LOFF_FLIP, 0x00);
    wreg(GPIO, 0x0F);                                                 // all inputs (10k pull-downs on board)
    wreg(PACE, 0x00);
    wreg(RESP, 0x20);                                                 // reserved bit 5 = 1
    wreg(CONFIG4, loff ? 0x02 : 0x00);                                // lead-off comparators
    // WCT = (RA + LA + LL) / 3: WCTA = CH2N (RA), WCTB = CH2P (LA), WCTC = CH3P (LL), all powered
    wreg(WCT1, m == Mode::Off ? 0x00 : 0x0B);
    wreg(WCT2, m == Mode::Off ? 0x00 : 0xD4);
}

void start() {
    digitalWrite(PIN_START, HIGH);
    delayMicroseconds(10);
    cmd(RDATAC);
}

void stop() {
    digitalWrite(PIN_START, LOW);
    cmd(SDATAC);
}

void readFrame(uint8_t *raw) {
    static const uint8_t zeros[FRAME_BYTES] = {0};
    spi.beginTransaction(DATA_SPI); sel();
    spi.transferBytes(zeros, raw, FRAME_BYTES);                       // DIN held low during RDATAC
    desel(); spi.endTransaction();
}

uint16_t leadOffMask(uint32_t st) {
    const uint8_t p = (st >> 12) & 0xFF, n = (st >> 4) & 0xFF;       // 1100 | STATP | STATN | GPIO
    uint16_t m = 0;
    if (n & 0x02) m |= 1 << 0;                                        // RA  = IN2N
    if (p & 0x02) m |= 1 << 1;                                        // LA  = IN2P
    if (p & 0x04) m |= 1 << 2;                                        // LL  = IN3P
    if (p & 0x80) m |= 1 << 3;                                        // V1  = IN8P
    if (p & 0x08) m |= 1 << 4;                                        // V2  = IN4P
    if (p & 0x10) m |= 1 << 5;                                        // V3  = IN5P
    if (p & 0x20) m |= 1 << 6;                                        // V4  = IN6P
    if (p & 0x40) m |= 1 << 7;                                        // V5  = IN7P
    if (p & 0x01) m |= 1 << 8;                                        // V6  = IN1P
    return m;
}

}  // namespace ads
