/*
 * Chirp dongle firmware (LILYGO T-Dongle-S3): ESP-NOW from the handheld -> USB microphone + keyboard.
 *
 *   USB          one device with a microphone (16 kHz mono), a keyboard and a serial log port.
 *   Radio        broadcasts HELLO twice a second so the handheld can find it, then receives the
 *                handheld's audio and button state (see ../common/chirp_link.h).
 *   Microphone   the PC always sees an open microphone. It carries the handheld's audio while there
 *                is some, and silence otherwise.
 *   Keyboard     each button sends the keys saved in the settings (settings.c). Out of the box:
 *                upper button (push-to-talk) held -> Win + Alt held (Win first, then Alt, like fingers)
 *                lower button held                -> Enter held, like a real Enter key
 *                A key goes down the moment the handheld says so. The push-to-talk keys come up only
 *                after the audio already queued has played out, so the last word is not cut off, and a
 *                quick double-tap still gives two separate presses. If the handheld goes quiet while a
 *                key is down, the key is released (no stuck keys).
 *   BOOT button  holding it acts as push-to-talk, handy for testing the PC side without the handheld.
 *   Serial port  a "Chirp Log" COM port: a readable log, one-letter commands (s status, t test tone on/off,
 *                m tap the push-to-talk keys, r reboot into the bootloader) and the Chirp app's '@' commands
 *                (@info, @status, @get, @set, @defaults, @boot). Opening it at 1200 baud and closing it also
 *                reboots into the bootloader, so re-flashing needs no BOOT button.
 *   Screen       a spinning 3D logo (lcd_logo.c) and the handheld's battery.
 *   LED          red = no PC, blue = PC but no handheld, cyan = handheld linked, green = audio
 *                arriving, white = a key is held, magenta = not paired. A setting turns it off.
 *   Pairing      the Chirp app gives this dongle and its handheld the same key ("@pair"). Only packets made
 *                with it are listened to (../../common/chirp_secure.h).
 */
#include <math.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "driver/gpio.h"
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_netif.h"
#include "esp_now.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "soc/rtc_cntl_reg.h"
#include "tusb.h"
#include "usb_device_uac.h"
#include "usb_ids.h"

#include "chirp_adpcm.h"
#include "chirp_link.h"
#include "chirp_secure.h"
#include "lcd_logo.h"
#include "settings.h"

#define APP_PROTOCOL        1           // the '@' commands the Chirp app speaks; bump when they change

static const char *TAG = "chirp";

// Which keys the buttons send is a saved setting (settings.c; the Chirp app changes it).
#define KEYS_FINGER_GAP_MS  20          // gap between the keys of a combination, like two fingers
#define KEYS_TAP_MS         30          // how long a "tap" binding holds its keys

#define PIN_BOOT_BUTTON     GPIO_NUM_0
#define PIN_LED_CLK         GPIO_NUM_39    // APA102 on the T-Dongle-S3 (from LILYGO's pin table)
#define PIN_LED_DIN         GPIO_NUM_40

// ------------------------------------------------------------------ tuning
#define RING_SAMPLES        8192                       // power of two: 512 ms
#define RING_MASK           (RING_SAMPLES - 1)
#define PREBUF_SAMPLES      (3 * CHIRP_FRAME_SAMPLES)  // wait for 60 ms before starting to play
#define HIGH_WATER_SAMPLES  (15 * CHIRP_FRAME_SAMPLES) // above 300 ms queued, skip ahead (clock drift)
#define FLUSH_US            60000                      // play out a short remainder after this long without audio
#define RELEASE_MARGIN_US   40000                      // push-to-talk key-up waits for the queue plus this much
#define STALE_US            1000000                    // queued audio this long after the last packet is old news
#define LINK_LOSS_US        500000                     // handheld silent this long with a key down = release it
#define LINK_ALIVE_US       2000000                    // handheld counts as linked for this long after a packet
#define GAP_FILL_MAX        5                          // lost frames filled with silence (more = just resync)
#define TONE_HZ             440.0f

// ------------------------------------------------------------------ shared state
static volatile bool s_mounted;
static volatile bool s_suspended;
static volatile bool s_touch_1200;
static volatile bool s_tone;
static volatile int64_t s_last_mic_us;
static SemaphoreHandle_t s_log_lock;

// audio ring: written by the decode task, read by the USB microphone callback
static int16_t s_ring[RING_SAMPLES];
static volatile uint32_t s_wr, s_rd;
static volatile bool s_playing;

// radio -> decode task
typedef struct {
    uint8_t src[6];
    int8_t rssi;
    uint8_t len;
    uint8_t data[250];
} rx_item_t;
static QueueHandle_t s_rx_q;

