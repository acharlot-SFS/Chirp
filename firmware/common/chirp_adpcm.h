/*
 * IMA ADPCM, 4 bits per sample (the standard "DVI/IMA" variant).
 *
 * Each packet starts with the encoder's predictor and step index in its header, so a lost
 * packet never damages the ones after it: the decoder just starts from the numbers in the header.
 * Low nibble first (sample 0 in the low 4 bits of byte 0).
 */
#pragma once

#include <stdint.h>

typedef struct {
    int16_t predictor;
    uint8_t index;          // 0..88
} chirp_adpcm_t;

static const int8_t k_ima_index_adj[16] = { -1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8 };

static const int16_t k_ima_step[89] = {
        7,     8,     9,    10,    11,    12,    13,    14,    16,    17,    19,    21,    23,    25,    28,
       31,    34,    37,    41,    45,    50,    55,    60,    66,    73,    80,    88,    97,   107,   118,
      130,   143,   157,   173,   190,   209,   230,   253,   279,   307,   337,   371,   408,   449,   494,
      544,   598,   658,   724,   796,   876,   963,  1060,  1166,  1282,  1411,  1552,  1707,  1878,  2066,
     2272,  2499,  2749,  3024,  3327,  3660,  4026,  4428,  4871,  5358,  5894,  6484,  7132,  7845,  8630,
     9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
};

static inline void chirp_adpcm_update(chirp_adpcm_t *s, int nibble, int vpdiff)
{
    int p = s->predictor;
    p += (nibble & 8) ? -vpdiff : vpdiff;
    if (p > 32767) {
        p = 32767;
    } else if (p < -32768) {
        p = -32768;
    }
    s->predictor = (int16_t)p;
    int idx = (int)s->index + k_ima_index_adj[nibble & 15];
    if (idx < 0) {
        idx = 0;
    } else if (idx > 88) {
        idx = 88;
    }
    s->index = (uint8_t)idx;
}

static inline uint8_t chirp_adpcm_encode_sample(chirp_adpcm_t *s, int16_t sample)
{
    int step = k_ima_step[s->index];
    int diff = (int)sample - (int)s->predictor;
    int nibble = 0;
    if (diff < 0) {
        nibble = 8;
        diff = -diff;
    }
    int vpdiff = step >> 3;
    if (diff >= step) {
        nibble |= 4;
        diff -= step;
        vpdiff += step;
    }
    step >>= 1;
    if (diff >= step) {
        nibble |= 2;
        diff -= step;
        vpdiff += step;
    }
    step >>= 1;
    if (diff >= step) {
        nibble |= 1;
        vpdiff += step;
    }
    chirp_adpcm_update(s, nibble, vpdiff);
    return (uint8_t)nibble;
}

static inline int16_t chirp_adpcm_decode_sample(chirp_adpcm_t *s, uint8_t nibble)
{
    int step = k_ima_step[s->index];
    int vpdiff = step >> 3;
    if (nibble & 4) {
        vpdiff += step;
    }
    if (nibble & 2) {
        vpdiff += step >> 1;
    }
    if (nibble & 1) {
        vpdiff += step >> 2;
    }
    chirp_adpcm_update(s, nibble, vpdiff);
    return s->predictor;
}

// Encode n samples (n even) into n/2 bytes. The state carries on from where it was.
static inline void chirp_adpcm_encode(chirp_adpcm_t *s, const int16_t *pcm, int n, uint8_t *out)
{
    for (int i = 0; i < n; i += 2) {
        uint8_t lo = chirp_adpcm_encode_sample(s, pcm[i]);
        uint8_t hi = chirp_adpcm_encode_sample(s, pcm[i + 1]);
        out[i / 2] = (uint8_t)(lo | (hi << 4));
    }
}

// Decode n samples (n even) from n/2 bytes.
static inline void chirp_adpcm_decode(chirp_adpcm_t *s, const uint8_t *in, int n, int16_t *pcm)
{
    for (int i = 0; i < n; i += 2) {
        pcm[i]     = chirp_adpcm_decode_sample(s, in[i / 2] & 0x0F);
        pcm[i + 1] = chirp_adpcm_decode_sample(s, in[i / 2] >> 4);
    }
}
