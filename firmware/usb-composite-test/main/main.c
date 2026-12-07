/*
 * Chirp dongle bench test: can one USB-A dongle (ESP32-S3, LILYGO T-Dongle-S3) be a
 * microphone AND a keyboard at the same time, as Wispr Flow needs?
 *
 * What it does (no radio involved yet):
 *   - Microphone: streams a steady 440 Hz tone, 16 kHz mono 16-bit, so the PC side can
 *     record it and check the audio arrives cleanly.
 *   - Keyboard:   holding the BOOT button holds Right-Shift + F13 (both harmless).
 *                 Serial commands do the same without touching the board:
 *                   k = tap Right-Shift + F13      m = tap Right-Shift alone (modifier only)
 *                   s = print status               r = reboot into the bootloader
 *   - Serial:     a log port ("Chirp Log"). Opening it at 1200 baud and closing it again
 *                 reboots into the bootloader, so re-flashing needs no BOOT button.
 *   - LED:        red = not connected to a PC, blue = connected, green = microphone open,
 *                 white = key held.
 */
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "soc/rtc_cntl_reg.h"
#include "tusb.h"
#include "usb_device_uac.h"
#include "usb_ids.h"

static const char *TAG = "chirp_test";

#define PIN_BOOT_BUTTON  GPIO_NUM_0
#define PIN_LED_CLK      GPIO_NUM_39    // APA102 on the T-Dongle-S3 (from LILYGO's pin table)
#define PIN_LED_DIN      GPIO_NUM_40

#define HID_KEY_F13_CODE   0x68
#define HID_MOD_RSHIFT     0x20
#define TONE_HZ            440.0f

static volatile bool s_mounted;
static volatile bool s_suspended;
static volatile bool s_key_down;
static volatile bool s_touch_1200;
static volatile int64_t s_last_mic_us;
static volatile uint32_t s_mic_calls;
static SemaphoreHandle_t s_log_lock;

// ------------------------------------------------------------------ log over the serial port
static void cdc_log(const char *fmt, ...)
{
    char line[160];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(line, sizeof(line) - 2, fmt, ap);
    va_end(ap);
    if (n < 0) {
        return;
    }
    if (n > (int)sizeof(line) - 3) {
        n = sizeof(line) - 3;
    }
    line[n++] = '\r';
    line[n++] = '\n';
    ESP_LOGI(TAG, "%.*s", n - 2, line);
    if (s_log_lock && xSemaphoreTake(s_log_lock, pdMS_TO_TICKS(20))) {
        if (tud_cdc_connected()) {
            tud_cdc_write(line, n);
            tud_cdc_write_flush();
        }
        xSemaphoreGive(s_log_lock);
    }
}

// ------------------------------------------------------------------ APA102 status LED
static void apa_byte(uint8_t b)
{
    for (int i = 7; i >= 0; i--) {
        gpio_set_level(PIN_LED_DIN, (b >> i) & 1);
        gpio_set_level(PIN_LED_CLK, 1);
        gpio_set_level(PIN_LED_CLK, 0);
    }
}

static void led_set(uint8_t r, uint8_t g, uint8_t b)
{
    for (int i = 0; i < 4; i++) apa_byte(0x00);       // start frame
    apa_byte(0xE0 | 4);                               // one LED, low brightness
    apa_byte(b);
    apa_byte(g);
    apa_byte(r);
    for (int i = 0; i < 4; i++) apa_byte(0xFF);       // end frame
}

// ------------------------------------------------------------------ microphone (test tone)
static esp_err_t mic_input_cb(uint8_t *buf, size_t len, size_t *bytes_read, void *ctx)
{
    static float phase;
    int16_t *s = (int16_t *)buf;
    size_t n = len / sizeof(int16_t);
    const float step = 2.0f * (float)M_PI * TONE_HZ / (float)CONFIG_UAC_SAMPLE_RATE;
    for (size_t i = 0; i < n; i++) {
        s[i] = (int16_t)(sinf(phase) * 9000.0f);       // about -11 dBFS
        phase += step;
        if (phase > 2.0f * (float)M_PI) {
            phase -= 2.0f * (float)M_PI;
        }
    }
    *bytes_read = len;
    s_last_mic_us = esp_timer_get_time();
    s_mic_calls++;
    return ESP_OK;
}

// ------------------------------------------------------------------ keyboard
static void key_report(bool down, bool with_f13)
{
    uint8_t keys[6] = {0};
    if (down && with_f13) {
        keys[0] = HID_KEY_F13_CODE;
    }
    // The previous report may still be in flight; a missed key-up would leave the key stuck.
    for (int i = 0; i < 50 && !tud_hid_ready(); i++) {
        vTaskDelay(pdMS_TO_TICKS(2));
    }
    if (tud_hid_ready()) {
        tud_hid_keyboard_report(0, down ? HID_MOD_RSHIFT : 0, keys);
    } else if (!down) {
        cdc_log("WARNING: key-up report could not be sent");
    }
}

static void key_tap(bool with_f13)
{
    key_report(true, with_f13);
    s_key_down = true;
    vTaskDelay(pdMS_TO_TICKS(300));
    key_report(false, with_f13);
    s_key_down = false;
}

