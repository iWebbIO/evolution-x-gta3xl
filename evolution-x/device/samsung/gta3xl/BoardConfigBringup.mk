BOARD_BUILD_SYSTEM_ROOT_IMAGE := true
BOARD_KERNEL_SEPARATED_DTBO := false
# Build recovery policy with the platform API. Stock vendor declares its own API at boot.
# The fixed-size product partition has about 1,500 entries. Reserve space for 8,192.
BOARD_PRODUCTIMAGE_EXTFS_INODE_COUNT := 8192
TARGET_FORCE_PREBUILT_KERNEL := true
TARGET_PREBUILT_KERNEL := $(DEVICE_PATH)/prebuilt/Image
BOARD_PREBUILT_DTBOIMAGE := $(DEVICE_PATH)/prebuilt/dtbo.img
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery.fstab
