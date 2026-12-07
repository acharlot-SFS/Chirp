/*
 * A spinning 3D copy of the Chirp mark on the T-Dongle-S3's screen (ST7735, 160 x 80).
 *
 * The mark is small flat pieces (logo_chirp.h, made by tools/make_logo.py) given some thickness. A second logo can
 * be loaded into the dongle's own flash and chosen instead (lcd_logo_set_custom); none comes with the firmware.
 * Every frame the pieces are turned a little, flat-shaded, and drawn with a depth buffer. To keep the edges smooth the picture is drawn at twice the size and
 * averaged down, a few rows at a time, so the working memory stays small.
 *
 * Beside the logo it also shows the handheld's battery (lcd_logo_set_battery).
 *
 * The screen setup (pins, colour order, offsets, orientation) follows LILYGO's own LCD example
 * for this board; see esp_lcd_st7735.c and LICENSE-LILYGO-T-Dongle-S3.txt.
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/spi_master.h"
#include "esp_heap_caps.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#include "esp_lcd_st7735.h"
#include "lcd_logo.h"

static const char *TAG = "lcd_logo";

// ------------------------------------------------------------------ screen wiring (T-Dongle-S3)
#define LCD_HOST        SPI2_HOST
#define PIN_LCD_MOSI    3
#define PIN_LCD_CLK     5
#define PIN_LCD_CS      4
#define PIN_LCD_DC      2
#define PIN_LCD_RST     1
#define PIN_LCD_BL      38           // backlight, on when LOW
#define LCD_W           160
#define LCD_H           80

// ------------------------------------------------------------------ look and feel
#define SPIN_SECONDS    4.0f         // one full turn
#define FRAME_US        33333        // about 30 frames a second
#define TILT_DEG        12.0f        // fixed forward tilt so the top faces show
#define CAM_DIST        4.0f
#define FILL            0.80f        // logo height as a fraction of the screen height
#define LCD_ROTATE_180  1            // 1 = turn the picture upside down from LILYGO's default (the dongle plugged in the other way up)

// ------------------------------------------------------------------ drawing buffers
#define SS              2                       // supersampling factor
#define SW              (LCD_W * SS)
#define BAND_ROWS       8                       // screen rows drawn at a time
#define BAND_SS_ROWS    (BAND_ROWS * SS)

// ------------------------------------------------------------------ the logo, in pieces
// A flat convex piece: its corners (x right, y down), which of its edges are on the outline (bit i: the edge from
// corner i to the next), and its colour.
typedef struct {
    uint8_t n;
    uint8_t sides;
    float pt[4][2];
    uint8_t rgb[3];
} logo_poly_t;

#include "logo_chirp.h"

static logo_poly_t s_custom[LCD_LOGO_MAX_PIECES];
static uint8_t s_custom_bg[3];
static volatile int s_ncustom;
static volatile uint32_t s_custom_changes;

typedef struct {
    uint8_t n;
    float v[4][3];
    float nrm[3];
    float rgb[3];
} face_t;

#define MAX_FACES 320
static face_t s_face[MAX_FACES];
static int s_nface;
static uint8_t s_bg[3];                         // the background of the logo being shown
static float s_ambient;                         // how lit a face is when turned from the light

static void add_face(const float (*v)[3], int n, const float *nrm, const uint8_t *rgb, float k)
{
    if (s_nface >= MAX_FACES) {
        return;
    }
    face_t *f = &s_face[s_nface++];
    f->n = (uint8_t)n;
    memcpy(f->v, v, sizeof(float) * 3 * n);
    memcpy(f->nrm, nrm, sizeof(float) * 3);
    for (int i = 0; i < 3; i++) {
        f->rgb[i] = rgb[i] * k;
    }
}

static void build_model(bool custom)
{
    const logo_poly_t *logo = custom ? s_custom : k_chirp;
    const size_t count = custom ? (size_t)s_ncustom : sizeof(k_chirp) / sizeof(k_chirp[0]);
    // Chirp: amber on the icon's near-black. A loaded logo brings its own background, and on a dark one it is lit
    // the way the Chirp mark is, so that its turned faces do not sink into it.
    const float depth = custom ? 0.16f : 0.15f;         // thickness, in units of the logo's height
    const bool dark = !custom || s_custom_bg[0] + s_custom_bg[1] + s_custom_bg[2] < 384;
    const float side = dark ? 0.78f : 0.92f;            // how much darker the thickness faces are
    s_ambient = dark ? 0.65f : 0.50f;
    if (custom) {
        memcpy(s_bg, s_custom_bg, 3);
    } else {
        s_bg[0] = 27;
        s_bg[1] = 27;
        s_bg[2] = 32;
    }

    float xmin = 1e9f, xmax = -1e9f, ymin = 1e9f, ymax = -1e9f;
    for (size_t p = 0; p < count; p++) {
        for (int i = 0; i < logo[p].n; i++) {
            float x = logo[p].pt[i][0], y = logo[p].pt[i][1];
            xmin = fminf(xmin, x); xmax = fmaxf(xmax, x);
            ymin = fminf(ymin, y); ymax = fmaxf(ymax, y);
        }
    }
    float cx = (xmin + xmax) / 2, cy = (ymin + ymax) / 2, scale = 1.0f / fmaxf(ymax - ymin, 1.0f);
    float t = depth / 2;

    s_nface = 0;
    for (size_t p = 0; p < count; p++) {
        int n = logo[p].n;
        float pts[4][2];
        for (int i = 0; i < n; i++) {                       // centre, scale, flip y (up is positive)
            pts[i][0] = (logo[p].pt[i][0] - cx) * scale;
            pts[i][1] = -(logo[p].pt[i][1] - cy) * scale;
        }
        float area = 0;                                     // which way round the corners go
        for (int i = 0; i < n; i++) {
            int j = (i + 1) % n;
            area += pts[i][0] * pts[j][1] - pts[j][0] * pts[i][1];
        }
        const float turn = area > 0 ? 1.0f : -1.0f;
        float front[4][3], back[4][3];
        for (int i = 0; i < n; i++) {
            front[i][0] = pts[i][0]; front[i][1] = pts[i][1]; front[i][2] = t;
            back[i][0] = pts[n - 1 - i][0]; back[i][1] = pts[n - 1 - i][1]; back[i][2] = -t;
        }
        const float nf[3] = { 0, 0, 1 }, nb[3] = { 0, 0, -1 };
        add_face(front, n, nf, logo[p].rgb, 1.0f);
        add_face(back, n, nb, logo[p].rgb, 1.0f);
        for (int i = 0; i < n; i++) {                       // a side wall on each edge of the outline
            int j = (i + 1) % n;
            float dx = pts[j][0] - pts[i][0], dy = pts[j][1] - pts[i][1];
            float len = sqrtf(dx * dx + dy * dy);
            if (!(logo[p].sides & (1 << i)) || len < 1e-6f) {
                continue;
            }
            const float ns[3] = { turn * dy / len, -turn * dx / len, 0 };
            const float quad[4][3] = {
                { pts[i][0], pts[i][1], -t }, { pts[j][0], pts[j][1], -t },
                { pts[j][0], pts[j][1],  t }, { pts[i][0], pts[i][1],  t },
            };
            add_face(quad, 4, ns, logo[p].rgb, side);
        }
    }
}

// ------------------------------------------------------------------ one frame
typedef struct {
    float x[3], y[3], w[3];     // screen position and 1/depth of each corner
    float inv_den;
    int xmin, xmax, ymin, ymax;
    uint16_t colour;            // RGB565
} tri_t;

#define MAX_TRIS 448
static tri_t s_tri[MAX_TRIS];
static int s_ntri;

static uint16_t rgb565(float r, float g, float b)
{
    int ri = (int)(r + 0.5f), gi = (int)(g + 0.5f), bi = (int)(b + 0.5f);
    ri = ri < 0 ? 0 : (ri > 255 ? 255 : ri);
    gi = gi < 0 ? 0 : (gi > 255 ? 255 : gi);
    bi = bi < 0 ? 0 : (bi > 255 ? 255 : bi);
    return (uint16_t)(((ri >> 3) << 11) | ((gi >> 2) << 5) | (bi >> 3));
}

// Turn, shade and project every visible face into screen-space triangles.
static void project_frame(float yaw)
{
    const float tilt = TILT_DEG * (float)M_PI / 180.0f;
    const float cy_ = cosf(yaw), sy_ = sinf(yaw), cx_ = cosf(tilt), sx_ = sinf(tilt);
    // R = Rx(tilt) * Ry(yaw)
    const float R[3][3] = {
        { cy_,        0,    sy_ },
        { sx_ * sy_,  cx_, -sx_ * cy_ },
        { -cx_ * sy_, sx_,  cx_ * cy_ },
    };
    float L[3] = { -0.45f, 0.55f, 0.70f };
    float ll = sqrtf(L[0] * L[0] + L[1] * L[1] + L[2] * L[2]);
    for (int i = 0; i < 3; i++) {
        L[i] /= ll;
    }
    const float focal = FILL * LCD_H * SS * CAM_DIST;

    s_ntri = 0;
    for (int fi = 0; fi < s_nface; fi++) {
        const face_t *f = &s_face[fi];
        float v[4][3], n[3], c[3] = { 0, 0, 0 };
        for (int i = 0; i < f->n; i++) {
            for (int r = 0; r < 3; r++) {
                v[i][r] = R[r][0] * f->v[i][0] + R[r][1] * f->v[i][1] + R[r][2] * f->v[i][2];
                c[r] += v[i][r] / f->n;
            }
        }
        for (int r = 0; r < 3; r++) {
            n[r] = R[r][0] * f->nrm[0] + R[r][1] * f->nrm[1] + R[r][2] * f->nrm[2];
        }
        if (n[0] * (0 - c[0]) + n[1] * (0 - c[1]) + n[2] * (CAM_DIST - c[2]) <= 0) {
            continue;                                       // facing away from the camera
        }
        float dif = n[0] * L[0] + n[1] * L[1] + n[2] * L[2];
        float shade = s_ambient + (1 - s_ambient) * (dif > 0 ? dif : 0) / L[2];
        if (shade > 1) {
            shade = 1;
        }
        uint16_t col = rgb565(f->rgb[0] * shade, f->rgb[1] * shade, f->rgb[2] * shade);

        float sx[4], sy[4], sw[4];
        for (int i = 0; i < f->n; i++) {
            float zc = CAM_DIST - v[i][2];
            sx[i] = SW / 2.0f + focal * v[i][0] / zc;
            sy[i] = LCD_H * SS / 2.0f - focal * v[i][1] / zc;
            sw[i] = 1.0f / zc;
        }
        for (int k = 1; k + 1 < f->n; k++) {                // fan of triangles (faces are convex)
            if (s_ntri >= MAX_TRIS) {
                return;
            }
            tri_t *t = &s_tri[s_ntri];
            int idx[3] = { 0, k, k + 1 };
            float minx = 1e9f, maxx = -1e9f, miny = 1e9f, maxy = -1e9f;
            for (int q = 0; q < 3; q++) {
                t->x[q] = sx[idx[q]];
                t->y[q] = sy[idx[q]];
                t->w[q] = sw[idx[q]];
                minx = fminf(minx, t->x[q]); maxx = fmaxf(maxx, t->x[q]);
                miny = fminf(miny, t->y[q]); maxy = fmaxf(maxy, t->y[q]);
            }
            float den = (t->y[1] - t->y[2]) * (t->x[0] - t->x[2]) + (t->x[2] - t->x[1]) * (t->y[0] - t->y[2]);
            if (fabsf(den) < 1e-6f) {
                continue;
            }
            t->inv_den = 1.0f / den;
            t->xmin = (int)floorf(minx); if (t->xmin < 0) t->xmin = 0;
            t->xmax = (int)ceilf(maxx);  if (t->xmax > SW - 1) t->xmax = SW - 1;
            t->ymin = (int)floorf(miny); if (t->ymin < 0) t->ymin = 0;
            t->ymax = (int)ceilf(maxy);  if (t->ymax > LCD_H * SS - 1) t->ymax = LCD_H * SS - 1;
            t->colour = col;
            s_ntri++;
        }
    }
}

static float    *s_zbuf;        // BAND_SS_ROWS x SW, holds 1/depth (bigger = nearer)
static uint16_t *s_cbuf;        // BAND_SS_ROWS x SW, RGB565
static uint16_t *s_out;         // LCD_W x LCD_H, byte-swapped RGB565 for the panel (DMA memory)

// Draw all triangles into the working buffers for the rows [y0, y0 + BAND_SS_ROWS).
static void raster_band(int y0, uint16_t bg)
{
    for (int i = 0; i < BAND_SS_ROWS * SW; i++) {
        s_zbuf[i] = 0.0f;
        s_cbuf[i] = bg;
    }
    for (int ti = 0; ti < s_ntri; ti++) {
        const tri_t *t = &s_tri[ti];
        int ya = t->ymin > y0 ? t->ymin : y0;
        int yb = t->ymax < y0 + BAND_SS_ROWS - 1 ? t->ymax : y0 + BAND_SS_ROWS - 1;
        if (ya > yb) {
            continue;
        }
        const float ax = t->x[0], ay = t->y[0], bx = t->x[1], by = t->y[1], cx = t->x[2], cy = t->y[2];
        for (int y = ya; y <= yb; y++) {
            float py = y + 0.5f;
            float *zrow = &s_zbuf[(y - y0) * SW];
            uint16_t *crow = &s_cbuf[(y - y0) * SW];
            for (int x = t->xmin; x <= t->xmax; x++) {
                float px = x + 0.5f;
                float l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) * t->inv_den;
                float l2 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) * t->inv_den;
                float l3 = 1.0f - l1 - l2;
                if (l1 < -1e-4f || l2 < -1e-4f || l3 < -1e-4f) {     // a hair of overlap, so pieces leave no seam
                    continue;
                }
                float z = l1 * t->w[0] + l2 * t->w[1] + l3 * t->w[2];
                if (z > zrow[x]) {
                    zrow[x] = z;
                    crow[x] = t->colour;
                }
            }
        }
    }
}

// Average each 2 x 2 block of the band into the output picture.
static void downsample_band(int out_y0)
{
    for (int oy = 0; oy < BAND_ROWS; oy++) {
        for (int ox = 0; ox < LCD_W; ox++) {
            int r = 0, g = 0, b = 0;
            for (int dy = 0; dy < SS; dy++) {
                for (int dx = 0; dx < SS; dx++) {
                    uint16_t c = s_cbuf[(oy * SS + dy) * SW + ox * SS + dx];
                    r += (c >> 11) & 31;
                    g += (c >> 5) & 63;
                    b += c & 31;
                }
            }
            int n = SS * SS;
            uint16_t px = (uint16_t)((((r + n / 2) / n) << 11) | (((g + n / 2) / n) << 5) | ((b + n / 2) / n));
            s_out[(out_y0 + oy) * LCD_W + ox] = (uint16_t)((px << 8) | (px >> 8));    // the panel wants the high byte first
        }
    }
}

// ------------------------------------------------------------------ battery of the handheld
// A small battery icon with the percentage under it, on the right, clear of the spinning logo.
static volatile int s_battery = -1;                // 0..100, or -1 = no handheld / no reading

void lcd_logo_set_battery(int percent)
{
    s_battery = percent;
}

// screen settings (see lcd_logo.h); the logo task reads them every frame
static volatile bool s_show_battery = true, s_spin = true, s_flip;
static volatile int s_brightness = 100;
static volatile bool s_want_custom;

void lcd_logo_set_options(bool show_battery, bool spin, bool flip, int brightness, bool custom_logo)
{
    s_show_battery = show_battery;
    s_spin = spin;
    s_flip = flip;
    s_brightness = brightness;
    s_want_custom = custom_logo;
}

// ------------------------------------------------------------------ the dongle's own second logo
// As stored and loaded: 'C' 'L' 1 count, background r g b, then for each piece: corners (3 or 4), r g b, and four
// x, y pairs (16-bit, low byte first; x right, y down, any scale).
#define CUSTOM_HEADER   7
#define CUSTOM_PIECE    20

bool lcd_logo_set_custom(const uint8_t *data, size_t len)
{
    if (!data || len == 0) {
        s_ncustom = 0;
        s_custom_changes++;
        return true;
    }
    int count = len >= CUSTOM_HEADER ? data[3] : 0;
    if (count < 1 || count > LCD_LOGO_MAX_PIECES || len != (size_t)(CUSTOM_HEADER + count * CUSTOM_PIECE)
            || data[0] != 'C' || data[1] != 'L' || data[2] != 1) {
        return false;
    }
    for (int p = 0; p < count; p++) {
        if (data[CUSTOM_HEADER + p * CUSTOM_PIECE] < 3 || data[CUSTOM_HEADER + p * CUSTOM_PIECE] > 4) {
            return false;
        }
    }
    s_ncustom = 0;                                  // not drawn from while it is being filled
    for (int p = 0; p < count; p++) {
        const uint8_t *in = data + CUSTOM_HEADER + p * CUSTOM_PIECE;
        logo_poly_t *out = &s_custom[p];
        out->n = in[0];
        out->sides = 0x0F;
        memcpy(out->rgb, in + 1, 3);
        for (int i = 0; i < 4; i++) {
            out->pt[i][0] = (float)(int16_t)(in[4 + 4 * i] | (in[5 + 4 * i] << 8));
            out->pt[i][1] = (float)(int16_t)(in[6 + 4 * i] | (in[7 + 4 * i] << 8));
        }
    }
    memcpy(s_custom_bg, data + 4, 3);
    s_ncustom = count;
    s_custom_changes++;
    return true;
}

bool lcd_logo_has_custom(void)
{
    return s_ncustom > 0;
}

// 5 x 7 pixel glyphs, one byte per row, the left-most pixel in bit 4.
static const uint8_t k_glyph[12][7] = {
    { 0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E },  // 0
    { 0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E },  // 1
    { 0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F },  // 2
    { 0x1E, 0x01, 0x01, 0x0E, 0x01, 0x01, 0x1E },  // 3
    { 0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02 },  // 4
    { 0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E },  // 5
    { 0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E },  // 6
    { 0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08 },  // 7
    { 0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E },  // 8
    { 0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C },  // 9
    { 0x19, 0x1A, 0x02, 0x04, 0x08, 0x0B, 0x13 },  // %
    { 0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00 },  // -
};

static void put_px(int x, int y, uint16_t c)
{
    if (x >= 0 && x < LCD_W && y >= 0 && y < LCD_H) {
        s_out[y * LCD_W + x] = (uint16_t)((c << 8) | (c >> 8));         // the panel wants the high byte first
    }
}

static void fill_rect(int x, int y, int w, int h, uint16_t c)
{
    for (int yy = y; yy < y + h; yy++) {
        for (int xx = x; xx < x + w; xx++) {
            put_px(xx, yy, c);
        }
    }
}

// glyph: 0..9, 10 = %, 11 = -. Returns the width drawn.
static int draw_glyph(int x, int y, int scale, int glyph, uint16_t c)
{
    for (int row = 0; row < 7; row++) {
        for (int col = 0; col < 5; col++) {
            if (k_glyph[glyph][row] & (0x10 >> col)) {
                fill_rect(x + col * scale, y + row * scale, scale, scale, c);
            }
        }
    }
    return 5 * scale;
}

static void draw_battery(void)
{
    const int pct = s_battery;
    const bool known = pct >= 0;
    const bool dark = s_bg[0] + s_bg[1] + s_bg[2] < 384;
    const uint16_t ink  = dark ? (known ? rgb565(228, 228, 234) : rgb565(105, 105, 115))
                               : (known ? rgb565(40, 50, 60) : rgb565(165, 170, 175));
    const uint16_t good = rgb565(30, 170, 60), low = rgb565(240, 170, 0), bad = rgb565(220, 40, 40);

    // the icon: outline 28 x 14 with a 3 x 6 nub, and a fill that grows with the charge
    const int ix = 124, iy = 23, iw = 28, ih = 14;
    fill_rect(ix, iy, iw, ih, ink);
    fill_rect(ix + 1, iy + 1, iw - 2, ih - 2, rgb565(s_bg[0], s_bg[1], s_bg[2]));
    fill_rect(ix + iw, iy + 4, 3, 6, ink);
    if (known) {
        int fill = (pct * (iw - 6) + 50) / 100;
        if (fill < 1 && pct > 0) {
            fill = 1;
        }
        fill_rect(ix + 3, iy + 3, fill, ih - 6, pct >= 40 ? good : (pct >= 15 ? low : bad));
    }

    // the number: big digits, and a small % when it fits
    char num[16];
    if (known) {
        snprintf(num, sizeof(num), "%d", pct);
    } else {
        snprintf(num, sizeof(num), "--");
    }
    const int scale = 2, gap = 2;
    const int n = (int)strlen(num);
    const bool with_pct = known && n <= 2;
    int width = n * (5 * scale + gap) - gap + (with_pct ? gap + 5 : 0);
    int x = ix + iw / 2 - width / 2;
    const int y = 45;
    for (int i = 0; i < n; i++) {
        int g = num[i] == '-' ? 11 : num[i] - '0';
        x += draw_glyph(x, y, scale, g, ink) + gap;
    }
    if (with_pct) {
        draw_glyph(x, y + 7, 1, 10, ink);
    }
}

// ------------------------------------------------------------------ screen
static SemaphoreHandle_t s_xfer_done;

static bool on_color_done(esp_lcd_panel_io_handle_t io, esp_lcd_panel_io_event_data_t *edata, void *ctx)
{
    BaseType_t woke = pdFALSE;
    xSemaphoreGiveFromISR(s_xfer_done, &woke);
    return woke == pdTRUE;
}

// A screen problem must never reboot the dongle (it is also the PC's microphone and keyboard),
// so every step reports an error and gives up instead of aborting.
#define LCD_TRY(call)                                                                  do {                                                                                   esp_err_t e_ = (call);                                                             if (e_ != ESP_OK) {                                                                    ESP_LOGE(TAG, "%s failed: %s", #call, esp_err_to_name(e_));                        return NULL;                                                                   }                                                                              } while (0)

// LCD_ROTATE_180 is the normal way up; "flip" turns that over.
static esp_err_t lcd_orient(esp_lcd_panel_handle_t panel, bool flip)
{
    const bool turned = (LCD_ROTATE_180 != 0) != flip;
    return esp_lcd_panel_mirror(panel, turned, !turned);
}

// The backlight is dimmed by switching it on and off 5000 times a second. Eyes are far more sensitive at the dim
// end, so the on-time follows the square of the setting, which makes the steps look even.
static void backlight_set(int percent)
{
    uint32_t duty = (uint32_t)(percent * percent) * 1024 / 10000;       // out of 1024
    if (percent > 0 && duty < 8) {
        duty = 8;
    }
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, duty);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
}

static esp_lcd_panel_handle_t lcd_init(void)
{
    gpio_config_t bl = { .pin_bit_mask = 1ULL << PIN_LCD_BL, .mode = GPIO_MODE_OUTPUT };
    gpio_config(&bl);
    gpio_set_level(PIN_LCD_BL, 1);                          // dark until the first picture is ready
    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = LEDC_TIMER_10_BIT,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 5000,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    LCD_TRY(ledc_timer_config(&timer));
    ledc_channel_config_t channel = {
        .gpio_num = PIN_LCD_BL,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0,
        .duty = 0,
        .flags.output_invert = 1,                           // the light is on when the pin is low
    };
    LCD_TRY(ledc_channel_config(&channel));

    spi_bus_config_t bus = {
        .mosi_io_num = PIN_LCD_MOSI,
        .miso_io_num = -1,
        .sclk_io_num = PIN_LCD_CLK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = LCD_W * LCD_H * sizeof(uint16_t),
    };
    LCD_TRY(spi_bus_initialize(LCD_HOST, &bus, SPI_DMA_CH_AUTO));

    esp_lcd_panel_io_handle_t io = NULL;
    esp_lcd_panel_io_spi_config_t io_cfg = ST7735_PANEL_IO_SPI_CONFIG(PIN_LCD_CS, PIN_LCD_DC, on_color_done, NULL);
    LCD_TRY(esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)LCD_HOST, &io_cfg, &io));

    esp_lcd_panel_handle_t panel = NULL;
    esp_lcd_panel_dev_config_t panel_cfg = {
        .reset_gpio_num = PIN_LCD_RST,
        .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_BGR,
        .data_endian = LCD_RGB_DATA_ENDIAN_LITTLE,
        .bits_per_pixel = 16,
    };
    LCD_TRY(esp_lcd_new_panel_st7735(io, &panel_cfg, &panel));
    LCD_TRY(esp_lcd_panel_reset(panel));
    LCD_TRY(esp_lcd_panel_init(panel));
    LCD_TRY(esp_lcd_panel_invert_color(panel, true));
    // Landscape, with the panel's built-in offsets, exactly as in LILYGO's example for this board.
    LCD_TRY(esp_lcd_panel_set_gap(panel, 1, 26));
    LCD_TRY(esp_lcd_panel_swap_xy(panel, true));
    LCD_TRY(lcd_orient(panel, s_flip));
    LCD_TRY(esp_lcd_panel_disp_on_off(panel, true));
    return panel;
}

static void logo_task(void *arg)
{
    bool custom = s_want_custom && s_ncustom > 0;           // which logo the model holds, and as of what
    uint32_t changes = s_custom_changes;
    build_model(custom);
    esp_lcd_panel_handle_t panel = lcd_init();
    if (!panel) {
        ESP_LOGE(TAG, "the screen did not start; the dongle works without it");
        vTaskDelete(NULL);
        return;
    }

    s_zbuf = heap_caps_malloc(sizeof(float) * BAND_SS_ROWS * SW, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    s_cbuf = heap_caps_malloc(sizeof(uint16_t) * BAND_SS_ROWS * SW, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    s_out = heap_caps_malloc(sizeof(uint16_t) * LCD_W * LCD_H, MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
    if (!s_zbuf || !s_cbuf || !s_out) {
        ESP_LOGE(TAG, "not enough memory for the logo, giving up");
        vTaskDelete(NULL);
        return;
    }
    ESP_LOGI(TAG, "logo running, %d faces, free heap %u bytes", s_nface, (unsigned)esp_get_free_heap_size());

    xSemaphoreGive(s_xfer_done);                            // nothing is being sent yet
    int lit = -1;                                           // backlight setting in use; -1 = still dark
    bool flipped = s_flip;                                  // as lcd_init set it

    for (;;) {
        int64_t t0 = esp_timer_get_time();
        bool wanted = s_want_custom && s_ncustom > 0;
        if (wanted != custom || (wanted && changes != s_custom_changes)) {
            custom = wanted;
            changes = s_custom_changes;
            build_model(custom);
        }
        const uint16_t bg = rgb565(s_bg[0], s_bg[1], s_bg[2]);
        float turns = s_spin ? fmodf((float)(t0 % 100000000LL) / 1e6f / SPIN_SECONDS, 1.0f) : 0.0f;
        project_frame(turns * 2.0f * (float)M_PI);

        xSemaphoreTake(s_xfer_done, portMAX_DELAY);         // the last picture must have left the buffer
        if (flipped != s_flip) {                            // only now: the screen is not being written
            flipped = s_flip;
            lcd_orient(panel, flipped);
        }
        for (int band = 0; band < LCD_H / BAND_ROWS; band++) {
            raster_band(band * BAND_SS_ROWS, bg);
            downsample_band(band * BAND_ROWS);
        }
        if (s_show_battery) {
            draw_battery();
        }
        esp_lcd_panel_draw_bitmap(panel, 0, 0, LCD_W, LCD_H, s_out);
        if (lit != s_brightness) {
            if (lit < 0) {
                vTaskDelay(pdMS_TO_TICKS(30));              // let the first picture land before the light comes on
            }
            lit = s_brightness;
            backlight_set(lit);
        }

        int64_t spent = esp_timer_get_time() - t0;
        int ms = (int)((FRAME_US - spent) / 1000);
        vTaskDelay(pdMS_TO_TICKS(ms > 1 ? ms : 1));
    }
}

void lcd_logo_start(void)
{
    s_xfer_done = xSemaphoreCreateBinary();
    xTaskCreate(logo_task, "logo", 6144, NULL, 3, NULL);
}
