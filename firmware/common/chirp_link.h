/*
 * Chirp radio link: the packet format shared by the handheld (Feather) and the dongle.
 *
 * Both sides include this file, so the two ends cannot drift apart.
 *
 * How the link works
 *   - ESP-NOW on a fixed Wi-Fi channel. No router.
 *   - The two boards are paired by a shared key, and everything on the air is encrypted with it: the packets
 *     described here travel inside the envelope in chirp_secure.h.
 *   - The dongle broadcasts a HELLO packet twice a second. Its own handheld listens for it, learns
 *     the dongle's address from it, and from then on sends to that address (unicast, so the
 *     radio acknowledges and retries each packet).
 *   - While the push-to-talk button is down the Feather sends one AUDIO packet every 20 ms.
 *     Otherwise it sends a tiny STATUS packet: twice a second when idle, at once whenever a button
 *     changes, and every 100 ms while a button is held.
 *   - STATUS packets also carry the handheld's battery: `index` is the percentage (0 to 100,
 *     CHIRP_BATT_UNKNOWN if there is no reading) and `predictor` is the cell voltage in millivolts.
 *   - Every AUDIO and STATUS packet carries the button state. The dongle turns that into keys:
 *     a press is applied at once. A push-to-talk release is applied after the audio already queued
 *     has been played out, so the last word is not cut off.
 *
 * Audio: 16 kHz, mono, 16-bit, compressed 4:1 with IMA ADPCM (see chirp_adpcm.h).
 * One AUDIO packet = an 8-byte header + 160 bytes = 320 samples = 20 ms.
 */
#pragma once

#include <stdint.h>

// Wi-Fi channel used by both ends. If the room is crowded, change it here and re-flash both.
#define CHIRP_WIFI_CHANNEL        1

#define CHIRP_SAMPLE_RATE         16000
#define CHIRP_FRAME_SAMPLES       320                              // 20 ms
#define CHIRP_FRAME_MS            20
#define CHIRP_AUDIO_BYTES         (CHIRP_FRAME_SAMPLES / 2)        // 4 bits per sample

#define CHIRP_MAGIC               0xC7        // first byte of the packet inside the envelope
#define CHIRP_PKT_HELLO           1           // dongle -> everyone (broadcast)
#define CHIRP_PKT_STATUS          2           // Feather -> dongle, no audio
#define CHIRP_PKT_AUDIO           3           // Feather -> dongle, one 20 ms frame

// STATUS packets: the `index` field holds the battery percentage, or this when there is no reading.
#define CHIRP_BATT_UNKNOWN        0xFF

// Button state, as one byte in every Feather packet.
#define CHIRP_BTN_PTT             0x01        // upper button held: push-to-talk (audio is sent while it is held)
#define CHIRP_BTN_ENTER           0x02        // lower button held: no audio, the dongle types Enter

typedef struct __attribute__((packed)) {
    uint8_t  magic;        // CHIRP_MAGIC
    uint8_t  type;         // CHIRP_PKT_*
    uint8_t  buttons;      // CHIRP_BTN_* bits
    uint8_t  index;        // ADPCM step index at the start of this frame
    int16_t  predictor;    // ADPCM predictor at the start of this frame
    uint16_t seq;          // AUDIO frame counter, wraps at 65536
} chirp_hdr_t;

#define CHIRP_HDR_BYTES           ((int)sizeof(chirp_hdr_t))                  // 8
#define CHIRP_AUDIO_PKT_BYTES     (CHIRP_HDR_BYTES + CHIRP_AUDIO_BYTES)       // 168 (ESP-NOW allows 250)
