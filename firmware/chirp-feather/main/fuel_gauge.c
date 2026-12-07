#include "fuel_gauge.h"

#include <stdint.h>

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "gauge";

#define PIN_SDA         3
#define PIN_SCL         4
// The I2C bus's pull-up resistors (and the STEMMA QT port) are powered from a switched 3.3 V rail that is
// off until this pin (called I2C_POWER on Adafruit's board) is driven high. With the rail off the bus floats
// and every transfer times out. The rail is switched on only for the moment of each reading.
#define PIN_I2C_POWER   7
#define ADDR_MAX17048   0x36
#define ADDR_LC709203F  0x0B

// MAX17048 registers (16 bits, high byte first)
#define MAX_REG_VCELL   0x02        // 78.125 microvolts per step
#define MAX_REG_SOC     0x04        // high byte = percent, low byte = 1/256 percent

// LC709203F commands (16 bits, low byte first, every transfer ends with a CRC-8)
#define LC_CMD_APA          0x0B    // adjustment for the pack size
#define LC_CMD_CELLVOLTAGE  0x09    // millivolts
#define LC_CMD_CELLITE      0x0F    // percent in tenths
#define LC_CMD_POWERMODE    0x15    // 1 = operating, 2 = sleep
#define LC_APA_500MAH       0x10    // the value Adafruit uses for a 500 mAh pack (ours is 420 mAh, close enough)

typedef enum { KIND_NONE, KIND_MAX17048, KIND_LC709203F } kind_t;

static kind_t s_kind = KIND_NONE;
static i2c_master_bus_handle_t s_bus;
static i2c_master_dev_handle_t s_dev;

const char *fuel_gauge_name(void)
{
    return s_kind == KIND_MAX17048 ? "MAX17048" : (s_kind == KIND_LC709203F ? "LC709203F" : "none");
}

static void i2c_rail(bool on)
{
    gpio_set_level(PIN_I2C_POWER, on ? 1 : 0);
    if (on) {
        vTaskDelay(pdMS_TO_TICKS(20));              // let the rail and the bus settle
    }
}

static uint8_t crc8(const uint8_t *data, int len)
{
    uint8_t crc = 0;
    for (int i = 0; i < len; i++) {
        crc ^= data[i];
        for (int b = 0; b < 8; b++) {
            crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1);
        }
    }
    return crc;
}

static bool lc_read(uint8_t cmd, uint16_t *out)
{
    uint8_t rx[3];
    if (i2c_master_transmit_receive(s_dev, &cmd, 1, rx, 3, 100) != ESP_OK) {
        return false;
    }
    // The CRC covers the write address, the command, the read address and the two data bytes.
    uint8_t frame[5] = { ADDR_LC709203F << 1, cmd, (uint8_t)((ADDR_LC709203F << 1) | 1), rx[0], rx[1] };
    if (crc8(frame, 5) != rx[2]) {
        return false;
    }
    *out = (uint16_t)(rx[0] | (rx[1] << 8));
    return true;
}

static bool lc_write(uint8_t cmd, uint16_t value)
{
    uint8_t crc_in[4] = { ADDR_LC709203F << 1, cmd, (uint8_t)(value & 0xFF), (uint8_t)(value >> 8) };
    uint8_t tx[4] = { cmd, crc_in[2], crc_in[3], crc8(crc_in, 4) };
    return i2c_master_transmit(s_dev, tx, 4, 100) == ESP_OK;
}

static bool max_read(uint8_t reg, uint16_t *out)
{
    uint8_t rx[2];
    if (i2c_master_transmit_receive(s_dev, &reg, 1, rx, 2, 100) != ESP_OK) {
        return false;
    }
    *out = (uint16_t)((rx[0] << 8) | rx[1]);
    return true;
}

bool fuel_gauge_init(void)
{
    if (s_kind != KIND_NONE) {
        return true;
    }
    gpio_config_t pwr = { .pin_bit_mask = 1ULL << PIN_I2C_POWER, .mode = GPIO_MODE_OUTPUT };
    gpio_config(&pwr);
    i2c_rail(true);

    i2c_master_bus_config_t bus_cfg = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = PIN_SDA,
        .scl_io_num = PIN_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,       // the board has its own pull-ups too
    };
    if (!s_bus && i2c_new_master_bus(&bus_cfg, &s_bus) != ESP_OK) {
        ESP_LOGE(TAG, "could not start the I2C bus");
        i2c_rail(false);
        return false;
    }

    uint8_t addr = 0;
    if (i2c_master_probe(s_bus, ADDR_MAX17048, 50) == ESP_OK) {
        s_kind = KIND_MAX17048;
        addr = ADDR_MAX17048;
    } else if (i2c_master_probe(s_bus, ADDR_LC709203F, 50) == ESP_OK) {
        s_kind = KIND_LC709203F;
        addr = ADDR_LC709203F;
    } else {
        ESP_LOGW(TAG, "no fuel gauge answered at 0x36 or 0x0B");
        i2c_rail(false);
        return false;
    }

    i2c_device_config_t dev_cfg = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = addr,
        .scl_speed_hz = 100000,
    };
    if (i2c_master_bus_add_device(s_bus, &dev_cfg, &s_dev) != ESP_OK) {
        s_kind = KIND_NONE;
        i2c_rail(false);
        return false;
    }
    if (s_kind == KIND_LC709203F) {
        lc_write(LC_CMD_POWERMODE, 1);              // wake it up
        lc_write(LC_CMD_APA, LC_APA_500MAH);        // tell it roughly how big the battery is
    }
    ESP_LOGI(TAG, "fuel gauge: %s", fuel_gauge_name());
    i2c_rail(false);
    return true;
}

static bool read_raw(int *pct, int *mv)
{
    if (s_kind == KIND_MAX17048) {
        uint16_t soc, vcell;
        if (!max_read(MAX_REG_SOC, &soc) || !max_read(MAX_REG_VCELL, &vcell)) {
            return false;
        }
        *pct = (soc + 128) >> 8;
        *mv = (int)(vcell * 78.125f / 1000.0f + 0.5f);
        return true;
    }
    if (s_kind == KIND_LC709203F) {
        uint16_t ite, volt;
        if (!lc_read(LC_CMD_CELLITE, &ite) || !lc_read(LC_CMD_CELLVOLTAGE, &volt)) {
            return false;
        }
        *pct = (ite + 5) / 10;
        *mv = volt;
        return true;
    }
    return false;
}

bool fuel_gauge_read(int *percent, int *millivolts)
{
    if (s_kind == KIND_NONE) {
        return false;
    }
    int pct = 0, mv = 0;
    i2c_rail(true);
    bool ok = read_raw(&pct, &mv);
    i2c_rail(false);
    if (!ok || mv < 2500 || mv > 4600) {            // no answer, or not a lithium cell (probably no battery connected)
        return false;
    }
    *percent = pct < 0 ? 0 : (pct > 100 ? 100 : pct);
    *millivolts = mv;
    return true;
}