// what the handheld asks for
static volatile uint8_t s_want;                 // CHIRP_BTN_* from the latest packet
static volatile int64_t s_release_at_us;        // earliest time a key-up may be applied
static volatile int64_t s_last_rx_us;           // any packet from the handheld
static volatile int64_t s_last_audio_rx_us;     // an AUDIO packet from the handheld
static volatile int8_t  s_rssi;
static volatile uint8_t s_batt_pct = CHIRP_BATT_UNKNOWN;    // the handheld's battery, from its STATUS packets
static volatile uint16_t s_batt_mv;
static uint8_t s_feather[6];
static volatile uint8_t s_applied;              // what is currently down on the keyboard
static volatile uint8_t s_presses[2];           // times the handheld has reported each button pressed
static uint8_t s_presses_done[2];               // how many of those the app task has turned into keys
static uint8_t s_prev_buttons;                  // decode task only

// pairing and encryption. The app task writes the key; s_pair_lock covers what the decode task reads of it.
static SemaphoreHandle_t s_pair_lock;
static uint8_t s_pair_key[CHIRP_KEY_BYTES];
static volatile bool s_paired;
static uint8_t s_session[CHIRP_SESSION_BYTES];      // this dongle's, new at every start
static volatile uint32_t s_hello_count;             // counter of the latest hello sent
static chirp_box_t s_hello_box;                     // app task only
static chirp_box_t s_peer_box, s_try_box;           // the handheld session being listened to; a new one on trial
static uint8_t s_peer_session[CHIRP_SESSION_BYTES];
static bool s_have_peer_session;
static uint32_t s_peer_counter, s_peer_echo;
static volatile uint32_t s_rejected;                // packets that were not from our handheld, or were old

// counters (printed by the log task)
static volatile uint32_t s_frames_ok, s_frames_lost, s_frames_dup, s_frames_bad, s_ring_full, s_underruns, s_trims;
static volatile uint32_t s_rx_dropped;
static double s_level_ss;                       // decode task only
static uint32_t s_level_n;

