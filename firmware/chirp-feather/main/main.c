/*
 * Chirp handheld firmware (Adafruit ESP32-S3 Feather): microphone and buttons -> ESP-NOW -> dongle.
 *
 *   Upper button (D6, mic end)   hold = push-to-talk: audio is sent while it is held.
 *   Lower button (D5, USB-C end) acts as the Enter key (no audio).
 *   Red LED (D13)                slow blink      no dongle answering yet
 *                                short flash     linked to the dongle, idle (every 2 s)
 *                                solid           linked and sending audio
 *                                fast flicker    sending audio, or a button is held, but there is no link
 *   Slide switch                 no code: it pulls EN to GND, which stops the board.
 *
 * The dongle decides what keys the buttons turn into; this side only reports button state.
 * See ../common/chirp_link.h for the packet format and how the two ends find each other, and
 * ../common/chirp_secure.h for the pairing and encryption.
 *
 * Over the same USB port the Chirp app can ask "@info" and send "@pair <key>".
 *
 * Output goes to the Feather's USB-C port (the chip's built-in USB Serial/JTAG), so the board can
 * be re-flashed through the case's USB slot without the BOOT button.
 */
#include <inttypes.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "driver/usb_serial_jtag.h"
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_now.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nvs_flash.h"

#include "chirp_adpcm.h"
#include "chirp_link.h"
#include "chirp_secure.h"
#include "fuel_gauge.h"

// ------------------------------------------------------------------ pins and tuning
#define PIN_LED        GPIO_NUM_13   // D13, the red LED on the Feather
#define PIN_MIC_POWER  GPIO_NUM_12   // D12 -> mic 3V
#define PIN_MIC_DOUT   GPIO_NUM_11   // D11 <- mic DOUT
#define PIN_MIC_LRCLK  GPIO_NUM_10   // D10 -> mic LRCLK
#define PIN_MIC_BCLK   GPIO_NUM_9    // D9  -> mic BCLK
#define PIN_BTN_UPPER  GPIO_NUM_6    // D6, upper button (mic end)
#define PIN_BTN_LOWER  GPIO_NUM_5    // D5, lower button (USB-C end)

// Microphone gain. The mic gives 18-bit samples; 0 keeps them as 16-bit by dropping the 2 low bits,
// 1 adds 6 dB, 2 adds 12 dB (the sound clips only above -6 dBFS / -12 dBFS of the mic's range).
#define MIC_GAIN_SHIFT        1
// After a release, send this many more frames (the first with the audio, the rest silent) so the
// dongle can see the release arrive in order with the audio.
#define TAIL_FRAMES           2
#define STATUS_PERIOD_US      500000      // idle "I am here" packet
#define STATUS_HELD_US        100000      // while a button is held and no audio is going out
#define LINK_TIMEOUT_US       1500000     // no acknowledgement for this long = link down
#define HELLO_SILENT_US       1500000     // only then may another start of the dongle take over
#define HELLO_FRESH_US        3000000     // linked only while its hellos keep coming
#define APP_PROTOCOL          1           // the '@' commands on the USB port, for the Chirp app

// ------------------------------------------------------------------ shared state
static volatile uint8_t  s_buttons;             // CHIRP_BTN_* bits
static volatile bool     s_active;              // audio is being sent (push-to-talk held, or its tail playing)
static volatile int64_t  s_last_ack_us;         // when the dongle last acknowledged a packet
static volatile uint32_t s_tx_ok, s_tx_fail;
static volatile uint8_t  s_batt_pct = CHIRP_BATT_UNKNOWN;   // battery percentage, or unknown
static volatile uint16_t s_batt_mv;                         // battery voltage in millivolts, 0 = unknown

static uint8_t           s_peer[6];             // the dongle
static bool              s_have_peer;

