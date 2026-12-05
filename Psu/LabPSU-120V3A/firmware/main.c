/* LabPSU front panel, AT32F415CBT7: USB serial, two encoders, output button, OLED, fans, output relay.
 * Talks to the floating side (MCP4728 + ADS1115) over I2C through the ISO1540.
 *
 * PB6 SCL, PB7 SDA            PA6/PA7 fan PWM (TMR3 CH1/2)   PB12/PB13 fan 12 V switch
 * PA0/PA1 fan tach            PA4 heatsink NTC
 * PB0/PB1/PB10 voltage knob   PB15/PA8/PB5 current knob      PB11 output button, PB14 LED
 * PF6 output relay (HF158F, in the OUT- lead) */
#include "at32f415.h"
#include "usbd_core.h"
#include "usbd_int.h"
#include "cdc_class.h"
#include "cdc_desc.h"
#include <string.h>

#define DAC   0x60
#define ADC   0x49
#define OLED  0x3C
#define V_MAX 120000   /* mV */
#define I_MAX 3000     /* mA */
#define TICK_HZ 3000

/* ---- C library bits ------------------------------------------------------ */
void *memcpy(void *d, const void *s, size_t n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, size_t n) { uint8_t *a = d; while (n--) *a++ = (uint8_t)c; return d; }
void __libc_init_array(void) {}

/* ---- time ---------------------------------------------------------------- */
static volatile uint32_t ticks;
static void delay_us(uint32_t us)
{
    uint32_t start = DWT->CYCCNT, n = us * (system_core_clock / 1000000U);
    while (DWT->CYCCNT - start < n) ;
}
void usb_delay_us(uint32_t us) { delay_us(us); }
void usb_delay_ms(uint32_t ms) { while (ms--) delay_us(1000); }

static void system_clock_config(void)
{
    crm_reset();
    flash_psr_set(FLASH_WAIT_CYCLE_4);
    crm_clock_source_enable(CRM_CLOCK_SOURCE_HEXT, TRUE);
    while (crm_hext_stable_wait() == ERROR) ;
    crm_pll_config(CRM_PLL_SOURCE_HEXT_DIV, CRM_PLL_MULT_36);      /* 8 MHz / 2 * 36 = 144 MHz */
    crm_clock_source_enable(CRM_CLOCK_SOURCE_PLL, TRUE);
    while (crm_flag_get(CRM_PLL_STABLE_FLAG) != SET) ;
    crm_ahb_div_set(CRM_AHB_DIV_1);
    crm_apb2_div_set(CRM_APB2_DIV_2);
    crm_apb1_div_set(CRM_APB1_DIV_2);
    crm_auto_step_mode_enable(TRUE);
    crm_sysclk_switch(CRM_SCLK_PLL);
    while (crm_sysclk_switch_status_get() != CRM_SCLK_PLL) ;
    crm_auto_step_mode_enable(FALSE);
    system_core_clock_update();
}

/* ---- pins ----------------------------------------------------------------- */
static void pin(gpio_type *port, uint16_t pins, gpio_mode_type mode, gpio_output_type out, gpio_pull_type pull)
{
    gpio_init_type g;
    gpio_default_para_init(&g);
    g.gpio_pins = pins; g.gpio_mode = mode; g.gpio_out_type = out; g.gpio_pull = pull;
    g.gpio_drive_strength = GPIO_DRIVE_STRENGTH_MODERATE;
    gpio_init(port, &g);
}
#define READ(port, p)   (gpio_input_data_bit_read(port, p) != RESET)
#define WRITE(port, p, v) ((v) ? gpio_bits_set(port, p) : gpio_bits_reset(port, p))

