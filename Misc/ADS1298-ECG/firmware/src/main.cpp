/*
 * ECG12 firmware - ADS1298 12-lead ECG on ESP32-S3-WROOM-1-N8R2
 *
 * The device opens its own Wi-Fi access point "ECG12-xxxx" (password below). Join it with any phone or laptop
 * and open http://192.168.4.1 : live 12-lead ECG, lead-off display, 10 s recording, CSV + PNG download.
 * No app, no internet, no cloud.
 *
 * SAFETY INTERLOCK: while USB is plugged in (VBUS present) the ECG never measures: conversions stop and
 * the right-leg driver and lead-off current sources are switched off. A person must never be connected to
 * a mains-powered device through this board. (Bench override: ECG_BENCH_ALLOW_USB, patient simulator only.)
 *
 * Boot self-test: input-shorted noise and internal test-signal gain on all 8 channels.
 *
 * LEDs:   green on        = measuring, all electrodes connected
 *         green blinking  = measuring, an electrode is off (see the web page which one)
 *         red slow flash  = USB plugged in, not measuring (charging LEDs are next to the USB port)
 *         red fast blink  = battery too low, not measuring
 *         red on          = fault (ADS1298 not found or self-test failed)
 * Button "MEASURE": starts a 10 s recording on the connected web page.
 *
 * Serial (USB CDC, 115200): status lines; 's' status, 't' rerun self-test.
 */
#include <Arduino.h>
#include <WiFi.h>
#include <atomic>
#include "mbedtls/base64.h"
#include "ads1298.h"
#include "web_page.h"

#ifndef ECG_BENCH_ALLOW_USB
#define ECG_BENCH_ALLOW_USB 0
#endif

static const char *WIFI_PASS = "12leadecg";       // change per deployment (min. 8 characters)
static const char *FW_VERSION = "1.0";

// ---------------------------------------------------------------- pins (see schematic MCU sheet)
constexpr int PIN_VBAT = 1;       // 1M/1M divider -> VBAT/2
constexpr int PIN_VBUS = 2;       // 100k/100k divider -> VBUS/2
constexpr int PIN_BTN = 39;       // MEASURE, active low, 10k pull-up
constexpr int PIN_LED_RED = 42;   // active high
constexpr int PIN_LED_GRN = 47;   // active high

constexpr float VBAT_STOP = 3.35f, VBAT_RESUME = 3.55f, VBAT_FULL = 4.15f, VBAT_EMPTY = 3.35f;

// ---------------------------------------------------------------- sample ring (acquisition task -> web)
constexpr uint32_t RING = 2048;                    // 4 s at 500 SPS
static uint8_t ring[RING][ads::FRAME_BYTES];
static std::atomic<uint32_t> ringHead{0};          // number of frames ever written
static std::atomic<bool> streaming{false};
static SemaphoreHandle_t spiLock;
static TaskHandle_t acqTask;

static void IRAM_ATTR onDrdy() {
    BaseType_t woken = pdFALSE;
    vTaskNotifyGiveFromISR(acqTask, &woken);
    portYIELD_FROM_ISR(woken);
}

static void acqLoop(void *) {
    for (;;) {
        if (!ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100)) || !streaming.load()) continue;
        xSemaphoreTake(spiLock, portMAX_DELAY);
        if (streaming.load()) {
            uint32_t h = ringHead.load(std::memory_order_relaxed);
            ads::readFrame(ring[h % RING]);
            ringHead.store(h + 1, std::memory_order_release);
        }
        xSemaphoreGive(spiLock);
    }
}

static void adsRun(ads::Mode m) {
    xSemaphoreTake(spiLock, portMAX_DELAY);
    streaming.store(false);
    ads::configure(m);
    if (m != ads::Mode::Off) {
        ads::start();
        streaming.store(true);
    }
    xSemaphoreGive(spiLock);
}

// ---------------------------------------------------------------- state
enum class State { Fault, UsbBlock, LowBat, Run };
static State state = State::Fault;
static bool adsOk = false;
static uint8_t adsId = 0;
static float vbat = 0, vbus = 0;
static uint16_t leadOff = 0x1FF;
static uint32_t btnCount = 0;

struct SelfTest {
    bool done = false, ok = false;
    float noise_uVpp[8] = {0}, test_mVpp[8] = {0};
} selftest;

static const char *stateName() {
    switch (state) {
        case State::Fault: return "fault";
        case State::UsbBlock: return "usb";
        case State::LowBat: return "lowbat";
        default: return "run";
    }
}

