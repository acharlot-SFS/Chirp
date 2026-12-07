#pragma once

// Test identifiers only. 0x303A is Espressif's vendor ID, used here for bench testing.
// A finished product needs its own vendor/product ID pair.
#define TEST_USB_VID  0x303A
#define TEST_USB_PID  0x8000

// Interface number of the microphone's audio-streaming interface (see usb_descriptors.c)
#define TEST_ITF_AUDIO_STREAMING_MIC  1

extern char usb_serial_string[13];