/* ---- I2C, bit-banged, open drain with external pull-ups ------------------- */
#define SCL(v) WRITE(GPIOB, GPIO_PINS_6, v)
#define SDA(v) WRITE(GPIOB, GPIO_PINS_7, v)
static void i2c_delay(void) { delay_us(3); }
static void scl_high(void)
{
    uint32_t n = 500;                       /* the isolator makes edges slow: wait for the line, with a limit */
    SCL(1);
    while (!READ(GPIOB, GPIO_PINS_6) && --n) delay_us(1);
    i2c_delay();
}
static void i2c_start(void) { SDA(1); scl_high(); SDA(0); i2c_delay(); SCL(0); }
static void i2c_stop(void)  { SDA(0); i2c_delay(); scl_high(); SDA(1); i2c_delay(); }
static int i2c_put(uint8_t b)
{
    int i, ack;
    for (i = 0; i < 8; i++, b <<= 1) { SDA(b & 0x80); i2c_delay(); scl_high(); SCL(0); }
    SDA(1); i2c_delay(); scl_high();
    ack = !READ(GPIOB, GPIO_PINS_7);
    SCL(0);
    return ack;
}
static uint8_t i2c_get(int ack)
{
    int i; uint8_t b = 0;
    SDA(1);
    for (i = 0; i < 8; i++) { i2c_delay(); scl_high(); b = (uint8_t)((b << 1) | READ(GPIOB, GPIO_PINS_7)); SCL(0); }
    SDA(!ack); i2c_delay(); scl_high(); SCL(0); SDA(1);
    return b;
}
static int write_reg(uint8_t addr, uint8_t reg, uint16_t value)
{
    int ok;
    i2c_start();
    ok = i2c_put(addr << 1) && i2c_put(reg) && i2c_put(value >> 8) && i2c_put(value & 0xFF);
    i2c_stop();
    return ok;
}
static int adc_read(uint8_t channel, int16_t *result)
{
    uint8_t hi, lo;
    /* single shot, AINx to GND, +/-4.096 V, 860 SPS, comparator off */
    if (!write_reg(ADC, 1, (uint16_t)(0x83E3 | ((4 + channel) << 12)))) return 0;
    usb_delay_ms(3);
    i2c_start();
    if (!(i2c_put(ADC << 1) && i2c_put(0))) { i2c_stop(); return 0; }
    i2c_start();
    if (!i2c_put((ADC << 1) | 1)) { i2c_stop(); return 0; }
    hi = i2c_get(1); lo = i2c_get(0);
    i2c_stop();
    *result = (int16_t)((hi << 8) | lo);
    return 1;
}

/* MCP4728 multi-write, volatile registers only: internal 2.048 V reference, gain 2, so one count is 1 mV */
static int dac_write(uint8_t channel, uint16_t code)
{
    int ok;
    i2c_start();
    ok = i2c_put(DAC << 1) && i2c_put((uint8_t)(0x40 | (channel << 1))) && i2c_put((uint8_t)(0x90 | (code >> 8))) && i2c_put((uint8_t)code);
    i2c_stop();
    return ok;
}

/* ---- set-points ----------------------------------------------------------- */
static uint32_t set_mv = 0, set_ma = 100, meas_mv, meas_ma;
static int output_on, link_ok;

static const char *fault;                              /* "SHORT" / "OVER" until the output is switched on again */
static int short_trip = 1;
static uint32_t changed_at;                            /* tick of the last set-point or output change */

#define RELAY(v) WRITE(GPIOF, GPIO_PINS_6, v)

/* Channel A (voltage): out = DAC * 480k / 16k = 30 x.  Channel B (current): out = DAC * 10 / 134 / 0.1 ohm. */
static int apply(int live)
{
    uint32_t v = 0, i = 0;
    if (live) {
        v = set_mv / 30U;
        i = (set_ma * 134U) / 100U;
        if (v > 4095U) v = 4095U;
        if (i > 4095U) i = 4095U;
    }
    return dac_write(1, (uint16_t)i) && dac_write(0, (uint16_t)v);
}

