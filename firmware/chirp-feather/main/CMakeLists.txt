# ../../common holds chirp_link.h and chirp_adpcm.h, shared with the dongle firmware.
idf_component_register(SRCS "main.c" "fuel_gauge.c" INCLUDE_DIRS "." "../../common")
