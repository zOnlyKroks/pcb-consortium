/*
 * ADS1293 3-Lead ECG Monitor - ESP32-S3
 * Configuration per TI datasheet SNAS602C section 9.2.1.2, with R3 = 16.
 *
 * - Lead I (LA-RA) on CH1, Lead II (LL-RA) on CH2, RLD drives RL via IN4
 * - R2 = 5, R3 = 16 -> 320 SPS, 65 Hz bandwidth, ADCMAX = 0xC35000
 * - Samples are read on every DRDYB falling edge (no polling/aliasing)
 * - Output codes are OFFSET BINARY (0 V differential = ADCMAX/2), not two's complement
 *
 * Serial (921600 baud): t_ms,code_ch1,leadI_mV,leadII_mV
 *   code_ch1  = raw 24-bit CH1 code (unsigned)
 *   leadI/II  = input-referred mV, 0.5 Hz high-pass + optional 50 Hz notch
 * Lines starting with '#' are status messages.
 *
 * Commands (send a single character):
 *   r  toggle right-leg drive (on = RLD_CN 0x04, off = RLD powered down)
 *   n  toggle 50 Hz notch filter
 *   s  print status now
 *   h  help
 */

#include <Arduino.h>
#include <SPI.h>

// ---------------------------------------------------------------- pins
#define PIN_SDO    13   // MISO  <- J2.1
#define PIN_SDI    12   // MOSI  -> J2.2
#define PIN_SCLK   11   //       -> J2.3
#define PIN_CSB    10   // ADS1293 CSB -> J2.4   (J2.5 = flash CS#, tie to 3V3)
#define PIN_DRDYB  4    // <- J7.1
#define PIN_ALARMB 5    // <- J7.2 (optional)

#define SERIAL_BAUD 921600

// ---------------------------------------------------------------- registers
#define REG_CONFIG        0x00
#define REG_FLEX_CH1_CN   0x01
#define REG_FLEX_CH2_CN   0x02
#define REG_LOD_CN        0x06   // [3] SHDN_LOD, [2] SELAC_LOD (0 = DC)
#define REG_LOD_EN        0x07   // one bit per input, LSB = IN1
#define REG_LOD_CURRENT   0x08   // 8 nA steps
#define REG_CMDET_EN      0x0A
#define REG_RLD_CN        0x0C
#define REG_OSC_CN        0x12
#define REG_AFE_SHDN_CN   0x14
#define REG_ERROR_LOD     0x18
#define REG_ERROR_STATUS  0x19
#define REG_ERROR_RANGE1  0x1A
#define REG_ERROR_RANGE2  0x1B
#define REG_R2_RATE       0x21
#define REG_R3_RATE_CH1   0x22
#define REG_R3_RATE_CH2   0x23
#define REG_DRDYB_SRC     0x27
#define REG_CH_CNFG       0x2F
#define REG_DATA_STATUS   0x30   // [5] E1_DRDY = new CH1 ECG sample
#define REG_DATA_CH1_ECG  0x37   // 0x37..0x39 CH1, 0x3A..0x3C CH2 (auto-increment)
#define REG_REVID         0x40

// RLD_CN: [3] SHDN_RLD, [2:0] SELRLD (100 = IN4, 101 = IN5)
#define RLD_OFF  0x08   // RLD powered down, output disconnected
// Electrode the RLD drives: 5 = J8 sleeve (default), 4 = J1 sleeve. Toggle at runtime with 'e'.
// 2026-12-06: RLD routed to IN4 never referenced the body (all leads OFF) even though J1 pad 1 ->
// R11 -> IN4 pad has continuity; routed to IN5 everything works. So electrode 5 is the right-leg
// drive electrode (stick it on the right lower belly), electrode 4 is unused.
uint8_t rldInput = 5;
#define RLD_ON   (rldInput & 0x07)   // RLD powered, low BW / low cap drive

// ---------------------------------------------------------------- data format
// R2 = 5 (0x02), R3 = 16 (0x10): Table 8 -> ECG ODR 320 Hz, BW 65 Hz, ADCMAX 0xC35000
#define R2_CODE   0x02
#define R3_CODE   0x10
static const float ADC_MAX = (float)0xC35000;
static const float SPS     = 320.0f;
static const float VREF_MV = 2400.0f;
static const float INA_GAIN = 3.5f;