/* The relay is only ever switched with the set-points at zero, so it never makes or breaks a working load. */
static void set_output(int on)
{
    changed_at = ticks;
    if (on && !output_on) {
        fault = 0;
        if (!apply(0)) return;
        RELAY(1);
        usb_delay_ms(20);
        output_on = apply(1);
    } else if (on) {
        output_on = apply(1);
    } else {
        apply(0);
        output_on = 0;
    }
    if (!output_on) {
        apply(0);
        usb_delay_ms(10);                               /* let the current collapse first */
        RELAY(0);
    }
    WRITE(GPIOB, GPIO_PINS_14, output_on);
}

/* Called after every measurement while the output is on. */
static void protect(void)
{
    static int shorted, over;
    uint32_t limit = set_ma < 950 ? set_ma : 950;      /* fold-back holds about 0.97 A into a short */
    if (!output_on || ticks - changed_at < TICK_HZ / 2) { shorted = over = 0; return; }
    if (short_trip && set_mv >= 2000 && meas_mv < 500 && meas_ma * 10U >= limit * 7U) shorted++; else shorted = 0;
    /* output well above the set-point and not just discharging after a down-step */
    if (meas_mv > set_mv + 6000 && ticks - changed_at > 3 * TICK_HZ) over++; else over = 0;
    if (shorted >= 2 || over >= 3) {
        const char *why = shorted >= 2 ? "SHORT" : "OVER";
        set_output(0);
        fault = why;
        shorted = over = 0;
    }
}

static void measure(void)
{
    int16_t v, i;
    link_ok = adc_read(0, &v) && adc_read(1, &i);
    if (!link_ok) {                                    /* floating side unpowered: never come back on by itself */
        output_on = 0;
        RELAY(0);
        WRITE(GPIOB, GPIO_PINS_14, 0);
        meas_mv = meas_ma = 0;
        return;
    }
    meas_mv = v > 0 ? (uint32_t)v * 6U : 0;            /* 125 uV/LSB * 48 */
    meas_ma = i > 0 ? (uint32_t)i * 5U / 34U : 0;      /* IMON = 0.85 V/A */
}

/* ---- knobs, button, fan switching: 3 kHz tick ----------------------------- */
static volatile int turns[2];                          /* detents since last read */
static volatile uint8_t pressed;                       /* bit 0: V knob, 1: I knob, 2: output button */
static volatile uint8_t chop[2] = {100, 100};          /* 12 V duty in percent (3-pin fans) */
static volatile uint16_t rpm_edges[2];                 /* falling edges counted over the last second */

static void encoder(int n, int a, int b)
{
    static uint8_t state[2] = {3, 3};
    static int8_t acc[2];
    static const int8_t step[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};
    uint8_t now = (uint8_t)((a << 1) | b);
    acc[n] = (int8_t)(acc[n] + step[(state[n] << 2) | now]);
    state[n] = now;
    if (now == 3 || now == 0) {                        /* 36 detents / 18 pulses: rests at both */
        if (acc[n] >= 2) turns[n]++;
        else if (acc[n] <= -2) turns[n]--;
        acc[n] = 0;
    }
}

void SysTick_Handler(void)
{
    static uint8_t phase, hold[3];
    static uint16_t second, edges[2];
    static int last_tach[2] = {1, 1};
    int i, level[3], t;

    ticks++;
    encoder(0, READ(GPIOB, GPIO_PINS_0), READ(GPIOB, GPIO_PINS_1));
    encoder(1, READ(GPIOB, GPIO_PINS_15), READ(GPIOA, GPIO_PINS_8));

    level[0] = !READ(GPIOB, GPIO_PINS_10);
    level[1] = !READ(GPIOB, GPIO_PINS_5);
    level[2] = !READ(GPIOB, GPIO_PINS_11);
    for (i = 0; i < 3; i++) {                          /* 20 ms debounce, one event per press */
        if (!level[i]) hold[i] = 0;
        else if (hold[i] <= 60 && ++hold[i] == 60) pressed |= (uint8_t)(1 << i);
    }

    if (++phase >= 100) phase = 0;                     /* 30 Hz */
    WRITE(GPIOB, GPIO_PINS_12, phase < chop[0]);
    WRITE(GPIOB, GPIO_PINS_13, phase < chop[1]);

    for (i = 0; i < 2; i++) {
        t = READ(GPIOA, i ? GPIO_PINS_1 : GPIO_PINS_0);
        if (last_tach[i] && !t) edges[i]++;
        last_tach[i] = t;
    }
    if (++second >= TICK_HZ) {
        second = 0;
        for (i = 0; i < 2; i++) { rpm_edges[i] = edges[i]; edges[i] = 0; }
    }
}