// ------------------------------------------------------------------ log over the serial port
static void cdc_log(const char *fmt, ...)
{
    char line[200];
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

// ------------------------------------------------------------------ microphone (USB side)
static inline uint32_t ring_used(void)
{
    return s_wr - s_rd;
}

// Is a program on the PC recording from the microphone right now? Only then does the queued audio drain.
static inline bool pc_listening(int64_t now)
{
    return s_last_mic_us != 0 && (now - s_last_mic_us) < 100000;
}

// Called by the USB audio component for every 10 ms of microphone data the PC asks for.
static esp_err_t mic_input_cb(uint8_t *buf, size_t len, size_t *bytes_read, void *ctx)
{
    int16_t *out = (int16_t *)buf;
    size_t n = len / sizeof(int16_t);
    int64_t now = esp_timer_get_time();
    s_last_mic_us = now;
    *bytes_read = len;

    if (s_tone) {
        static float phase;
        const float step = 2.0f * (float)M_PI * TONE_HZ / (float)CONFIG_UAC_SAMPLE_RATE;
        for (size_t i = 0; i < n; i++) {
            out[i] = (int16_t)(sinf(phase) * 9000.0f);
            phase += step;
            if (phase > 2.0f * (float)M_PI) {
                phase -= 2.0f * (float)M_PI;
            }
        }
        return ESP_OK;
    }

    uint32_t avail = ring_used();
    if (avail > 0 && (now - s_last_audio_rx_us) > STALE_US) {
        s_rd += avail;                                       // left over from when nothing was listening: drop it
        avail = 0;
        s_playing = false;
    }
    if (!s_playing) {
        // start once there is a little cushion, or play out a short remainder at the end of a burst
        if (avail >= PREBUF_SAMPLES || (avail > 0 && (now - s_last_audio_rx_us) > FLUSH_US)) {
            s_playing = true;
        }
    }
    if (s_playing && avail > HIGH_WATER_SAMPLES) {          // the handheld's clock runs a little fast: skip ahead
        s_rd += avail - PREBUF_SAMPLES;
        avail = PREBUF_SAMPLES;
        s_trims++;
    }
    size_t k = 0;
    if (s_playing) {
        k = (avail < n) ? avail : n;
        uint32_t rd = s_rd;
        for (size_t i = 0; i < k; i++) {
            out[i] = s_ring[(rd + i) & RING_MASK];
        }
        __sync_synchronize();
        s_rd = rd + (uint32_t)k;
        if (k < n) {                                        // ran dry
            s_playing = false;
            if ((now - s_last_audio_rx_us) < FLUSH_US) {
                s_underruns++;                              // audio was still arriving: a real underrun
            }
        }
    }
    for (size_t i = k; i < n; i++) {
        out[i] = 0;
    }
    return ESP_OK;
}

// ------------------------------------------------------------------ keyboard
// What each button is holding down right now (app task only). Releasing uses this, not the settings, so a
// setting changed while a button is held cannot leave a key stuck.
static uint8_t s_down_mods[2], s_down_key[2];

// A combination goes down one key at a time, the way fingers would: Win first, then Ctrl, Shift, and Alt
// last, then the ordinary key; it comes up in the reverse order. (Win + Alt sent in one report reaches the
// PC as Alt first, and the Alt tap leaks through and pops the application's menu bar.)
static const uint8_t k_mod_order[8] = { 0x08, 0x80, 0x01, 0x10, 0x02, 0x20, 0x04, 0x40 };

static void hid_send(void)
{
    uint8_t mods = s_down_mods[0] | s_down_mods[1];
    uint8_t keys[6] = { 0 };
    int n = 0;
    for (int i = 0; i < 2; i++) {
        if (s_down_key[i]) {
            keys[n++] = s_down_key[i];
        }
    }
    // The previous report may still be in flight; a missed key-up would leave the key stuck.
    for (int i = 0; i < 50 && !tud_hid_ready(); i++) {
        vTaskDelay(pdMS_TO_TICKS(2));
    }
    if (tud_hid_ready()) {
        tud_hid_keyboard_report(0, mods, keys);
    } else if (!mods && !n) {
        cdc_log("WARNING: key-up report could not be sent");
    }
}

static void finger_gap(bool *sent)
{
    if (*sent) {
        vTaskDelay(pdMS_TO_TICKS(KEYS_FINGER_GAP_MS));
    }
    *sent = true;
}

static void combo_down(int b)
{
    const binding_t *k = &g_settings.button[b];
    bool sent = false;
    for (int i = 0; i < 8; i++) {
        if (k->mods & k_mod_order[i]) {
            finger_gap(&sent);
            s_down_mods[b] |= k_mod_order[i];
            hid_send();
        }
    }
    if (k->key) {
        finger_gap(&sent);
        s_down_key[b] = k->key;
        hid_send();
    }
}

static void combo_up(int b)
{
    bool sent = false;
    if (s_down_key[b]) {
        finger_gap(&sent);
        s_down_key[b] = 0;
        hid_send();
    }
    for (int i = 7; i >= 0; i--) {
        if (s_down_mods[b] & k_mod_order[i]) {
            finger_gap(&sent);
            s_down_mods[b] &= (uint8_t)~k_mod_order[i];
            hid_send();
        }
    }
}

static void button_down(int b)
{
    combo_down(b);
    if (g_settings.button[b].tap) {
        vTaskDelay(pdMS_TO_TICKS(KEYS_TAP_MS));
        combo_up(b);
    }
}

// Moves the keyboard from one button state to another.
static void keys_apply(uint8_t from, uint8_t to)
{
    static const uint8_t k_bit[2] = { CHIRP_BTN_PTT, CHIRP_BTN_ENTER };
    for (int b = 0; b < 2; b++) {
        bool was = (from & k_bit[b]) != 0, is = (to & k_bit[b]) != 0;
        if (!was && is) {
            button_down(b);
        } else if (was && !is) {
            combo_up(b);                // nothing to do for a "tap" binding: its keys are already up
        }
    }
}

// A short press of the upper button's keys (serial command 'm').
static void ptt_tap(void)
{
    uint8_t cur = s_applied;
    if (!(cur & CHIRP_BTN_PTT)) {
        keys_apply(cur, cur | CHIRP_BTN_PTT);
        vTaskDelay(pdMS_TO_TICKS(300));
        keys_apply(cur | CHIRP_BTN_PTT, cur);
    }
}

// Turns the handheld's button state into keys. Runs in the app task only.
//
// Every press the handheld reports becomes one press here, even when the next one arrives before this one
// has been dealt with: the key comes up, then goes down again.
static void keys_update(bool boot_held)
{
    static const uint8_t k_bit[2] = { CHIRP_BTN_PTT, CHIRP_BTN_ENTER };
    static const char *const k_name[2] = { "push-to-talk", "lower button" };
    static bool boot_was_held;
    bool boot_fell = boot_was_held && !boot_held;
    boot_was_held = boot_held;
    if (!s_mounted) {
        s_applied = 0;
        memset(s_down_mods, 0, sizeof(s_down_mods));
        memset(s_down_key, 0, sizeof(s_down_key));
        s_presses_done[0] = s_presses[0];           // don't replay them when the PC comes back
        s_presses_done[1] = s_presses[1];
        return;
    }

    int64_t now = esp_timer_get_time();
    uint8_t cur = s_applied;
    uint8_t want = s_want;                          // read before the press counts, which are written first
    bool lost = cur && !boot_held && (now - s_last_rx_us) > LINK_LOSS_US;
    if (lost) {
        want = 0;
        s_want = 0;                                 // forget the stale state, or the key would be pressed again
        s_presses_done[0] = s_presses[0];
        s_presses_done[1] = s_presses[1];
    }
    uint8_t next = cur;

    for (int b = 0; b < 2; b++) {
        bool local = (b == SETTINGS_UPPER) && boot_held;        // the BOOT button stands in for push-to-talk
        bool level = (want & k_bit[b]) || local;
        bool waiting = s_presses[b] != s_presses_done[b];       // a press not yet turned into keys
        if (!(cur & k_bit[b])) {
            if (level || waiting) {
                next |= k_bit[b];
                if (waiting) {
                    s_presses_done[b]++;
                }
                cdc_log("keys: %s DOWN%s", k_name[b], local ? " (BOOT button)" : "");
            }
            continue;
        }
        // Held push-to-talk keys come up only once the queued audio has played out, so the last word is not
        // cut off. A "tap" has nothing held, and the lower button follows the finger, like a real key.
        bool due = b != SETTINGS_UPPER || g_settings.button[b].tap || now >= s_release_at_us;
        if (lost || (b == SETTINGS_UPPER && boot_fell) || (due && (!level || waiting))) {
            next &= ~k_bit[b];
            cdc_log("keys: %s UP%s", k_name[b], lost ? " (handheld went quiet)" : "");
        }
    }

    if (next != cur) {
        s_applied = next;
        keys_apply(cur, next);
    }
}

// ------------------------------------------------------------------ reboot into the ROM bootloader
static void reboot_to_bootloader(void)
{
    cdc_log("rebooting into the bootloader");
    vTaskDelay(pdMS_TO_TICKS(100));
    // Leave the USB bus, so the PC sees the dongle go, then hand the USB pins back to the chip's built-in
    // USB-Serial/JTAG hardware (these two bits survive a restart). The bootloader then answers on that, as it does
    // when the button is held while plugging in. Restarting with the pins still on the other USB controller only
    // worked now and then: the PC could be left with a port that answered nothing until the dongle was replugged.
    tud_disconnect();
    vTaskDelay(pdMS_TO_TICKS(500));
    REG_CLR_BIT(RTC_CNTL_USB_CONF_REG, RTC_CNTL_SW_HW_USB_PHY_SEL | RTC_CNTL_SW_USB_PHY_SEL);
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

// ------------------------------------------------------------------ radio
static const uint8_t k_broadcast[6] = { 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF };

static void on_recv(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
    if (len < CHIRP_HDR_BYTES || len > CHIRP_WIRE_MAX) {
        return;
    }
    if (data[0] == CHIRP_MAGIC && data[1] != CHIRP_PKT_HELLO) {
        s_rejected++;                       // unencrypted: forged, or a handheld with old firmware
        return;
    }
    if (data[0] != CHIRP_WIRE_MAGIC || data[1] == CHIRP_PKT_HELLO) {    // ignore other dongles' hellos
        return;
    }
    rx_item_t it;
    memcpy(it.src, info->src_addr, 6);
    it.rssi = info->rx_ctrl ? info->rx_ctrl->rssi : 0;
    it.len = (uint8_t)len;
    memcpy(it.data, data, len);
    if (xQueueSend(s_rx_q, &it, 0) != pdTRUE) {
        s_rx_dropped++;
    }
}

static void radio_init(void)
{
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        nvs_flash_init();
    }
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_set_channel(CHIRP_WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE));
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_register_recv_cb(on_recv));
    esp_now_peer_info_t p = { 0 };
    memcpy(p.peer_addr, k_broadcast, 6);
    p.channel = 0;
    p.ifidx = WIFI_IF_STA;
    p.encrypt = false;
    ESP_ERROR_CHECK(esp_now_add_peer(&p));
}

