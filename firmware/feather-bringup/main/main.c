/*
 * Chirp Feather bring-up test.
 *
 * A throwaway program for checking the wiring of the Chirp handheld one part at a time,
 * before the case is closed. It is not the real firmware: there is no radio, no streaming
 * and no keyboard here.
 *
 *   LED (red, D13)  heartbeat: 1 blink per second. While a button is held it flickers fast,
 *                   so the buttons can be checked on battery power with no PC attached.
 *   Buttons         D6 = upper (mic end), D5 = lower (USB-C end). Each press and release is
 *                   printed. Internal pull-ups are on: a pressed button reads LOW.
 *   Microphone      D12 powers the mic (so firmware can switch it off later). I2S clock and
 *                   data on D9 (BCLK), D10 (LRCLK) and D11 (DOUT). Twice a second it prints a
 *                   level bar, or says what looks wrong.
 *   Slide switch    No code: sliding it to the OFF side ties EN to GND and the board stops.
 *
 * Output goes to the Feather's USB-C port (the chip's built-in USB Serial/JTAG, not TinyUSB,
 * so the board can be re-flashed through the case's USB slot without the BOOT button).
 *
 * Pin numbers are the ESP32-S3 GPIO behind each Feather label (D5 = GPIO5 ... D13 = GPIO13),
 * checked against the module pad numbers in Adafruit's board file.
 */
#include <inttypes.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define PIN_LED        GPIO_NUM_13   // D13, the red LED on the Feather
#define PIN_MIC_POWER  GPIO_NUM_12   // D12 -> mic 3V
#define PIN_MIC_DOUT   GPIO_NUM_11   // D11 <- mic DOUT
#define PIN_MIC_LRCLK  GPIO_NUM_10   // D10 -> mic LRCLK
#define PIN_MIC_BCLK   GPIO_NUM_9    // D9  -> mic BCLK
#define PIN_BTN_UPPER  GPIO_NUM_6    // D6, upper button (mic end)
#define PIN_BTN_LOWER  GPIO_NUM_5    // D5, lower button (USB-C end)

// ------------------------------------------------------------------ helpers
static double now_s(void)
{
    return (double)esp_timer_get_time() / 1e6;
}

// ------------------------------------------------------------------ buttons
typedef struct {
    gpio_num_t pin;
    const char *label;
    bool down;          // debounced state
    int disagree;       // consecutive samples that differ from the debounced state
    unsigned presses;
} button_t;

static button_t s_btn[] = {
    { PIN_BTN_UPPER, "UPPER button (D6, mic end)",   false, 0, 0 },
    { PIN_BTN_LOWER, "LOWER button (D5, USB-C end)", false, 0, 0 },
};
#define N_BTN (sizeof(s_btn) / sizeof(s_btn[0]))

static volatile bool s_any_down;

static void button_task(void *arg)
{
    vTaskDelay(pdMS_TO_TICKS(100));
    for (size_t i = 0; i < N_BTN; i++) {
        if (gpio_get_level(s_btn[i].pin) == 0) {
            printf("WARNING: %s reads LOW right at start-up. If you are not pressing it, the pin is\n"
                   "         shorted to GND, or the switch is wired across two legs on the same side\n"
                   "         (those conduct all the time; use diagonal legs).\n", s_btn[i].label);
        }
    }
    for (;;) {
        bool any = false;
        for (size_t i = 0; i < N_BTN; i++) {
            button_t *b = &s_btn[i];
            bool raw = (gpio_get_level(b->pin) == 0);
            if (raw == b->down) {
                b->disagree = 0;
            } else if (++b->disagree >= 4) {            // 4 samples x 5 ms = 20 ms debounce
                b->down = raw;
                b->disagree = 0;
                if (raw) {
                    b->presses++;
                }
                if (raw) {
                    printf("[%8.2f s] %s PRESSED (press %u)\n", now_s(), b->label, b->presses);
                } else {
                    printf("[%8.2f s] %s released\n", now_s(), b->label);
                }
            }
            any = any || b->down;
        }
        s_any_down = any;
        vTaskDelay(pdMS_TO_TICKS(5));
    }
}

// ------------------------------------------------------------------ LED heartbeat
static void led_task(void *arg)
{
    for (;;) {
        int half_ms = s_any_down ? 60 : 500;
        gpio_set_level(PIN_LED, 1);
        vTaskDelay(pdMS_TO_TICKS(half_ms));
        gpio_set_level(PIN_LED, 0);
        vTaskDelay(pdMS_TO_TICKS(half_ms));
    }
}