// ------------------------------------------------------------------ reboot into the ROM bootloader
static void reboot_to_bootloader(void)
{
    cdc_log("rebooting into the bootloader");
    vTaskDelay(pdMS_TO_TICKS(100));
    REG_WRITE(RTC_CNTL_OPTION1_REG, RTC_CNTL_FORCE_DOWNLOAD_BOOT);
    esp_restart();
}

// ------------------------------------------------------------------ TinyUSB callbacks
void tud_mount_cb(void)
{
    s_mounted = true;
    s_suspended = false;
}

void tud_umount_cb(void)
{
    s_mounted = false;
}

void tud_suspend_cb(bool remote_wakeup_en)
{
    (void)remote_wakeup_en;
    s_suspended = true;
}

void tud_resume_cb(void)
{
    s_suspended = false;
}

uint16_t tud_hid_get_report_cb(uint8_t instance, uint8_t report_id, hid_report_type_t report_type,
                               uint8_t *buffer, uint16_t reqlen)
{
    (void)instance; (void)report_id; (void)report_type; (void)buffer; (void)reqlen;
    return 0;
}

void tud_hid_set_report_cb(uint8_t instance, uint8_t report_id, hid_report_type_t report_type,
                           uint8_t const *buffer, uint16_t bufsize)
{
    (void)instance; (void)report_id; (void)report_type; (void)buffer; (void)bufsize;   // keyboard LEDs: ignored
}

void tud_cdc_line_coding_cb(uint8_t itf, cdc_line_coding_t const *coding)
{
    (void)itf;
    s_touch_1200 = (coding->bit_rate == 1200);
}

void tud_cdc_line_state_cb(uint8_t itf, bool dtr, bool rts)
{
    (void)itf; (void)rts;
    if (!dtr && s_touch_1200) {         // 1200 baud, then closed: the usual "reboot to bootloader" signal
        reboot_to_bootloader();
    }
}

// ------------------------------------------------------------------ main loop
static void app_task(void *arg)
{
    bool mic_was_open = false;
    bool mounted_was = false;
    int tick = 0;

    for (;;) {
        // BOOT button held = key held
        bool pressed = (gpio_get_level(PIN_BOOT_BUTTON) == 0);
        if (pressed && !s_key_down && s_mounted) {
            s_key_down = true;
            key_report(true, true);
            cdc_log("BOOT held: Right-Shift + F13 down");
        } else if (!pressed && s_key_down && gpio_get_level(PIN_BOOT_BUTTON) == 1) {
            key_report(false, true);
            s_key_down = false;
            cdc_log("BOOT released: keys up");
        }

        // commands from the serial port
        while (tud_cdc_available()) {
            char c = 0;
            tud_cdc_read(&c, 1);
            if (c == 'k') {
                cdc_log("tap: Right-Shift + F13");
                key_tap(true);
            } else if (c == 'm') {
                cdc_log("tap: Right-Shift alone");
                key_tap(false);
            } else if (c == 's') {
                cdc_log("status: mounted=%d suspended=%d mic_calls=%lu uptime=%llus", s_mounted, s_suspended,
                        (unsigned long)s_mic_calls, (unsigned long long)(esp_timer_get_time() / 1000000));
            } else if (c == 'r') {
                reboot_to_bootloader();
            }
        }

        bool mic_open = (esp_timer_get_time() - s_last_mic_us) < 100000 && s_last_mic_us != 0;
        if (mic_open != mic_was_open) {
            cdc_log(mic_open ? "microphone opened by the PC" : "microphone closed");
            mic_was_open = mic_open;
        }
        if (s_mounted != mounted_was) {
            cdc_log(s_mounted ? "USB connected to the PC" : "USB disconnected");
            mounted_was = s_mounted;
        }

        if (tick++ % 4 == 0) {      // refresh the LED about five times a second
            if (s_key_down)        led_set(60, 60, 60);
            else if (mic_open)     led_set(0, 80, 0);
            else if (s_mounted)    led_set(0, 0, 80);
            else                   led_set(80, 0, 0);
        }
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

void app_main(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(usb_serial_string, sizeof(usb_serial_string), "%02X%02X%02X%02X%02X%02X",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);

    s_log_lock = xSemaphoreCreateMutex();

    gpio_config_t out = {
        .pin_bit_mask = (1ULL << PIN_LED_CLK) | (1ULL << PIN_LED_DIN),
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_config(&out);
    gpio_config_t in = {
        .pin_bit_mask = (1ULL << PIN_BOOT_BUTTON),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    gpio_config(&in);
    led_set(80, 0, 0);

    uac_device_config_t cfg = {
        .output_cb = NULL,              // no speaker
        .input_cb = mic_input_cb,
        .set_mute_cb = NULL,
        .set_volume_cb = NULL,
        .cb_ctx = NULL,
        .skip_tinyusb_init = false,     // the UAC component starts TinyUSB with our descriptors
        .spk_itf_num = 0,
        .mic_itf_num = TEST_ITF_AUDIO_STREAMING_MIC,
    };
    ESP_ERROR_CHECK(uac_device_init(&cfg));

    xTaskCreate(app_task, "app", 4096, NULL, 5, NULL);
}