static void send_hello(void)
{
    if (!s_paired) {
        return;
    }
    chirp_hdr_t inner = { CHIRP_MAGIC, CHIRP_PKT_HELLO, 0, 0, 0, 0 };
    chirp_wire_t w = { .magic = CHIRP_WIRE_MAGIC, .type = CHIRP_PKT_HELLO, .counter = s_hello_count + 1 };
    memcpy(w.session, s_session, sizeof(w.session));
    uint8_t out[CHIRP_WIRE_BYTES(sizeof(chirp_hdr_t))];
    int n = chirp_seal(&s_hello_box, &w, &inner, sizeof(inner), out);
    if (n) {
        s_hello_count++;
        esp_now_send(k_broadcast, out, n);
    }
}

// ------------------------------------------------------------------ pairing
// Starts using s_pair_key: derive the key for our hellos and forget whoever we were listening to.
static void use_pair_key(void)
{
    uint8_t key[CHIRP_KEY_BYTES];
    chirp_derive(s_pair_key, "hello", s_session, NULL, key);
    chirp_box_set(&s_hello_box, key);
    s_have_peer_session = false;
    s_paired = true;
}

// Opens a packet from the air into `inner`. Returns its length, or -1 to ignore it: not made with our key,
// altered on the way, or a recording of something sent before.
static int accept_packet(const rx_item_t *it, uint8_t *inner)
{
    if (!s_paired || it->len < CHIRP_WIRE_BYTES(sizeof(chirp_hdr_t))) {
        return -1;
    }
    chirp_wire_t w;
    memcpy(&w, it->data, sizeof(w));
    if (w.type != CHIRP_PKT_AUDIO && w.type != CHIRP_PKT_STATUS) {
        return -1;
    }
    if (s_hello_count - w.echo > CHIRP_ECHO_WINDOW) {
        return -1;                                          // answers no recent hello of ours
    }
    bool same = s_have_peer_session && memcmp(w.session, s_peer_session, sizeof(w.session)) == 0;
    if (same ? w.counter <= s_peer_counter : (s_have_peer_session && w.echo < s_peer_echo)) {
        return -1;                                          // seen before, or older than what we are hearing
    }
    uint8_t key[CHIRP_KEY_BYTES];
    if (!same) {
        chirp_derive(s_pair_key, "data", s_session, w.session, key);
        chirp_box_set(&s_try_box, key);
    }
    int n = chirp_open(same ? &s_peer_box : &s_try_box, it->data, it->len, inner);
    if (n < 0 || inner[0] != CHIRP_MAGIC || inner[1] != w.type) {
        return -1;
    }
    if (!same) {                                            // the handheld has restarted
        chirp_box_set(&s_peer_box, key);
        memcpy(s_peer_session, w.session, sizeof(s_peer_session));
        s_have_peer_session = true;
    }
    s_peer_counter = w.counter;
    s_peer_echo = w.echo;
    return n;
}