// ------------------------------------------------------------------ microphone
static const uint32_t k_rates[] = { 16000, 48000 };
#define N_RATES            (sizeof(k_rates) / sizeof(k_rates[0]))
#define FRAMES_PER_READ    256
#define WINDOW_US          500000
#define BAD_WINDOWS_MAX    6            // 3 s of no data at one rate, then try the next
#define FULL_SCALE         131072.0     // 2^17: the mic gives 18-bit signed samples
#define BAR_WIDTH          32

static int32_t s_buf[FRAMES_PER_READ * 2];      // stereo: left, right, left, right ...

static i2s_chan_handle_t mic_open(uint32_t rate)
{
    i2s_chan_handle_t rx = NULL;
    i2s_chan_config_t cc = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    if (i2s_new_channel(&cc, NULL, &rx) != ESP_OK) {
        printf("mic: i2s_new_channel failed\n");
        return NULL;
    }
    i2s_std_config_t sc = {
        .clk_cfg  = I2S_STD_CLK_DEFAULT_CONFIG(rate),
        // 32-bit slots, stereo, so both channels are seen and the mic's SEL setting shows up
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = PIN_MIC_BCLK,
            .ws   = PIN_MIC_LRCLK,
            .dout = I2S_GPIO_UNUSED,
            .din  = PIN_MIC_DOUT,
            .invert_flags = { .mclk_inv = false, .bclk_inv = false, .ws_inv = false },
        },
    };
    if (i2s_channel_init_std_mode(rx, &sc) != ESP_OK || i2s_channel_enable(rx) != ESP_OK) {
        printf("mic: I2S start failed at %" PRIu32 " Hz\n", rate);
        i2s_del_channel(rx);
        return NULL;
    }
    // The mic drives DOUT only in its own channel slot. A pull-down makes the idle slot (and a
    // DOUT wire that is not connected) read as zero instead of random noise.
    gpio_pulldown_en(PIN_MIC_DOUT);
    return rx;
}

static void mic_close(i2s_chan_handle_t rx)
{
    if (rx) {
        i2s_channel_disable(rx);
        i2s_del_channel(rx);
    }
}

static void make_bar(char *out, double rms)
{
    double db = 20.0 * log10((rms < 1.0 ? 1.0 : rms) / FULL_SCALE);
    int n = (int)((db + 90.0) / 60.0 * BAR_WIDTH + 0.5);     // -90 dBFS empty, -30 dBFS full
    if (n < 0) {
        n = 0;
    }
    if (n > BAR_WIDTH) {
        n = BAR_WIDTH;
    }
    for (int i = 0; i < BAR_WIDTH; i++) {
        out[i] = (i < n) ? '#' : '.';
    }
    out[BAR_WIDTH] = 0;
}