// Equation 13: code = (3.5 * Vdiff / (2 * VREF) + 0.5) * ADCMAX
static inline float codeToMv(uint32_t code) {
  return ((float)code / ADC_MAX - 0.5f) * 2.0f * VREF_MV / INA_GAIN;
}

SPISettings ads1293Settings(4000000, MSBFIRST, SPI_MODE0);

// ---------------------------------------------------------------- prototypes
uint8_t readRegister(uint8_t reg);
void writeRegister(uint8_t reg, uint8_t value);
void readBurst(uint8_t reg, uint8_t* buf, size_t n);
void initializeADS1293();
void setRld(bool on);
void printStatus();
void handleSerial();

// ---------------------------------------------------------------- filters
// One-pole high-pass (baseline removal)
struct HighPass {
  float a = 0, xPrev = 0, y = 0;
  bool primed = false;
  void setup(float fc, float fs) {
    float rc = 1.0f / (2.0f * PI * fc);
    float dt = 1.0f / fs;
    a = rc / (rc + dt);
  }
  float step(float x) {
    if (!primed) { xPrev = x; primed = true; }
    y = a * (y + x - xPrev);
    xPrev = x;
    return y;
  }
  void reset() { primed = false; y = 0; }
};

// RBJ biquad notch
struct Notch {
  float b0, b1, b2, a1, a2;
  float x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  void setup(float f0, float fs, float q) {
    float w0 = 2.0f * PI * f0 / fs;
    float alpha = sinf(w0) / (2.0f * q);
    float a0 = 1.0f + alpha;
    b0 = 1.0f / a0;
    b1 = -2.0f * cosf(w0) / a0;
    b2 = 1.0f / a0;
    a1 = -2.0f * cosf(w0) / a0;
    a2 = (1.0f - alpha) / a0;
  }
  float step(float x) {
    float y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
    x2 = x1; x1 = x; y2 = y1; y1 = y;
    return y;
  }
};

HighPass hp1, hp2;
Notch nt1, nt2;
bool notchOn = true;
bool rldOn = true;
bool lodOn = true;   // DC lead-off detect on IN1..IN3 (32 nA), reported in STATS

// ---------------------------------------------------------------- DRDYB
volatile bool drdyFlag = false;
void IRAM_ATTR onDrdy() { drdyFlag = true; }

// ---------------------------------------------------------------- stats
static uint32_t statSamples = 0;
static float statMin = 1e9, statMax = -1e9;       // filtered lead I
static float statRawMin = 1e9, statRawMax = -1e9; // unfiltered lead I
static uint32_t statClip = 0;
static uint32_t statSpurious = 0;   // DRDYB edges with no new data (crosstalk on the DRDYB wire)
static uint32_t lastStats = 0;
static uint32_t lastSampleMs = 0;

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(500);
  Serial.println("\n# === ADS1293 3-lead ECG ===");

  pinMode(PIN_CSB, OUTPUT);
  digitalWrite(PIN_CSB, HIGH);
  pinMode(PIN_DRDYB, INPUT_PULLUP);
  pinMode(PIN_ALARMB, INPUT_PULLUP);

  SPI.begin(PIN_SCLK, PIN_SDO, PIN_SDI, PIN_CSB);
  delay(50);

  uint8_t rev = readRegister(REG_REVID);
  Serial.printf("# REVID = 0x%02X\n", rev);
  if (rev == 0x00 || rev == 0xFF) {
    Serial.println("# ERROR: no SPI response. Check J2.1-J2.4 wiring and that J2.5 (flash CS#) is tied to 3V3.");
    while (true) delay(1000);
  }

  hp1.setup(0.5f, SPS);  hp2.setup(0.5f, SPS);
  nt1.setup(50.0f, SPS, 8.0f);  nt2.setup(50.0f, SPS, 8.0f);

  initializeADS1293();
  attachInterrupt(digitalPinToInterrupt(PIN_DRDYB), onDrdy, FALLING);

  Serial.println("# Output: t_ms,code_ch1,leadI_mV,leadII_mV  (send 'h' for commands)");
  printStatus();
  lastStats = millis();
  lastSampleMs = millis();
}

