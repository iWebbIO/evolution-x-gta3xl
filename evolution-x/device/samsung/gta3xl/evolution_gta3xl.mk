EVOLUTION_BUILD := gta3xl
TARGET_FACE_UNLOCK_SUPPORTED := false

$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/window_extensions.mk)
$(call inherit-product, device/samsung/gta3xl/device.mk)
$(call inherit-product, vendor/evolution/config/common_full.mk)
$(call inherit-product, vendor/evolution/config/telephony.mk)

PRODUCT_NAME := evolution_gta3xl
PRODUCT_DEVICE := gta3xl
PRODUCT_BRAND := samsung
PRODUCT_MODEL := SM-T515
PRODUCT_MANUFACTURER := samsung
PRODUCT_CHARACTERISTICS := tablet
PRODUCT_SHIPPING_API_LEVEL := 28
PRODUCT_EXTRA_VNDK_VERSIONS := 30

PRODUCT_SYSTEM_PROPERTIES += \
    ro.config.low_ram=true \
    ro.lmk.use_psi=false

# The tablet's embedded Settings homepage renders a blank category pane.
PRODUCT_SYSTEM_PROPERTIES += \
    persist.sys.fflag.override.settings_support_large_screen=false