// ------------------------------------------------------------------ decode task: packets -> audio ring + button state
static uint16_t s_expect_seq;
static bool s_have_seq;

static void ring_put(const int16_t *pcm, int n)
{
    uint32_t wr = s_wr;
    if ((RING_SAMPLES - (wr - s_rd)) < (uint32_t)n) {
        s_ring_full++;
        return;
    }
    for (int i = 0; i < n; i++) {
        s_ring[(wr + i) & RING_MASK] = pcm[i];
    }
    __sync_synchronize();
    s_wr = wr + (uint32_t)n;
}

static void handle_buttons(uint8_t b, int64_t now)
{
    uint8_t pressed = b & (uint8_t)~s_prev_buttons;
    if ((s_prev_buttons & ~b) & CHIRP_BTN_PTT) {
        // Push-to-talk has just been let go: its key-up waits until the audio already queued has played out.
        // With nothing recording on the PC the queue does not drain, so there is nothing to wait for.
        uint32_t queued_us = pc_listening(now)
                             ? (uint32_t)((uint64_t)ring_used() * 1000000ULL / CHIRP_SAMPLE_RATE) : 0;
        s_release_at_us = now + queued_us + RELEASE_MARGIN_US;
    }
    if (pressed & CHIRP_BTN_PTT) {
        s_presses[SETTINGS_UPPER]++;
    }
    if (pressed & CHIRP_BTN_ENTER) {
        s_presses[SETTINGS_LOWER]++;
    }
    s_prev_buttons = b;
    s_want = b;
}

static void handle_audio(const uint8_t *data, int len, int64_t now)
{
    const chirp_hdr_t *h = (const chirp_hdr_t *)data;
    if (len != CHIRP_AUDIO_PKT_BYTES || h->index > 88) {
        s_frames_bad++;
        return;
    }
    if (s_have_seq && (now - s_last_audio_rx_us) > 1000000) {
        s_have_seq = false;                                  // a new burst, or the handheld restarted
    }
    if (s_have_seq) {
        uint16_t diff = (uint16_t)(h->seq - s_expect_seq);
        if (diff >= 0x8000) {                                // late or repeated
            s_frames_dup++;
            return;
        }
        if (diff > 0) {
            s_frames_lost += diff;
            static const int16_t zeros[CHIRP_FRAME_SAMPLES];
            for (int i = 0; i < (diff < GAP_FILL_MAX ? diff : GAP_FILL_MAX); i++) {
                ring_put(zeros, CHIRP_FRAME_SAMPLES);        // keep the timing: silence for the missing frames
            }
        }
    }
    chirp_adpcm_t st = { h->predictor, h->index };
    static int16_t pcm[CHIRP_FRAME_SAMPLES];
    chirp_adpcm_decode(&st, data + CHIRP_HDR_BYTES, CHIRP_FRAME_SAMPLES, pcm);
    for (int i = 0; i < CHIRP_FRAME_SAMPLES; i++) {
        s_level_ss += (double)pcm[i] * (double)pcm[i];
    }
    s_level_n += CHIRP_FRAME_SAMPLES;
    ring_put(pcm, CHIRP_FRAME_SAMPLES);
    s_expect_seq = (uint16_t)(h->seq + 1);
    s_have_seq = true;
    s_last_audio_rx_us = now;
    s_frames_ok++;
}

