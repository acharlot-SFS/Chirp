idf_component_register(SRCS "main.c" "usb_descriptors.c"
                       INCLUDE_DIRS "."
                       PRIV_REQUIRES esp_driver_gpio esp_timer esp_system esp_hw_support soc
                                    espressif__tinyusb espressif__usb_device_uac)

# TinyUSB (a managed component) must find OUR tusb_config.h, and the audio function's
# helper headers (uac_config.h, uac_descriptors.h, tusb_config_uac.h) that ship with
# the UAC component. This is the "USB_DEVICE_UAC_AS_PART" way of building a composite device.
idf_build_get_property(build_components BUILD_COMPONENTS)
if(tinyusb IN_LIST build_components)
    set(tinyusb_name tinyusb)
else()
    set(tinyusb_name espressif__tinyusb)
endif()
idf_component_get_property(tusb_lib ${tinyusb_name} COMPONENT_LIB)
idf_component_get_property(uac_dir espressif__usb_device_uac COMPONENT_DIR)
target_include_directories(${tusb_lib} PUBLIC "${CMAKE_CURRENT_LIST_DIR}" "${uac_dir}/tusb_uac")
target_include_directories(${COMPONENT_LIB} PRIVATE "${uac_dir}/tusb_uac")