/* ---- fans ----------------------------------------------------------------- */
#define FAN_MIN 30
#define PWM_PERIOD 5760                                /* 144 MHz / 5760 = 25 kHz */
static uint8_t fan_pct[2] = {100, 100}, fan_manual[2] = {255, 255}, fan_pins[2] = {4, 4};
static int temperature = -1;                           /* degrees C; -1 = no sensor */

static void fan_apply(int n, uint8_t pct)
{
    uint32_t duty = fan_pins[n] == 4 ? (uint32_t)pct * PWM_PERIOD / 100 : PWM_PERIOD;
    fan_pct[n] = pct;
    chop[n] = fan_pins[n] == 4 ? 100 : pct;
    tmr_channel_value_set(TMR3, n ? TMR_SELECT_CHANNEL_2 : TMR_SELECT_CHANNEL_1, duty);
}

/* 10k NTC (B3435) to ground, 10k pull-up: 12-bit codes at 25, 30 ... 90 C */
static const uint16_t ntc_table[] = {2048, 1854, 1670, 1497, 1337, 1191, 1059, 941, 835, 741, 657, 584, 519, 462};

static void read_temperature(void)
{
    uint32_t code;
    unsigned i;
    adc_ordinary_software_trigger_enable(ADC1, TRUE);
    while (adc_flag_get(ADC1, ADC_CCE_FLAG) == RESET) ;
    code = adc_ordinary_conversion_data_get(ADC1);
    adc_flag_clear(ADC1, ADC_CCE_FLAG);
    if (code > 3200) { temperature = -1; return; }     /* open: no sensor */
    if (code < 130) { temperature = 99; return; }      /* shorted: treat as hot */
    for (i = 0; i < sizeof(ntc_table) / sizeof(ntc_table[0]) && code <= ntc_table[i]; i++) ;
    temperature = i ? 25 + 5 * (int)(i - 1) : 20;
}

/* automatic: 30 % up to 40 C, 100 % from 70 C; without a sensor it follows the output current */
static void fan_update(void)
{
    int n; uint8_t pct;
    read_temperature();
    if (temperature < 0) pct = link_ok ? (uint8_t)(FAN_MIN + (meas_ma > 3000 ? 70 : meas_ma * 70 / 3000)) : 100;
    else if (temperature <= 40) pct = FAN_MIN;
    else if (temperature >= 70) pct = 100;
    else pct = (uint8_t)(FAN_MIN + (temperature - 40) * 70 / 30);
    for (n = 0; n < 2; n++) fan_apply(n, fan_manual[n] == 255 ? pct : fan_manual[n]);
}