static void decode_task(void *arg)
{
    rx_item_t it;
    for (;;) {
        if (xQueueReceive(s_rx_q, &it, portMAX_DELAY) != pdTRUE) {
            continue;
        }
        int64_t now = esp_timer_get_time();
        static uint8_t inner[CHIRP_AUDIO_PKT_BYTES];
        xSemaphoreTake(s_pair_lock, portMAX_DELAY);
        int n = accept_packet(&it, inner);
        xSemaphoreGive(s_pair_lock);
        if (n < 0) {
            s_rejected++;
            continue;
        }
        const chirp_hdr_t *h = (const chirp_hdr_t *)inner;
        if (memcmp(s_feather, it.src, 6) != 0 || (now - s_last_rx_us) > LINK_ALIVE_US) {
            memcpy(s_feather, it.src, 6);
            cdc_log("handheld linked: %02X:%02X:%02X:%02X:%02X:%02X  (rssi %d dBm)", it.src[0], it.src[1], it.src[2],
                    it.src[3], it.src[4], it.src[5], it.rssi);
        }
        if ((now - s_last_rx_us) > LINK_LOSS_US) {
            s_prev_buttons = 0;                 // the handheld was silent for a while: start from a clean state
        }
        s_last_rx_us = now;
        s_rssi = it.rssi;
        if (h->type == CHIRP_PKT_AUDIO) {
            handle_audio(inner, n, now);
        } else {                                // STATUS: the battery rides in the unused ADPCM fields
            s_batt_pct = h->index;
            s_batt_mv = (uint16_t)h->predictor;
        }
        handle_buttons(h->buttons, now);
    }
}

// ------------------------------------------------------------------ main loop
static void print_status(void)
{
    int64_t now = esp_timer_get_time();
    char batt[24];
    if (s_batt_pct == CHIRP_BATT_UNKNOWN) {
        snprintf(batt, sizeof(batt), "unknown");
    } else {
        snprintf(batt, sizeof(batt), "%u%% %u.%02uV", (unsigned)s_batt_pct, s_batt_mv / 1000, (s_batt_mv % 1000) / 10);
    }
    cdc_log("status: usb %s%s | handheld %s (rssi %d, battery %s) | frames ok %lu lost %lu dup %lu bad %lu | ring full %lu "
            "underruns %lu trims %lu rx-dropped %lu | %s, rejected %lu | keys down: %s%s | uptime %llus",
            s_mounted ? "mounted" : "NOT mounted", s_suspended ? " (suspended)" : "",
            (now - s_last_rx_us) < LINK_ALIVE_US && s_last_rx_us ? "LINKED" : "not heard", s_rssi, batt,
            (unsigned long)s_frames_ok, (unsigned long)s_frames_lost, (unsigned long)s_frames_dup, (unsigned long)s_frames_bad,
            (unsigned long)s_ring_full, (unsigned long)s_underruns, (unsigned long)s_trims, (unsigned long)s_rx_dropped,
            s_paired ? "paired" : "NOT PAIRED", (unsigned long)s_rejected,
            (s_applied & CHIRP_BTN_PTT) ? "push-to-talk " : "", (s_applied & CHIRP_BTN_ENTER) ? "lower" : "",
            (unsigned long long)(now / 1000000));
}

// ------------------------------------------------------------------ commands from the Chirp app
// A line starting with '@'. Every answer also starts with '@', so the app can tell it from the log.
static void send_cfg(void)
{
    char words[128];
    settings_format(&g_settings, lcd_logo_has_custom(), words, sizeof(words));
    cdc_log("@cfg %s", words);
}

static void use_settings(void)
{
    // let go of anything held under the old keys before the new ones take over
    combo_up(SETTINGS_UPPER);
    combo_up(SETTINGS_LOWER);
    lcd_logo_set_options(g_settings.screen_battery, g_settings.screen_spin, g_settings.screen_flip,
                         g_settings.brightness, g_settings.logo);
}

#define LOGO_BYTES_MAX    (7 + LCD_LOGO_MAX_PIECES * 20)