// pairing and encryption
typedef struct {
    uint8_t src[6];
    uint8_t data[CHIRP_WIRE_BYTES(sizeof(chirp_hdr_t))];
} hello_t;
static QueueHandle_t     s_hello_q;
static uint8_t           s_pair_key[CHIRP_KEY_BYTES];      // audio task only, once it is running
static volatile bool     s_paired;
static uint8_t           s_new_key[CHIRP_KEY_BYTES];       // from the USB port, for the audio task to take over
static volatile bool     s_new_key_flag;
static uint8_t           s_session[CHIRP_SESSION_BYTES];   // ours, new at every start
static uint32_t          s_counter;                        // packets sent in this session
static chirp_box_t       s_hello_box, s_data_box;
static uint8_t           s_dongle_session[CHIRP_SESSION_BYTES];
static bool              s_have_dongle_session;
static uint32_t          s_hello_heard;                    // counter of the dongle's latest hello
static int64_t           s_hello_us;

static double now_s(void)
{
    return (double)esp_timer_get_time() / 1e6;
}

static bool link_up(void)
{
    // The radio acknowledges even packets the dongle then throws away, so also require its recent, genuine hello.
    int64_t now = esp_timer_get_time();
    return s_last_ack_us != 0 && (now - s_last_ack_us) < LINK_TIMEOUT_US
           && s_have_dongle_session && (now - s_hello_us) < HELLO_FRESH_US;
}

// ------------------------------------------------------------------ buttons
typedef struct {
    gpio_num_t pin;
    const char *label;
    bool down;          // debounced state
    int disagree;       // consecutive samples that differ from the debounced state
} button_t;

static button_t s_btn[] = {
    { PIN_BTN_UPPER, "UPPER (D6, push-to-talk)", false, 0 },
    { PIN_BTN_LOWER, "LOWER (D5, Enter)",        false, 0 },
};
#define N_BTN (sizeof(s_btn) / sizeof(s_btn[0]))

static void button_task(void *arg)
{
    vTaskDelay(pdMS_TO_TICKS(100));
    for (size_t i = 0; i < N_BTN; i++) {
        if (gpio_get_level(s_btn[i].pin) == 0) {
            printf("WARNING: %s reads LOW at start-up. If you are not pressing it, check its wiring.\n", s_btn[i].label);
        }
    }
    for (;;) {
        for (size_t i = 0; i < N_BTN; i++) {
            button_t *b = &s_btn[i];
            bool raw = (gpio_get_level(b->pin) == 0);
            if (raw == b->down) {
                b->disagree = 0;
            } else if (++b->disagree >= 4) {            // 4 samples x 5 ms = 20 ms debounce
                b->down = raw;
                b->disagree = 0;
                uint8_t bit = (i == 0) ? CHIRP_BTN_PTT : CHIRP_BTN_ENTER;     // each bit follows its button
                s_buttons = raw ? (s_buttons | bit) : (s_buttons & ~bit);
                printf("[%8.2f s] %s %s\n", now_s(), b->label, raw ? "PRESSED" : "released");
            }
        }
        vTaskDelay(pdMS_TO_TICKS(5));
    }
}

