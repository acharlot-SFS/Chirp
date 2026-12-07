/*
 * TinyUSB configuration for the Chirp dongle test: one USB device with
 *   - a microphone      (USB Audio Class 2, from Espressif's usb_device_uac component)
 *   - a keyboard        (HID)
 *   - a debug serial    (CDC), also used to reboot into the bootloader (1200 baud touch)
 */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

#include "sdkconfig.h"
#include "uac_config.h"          // from the UAC component (tusb_uac/)
#include "uac_descriptors.h"
#include "tusb_config_uac.h"     // sets CFG_TUD_AUDIO and the audio buffer sizes

// ESP32-S3 has a full-speed USB controller only.
#define CFG_TUSB_RHPORT0_MODE       (OPT_MODE_DEVICE | OPT_MODE_FULL_SPEED)
#define CONFIG_USB_HS               0

#ifndef CFG_TUSB_MCU
#error CFG_TUSB_MCU must be defined
#endif

#ifndef CFG_TUSB_OS
#define CFG_TUSB_OS                 OPT_OS_FREERTOS
#endif
#ifndef ESP_PLATFORM
#define ESP_PLATFORM                1
#endif
#ifndef CFG_TUSB_DEBUG
#define CFG_TUSB_DEBUG              0
#endif
#define CFG_TUSB_OS_INC_PATH        freertos/

#define CFG_TUD_ENABLED             1

#ifndef CFG_TUSB_MEM_SECTION
#define CFG_TUSB_MEM_SECTION
#endif
#ifndef CFG_TUSB_MEM_ALIGN
#define CFG_TUSB_MEM_ALIGN          __attribute__ ((aligned(4)))
#endif

#define CFG_TUD_ENDPOINT0_SIZE      64

// Classes (CFG_TUD_AUDIO comes from tusb_config_uac.h)
#define CFG_TUD_HID                 1
#define CFG_TUD_HID_EP_BUFSIZE      16

#define CFG_TUD_CDC                 1
#define CFG_TUD_CDC_RX_BUFSIZE      256
#define CFG_TUD_CDC_TX_BUFSIZE      1024
#define CFG_TUD_CDC_EP_BUFSIZE      64

#define CFG_TUD_MSC                 0
#define CFG_TUD_MIDI                0
#define CFG_TUD_VENDOR              0

#ifdef __cplusplus
}
#endif