/* ---- text ------------------------------------------------------------------ */
static char *put_s(char *o, const char *s) { while (*s) *o++ = *s++; *o = 0; return o; }
static char *put_u(char *o, uint32_t v)
{
    char t[10]; int n = 0;
    do { t[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (n) *o++ = t[--n];
    *o = 0;
    return o;
}
static char *put_milli(char *o, uint32_t v)            /* 12345 -> "12.345" */
{
    o = put_u(o, v / 1000);
    *o++ = '.';
    *o++ = (char)('0' + v / 100 % 10); *o++ = (char)('0' + v / 10 % 10); *o++ = (char)('0' + v % 10);
    *o = 0;
    return o;
}
static int parse(const char *s, uint32_t *milli)
{
    uint32_t whole = 0, frac = 0, scale = 100;
    int any = 0;
    while (*s == ' ') s++;
    while (*s >= '0' && *s <= '9') { whole = whole * 10 + (uint32_t)(*s++ - '0'); any = 1; if (whole > 1000) return 0; }
    if (*s == '.') for (s++; *s >= '0' && *s <= '9'; s++) { frac += (uint32_t)(*s - '0') * scale; scale /= 10; any = 1; }
    if (!any || *s) return 0;
    *milli = whole * 1000 + frac;
    return 1;
}

/* ---- OLED (SSD1306 128x64) ------------------------------------------------- */
static const char glyphs[] = "0123456789.VAONFSETLIKCMPHR>- ";
static const uint8_t font[][5] = {
    {0x3E,0x51,0x49,0x45,0x3E}, {0x00,0x42,0x7F,0x40,0x00}, {0x42,0x61,0x51,0x49,0x46}, {0x21,0x41,0x45,0x4B,0x31},
    {0x18,0x14,0x12,0x7F,0x10}, {0x27,0x45,0x45,0x45,0x39}, {0x3C,0x4A,0x49,0x49,0x30}, {0x01,0x71,0x09,0x05,0x03},
    {0x36,0x49,0x49,0x49,0x36}, {0x06,0x49,0x49,0x29,0x1E}, {0x00,0x60,0x60,0x00,0x00}, {0x1F,0x20,0x40,0x20,0x1F},
    {0x7E,0x11,0x11,0x11,0x7E}, {0x3E,0x41,0x41,0x41,0x3E}, {0x7F,0x04,0x08,0x10,0x7F}, {0x7F,0x09,0x09,0x09,0x01},
    {0x46,0x49,0x49,0x49,0x31}, {0x7F,0x49,0x49,0x49,0x41}, {0x01,0x01,0x7F,0x01,0x01}, {0x7F,0x40,0x40,0x40,0x40},
    {0x00,0x41,0x7F,0x41,0x00}, {0x7F,0x08,0x14,0x22,0x41}, {0x3E,0x41,0x41,0x41,0x22}, {0x7F,0x02,0x0C,0x02,0x7F},
    {0x7F,0x09,0x09,0x09,0x06}, {0x7F,0x08,0x08,0x08,0x7F}, {0x7F,0x09,0x19,0x29,0x46}, {0x00,0x41,0x22,0x14,0x08}, {0x08,0x08,0x08,0x08,0x08}, {0x00,0x00,0x00,0x00,0x00},
};
_Static_assert(sizeof(font) / 5 == sizeof(glyphs) - 1, "font does not match glyph list");
static void oled_command(uint8_t c) { i2c_start(); i2c_put(OLED << 1); i2c_put(0x00); i2c_put(c); i2c_stop(); }
static void oled_line(uint8_t row, const char *s)
{
    int col, k; unsigned g;
    oled_command(0xB0 | row); oled_command(0x00); oled_command(0x10);
    i2c_start(); i2c_put(OLED << 1); i2c_put(0x40);
    for (col = 0; col < 21; col++) {
        char c = *s ? *s++ : ' ';
        for (g = 0; glyphs[g] && glyphs[g] != c; g++) ;
        if (!glyphs[g]) g = sizeof(glyphs) - 2;
        for (k = 0; k < 5; k++) i2c_put(font[g][k]);
        i2c_put(0);
    }
    i2c_put(0); i2c_put(0);
    i2c_stop();
}
static void oled_init(void)
{
    static const uint8_t init[] = {0xAE,0xD5,0x80,0xA8,0x3F,0xD3,0x00,0x40,0x8D,0x14,0x20,0x02,0xA1,0xC8,0xDA,0x12,
                                   0x81,0x7F,0xD9,0xF1,0xDB,0x40,0xA4,0xA6,0xAF};
    unsigned i;
    for (i = 0; i < sizeof(init); i++) oled_command(init[i]);
    for (i = 0; i < 8; i++) oled_line((uint8_t)i, "");
}

static uint32_t step_mv = 100, step_ma = 10;           /* push a knob to switch between fine and coarse */

static void show(void)
{
    char t[32], *p;
    oled_line(0, !link_ok ? "NO LINK" : output_on ? "ON" : fault ? fault : "OFF");
    p = put_milli(t, meas_mv); put_s(p, " V"); oled_line(2, t);
    p = put_milli(t, meas_ma); put_s(p, " A"); oled_line(3, t);
    p = put_s(t, "SET "); p = put_milli(p, set_mv); p = put_s(p, "V "); p = put_milli(p, set_ma); put_s(p, "A");
    oled_line(4, t);
    p = put_s(t, "STEP "); p = put_milli(p, step_mv); p = put_s(p, "V "); p = put_milli(p, step_ma); put_s(p, "A");
    oled_line(5, t);
    p = put_s(t, "FAN "); p = put_u(p, fan_pct[0]); p = put_s(p, " "); p = put_u(p, fan_pct[1]);
    if (temperature >= 0) { p = put_s(p, "  T "); p = put_u(p, (uint32_t)temperature); put_s(p, "C"); }
    oled_line(7, t);
}

/* ---- USB serial ------------------------------------------------------------ */
static otg_core_type otg;
void OTGFS1_IRQHandler(void) { usbd_irq_handler(&otg); }
void usb_usart_config(linecoding_type linecoding) { (void)linecoding; }   /* no real UART behind the port */

static void usb_puts(const char *s)
{
    static uint8_t buf[64];
    while (*s) {
        uint16_t n = 0;
        uint32_t start = ticks;
        while (n < 63 && *s) buf[n++] = (uint8_t)*s++;
        while (usb_vcp_send_data(&otg.dev, buf, n) != SUCCESS)
            if (ticks - start > TICK_HZ / 50) return;  /* host not reading: give up after 20 ms */
        while (ticks - start < 3) ;                    /* let the buffer go before reusing it */
    }
}

static void reply_status(void)
{
    char t[96], *p;
    int n;
    if (fault) { p = put_s(t, "FAULT "); p = put_s(p, fault); put_s(p, "\r\n"); usb_puts(t); }
    p = put_s(t, output_on ? "ON " : "OFF "); p = put_milli(p, meas_mv); p = put_s(p, "V "); p = put_milli(p, meas_ma);
    p = put_s(p, "A SET "); p = put_milli(p, set_mv); p = put_s(p, "V "); p = put_milli(p, set_ma);
    put_s(p, link_ok ? "A\r\n" : "A NOLINK\r\n"); usb_puts(t);
    for (n = 0; n < 2; n++) {
        p = put_s(t, n ? "FAN2 " : "FAN1 "); p = put_u(p, fan_pct[n]);
        p = put_s(p, fan_manual[n] == 255 ? "% auto " : "% manual "); p = put_u(p, fan_pins[n]); p = put_s(p, "-pin ");
        p = put_u(p, rpm_edges[n] * 30U); put_s(p, " rpm\r\n"); usb_puts(t);
    }
    if (temperature >= 0) { p = put_s(t, "TEMP "); p = put_u(p, (uint32_t)temperature); put_s(p, "C\r\n"); usb_puts(t); }
    else usb_puts("TEMP no sensor\r\n");
}

/* F50, F1 50, F2 50, FA (automatic), M1 3 / M1 4 (fan has 3 / 4 pins) */
static int fan_command(const char *line)
{
    const char *s = line + 1;
    int first = 0, last = 1, n;
    uint32_t value;
    if ((s[0] == '1' || s[0] == '2') && s[1] == ' ') { first = last = s[0] - '1'; s += 2; }
    if (line[0] == 'F' && s[0] == 'A' && !s[1]) value = 255;
    else {
        if (!parse(s, &value)) return 0;
        value /= 1000;
        if (line[0] == 'M' ? (value != 3 && value != 4) : value > 100) return 0;
    }
    for (n = first; n <= last; n++) {
        if (line[0] == 'M') fan_pins[n] = (uint8_t)value; else fan_manual[n] = (uint8_t)value;
    }
    fan_update();
    return 1;
}

static void command(const char *line)
{
    uint32_t value;
    int on = output_on;
    if (line[0] == '?') { reply_status(); return; }
    if (line[0] == 'P' && (line[1] == '0' || line[1] == '1') && !line[2]) {
        short_trip = line[1] - '0';
        usb_puts("OK\r\n");
        return;
    }
    if (line[0] == 'F' || line[0] == 'M') {
        usb_puts(fan_command(line) ? "OK\r\n" : "ERR use: F<0-100> F1 <pct> F2 <pct> FA M1 <3|4> M2 <3|4>\r\n");
        return;
    }
    if (line[0] == 'V' && parse(line + 1, &value) && value <= V_MAX) set_mv = value;
    else if (line[0] == 'I' && parse(line + 1, &value) && value <= I_MAX) set_ma = value;
    else if (line[0] == 'O' && line[1] == 'N' && !line[2]) on = 1;
    else if (line[0] == 'O' && line[1] == 'F' && line[2] == 'F' && !line[3]) on = 0;
    else { usb_puts("ERR use: V<volt> I<amp> ON OFF P0 P1 F M ?\r\n"); return; }
    set_output(on);
    usb_puts(on && !output_on ? "ERR NOLINK\r\n" : "OK\r\n");
}

static void serial_poll(void)
{
    static uint8_t rx[64];
    static char line[16];
    static unsigned len;
    uint16_t i, n = usb_vcp_get_rxdata(&otg.dev, rx);
    for (i = 0; i < n; i++) {
        char c = (char)rx[i];
        if (c == '\r' || c == '\n') {
            if (len) { line[len] = 0; command(line); len = 0; }
        } else if (len < sizeof(line) - 1) {
            line[len++] = (c >= 'a' && c <= 'z') ? (char)(c - 32) : c;
        }
    }
}

/* knobs and button; returns 1 if something changed */
static int panel_poll(void)
{
    int tv, ti;
    uint8_t keys;
    __disable_irq();
    tv = turns[0]; ti = turns[1]; keys = pressed;
    turns[0] = turns[1] = 0; pressed = 0;
    __enable_irq();
    if (!(tv || ti || keys)) return 0;
    if (keys & 1) step_mv = step_mv == 100 ? 1000 : 100;
    if (keys & 2) step_ma = step_ma == 10 ? 100 : 10;
    if (tv) {
        int32_t v = (int32_t)set_mv + tv * (int32_t)step_mv;
        set_mv = v < 0 ? 0 : v > V_MAX ? V_MAX : (uint32_t)v;
    }
    if (ti) {
        int32_t v = (int32_t)set_ma + ti * (int32_t)step_ma;
        set_ma = v < 0 ? 0 : v > I_MAX ? I_MAX : (uint32_t)v;
    }
    set_output((keys & 4) ? !output_on : output_on);
    return 1;
}

/* ---- start-up --------------------------------------------------------------- */
static void hardware_init(void)
{
    tmr_output_config_type oc;
    adc_base_config_type adc;

    crm_periph_clock_enable(CRM_GPIOA_PERIPH_CLOCK, TRUE);
    crm_periph_clock_enable(CRM_GPIOB_PERIPH_CLOCK, TRUE);
    crm_periph_clock_enable(CRM_IOMUX_PERIPH_CLOCK, TRUE);
    crm_periph_clock_enable(CRM_TMR3_PERIPH_CLOCK, TRUE);
    crm_periph_clock_enable(CRM_ADC1_PERIPH_CLOCK, TRUE);

    SCL(1); SDA(1);
    pin(GPIOB, GPIO_PINS_6 | GPIO_PINS_7, GPIO_MODE_OUTPUT, GPIO_OUTPUT_OPEN_DRAIN, GPIO_PULL_NONE);
    gpio_bits_set(GPIOB, GPIO_PINS_12 | GPIO_PINS_13);                 /* fans powered */
    gpio_bits_reset(GPIOB, GPIO_PINS_14);
    crm_periph_clock_enable(CRM_GPIOF_PERIPH_CLOCK, TRUE);
    gpio_bits_reset(GPIOF, GPIO_PINS_6);                               /* relay open */
    pin(GPIOF, GPIO_PINS_6, GPIO_MODE_OUTPUT, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_NONE);
    pin(GPIOB, GPIO_PINS_12 | GPIO_PINS_13 | GPIO_PINS_14, GPIO_MODE_OUTPUT, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_NONE);
    pin(GPIOB, GPIO_PINS_0 | GPIO_PINS_1 | GPIO_PINS_5 | GPIO_PINS_10 | GPIO_PINS_11 | GPIO_PINS_15,
        GPIO_MODE_INPUT, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_UP);
    pin(GPIOA, GPIO_PINS_8, GPIO_MODE_INPUT, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_UP);
    pin(GPIOA, GPIO_PINS_0 | GPIO_PINS_1, GPIO_MODE_INPUT, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_NONE);
    pin(GPIOA, GPIO_PINS_4, GPIO_MODE_ANALOG, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_NONE);
    pin(GPIOA, GPIO_PINS_6 | GPIO_PINS_7, GPIO_MODE_MUX, GPIO_OUTPUT_PUSH_PULL, GPIO_PULL_NONE);

    tmr_base_init(TMR3, PWM_PERIOD - 1, 0);
    tmr_cnt_dir_set(TMR3, TMR_COUNT_UP);
    tmr_output_default_para_init(&oc);
    oc.oc_mode = TMR_OUTPUT_CONTROL_PWM_MODE_A;
    oc.oc_output_state = TRUE;
    tmr_output_channel_config(TMR3, TMR_SELECT_CHANNEL_1, &oc);
    tmr_output_channel_config(TMR3, TMR_SELECT_CHANNEL_2, &oc);
    tmr_channel_value_set(TMR3, TMR_SELECT_CHANNEL_1, PWM_PERIOD);
    tmr_channel_value_set(TMR3, TMR_SELECT_CHANNEL_2, PWM_PERIOD);
    tmr_counter_enable(TMR3, TRUE);

    crm_adc_clock_div_set(CRM_ADC_DIV_6);
    adc_base_default_para_init(&adc);
    adc.ordinary_channel_length = 1;
    adc_base_config(ADC1, &adc);
    adc_ordinary_channel_set(ADC1, ADC_CHANNEL_4, 1, ADC_SAMPLETIME_239_5);
    adc_ordinary_conversion_trigger_set(ADC1, ADC12_ORDINARY_TRIG_SOFTWARE, TRUE);
    adc_enable(ADC1, TRUE);
    adc_calibration_init(ADC1);
    while (adc_calibration_init_status_get(ADC1)) ;
    adc_calibration_start(ADC1);
    while (adc_calibration_status_get(ADC1)) ;
}

static void usb_start(void)
{
    crm_periph_clock_enable(CRM_OTGFS1_PERIPH_CLOCK, TRUE);
    crm_usb_clock_div_set(CRM_USB_DIV_3);              /* 144 MHz / 3 = 48 MHz */
    nvic_irq_enable(OTGFS1_IRQn, 1, 0);
    usbd_init(&otg, USB_FULL_SPEED_CORE_ID, USB_ID, &cdc_class_handler, &cdc_desc_handler);
}

int main(void)
{
    uint32_t last = 0;

    nvic_priority_group_config(NVIC_PRIORITY_GROUP_4);
    system_clock_config();
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    hardware_init();
    SysTick_Config(system_core_clock / TICK_HZ);
    usb_start();
    usb_delay_ms(200);                                 /* floating supplies and OLED settle */
    set_output(0);                                     /* an MCU reset must not leave the output on */
    oled_init();

    for (;;) {
        static uint32_t drawn;
        serial_poll();
        if (panel_poll()) show();
        if (ticks - last >= TICK_HZ / 20) {
            last = ticks;
            measure();
            protect();
        }
        if (ticks - drawn >= TICK_HZ / 4) {
            drawn = ticks;
            fan_update();
            show();
        }
    }
}