// ------------------------------------------------------------------ LED
static void led_task(void *arg)
{
    unsigned phase = 0;
    for (;;) {
        bool on;
        if (s_active || s_buttons) {
            on = link_up() ? true : ((phase & 1) != 0);         // solid, or fast flicker
        } else if (link_up()) {
            on = (phase % 40) < 2;                               // 100 ms flash every 2 s
        } else {
            on = (phase % 20) < 10;                              // 1 Hz blink
        }
        gpio_set_level(PIN_LED, on);
        phase++;
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

// ------------------------------------------------------------------ battery
// Reads the fuel gauge every few seconds. Three misses in a row (no battery, no gauge) = unknown.
static void battery_task(void *arg)
{
    vTaskDelay(pdMS_TO_TICKS(2000));                        // let the gauge settle after power-up
    bool have_gauge = fuel_gauge_init();
    printf("[%8.2f s] fuel gauge: %s\n", now_s(), fuel_gauge_name());
    int misses = 0;
    for (;;) {
        int pct, mv;
        if (have_gauge && fuel_gauge_read(&pct, &mv)) {
            s_batt_pct = (uint8_t)pct;
            s_batt_mv = (uint16_t)mv;
            misses = 0;
        } else if (++misses >= 3) {
            s_batt_pct = CHIRP_BATT_UNKNOWN;
            s_batt_mv = 0;
        }
        vTaskDelay(pdMS_TO_TICKS(have_gauge ? 5000 : 30000));
    }
}

// ------------------------------------------------------------------ radio
static void on_recv(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
    hello_t m;
    if (len != (int)sizeof(m.data) || data[0] != CHIRP_WIRE_MAGIC || data[1] != CHIRP_PKT_HELLO) {
        return;
    }
    memcpy(m.src, info->src_addr, 6);
    memcpy(m.data, data, len);
    xQueueSend(s_hello_q, &m, 0);               // checked by the audio task
}

static void on_sent(const esp_now_send_info_t *tx_info, esp_now_send_status_t status)
{
    (void)tx_info;
    if (status == ESP_NOW_SEND_SUCCESS) {
        s_tx_ok++;
        s_last_ack_us = esp_timer_get_time();
    } else {
        s_tx_fail++;
    }
}

static void forget_dongle(void)
{
    if (s_have_peer) {
        esp_now_del_peer(s_peer);
        s_have_peer = false;
    }
    s_have_dongle_session = false;
    s_last_ack_us = 0;
}

static void use_peer(const uint8_t *mac)
{
    if (s_have_peer && memcmp(s_peer, mac, 6) == 0) {
        return;
    }
    if (s_have_peer) {
        esp_now_del_peer(s_peer);
        s_have_peer = false;
    }
    esp_now_peer_info_t p = { 0 };
    memcpy(p.peer_addr, mac, 6);
    p.channel = 0;                  // the channel we are on
    p.ifidx = WIFI_IF_STA;
    p.encrypt = false;              // the packets are encrypted by us (chirp_secure.h)
    if (esp_now_add_peer(&p) == ESP_OK) {
        memcpy(s_peer, mac, 6);
        s_have_peer = true;
        printf("[%8.2f s] dongle found: %02X:%02X:%02X:%02X:%02X:%02X\n", now_s(),
               s_peer[0], s_peer[1], s_peer[2], s_peer[3], s_peer[4], s_peer[5]);
    } else {
        printf("[%8.2f s] could not add the dongle as a peer\n", now_s());
    }
}

// Takes over a new pairing key, then checks the hellos that have come in. Only a hello made with our key counts,
// and a recorded one can neither move us backwards nor push out a dongle that is still talking.
static void check_hellos(void)
{
    if (s_new_key_flag) {
        memcpy(s_pair_key, s_new_key, sizeof(s_pair_key));
        s_new_key_flag = false;
        s_paired = true;
        forget_dongle();
    }
    hello_t m;
    while (xQueueReceive(s_hello_q, &m, 0) == pdTRUE) {
        if (!s_paired) {
            continue;
        }
        chirp_wire_t w;
        memcpy(&w, m.data, sizeof(w));
        int64_t now = esp_timer_get_time();
        bool same = s_have_dongle_session && memcmp(w.session, s_dongle_session, sizeof(w.session)) == 0;
        if (same ? w.counter <= s_hello_heard : (s_have_dongle_session && now - s_hello_us < HELLO_SILENT_US)) {
            continue;
        }
        uint8_t key[CHIRP_KEY_BYTES], inner[CHIRP_AUDIO_PKT_BYTES];
        chirp_derive(s_pair_key, "hello", w.session, NULL, key);
        chirp_box_set(&s_hello_box, key);
        if (chirp_open(&s_hello_box, m.data, sizeof(m.data), inner) != CHIRP_HDR_BYTES) {
            continue;                               // not our dongle
        }
        if (!same) {
            memcpy(s_dongle_session, w.session, sizeof(s_dongle_session));
            chirp_derive(s_pair_key, "data", s_dongle_session, s_session, key);
            chirp_box_set(&s_data_box, key);
            s_have_dongle_session = true;
        }
        s_hello_heard = w.counter;
        s_hello_us = now;
        use_peer(m.src);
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
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));         // keep the radio listening for the dongle's hello
    ESP_ERROR_CHECK(esp_wifi_set_channel(CHIRP_WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE));
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_register_recv_cb(on_recv));
    ESP_ERROR_CHECK(esp_now_register_send_cb(on_sent));
}