void initializeADS1293() {
  writeRegister(REG_CONFIG, 0x00);          // stop conversions
  delay(10);
  writeRegister(REG_FLEX_CH1_CN, 0x11);     // CH1: INP = IN2 (LA), INN = IN1 (RA)
  writeRegister(REG_FLEX_CH2_CN, 0x19);     // CH2: INP = IN3 (LL), INN = IN1 (RA)
  if (lodOn) {                              // DC lead-off: 32 nA into IN1..IN3
    writeRegister(REG_LOD_CN, 0x00);
    writeRegister(REG_LOD_EN, 0x07);
    writeRegister(REG_LOD_CURRENT, 0x04);
  } else {
    writeRegister(REG_LOD_EN, 0x00);
    writeRegister(REG_LOD_CURRENT, 0x00);
    writeRegister(REG_LOD_CN, 0x08);        // shut down
  }
  writeRegister(REG_CMDET_EN, 0x07);        // common-mode = avg(IN1, IN2, IN3)
  writeRegister(REG_RLD_CN, rldOn ? RLD_ON : RLD_OFF);
  writeRegister(REG_OSC_CN, 0x04);          // external 4.096 MHz crystal
  writeRegister(REG_AFE_SHDN_CN, 0x24);     // shut down unused CH3
  writeRegister(REG_R2_RATE, R2_CODE);      // R2 = 5
  writeRegister(REG_R3_RATE_CH1, R3_CODE);  // R3 = 16
  writeRegister(REG_R3_RATE_CH2, R3_CODE);
  writeRegister(REG_DRDYB_SRC, 0x08);       // DRDYB from CH1 ECG
  writeRegister(REG_CH_CNFG, 0x30);         // loop read-back: CH1 + CH2 ECG
  delay(10);
  writeRegister(REG_CONFIG, 0x01);          // start
  hp1.reset(); hp2.reset();
}

void setRld(bool on) {
  rldOn = on;
  writeRegister(REG_CONFIG, 0x00);
  writeRegister(REG_RLD_CN, on ? RLD_ON : RLD_OFF);
  writeRegister(REG_CONFIG, 0x01);
  Serial.printf("# RLD %s -> electrode %u (RLD_CN=0x%02X)\n", on ? "ON" : "OFF", rldInput,
                readRegister(REG_RLD_CN));
}

void loop() {
  handleSerial();

  if (drdyFlag) {
    drdyFlag = false;

    // DATA_STATUS (0x30), pace data (0x31..0x36), CH1 + CH2 ECG (0x37..0x3C) in one burst.
    // A falling edge without E1_DRDY set is a glitch on the DRDYB wire, not a new sample.
    uint8_t b[13];
    readBurst(REG_DATA_STATUS, b, 13);
    if (!(b[0] & 0x20)) {
      statSpurious++;
      return;
    }
    const uint8_t* e = b + (REG_DATA_CH1_ECG - REG_DATA_STATUS);
    uint32_t c1 = ((uint32_t)e[0] << 16) | ((uint32_t)e[1] << 8) | e[2];
    uint32_t c2 = ((uint32_t)e[3] << 16) | ((uint32_t)e[4] << 8) | e[5];

    float v1 = codeToMv(c1);
    float v2 = codeToMv(c2);

    float f1 = hp1.step(v1);
    float f2 = hp2.step(v2);
    if (notchOn) { f1 = nt1.step(f1); f2 = nt2.step(f2); }

    uint32_t now = millis();
    lastSampleMs = now;

    statSamples++;
    if (f1 < statMin) statMin = f1;
    if (f1 > statMax) statMax = f1;
    if (v1 < statRawMin) statRawMin = v1;
    if (v1 > statRawMax) statRawMax = v1;
    if (fabsf(v1) > 380.0f || fabsf(v2) > 380.0f) statClip++;   // DIVR is +-400 mV

    char line[64];
    int n = snprintf(line, sizeof(line), "%lu,%lu,%.4f,%.4f\n",
                     (unsigned long)now, (unsigned long)c1, f1, f2);
    Serial.write((const uint8_t*)line, n);
  }

  uint32_t now = millis();
  if (now - lastSampleMs > 500) {
    Serial.println("# WARNING: no DRDYB edges for 500 ms - check J7.1 -> GPIO4. Re-initializing.");
    initializeADS1293();
    lastSampleMs = now;
  }

  if (now - lastStats >= 2000) {
    printStatus();
    lastStats = now;
  }
}

