# The SM-T515 bootloader reads the base tree from a separate DTB partition.
gta3xl_dtb_source := device/samsung/gta3xl/prebuilt/dt.img
gta3xl_dtb_image := $(PRODUCT_OUT)/dtb.img

$(gta3xl_dtb_image): $(gta3xl_dtb_source) $(AVBTOOL)
	$(hide) cp $< $@
	$(hide) $(AVBTOOL) add_hash_footer --image $@ \
	    --partition_size $(BOARD_DTBIMG_PARTITION_SIZE) --partition_name dtb

$(PRODUCT_OUT)/vbmeta.img: $(gta3xl_dtb_image)
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --include_descriptors_from_image $(gta3xl_dtb_image)
INSTALLED_RADIOIMAGE_TARGET += $(gta3xl_dtb_image)

.PHONY: dtbimage
dtbimage: $(gta3xl_dtb_image)