static void send_packet(const void *inner, size_t len)
{
    if (!s_have_peer || !s_have_dongle_session) {
        return;
    }
    static uint8_t out[CHIRP_WIRE_MAX];
    chirp_wire_t w = { .magic = CHIRP_WIRE_MAGIC, .type = ((const chirp_hdr_t *)inner)->type,
                       .counter = ++s_counter, .echo = s_hello_heard };
    memcpy(w.session, s_session, sizeof(w.session));
    int n = chirp_seal(&s_data_box, &w, inner, (int)len, out);
    if (!n || esp_now_send(s_peer, out, n) != ESP_OK) {
        s_tx_fail++;
    }
}

// ------------------------------------------------------------------ commands from the Chirp app, on the USB port
static void run_command(char *line)
{
    char *args = strchr(line, ' ');
    if (args) {
        *args++ = '\0';
    }
    if (strcmp(line, "@info") == 0) {
        char pair[9] = "none";
        uint8_t key[CHIRP_KEY_BYTES];
        if (chirp_key_load(key)) {
            chirp_fingerprint(key, pair);
        }
        printf("@info board=handheld version=%s protocol=%d pair=%s\n", esp_app_get_description()->version,
               APP_PROTOCOL, pair);
    } else if (strcmp(line, "@pair") == 0 && args) {
        uint8_t key[CHIRP_KEY_BYTES];
        if (!chirp_parse_key(args, key)) {
            printf("@err bad key\n");
        } else if (!chirp_key_save(key)) {
            printf("@err could not save to flash\n");
        } else {
            memcpy(s_new_key, key, sizeof(s_new_key));
            s_new_key_flag = true;
            printf("@ok\n");
        }
    } else {
        printf("@err unknown command\n");
    }
    fflush(stdout);
}

static void command_task(void *arg)
{
    usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    if (usb_serial_jtag_driver_install(&cfg) != ESP_OK) {
        printf("the USB port cannot take commands, so pairing is not possible\n");
        vTaskDelete(NULL);
    }
    char line[64];
    size_t n = 0;
    for (;;) {
        uint8_t c;
        if (usb_serial_jtag_read_bytes(&c, 1, pdMS_TO_TICKS(200)) != 1) {
            continue;
        }
        if (c == '\n') {
            line[n] = '\0';
            if (n && line[0] == '@') {
                run_command(line);
            }
            n = 0;
        } else if (c != '\r' && n < sizeof(line) - 1) {
            line[n++] = (char)c;
        }
    }
}

// ------------------------------------------------------------------ microphone
static i2s_chan_handle_t mic_open(void)
{
    i2s_chan_handle_t rx = NULL;
    i2s_chan_config_t cc = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    cc.dma_desc_num = 8;                    // 8 x 320 frames = 160 ms of slack if the radio is busy
    cc.dma_frame_num = CHIRP_FRAME_SAMPLES;
    if (i2s_new_channel(&cc, NULL, &rx) != ESP_OK) {
        printf("mic: i2s_new_channel failed\n");
        return NULL;
    }
    i2s_std_config_t sc = {
        .clk_cfg  = I2S_STD_CLK_DEFAULT_CONFIG(CHIRP_SAMPLE_RATE),
        // Same setup the bring-up test proved: 32-bit slots, stereo; only the left slot is used.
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
        printf("mic: I2S start failed\n");
        i2s_del_channel(rx);
        return NULL;
    }
    gpio_pulldown_en(PIN_MIC_DOUT);         // an unconnected DOUT reads as zero, not noise
    return rx;
}

static void print_status(uint32_t frames_sent, double ss, uint32_t ns, uint32_t read_errors)
{
    double rms = ns ? sqrt(ss / (double)ns) : 0.0;
    double db = 20.0 * log10((rms < 1.0 ? 1.0 : rms) / 32768.0);
    uint8_t b = s_buttons;
    char batt[24];
    if (s_batt_pct == CHIRP_BATT_UNKNOWN) {
        snprintf(batt, sizeof(batt), "battery  ?  ");
    } else {
        snprintf(batt, sizeof(batt), "battery %3u%% %u.%02uV", (unsigned)s_batt_pct, s_batt_mv / 1000, (s_batt_mv % 1000) / 10);
    }
    printf("[%8.2f s] %s | %s | sent %3" PRIu32 " frames | radio ok %" PRIu32 " fail %" PRIu32 " | %s | mic %6.1f dBFS%s%s%s\n",
           now_s(), !s_paired ? "NOT PAIRED" : link_up() ? "LINK UP  " : (s_have_peer ? "NO ANSWER" : "NO DONGLE"),
           s_active ? "SENDING" : "idle   ", frames_sent, s_tx_ok, s_tx_fail, batt, db,
           (b & CHIRP_BTN_PTT) ? "  [push-to-talk]" : "", (b & CHIRP_BTN_ENTER) ? "  [Enter]" : "",
           read_errors ? "  (MIC READ ERRORS)" : "");
}