void printStatus() {
  uint8_t cfg = readRegister(REG_CONFIG);
  uint8_t err = readRegister(REG_ERROR_STATUS);
  uint8_t lod = readRegister(REG_ERROR_LOD);
  uint8_t r1 = readRegister(REG_ERROR_RANGE1);
  uint8_t r2 = readRegister(REG_ERROR_RANGE2);

  float secs = 2.0f;
  Serial.printf("# STATS sps=%.0f leadI_pp=%.3fmV leadI_dc=%.1f..%.1fmV clip=%lu RLD=%s notch=%s err=0x%02X",
                statSamples / secs, statMax - statMin, statRawMin, statRawMax,
                (unsigned long)statClip, rldOn ? "on" : "off", notchOn ? "on" : "off", err);
  if (err & 0x01) Serial.print(" CMOR");      // common mode out of range
  if (err & 0x02) Serial.print(" RLDRAIL");   // RLD output near a rail
  if (err & 0x08) Serial.print(" LEADOFF");
  if (err & 0x10) Serial.print(" CH1ERR");
  if (err & 0x20) Serial.print(" CH2ERR");
  Serial.printf(" range1=0x%02X range2=0x%02X lod=0x%02X spurious_drdy=%lu\n", r1, r2, lod,
                (unsigned long)statSpurious);

  // Plain-language electrode check (electrode n = INn)
  if (lodOn) {
    uint8_t off = lod & 0x07;
    Serial.print("# LEADS 1:");  Serial.print(off & 0x01 ? "OFF" : "ok");
    Serial.print(" 2:");         Serial.print(off & 0x02 ? "OFF" : "ok");
    Serial.print(" 3:");         Serial.print(off & 0x04 ? "OFF" : "ok");
    if (off == 0x07)
      Serial.print("  -> all off: check electrode 4 (RL) first, it is the return path");
    else if (off)
      Serial.print("  -> fix the OFF electrode(s): pad contact, plug fully in, cable");
    else if (err & 0x03)
      Serial.print("  -> leads connected but common mode out of range: check electrode 4 (RL)");
    Serial.println();
  }

  if (cfg != 0x01) {
    Serial.printf("# WARNING: CONFIG=0x%02X (chip reset?) - re-initializing\n", cfg);
    initializeADS1293();
  }

  statSamples = 0; statClip = 0; statSpurious = 0;
  statMin = 1e9; statMax = -1e9; statRawMin = 1e9; statRawMax = -1e9;
}

void handleSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    switch (c) {
      case 'r': setRld(!rldOn); break;
      case 'n':
        notchOn = !notchOn;
        Serial.printf("# 50 Hz notch %s\n", notchOn ? "ON" : "OFF");
        break;
      case 's': printStatus(); break;
      case 'e':
        rldInput = (rldInput == 4) ? 5 : 4;
        setRld(true);
        break;
      case 'l':
        lodOn = !lodOn;
        initializeADS1293();
        Serial.printf("# lead-off detect %s\n", lodOn ? "ON" : "OFF");
        break;
      case 'h':
        Serial.println("# r = toggle RLD, e = RLD electrode 4<->5, n = toggle 50 Hz notch, l = toggle lead-off detect, s = status, h = help");
        break;
      default: break;
    }
  }
}

// ---------------------------------------------------------------- SPI
uint8_t readRegister(uint8_t reg) {
  uint8_t v;
  readBurst(reg, &v, 1);
  return v;
}

void readBurst(uint8_t reg, uint8_t* buf, size_t n) {
  SPI.beginTransaction(ads1293Settings);
  digitalWrite(PIN_CSB, LOW);
  SPI.transfer(0x80 | reg);              // read, address auto-increments
  for (size_t i = 0; i < n; i++) buf[i] = SPI.transfer(0x00);
  digitalWrite(PIN_CSB, HIGH);
  SPI.endTransaction();
}

void writeRegister(uint8_t reg, uint8_t value) {
  SPI.beginTransaction(ads1293Settings);
  digitalWrite(PIN_CSB, LOW);
  SPI.transfer(reg & 0x7F);
  SPI.transfer(value);
  digitalWrite(PIN_CSB, HIGH);
  SPI.endTransaction();
}