// wait for n fresh frames and hand each to fn
template <typename F> static bool collect(uint32_t n, F fn) {
    uint32_t start = ringHead.load(std::memory_order_acquire), got = 0, t0 = millis();
    while (got < n) {
        if (millis() - t0 > n * 4 + 1000) return false;              // DRDY not arriving
        uint32_t h = ringHead.load(std::memory_order_acquire);
        while (start + got < h && got < n) fn(ring[(start + got) % RING]), got++;
        delay(2);
    }
    return true;
}

// Self-test: (1) inputs shorted -> peak-to-peak noise per channel (datasheet: 4 uVpp typ at gain 6);
// (2) internal test square wave (about 1 Hz, amplitude set by VREF/2400) -> amplitude per channel; all 8 channels
// must agree within 5 %, which checks every PGA/ADC. Measures only internal signals; RLD and lead-off are off.
static void runSelfTest() {
    selftest = SelfTest();
    if (!adsOk) return;
    bool ok = true;
    adsRun(ads::Mode::Shorted);
    collect(200, [](const uint8_t *) {});                            // digital filter settling
    int32_t mn[8], mx[8];
    for (int c = 0; c < 8; c++) mn[c] = INT32_MAX, mx[c] = INT32_MIN;
    ok &= collect(500, [&](const uint8_t *f) {
        for (int c = 0; c < 8; c++) { int32_t v = ads::channel(f, c); mn[c] = min(mn[c], v); mx[c] = max(mx[c], v); }
    });
    for (int c = 0; c < 8; c++) {
        selftest.noise_uVpp[c] = (mx[c] - mn[c]) * ads::UV_PER_LSB;
        if (selftest.noise_uVpp[c] > 25.0f || mx[c] == mn[c]) ok = false;   // 25 uVpp: generous limit
    }
    adsRun(ads::Mode::Test);
    collect(200, [](const uint8_t *) {});
    static int32_t buf[8][1250];
    uint32_t i = 0;
    ok &= collect(1250, [&](const uint8_t *f) {
        for (int c = 0; c < 8; c++) buf[c][i] = ads::channel(f, c);
        i++;
    });
    float amp[8], sum = 0;
    for (int c = 0; c < 8; c++) {
        // square wave: midpoint of min/max splits the two levels; amplitude = mean(high) - mean(low)
        int32_t lo = INT32_MAX, hi = INT32_MIN;
        for (uint32_t k = 0; k < i; k++) lo = min(lo, buf[c][k]), hi = max(hi, buf[c][k]);
        double mid = (double(lo) + hi) / 2, sh = 0, sl = 0;
        int nh = 0, nl = 0;
        for (uint32_t k = 0; k < i; k++) (buf[c][k] > mid) ? (sh += buf[c][k], nh++) : (sl += buf[c][k], nl++);
        amp[c] = (nh && nl) ? float((sh / nh - sl / nl) * ads::UV_PER_LSB / 1000.0) : 0;
        selftest.test_mVpp[c] = amp[c];
        sum += amp[c];
    }
    float avg = sum / 8;
    if (avg < 0.5f || avg > 4.0f) ok = false;                         // expected 1-2 mVpp (VREF / 2400 scale)
    for (int c = 0; c < 8; c++)
        if (fabsf(amp[c] - avg) > 0.05f * avg) ok = false;
    selftest.done = true;
    selftest.ok = ok;
    adsRun(ads::Mode::Off);
}

static void printSelfTest() {
    Serial.printf("# self-test %s (ID 0x%02X)\n#  noise uVpp:", selftest.ok ? "PASSED" : "FAILED", adsId);
    for (float v : selftest.noise_uVpp) Serial.printf(" %.1f", v);
    Serial.print("\n#  test mVpp:");
    for (float v : selftest.test_mVpp) Serial.printf(" %.3f", v);
    Serial.println();
}

// ---------------------------------------------------------------- web server (one page, one SSE stream)
static WiFiServer server(80);
static WiFiClient sse;
static uint32_t sseSeq = 0;
static uint32_t lastStatus = 0, lastData = 0;

static void sendAll(WiFiClient &c, const char *p, size_t n) {
    while (n) {
        size_t w = c.write(reinterpret_cast<const uint8_t *>(p), min<size_t>(n, 1436));
        if (!w) return;
        p += w;
        n -= w;
    }
}

