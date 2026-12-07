/*
 * Encryption for the Chirp radio link, shared by the handheld and the dongle.
 *
 * Pairing: the Chirp app makes a random 16-byte key and writes it to both boards over USB. It never goes over
 * the air. A board without a key neither sends nor accepts anything.
 *
 * On the air every packet is
 *
 *     outer header (18 bytes, readable but protected) | inner packet, encrypted | tag (8 bytes)
 *
 * where the inner packet is what chirp_link.h describes. AES-128 in CCM mode: without the key a packet can
 * neither be read, made up, nor altered.
 *
 * Each board picks a random 8-byte "session" number every time it starts, and packets are encrypted with a key
 * derived from the pairing key and those numbers. So a packet counter that starts again at 1 after a restart
 * never re-uses a key with a counter, and packets recorded before the dongle restarted are useless afterwards.
 *
 * Recordings from the current session are refused too: the handheld's packets carry the counter of the last
 * hello it heard, which must be recent, and their own counter, which must go up (see the dongle's main.c).
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "mbedtls/ccm.h"
#include "mbedtls/md.h"
#include "nvs.h"

#include "chirp_link.h"

#define CHIRP_WIRE_MAGIC        0xC8        // "Chirp, link version 2": what is on the air
#define CHIRP_KEY_BYTES         16
#define CHIRP_SESSION_BYTES     8
#define CHIRP_TAG_BYTES         8
#define CHIRP_ECHO_WINDOW       10          // a handheld packet must answer one of the last 10 hellos (5 s)

typedef struct __attribute__((packed)) {
    uint8_t  magic;                             // CHIRP_WIRE_MAGIC
    uint8_t  type;                              // CHIRP_PKT_*
    uint8_t  session[CHIRP_SESSION_BYTES];      // HELLO: the dongle's. Otherwise: the handheld's.
    uint32_t counter;                           // goes up with every packet of a session
    uint32_t echo;                              // from the handheld: counter of the latest hello it heard
} chirp_wire_t;

#define CHIRP_WIRE_BYTES(inner)     ((int)sizeof(chirp_wire_t) + (int)(inner) + CHIRP_TAG_BYTES)
#define CHIRP_WIRE_MAX              CHIRP_WIRE_BYTES(CHIRP_AUDIO_PKT_BYTES)         // 194 (ESP-NOW allows 250)
_Static_assert(CHIRP_WIRE_MAX <= 250, "an encrypted audio packet must fit in one ESP-NOW frame");

// ------------------------------------------------------------------ keys
// HMAC-SHA256(key, label | a | b), cut to 16 bytes. a and b are session numbers, or NULL.
static inline void chirp_derive(const uint8_t *key, const char *label, const uint8_t *a, const uint8_t *b,
                                uint8_t out[CHIRP_KEY_BYTES])
{
    uint8_t msg[8 + 2 * CHIRP_SESSION_BYTES], full[32] = { 0 };
    size_t n = strlen(label);
    memcpy(msg, label, n);
    if (a) {
        memcpy(msg + n, a, CHIRP_SESSION_BYTES);
        n += CHIRP_SESSION_BYTES;
    }
    if (b) {
        memcpy(msg + n, b, CHIRP_SESSION_BYTES);
        n += CHIRP_SESSION_BYTES;
    }
    mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), key, CHIRP_KEY_BYTES, msg, n, full);
    memcpy(out, full, CHIRP_KEY_BYTES);
}

// A short name for a key, so the app can tell whether two boards hold the same one without seeing it.
static inline void chirp_fingerprint(const uint8_t *key, char out[9])
{
    uint8_t d[CHIRP_KEY_BYTES];
    chirp_derive(key, "id", NULL, NULL, d);
    snprintf(out, 9, "%02X%02X%02X%02X", d[0], d[1], d[2], d[3]);
}

// 32 hex digits -> key
static inline bool chirp_parse_key(const char *hex, uint8_t key[CHIRP_KEY_BYTES])
{
    if (strlen(hex) != 2 * CHIRP_KEY_BYTES) {
        return false;
    }
    for (int i = 0; i < 2 * CHIRP_KEY_BYTES; i++) {
        char c = hex[i];
        int v = (c >= '0' && c <= '9') ? c - '0' : (c >= 'a' && c <= 'f') ? c - 'a' + 10
              : (c >= 'A' && c <= 'F') ? c - 'A' + 10 : -1;
        if (v < 0) {
            return false;
        }
        key[i / 2] = (uint8_t)((i & 1) ? (key[i / 2] | v) : (v << 4));
    }
    return true;
}

// The pairing key lives in the board's flash (NVS must be initialised). Re-flashing the firmware keeps it.
static inline bool chirp_key_load(uint8_t key[CHIRP_KEY_BYTES])
{
    nvs_handle_t h;
    if (nvs_open("chirp", NVS_READONLY, &h) != ESP_OK) {
        return false;
    }
    size_t len = CHIRP_KEY_BYTES;
    bool ok = nvs_get_blob(h, "pairkey", key, &len) == ESP_OK && len == CHIRP_KEY_BYTES;
    nvs_close(h);
    return ok;
}

static inline bool chirp_key_save(const uint8_t key[CHIRP_KEY_BYTES])
{
    nvs_handle_t h;
    if (nvs_open("chirp", NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    bool ok = nvs_set_blob(h, "pairkey", key, CHIRP_KEY_BYTES) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

// ------------------------------------------------------------------ sealing and opening packets
typedef struct {
    mbedtls_ccm_context ccm;        // start with the whole struct zeroed
    bool ready;
} chirp_box_t;

static inline void chirp_box_set(chirp_box_t *box, const uint8_t key[CHIRP_KEY_BYTES])
{
    mbedtls_ccm_free(&box->ccm);
    mbedtls_ccm_init(&box->ccm);
    box->ready = mbedtls_ccm_setkey(&box->ccm, MBEDTLS_CIPHER_ID_AES, key, 8 * CHIRP_KEY_BYTES) == 0;
}

static inline void chirp_nonce(const chirp_wire_t *w, uint8_t nonce[13])
{
    nonce[0] = w->type;
    memcpy(nonce + 1, w->session, CHIRP_SESSION_BYTES);
    memcpy(nonce + 9, &w->counter, 4);
}

// Writes the packet to send into out. Returns its length, or 0 if it could not be made.
static inline int chirp_seal(chirp_box_t *box, const chirp_wire_t *outer, const void *inner, int len, uint8_t *out)
{
    uint8_t nonce[13];
    chirp_nonce(outer, nonce);
    memcpy(out, outer, sizeof(*outer));
    uint8_t *body = out + sizeof(*outer);
    if (!box->ready || mbedtls_ccm_encrypt_and_tag(&box->ccm, len, nonce, sizeof(nonce), out, sizeof(*outer),
                                                   inner, body, body + len, CHIRP_TAG_BYTES) != 0) {
        return 0;
    }
    return CHIRP_WIRE_BYTES(len);
}

// Writes the inner packet to `inner` and returns its length, or -1 if the packet was not made with this key or
// has been altered.
static inline int chirp_open(chirp_box_t *box, const uint8_t *wire, int len, uint8_t *inner)
{
    int n = len - CHIRP_WIRE_BYTES(0);
    if (!box->ready || n < CHIRP_HDR_BYTES || n > CHIRP_AUDIO_PKT_BYTES) {
        return -1;
    }
    chirp_wire_t outer;
    memcpy(&outer, wire, sizeof(outer));
    uint8_t nonce[13];
    chirp_nonce(&outer, nonce);
    const uint8_t *body = wire + sizeof(outer);
    if (mbedtls_ccm_auth_decrypt(&box->ccm, n, nonce, sizeof(nonce), wire, sizeof(outer),
                                 body, inner, body + n, CHIRP_TAG_BYTES) != 0) {
        return -1;
    }
    return n;
}

// Run once at start-up: a packet must survive the round trip, and an altered one or a wrong key must not.
static inline bool chirp_secure_selftest(void)
{
    static chirp_box_t box;
    uint8_t key[CHIRP_KEY_BYTES] = { 1, 2, 3 }, wire[CHIRP_WIRE_BYTES(CHIRP_HDR_BYTES)], back[CHIRP_HDR_BYTES];
    chirp_hdr_t in = { CHIRP_MAGIC, CHIRP_PKT_STATUS, CHIRP_BTN_PTT, 55, 3800, 7 };
    chirp_wire_t outer = { .magic = CHIRP_WIRE_MAGIC, .type = CHIRP_PKT_STATUS, .counter = 1, .echo = 1 };

    chirp_box_set(&box, key);
    int n = chirp_seal(&box, &outer, &in, sizeof(in), wire);
    bool ok = n == (int)sizeof(wire) && chirp_open(&box, wire, n, back) == CHIRP_HDR_BYTES
              && memcmp(back, &in, sizeof(in)) == 0;
    wire[sizeof(chirp_wire_t) + 2] ^= CHIRP_BTN_ENTER;          // try to turn it into an Enter press
    ok = ok && chirp_open(&box, wire, n, back) < 0;
    wire[sizeof(chirp_wire_t) + 2] ^= CHIRP_BTN_ENTER;
    key[0] ^= 1;
    chirp_box_set(&box, key);
    return ok && chirp_open(&box, wire, n, back) < 0;
}
