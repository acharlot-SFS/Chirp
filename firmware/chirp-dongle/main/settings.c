#include "settings.h"

#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "nvs.h"

#define NVS_SPACE       "chirp"
#define NVS_KEY         "settings"
#define NVS_LOGO        "logo"
#define SAVED_VERSION   1               // bump only if existing fields change (old saves then fall back to defaults)

typedef struct {
    uint8_t version;
    settings_t s;
} saved_t;

settings_t g_settings;

void settings_defaults(settings_t *s)
{
    memset(s, 0, sizeof(*s));
    s->button[SETTINGS_UPPER].mods = 0x08 | 0x04;      // Win + Alt, held
    s->button[SETTINGS_LOWER].key = 0x28;              // Enter, held
    s->screen_battery = 1;
    s->screen_spin = 1;
    s->screen_flip = 0;
    s->led = 1;
    s->brightness = 100;
    s->logo = 0;
}

void settings_load(void)
{
    settings_defaults(&g_settings);
    nvs_handle_t h;
    if (nvs_open(NVS_SPACE, NVS_READONLY, &h) != ESP_OK) {
        return;                                        // nothing saved yet
    }
    // starting from the defaults, so a shorter save from older firmware leaves the newer fields at their defaults
    saved_t saved = { .version = 0, .s = g_settings };
    size_t len = sizeof(saved);
    if (nvs_get_blob(h, NVS_KEY, &saved, &len) == ESP_OK && len >= offsetof(saved_t, s.led)
            && saved.version == SAVED_VERSION) {
        g_settings = saved.s;
    }
    nvs_close(h);
}

bool settings_save(void)
{
    nvs_handle_t h;
    if (nvs_open(NVS_SPACE, NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    saved_t saved = { .version = SAVED_VERSION, .s = g_settings };
    bool ok = nvs_set_blob(h, NVS_KEY, &saved, sizeof(saved)) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

// "0C,00,hold" -> binding
static bool parse_binding(const char *v, binding_t *b)
{
    char *end;
    unsigned long mods = strtoul(v, &end, 16);
    if (end == v || *end != ',' || mods > 0xFF) {
        return false;
    }
    const char *p = end + 1;
    unsigned long key = strtoul(p, &end, 16);
    // 0 = none; 0x04..0xA4 are the ordinary keyboard keys (0xE0.. are the modifiers, which go in mods)
    if (end == p || *end != ',' || (key != 0 && (key < 0x04 || key > 0xA4))) {
        return false;
    }
    const char *mode = end + 1;
    if (strcmp(mode, "hold") == 0) {
        b->tap = 0;
    } else if (strcmp(mode, "tap") == 0) {
        b->tap = 1;
    } else {
        return false;
    }
    b->mods = (uint8_t)mods;
    b->key = (uint8_t)key;
    return true;
}

static bool parse_flag(const char *v, uint8_t *out)
{
    if ((v[0] != '0' && v[0] != '1') || v[1] != '\0') {
        return false;
    }
    *out = (uint8_t)(v[0] - '0');
    return true;
}

static bool parse_percent(const char *v, uint8_t *out)
{
    char *end;
    unsigned long n = strtoul(v, &end, 10);
    if (v[0] < '0' || v[0] > '9' || *end != '\0' || n > 100) {
        return false;
    }
    *out = (uint8_t)n;
    return true;
}

const char *settings_apply_words(settings_t *s, char *words)
{
    settings_t next = *s;
    char *save = NULL;
    for (char *w = strtok_r(words, " ", &save); w; w = strtok_r(NULL, " ", &save)) {
        char *eq = strchr(w, '=');
        if (!eq) {
            return "expected name=value";
        }
        *eq = '\0';
        const char *v = eq + 1;
        bool ok;
        if (strcmp(w, "upper") == 0) {
            ok = parse_binding(v, &next.button[SETTINGS_UPPER]);
        } else if (strcmp(w, "lower") == 0) {
            ok = parse_binding(v, &next.button[SETTINGS_LOWER]);
        } else if (strcmp(w, "battery") == 0) {
            ok = parse_flag(v, &next.screen_battery);
        } else if (strcmp(w, "spin") == 0) {
            ok = parse_flag(v, &next.screen_spin);
        } else if (strcmp(w, "flip") == 0) {
            ok = parse_flag(v, &next.screen_flip);
        } else if (strcmp(w, "led") == 0) {
            ok = parse_flag(v, &next.led);
        } else if (strcmp(w, "logo") == 0) {
            ok = parse_flag(v, &next.logo);
        } else if (strcmp(w, "brightness") == 0) {
            ok = parse_percent(v, &next.brightness);
        } else {
            return "unknown setting";
        }
        if (!ok) {
            return "bad value";
        }
    }
    *s = next;
    return NULL;
}

size_t settings_logo_load(uint8_t *data, size_t max)
{
    nvs_handle_t h;
    if (nvs_open(NVS_SPACE, NVS_READONLY, &h) != ESP_OK) {
        return 0;
    }
    size_t len = max;
    if (nvs_get_blob(h, NVS_LOGO, data, &len) != ESP_OK) {
        len = 0;
    }
    nvs_close(h);
    return len;
}

bool settings_logo_save(const uint8_t *data, size_t len)
{
    nvs_handle_t h;
    if (nvs_open(NVS_SPACE, NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    esp_err_t e = len ? nvs_set_blob(h, NVS_LOGO, data, len) : nvs_erase_key(h, NVS_LOGO);
    bool ok = (e == ESP_OK || (!len && e == ESP_ERR_NVS_NOT_FOUND)) && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

void settings_format(const settings_t *s, bool has_logo, char *out, size_t len)
{
    const binding_t *u = &s->button[SETTINGS_UPPER], *l = &s->button[SETTINGS_LOWER];
    snprintf(out, len, "upper=%02X,%02X,%s lower=%02X,%02X,%s battery=%u spin=%u flip=%u led=%u brightness=%u",
             u->mods, u->key, u->tap ? "tap" : "hold", l->mods, l->key, l->tap ? "tap" : "hold",
             s->screen_battery, s->screen_spin, s->screen_flip, s->led, s->brightness);
    if (has_logo) {
        size_t used = strlen(out);
        snprintf(out + used, len - used, " logo=%u", s->logo);
    }
}
