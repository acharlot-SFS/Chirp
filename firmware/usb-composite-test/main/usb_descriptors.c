/*
 * USB descriptors: microphone (UAC2) + keyboard (HID) + debug serial (CDC).
 * Interface layout:
 *   0  audio control   } microphone (one IAD)
 *   1  audio streaming }
 *   2  HID keyboard
 *   3  CDC control     } serial log port (one IAD)
 *   4  CDC data        }
 */
#include <string.h>
#include "tusb.h"
#include "uac_descriptors.h"
#include "usb_ids.h"

enum {
    ITF_NUM_AUDIO_CONTROL = 0,
    ITF_NUM_AUDIO_STREAMING_MIC,
    ITF_NUM_HID,
    ITF_NUM_CDC,
    ITF_NUM_CDC_DATA,
    ITF_NUM_TOTAL
};

// Endpoint addresses (ESP32-S3 has few endpoints: 4 IN + 1 OUT used here)
#define EPNUM_CDC_NOTIF   0x81
#define EPNUM_CDC_OUT     0x02
#define EPNUM_CDC_IN      0x82
#define EPNUM_HID_IN      0x83
#define EPNUM_AUDIO_IN    0x84

// String table indices
enum {
    STR_LANG = 0,
    STR_MANUFACTURER,
    STR_PRODUCT,
    STR_SERIAL,
    STR_AUDIO_CONTROL,    // 4: used by the audio macros for the control interface
    STR_AUDIO_STREAM,     // 5: audio macros use (control index + 1) for the streaming interface
    STR_HID,
    STR_CDC,
};

static const uint8_t hid_report_desc[] = {
    TUD_HID_REPORT_DESC_KEYBOARD()      // standard 8-byte keyboard report, no report ID
};

tusb_desc_device_t const desc_device = {
    .bLength            = sizeof(tusb_desc_device_t),
    .bDescriptorType    = TUSB_DESC_DEVICE,
    .bcdUSB             = 0x0200,
    // Interface Association Descriptors are used (audio and CDC)
    .bDeviceClass       = TUSB_CLASS_MISC,
    .bDeviceSubClass    = MISC_SUBCLASS_COMMON,
    .bDeviceProtocol    = MISC_PROTOCOL_IAD,
    .bMaxPacketSize0    = CFG_TUD_ENDPOINT0_SIZE,
    .idVendor           = TEST_USB_VID,
    .idProduct          = TEST_USB_PID,
    .bcdDevice          = 0x0100,
    .iManufacturer      = STR_MANUFACTURER,
    .iProduct           = STR_PRODUCT,
    .iSerialNumber      = STR_SERIAL,
    .bNumConfigurations = 0x01
};

uint8_t const *tud_descriptor_device_cb(void)
{
    return (uint8_t const *)&desc_device;
}

#define CONFIG_TOTAL_LEN (TUD_CONFIG_DESC_LEN + TUD_AUDIO_DEVICE_DESC_LEN + TUD_HID_DESC_LEN + TUD_CDC_DESC_LEN)

static const uint8_t desc_configuration[] = {
    // config number, interface count, string index, total length, attributes, power in mA
    TUD_CONFIG_DESCRIPTOR(1, ITF_NUM_TOTAL, 0, CONFIG_TOTAL_LEN, 0x00, 100),

    // microphone: first interface, string index, (speaker OUT, mic IN, feedback: only the mic IN is used)
    TUD_AUDIO_DESCRIPTOR(ITF_NUM_AUDIO_CONTROL, STR_AUDIO_CONTROL, 0x00, EPNUM_AUDIO_IN, 0x00),

    // keyboard: interface, string, boot protocol, report descriptor length, IN endpoint, size, poll interval (ms)
    TUD_HID_DESCRIPTOR(ITF_NUM_HID, STR_HID, HID_ITF_PROTOCOL_NONE, sizeof(hid_report_desc), EPNUM_HID_IN, CFG_TUD_HID_EP_BUFSIZE, 4),

    // serial: interface, string, notification EP, size, OUT EP, IN EP, size
    TUD_CDC_DESCRIPTOR(ITF_NUM_CDC, STR_CDC, EPNUM_CDC_NOTIF, 8, EPNUM_CDC_OUT, EPNUM_CDC_IN, CFG_TUD_CDC_EP_BUFSIZE),
};

uint8_t const *tud_descriptor_configuration_cb(uint8_t index)
{
    (void)index;
    return desc_configuration;
}

uint8_t const *tud_hid_descriptor_report_cb(uint8_t instance)
{
    (void)instance;
    return hid_report_desc;
}

// The serial number string is filled in at start-up from the chip's MAC address.
char usb_serial_string[13] = "000000000000";

static char const *string_desc_arr[] = {
    (const char[]){0x09, 0x04},     // 0: English (0x0409)
    "Chirp (test)",                  // 1: manufacturer
    "Chirp Dongle Test",             // 2: product
    usb_serial_string,               // 3: serial number
    "Chirp Mic",                     // 4: audio control interface
    "Chirp Mic",                     // 5: audio streaming interface
    "Chirp Keys",                    // 6: HID
    "Chirp Log",                     // 7: CDC
};

static uint16_t desc_str[33];

uint16_t const *tud_descriptor_string_cb(uint8_t index, uint16_t langid)
{
    (void)langid;
    uint8_t chr_count;

    if (index == 0) {
        memcpy(&desc_str[1], string_desc_arr[0], 2);
        chr_count = 1;
    } else {
        if (index >= sizeof(string_desc_arr) / sizeof(string_desc_arr[0])) {
            return NULL;
        }
        const char *str = string_desc_arr[index];
        chr_count = (uint8_t)strlen(str);
        if (chr_count > 31) {
            chr_count = 31;
        }
        for (uint8_t i = 0; i < chr_count; i++) {
            desc_str[1 + i] = str[i];
        }
    }
    desc_str[0] = (uint16_t)((TUSB_DESC_STRING << 8) | (2 * chr_count + 2));
    return desc_str;
}