static void handleHttp() {
    WiFiClient c = server.accept();
    if (!c) return;
    c.setTimeout(1);
    String req = c.readStringUntil('\n');
    uint32_t t0 = millis();
    while (c.connected() && millis() - t0 < 500) {                   // skip headers
        String h = c.readStringUntil('\n');
        if (h.length() <= 1) break;
    }
    if (req.startsWith("GET /stream")) {
        const char *hdr = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n"
                          "Connection: keep-alive\r\n\r\nretry: 1000\n\n";
        sendAll(c, hdr, strlen(hdr));
        if (sse) sse.stop();
        sse = c;
        sse.setNoDelay(true);
        sseSeq = ringHead.load() > 100 ? ringHead.load() - 100 : 0;
        lastStatus = 0;
        return;
    }
    if (req.startsWith("GET / ") || req.startsWith("GET /index")) {
        String hdr = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: " +
                     String(strlen(WEB_PAGE)) + "\r\nConnection: close\r\n\r\n";
        sendAll(c, hdr.c_str(), hdr.length());
        sendAll(c, WEB_PAGE, strlen(WEB_PAGE));
    } else {
        const char *nf = "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
        sendAll(c, nf, strlen(nf));
    }
    c.stop();
}

static void sendStatus() {
    char js[512];
    int n = snprintf(js, sizeof js,
                     "event: st\ndata: {\"st\":\"%s\",\"bat\":%.2f,\"pct\":%d,\"usb\":%d,\"lo\":%u,\"btn\":%lu,"
                     "\"fw\":\"%s\",\"self\":{\"done\":%d,\"ok\":%d,\"noise\":[",
                     stateName(), vbat, int(constrain((vbat - VBAT_EMPTY) / (VBAT_FULL - VBAT_EMPTY) * 100, 0, 100)),
                     vbus > 4.0f, leadOff, (unsigned long)btnCount, FW_VERSION, selftest.done, selftest.ok);
    for (int c = 0; c < 8; c++) n += snprintf(js + n, sizeof js - n, "%s%.1f", c ? "," : "", selftest.noise_uVpp[c]);
    n += snprintf(js + n, sizeof js - n, "],\"test\":[");
    for (int c = 0; c < 8; c++) n += snprintf(js + n, sizeof js - n, "%s%.3f", c ? "," : "", selftest.test_mVpp[c]);
    n += snprintf(js + n, sizeof js - n, "]}}\n\n");
    sendAll(sse, js, n);
}

// data event: base64( u32 first_seq | u8 count | count x 27 raw ADS1298 bytes )
static void sendData() {
    constexpr int MAXN = 40;
    static uint8_t bin[5 + MAXN * ads::FRAME_BYTES];
    static unsigned char b64[8 + (sizeof bin + 2) / 3 * 4 + 16];
    uint32_t h = ringHead.load(std::memory_order_acquire);
    if (h - sseSeq > RING - 64) sseSeq = h - (RING - 64);             // client too slow: skip ahead
    while (sseSeq < h && sse.connected()) {
        uint32_t n = min<uint32_t>(h - sseSeq, MAXN);
        memcpy(bin, &sseSeq, 4);
        bin[4] = n;
        for (uint32_t i = 0; i < n; i++) memcpy(bin + 5 + i * ads::FRAME_BYTES, ring[(sseSeq + i) % RING], ads::FRAME_BYTES);
        memcpy(b64, "data: ", 6);
        size_t olen = 0;
        mbedtls_base64_encode(b64 + 6, sizeof b64 - 9, &olen, bin, 5 + n * ads::FRAME_BYTES);
        b64[6 + olen] = '\n';
        b64[7 + olen] = '\n';
        sendAll(sse, reinterpret_cast<const char *>(b64), 8 + olen);
        sseSeq += n;
    }
}

// ---------------------------------------------------------------- housekeeping
static float readDivider(int pin) { return analogReadMilliVolts(pin) * 2 / 1000.0f; }

static void updateLeds() {
    const uint32_t t = millis();
    bool g = false, r = false;
    switch (state) {
        case State::Run: g = leadOff ? (t / 500) % 2 : true; break;
        case State::UsbBlock: r = (t % 2000) < 100; break;
        case State::LowBat: r = (t / 125) % 2; break;
        case State::Fault: r = true; break;
    }
    if (state == State::Run && selftest.done && !selftest.ok) r = (t % 1000) < 100;
    digitalWrite(PIN_LED_GRN, g);
    digitalWrite(PIN_LED_RED, r);
}