static void audio_task(void *arg)
{
    static int32_t raw[CHIRP_FRAME_SAMPLES * 2];            // stereo, 32-bit slots
    static int16_t pcm[CHIRP_FRAME_SAMPLES];
    static uint8_t pkt[CHIRP_AUDIO_PKT_BYTES];
    chirp_hdr_t *hdr = (chirp_hdr_t *)pkt;

    i2s_chan_handle_t rx = NULL;
    chirp_adpcm_t enc = { 0, 0 };
    int32_t dc_x = 0, dc_y = 0;                             // DC blocker state
    uint16_t seq = 0;
    bool streaming = false;
    int tail_left = 0;
    int64_t last_status_us = 0, last_report_us = 0;
    uint8_t last_sent_b = 0;
    uint32_t frames_sent = 0, read_errors = 0, ns = 0;
    double ss = 0;

    for (;;) {
        if (!rx) {
            rx = mic_open();
            if (!rx) {
                vTaskDelay(pdMS_TO_TICKS(1000));
                continue;
            }
        }
        size_t got = 0;
        esp_err_t e = i2s_channel_read(rx, raw, sizeof(raw), &got, 200);
        if (e != ESP_OK || got != sizeof(raw)) {
            read_errors++;
            vTaskDelay(pdMS_TO_TICKS(5));
            continue;
        }
        check_hellos();

        // left slot -> 18-bit sample -> remove the DC offset -> gain -> 16-bit
        for (int i = 0; i < CHIRP_FRAME_SAMPLES; i++) {
            int32_t x = raw[2 * i] >> 14;
            int32_t y = x - dc_x + dc_y - (dc_y >> 7);      // one-pole high-pass, corner about 20 Hz
            dc_x = x;
            dc_y = y;
            int32_t v = y >> (2 - MIC_GAIN_SHIFT);
            if (v > 32767) {
                v = 32767;
            } else if (v < -32768) {
                v = -32768;
            }
            pcm[i] = (int16_t)v;
            ss += (double)v * (double)v;
        }
        ns += CHIRP_FRAME_SAMPLES;

        uint8_t b = s_buttons;
        bool want = (b & CHIRP_BTN_PTT) != 0;               // only push-to-talk sends audio
        bool send_audio = false;
        bool silent = false;
        if (want) {
            if (!streaming) {
                streaming = true;
                enc.predictor = 0;
                enc.index = 0;
            }
            tail_left = TAIL_FRAMES;
            send_audio = true;
        } else if (streaming) {
            if (tail_left > 0) {
                silent = (tail_left != TAIL_FRAMES);        // first frame after release keeps its audio
                tail_left--;
                send_audio = true;
            } else {
                streaming = false;
            }
        }
        s_active = streaming;

        int64_t now = esp_timer_get_time();
        if (send_audio) {
            if (silent) {
                memset(pcm, 0, sizeof(pcm));
            }
            hdr->magic = CHIRP_MAGIC;
            hdr->type = CHIRP_PKT_AUDIO;
            hdr->buttons = b;
            hdr->index = enc.index;
            hdr->predictor = enc.predictor;
            hdr->seq = seq++;
            chirp_adpcm_encode(&enc, pcm, CHIRP_FRAME_SAMPLES, pkt + CHIRP_HDR_BYTES);
            send_packet(pkt, sizeof(pkt));
            frames_sent++;
            last_sent_b = b;
        } else if (!streaming) {
            // A button change goes out at once; while a button is held the state is repeated every
            // 100 ms (so a lost packet cannot leave a key stuck); idle, just "I am here" twice a second.
            int64_t every = b ? STATUS_HELD_US : STATUS_PERIOD_US;
            if (b != last_sent_b || (now - last_status_us) >= every) {
                last_status_us = now;
                last_sent_b = b;
                chirp_hdr_t st = { CHIRP_MAGIC, CHIRP_PKT_STATUS, b, s_batt_pct, (int16_t)s_batt_mv, 0 };
                send_packet(&st, sizeof(st));
            }
        }

        // a status line: every second while sending, every 5 seconds while idle
        int64_t report_every = streaming ? 1000000 : 5000000;
        if (now - last_report_us >= report_every) {
            last_report_us = now;
            print_status(frames_sent, ss, ns, read_errors);
            frames_sent = 0;
            ss = 0;
            ns = 0;
            read_errors = 0;
        }
    }
}