static void mic_task(void *arg)
{
    size_t rate_idx = 0;
    int bad_windows = 0;
    i2s_chan_handle_t rx = NULL;
    bool announce = true;

    for (;;) {
        if (!rx) {
            rx = mic_open(k_rates[rate_idx]);
            if (!rx) {
                vTaskDelay(pdMS_TO_TICKS(1000));
                continue;
            }
            announce = true;
        }

        // one window: about half a second of audio, summarised per channel
        double ss[2] = { 0, 0 };
        double peak[2] = { 0, 0 };
        int32_t vmin[2] = { INT32_MAX, INT32_MAX };
        int32_t vmax[2] = { INT32_MIN, INT32_MIN };
        uint64_t frames = 0;
        int read_errors = 0;
        int64_t t_end = esp_timer_get_time() + WINDOW_US;

        while (esp_timer_get_time() < t_end) {
            size_t got = 0;
            esp_err_t e = i2s_channel_read(rx, s_buf, sizeof(s_buf), &got, 200);
            if (e != ESP_OK || got < 8) {
                read_errors++;
                vTaskDelay(pdMS_TO_TICKS(10));
                continue;
            }
            size_t n = got / 8;                     // frames: 2 x 4 bytes each
            if (announce) {
                announce = false;
                printf("mic: running at %" PRIu32 " Hz. First raw words: L=%08" PRIX32 " R=%08" PRIX32
                       "  L=%08" PRIX32 " R=%08" PRIX32 "\n", k_rates[rate_idx],
                       (uint32_t)s_buf[0], (uint32_t)s_buf[1], (uint32_t)s_buf[2], (uint32_t)s_buf[3]);
            }
            for (int ch = 0; ch < 2; ch++) {
                double sum = 0;
                for (size_t i = 0; i < n; i++) {
                    int32_t x = s_buf[2 * i + ch] >> 14;        // 18-bit signed sample
                    sum += x;
                    if (x < vmin[ch]) {
                        vmin[ch] = x;
                    }
                    if (x > vmax[ch]) {
                        vmax[ch] = x;
                    }
                }
                double mean = sum / (double)n;                  // remove the mic's DC offset
                for (size_t i = 0; i < n; i++) {
                    double d = (double)(s_buf[2 * i + ch] >> 14) - mean;
                    ss[ch] += d * d;
                    if (fabs(d) > peak[ch]) {
                        peak[ch] = fabs(d);
                    }
                }
            }
            frames += n;
        }

        unsigned khz = (unsigned)(k_rates[rate_idx] / 1000);
        bool bad = false;
        if (frames == 0) {
            printf("mic: %2u kHz  I2S read failed (%d errors). The I2S clock is not running.\n", khz, read_errors);
            bad = true;
        } else if (vmax[0] == vmin[0] && vmax[1] == vmin[1]) {
            if (vmax[0] == 0 && vmax[1] == 0) {
                printf("mic: %2u kHz  NO DATA (all zeros). Check, in order: mic 3V (D12 high) and GND,\n"
                       "             then BCLK (D9) and LRCLK (D10), then DOUT (D11).\n", khz);
            } else {
                printf("mic: %2u kHz  STUCK at %" PRId32 " on both channels. DOUT (D11) is probably shorted\n"
                       "             to 3V or GND, or the mic has no power.\n", khz, vmax[0]);
            }
            bad = true;
        } else {
            int ch = (ss[1] > ss[0]) ? 1 : 0;
            double rms = sqrt(ss[ch] / (double)frames);
            double db = 20.0 * log10((rms < 1.0 ? 1.0 : rms) / FULL_SCALE);
            char bar[BAR_WIDTH + 1];
            make_bar(bar, rms);
            printf("mic: %2u kHz  %c  [%s]  rms %6.0f (%6.1f dBFS)  peak %6.0f%s\n", khz,
                   ch ? 'R' : 'L', bar, rms, db, peak[ch],
                   ch ? "   (right channel: is SEL tied to 3V?)" : "");
        }

        if (bad) {
            if (++bad_windows >= BAD_WINDOWS_MAX) {
                bad_windows = 0;
                rate_idx = (rate_idx + 1) % N_RATES;
                printf("mic: no data for 3 s, trying %" PRIu32 " Hz\n", k_rates[rate_idx]);
                mic_close(rx);
                rx = NULL;
            }
        } else {
            bad_windows = 0;
        }
    }
}

// ------------------------------------------------------------------ start-up
void app_main(void)
{
    vTaskDelay(pdMS_TO_TICKS(1500));        // let a serial monitor attach before the banner
    printf("\n\n=== Chirp Feather bring-up test ===\n");
    printf("  LED (D13)  blinks once a second; flickers fast while a button is held\n");
    printf("  buttons    D6 = upper (mic end), D5 = lower (USB-C end); presses are listed below\n");
    printf("  mic        powered from D12; I2S on D9 / D10 / D11; a level bar prints twice a second\n");
    printf("  Try: press each button, tap or talk at the cone, slide the power switch to OFF\n\n");

    gpio_config_t out = {
        .pin_bit_mask = (1ULL << PIN_LED) | (1ULL << PIN_MIC_POWER),
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_config(&out);
    gpio_set_level(PIN_LED, 0);
    gpio_set_level(PIN_MIC_POWER, 1);       // mic on
    vTaskDelay(pdMS_TO_TICKS(100));         // the mic needs a little time to wake up

    gpio_config_t in = {
        .pin_bit_mask = (1ULL << PIN_BTN_UPPER) | (1ULL << PIN_BTN_LOWER),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    gpio_config(&in);

    xTaskCreate(led_task, "led", 2048, NULL, 1, NULL);
    xTaskCreate(button_task, "buttons", 4096, NULL, 2, NULL);
    xTaskCreate(mic_task, "mic", 6144, NULL, 3, NULL);
}