static void updateState() {
    vbus = readDivider(PIN_VBUS);
    vbat = vbat == 0 ? readDivider(PIN_VBAT) : vbat * 0.9f + readDivider(PIN_VBAT) * 0.1f;
    const bool usb = vbus > 3.0f && !ECG_BENCH_ALLOW_USB;
    State want;
    if (!adsOk) want = State::Fault;            // self-test failure = warning on page + LED, not a block
    else if (usb) want = State::UsbBlock;
    else if (vbat < VBAT_STOP || (state == State::LowBat && vbat < VBAT_RESUME)) want = State::LowBat;
    else want = State::Run;
    if (want == state) return;
    if (want == State::Run) adsRun(ads::Mode::Normal);
    else if (adsOk) adsRun(ads::Mode::Off);
    Serial.printf("# state %s -> ", stateName());
    state = want;
    Serial.printf("%s (vbat %.2f V, vbus %.2f V)\n", stateName(), vbat, vbus);
}

void setup() {
    Serial.begin(115200);
    pinMode(PIN_LED_GRN, OUTPUT);
    pinMode(PIN_LED_RED, OUTPUT);
    pinMode(PIN_BTN, INPUT_PULLUP);
    digitalWrite(PIN_LED_GRN, HIGH);
    digitalWrite(PIN_LED_RED, HIGH);                                  // lamp test during boot
    analogReadResolution(12);
    analogSetPinAttenuation(PIN_VBAT, ADC_11db);
    analogSetPinAttenuation(PIN_VBUS, ADC_11db);

    spiLock = xSemaphoreCreateMutex();
    xTaskCreatePinnedToCore(acqLoop, "acq", 4096, nullptr, configMAX_PRIORITIES - 2, &acqTask, 1);
    adsOk = ads::begin(&adsId);
    attachInterrupt(digitalPinToInterrupt(ads::PIN_DRDY), onDrdy, FALLING);
    Serial.printf("# ECG12 fw %s, ADS1298 ID 0x%02X %s\n", FW_VERSION, adsId, adsOk ? "OK" : "NOT FOUND");
    if (adsOk) {
        runSelfTest();
        printSelfTest();
    }
    state = State::Fault;
    vbat = 0;
    updateState();
    if (state == State::Fault) adsRun(ads::Mode::Off);

    uint8_t mac[6];
    WiFi.macAddress(mac);
    char ssid[16];
    snprintf(ssid, sizeof ssid, "ECG12-%02X%02X", mac[4], mac[5]);
    WiFi.mode(WIFI_AP);
    WiFi.softAP(ssid, WIFI_PASS, 6, 0, 2);
    WiFi.setSleep(false);
    server.begin();
    server.setNoDelay(true);
    Serial.printf("# Wi-Fi \"%s\" password \"%s\" -> http://%s\n", ssid, WIFI_PASS, WiFi.softAPIP().toString().c_str());
}

void loop() {
    static uint32_t tState = 0, tBtn = 0;
    static bool btnPrev = true;
    const uint32_t now = millis();

    if (now - tState >= 100) {
        tState = now;
        updateState();
        updateLeds();
    }
    // lead-off status from the newest frame
    uint32_t h = ringHead.load(std::memory_order_acquire);
    if (state == State::Run && h) leadOff = ads::leadOffMask(ads::status(ring[(h - 1) % RING]));
    else if (state != State::Run) leadOff = 0x1FF;

    const bool b = digitalRead(PIN_BTN);
    if (!b && btnPrev && now - tBtn > 300) { btnCount++; tBtn = now; }
    btnPrev = b;

    handleHttp();
    if (sse && !sse.connected()) sse.stop();
    if (sse) {
        if (state == State::Run && now - lastData >= 40) { lastData = now; sendData(); }
        if (now - lastStatus >= 500) { lastStatus = now; sendStatus(); }
    }

    if (Serial.available()) {
        char c = Serial.read();
        if (c == 's') {
            Serial.printf("# state %s vbat %.2f vbus %.2f leadoff 0x%03X frames %lu\n", stateName(), vbat, vbus, leadOff,
                          (unsigned long)ringHead.load());
            printSelfTest();
        } else if (c == 't') {
            runSelfTest();
            printSelfTest();
            state = State::Fault;                                     // force re-entry into the right mode
            updateState();
        }
    }
    delay(1);
}