// "0a1b..." -> bytes. Returns how many, or -1.
static int hex_bytes(const char *hex, uint8_t *out, size_t max)
{
    size_t n = strlen(hex);
    if (n % 2 || n / 2 > max) {
        return -1;
    }
    for (size_t i = 0; i < n; i++) {
        char c = hex[i];
        int v = (c >= '0' && c <= '9') ? c - '0' : (c >= 'a' && c <= 'f') ? c - 'a' + 10
              : (c >= 'A' && c <= 'F') ? c - 'A' + 10 : -1;
        if (v < 0) {
            return -1;
        }
        out[i / 2] = (uint8_t)((i & 1) ? (out[i / 2] | v) : (v << 4));
    }
    return (int)(n / 2);
}

static void send_info(void)
{
    char pair[9] = "none";
    if (s_paired) {
        chirp_fingerprint(s_pair_key, pair);
    }
    cdc_log("@info board=dongle version=%s protocol=%d pair=%s", esp_app_get_description()->version, APP_PROTOCOL, pair);
}

static void run_command(char *line)
{
    char *args = strchr(line, ' ');
    if (args) {
        *args++ = '\0';
    }
    if (strcmp(line, "info") == 0) {
        send_info();
    } else if (strcmp(line, "get") == 0) {
        send_cfg();
    } else if (strcmp(line, "status") == 0) {
        bool linked = s_last_rx_us && (esp_timer_get_time() - s_last_rx_us) < LINK_ALIVE_US;
        cdc_log("@status linked=%d rssi=%d battery=%d mv=%u rejected=%lu", linked, s_rssi,
                linked && s_batt_pct <= 100 ? (int)s_batt_pct : -1, linked ? s_batt_mv : 0, (unsigned long)s_rejected);
    } else if (strcmp(line, "set") == 0 && args) {
        const char *err = settings_apply_words(&g_settings, args);
        if (err) {
            cdc_log("@err %s", err);
            return;
        }
        use_settings();
        cdc_log(settings_save() ? "@ok" : "@err could not save to flash");
        send_cfg();
    } else if (strcmp(line, "defaults") == 0) {
        settings_defaults(&g_settings);
        use_settings();
        cdc_log(settings_save() ? "@ok" : "@err could not save to flash");
        send_cfg();
    } else if (strcmp(line, "pair") == 0 && args) {
        uint8_t key[CHIRP_KEY_BYTES];
        if (!chirp_parse_key(args, key)) {
            cdc_log("@err bad key");
        } else if (!chirp_key_save(key)) {
            cdc_log("@err could not save to flash");
        } else {
            xSemaphoreTake(s_pair_lock, portMAX_DELAY);
            memcpy(s_pair_key, key, sizeof(s_pair_key));
            use_pair_key();
            s_last_rx_us = 0;                       // not linked until the new handheld speaks
            xSemaphoreGive(s_pair_lock);
            cdc_log("@ok");
        }
    } else if (strcmp(line, "logo") == 0 && args) {
        static uint8_t data[LOGO_BYTES_MAX];
        int len = strcmp(args, "none") == 0 ? 0 : hex_bytes(args, data, sizeof(data));
        if (len < 0 || !lcd_logo_set_custom(len ? data : NULL, (size_t)len)) {
            cdc_log("@err not a logo");
            return;
        }
        cdc_log(settings_logo_save(data, (size_t)len) ? "@ok" : "@err could not save to flash");
        send_cfg();
    } else if (strcmp(line, "boot") == 0) {
        cdc_log("@ok");
        reboot_to_bootloader();
    } else {
        cdc_log("@err unknown command");
    }
}

static void serial_input(char c)
{
    static char line[560];              // room for "@logo" with the largest logo
    static int len = -1;                // -1 = not inside an '@' command
    if (len >= 0) {
        if (c == '\n') {
            if (len < (int)sizeof(line)) {
                line[len] = '\0';
                run_command(line);
            } else {
                cdc_log("@err command too long");
            }
            len = -1;
        } else if (c != '\r') {
            if (len < (int)sizeof(line) - 1) {
                line[len++] = c;
            } else {
                len = (int)sizeof(line);        // swallow the rest of an over-long line
            }
        }
        return;
    }
    if (c == '@') {
        len = 0;
    } else if (c == 'm') {
        cdc_log("tap: push-to-talk keys");
        ptt_tap();
    } else if (c == 't') {
        s_tone = !s_tone;
        cdc_log("test tone %s", s_tone ? "ON (the PC microphone now carries a 440 Hz tone)" : "off");
    } else if (c == 's') {
        print_status();
    } else if (c == 'r') {
        reboot_to_bootloader();
    }
}