// ------------------------------------------------------------------ codec self-test
// Encodes and decodes a test tone on the chip itself, to prove the compression code works here.
static void adpcm_selftest(void)
{
    chirp_adpcm_t enc = { 0, 0 };
    static int16_t in[CHIRP_FRAME_SAMPLES], out[CHIRP_FRAME_SAMPLES];
    static uint8_t buf[CHIRP_AUDIO_BYTES];
    double sig = 0, err = 0;
    for (int f = 0; f < 20; f++) {
        for (int i = 0; i < CHIRP_FRAME_SAMPLES; i++) {
            float t = (float)(f * CHIRP_FRAME_SAMPLES + i) / (float)CHIRP_SAMPLE_RATE;
            in[i] = (int16_t)(6000.0f * sinf(6.2831853f * 440.0f * t) + 2500.0f * sinf(6.2831853f * 1700.0f * t));
        }
        chirp_adpcm_t dec = enc;                            // what the packet header would carry
        chirp_adpcm_encode(&enc, in, CHIRP_FRAME_SAMPLES, buf);
        chirp_adpcm_decode(&dec, buf, CHIRP_FRAME_SAMPLES, out);
        if (f >= 1) {
            for (int i = 0; i < CHIRP_FRAME_SAMPLES; i++) {
                double d = (double)in[i] - (double)out[i];
                sig += (double)in[i] * (double)in[i];
                err += d * d;
            }
        }
    }
    double snr = 10.0 * log10(sig / (err < 1.0 ? 1.0 : err));
    printf("codec self-test: ADPCM round trip %.1f dB signal-to-noise (%s)\n", snr, snr > 20.0 ? "ok" : "TOO LOW, the codec is broken");
}

// ------------------------------------------------------------------ start-up
void app_main(void)
{
    vTaskDelay(pdMS_TO_TICKS(1500));        // let a serial monitor attach before the banner
    esp_log_level_set("wifi", ESP_LOG_WARN);
    esp_log_level_set("wifi_init", ESP_LOG_WARN);

    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    printf("\n\n=== Chirp handheld ===\n");
    printf("  this board  %02X:%02X:%02X:%02X:%02X:%02X   radio channel %d\n", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5], CHIRP_WIFI_CHANNEL);
    printf("  upper button (D6, mic end)    hold = push-to-talk\n");
    printf("  lower button (D5, USB-C end)  acts as the Enter key\n");
    printf("  LED: slow blink = no dongle, short flash = linked, solid = sending, fast flicker = button but no link\n\n");
    adpcm_selftest();
    printf("radio encryption self-test: %s\n", chirp_secure_selftest() ? "ok" : "FAILED");
    s_hello_q = xQueueCreate(8, sizeof(hello_t));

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

    radio_init();                                       // also starts the flash storage (NVS)
    esp_fill_random(s_session, sizeof(s_session));      // truly random now that the radio is on
    s_paired = chirp_key_load(s_pair_key);
    printf("pairing: %s\n", s_paired ? "paired" : "NOT PAIRED (use the Chirp app)");

    xTaskCreate(command_task, "commands", 4096, NULL, 2, NULL);
    xTaskCreate(battery_task, "battery", 3072, NULL, 1, NULL);
    xTaskCreate(led_task, "led", 2048, NULL, 1, NULL);
    xTaskCreate(button_task, "buttons", 4096, NULL, 4, NULL);
    xTaskCreate(audio_task, "audio", 8192, NULL, 5, NULL);
}