static void app_task(void *arg)
{
    bool mic_was_open = false;
    bool mounted_was = false;
    bool linked_was = false;
    int tick = 0;
    int64_t last_hello = 0, last_report = 0;
    uint32_t rep_ok = 0, rep_lost = 0, rep_under = 0;

    for (;;) {
        int64_t now = esp_timer_get_time();

        // BOOT button held = push-to-talk (local test)
        bool boot_held = (gpio_get_level(PIN_BOOT_BUTTON) == 0);
        keys_update(boot_held);

        // commands from the serial port
        while (tud_cdc_available()) {
            char c = 0;
            tud_cdc_read(&c, 1);
            serial_input(c);
        }

        if (now - last_hello >= 500000) {
            last_hello = now;
            send_hello();
        }

        bool mic_open = pc_listening(now);
        if (mic_open != mic_was_open) {
            cdc_log(mic_open ? "microphone opened by the PC" : "microphone closed");
            mic_was_open = mic_open;
        }
        if (s_mounted != mounted_was) {
            cdc_log(s_mounted ? "USB connected to the PC" : "USB disconnected");
            mounted_was = s_mounted;
        }
        bool linked = s_last_rx_us && (now - s_last_rx_us) < LINK_ALIVE_US;
        if (linked_was && !linked) {
            cdc_log("handheld link lost (nothing heard for %d s)", LINK_ALIVE_US / 1000000);
        }
        linked_was = linked;
        lcd_logo_set_battery(linked && s_batt_pct <= 100 ? (int)s_batt_pct : -1);   // the screen shows it

        // once a second while audio is arriving: a one-line summary
        if (now - last_report >= 1000000) {
            last_report = now;
            uint32_t ok = s_frames_ok, lost = s_frames_lost, under = s_underruns;
            if ((now - s_last_audio_rx_us) < 1500000 && s_last_audio_rx_us) {
                double rms = s_level_n ? sqrt(s_level_ss / (double)s_level_n) : 0.0;
                double db = 20.0 * log10((rms < 1.0 ? 1.0 : rms) / 32768.0);
                cdc_log("audio: %lu frames/s, lost %lu, underruns %lu, queued %lu ms, rssi %d dBm, level %.1f dBFS",
                        (unsigned long)(ok - rep_ok), (unsigned long)(lost - rep_lost), (unsigned long)(under - rep_under),
                        (unsigned long)(ring_used() * 1000 / CHIRP_SAMPLE_RATE), s_rssi, db);
            }
            rep_ok = ok;
            rep_lost = lost;
            rep_under = under;
            s_level_ss = 0;
            s_level_n = 0;
        }

        if (tick++ % 4 == 0) {      // refresh the LED about 12 times a second
            bool audio = s_last_audio_rx_us && (now - s_last_audio_rx_us) < 300000;
            if (!g_settings.led)   led_set(0, 0, 0);
            else if (s_applied)    led_set(60, 60, 60);
            else if (audio)        led_set(0, 80, 0);
            else if (linked)       led_set(0, 60, 60);
            else if (s_mounted && !s_paired)  led_set(60, 0, 60);
            else if (s_mounted)    led_set(0, 0, 80);
            else                   led_set(80, 0, 0);
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

void app_main(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(usb_serial_string, sizeof(usb_serial_string), "%02X%02X%02X%02X%02X%02X",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);

    s_log_lock = xSemaphoreCreateMutex();
    s_pair_lock = xSemaphoreCreateMutex();
    s_rx_q = xQueueCreate(24, sizeof(rx_item_t));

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

    esp_log_level_set("wifi", ESP_LOG_WARN);
    esp_log_level_set("wifi_init", ESP_LOG_WARN);
    radio_init();
    settings_load();                // after radio_init: it starts the flash storage (NVS)
    static uint8_t logo[LOGO_BYTES_MAX];
    size_t logo_len = settings_logo_load(logo, sizeof(logo));
    if (logo_len) {
        lcd_logo_set_custom(logo, logo_len);
    }
    esp_fill_random(s_session, sizeof(s_session));      // truly random now that the radio is on
    if (!chirp_secure_selftest()) {
        ESP_LOGE("chirp", "radio encryption self-test FAILED");
    } else if (chirp_key_load(s_pair_key)) {
        use_pair_key();
    }
    if (g_settings.led) {
        led_set(80, 0, 0);          // red until the PC answers
    } else {
        led_set(0, 0, 0);
    }
    lcd_logo_set_options(g_settings.screen_battery, g_settings.screen_spin, g_settings.screen_flip,
                         g_settings.brightness, g_settings.logo);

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

    xTaskCreate(decode_task, "decode", 4096, NULL, 6, NULL);
    xTaskCreate(app_task, "app", 6144, NULL, 5, NULL);     // saving settings needs the extra room
    lcd_logo_start();               // the spinning logo on the screen (its own low-priority task)
}
