# Copyright (C) 2021 The LineageOS Open Source Project
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

import common
import images


def vendor_block_difference(target_dir):
    # Write the complete prebuilt vendor image so it matches the new vbmeta descriptor.
    sparse_image = Path(target_dir) / "IMAGES" / "vendor.img"
    raw_image = Path(common.MakeTempDir()) / "vendor.img"
    common.RunAndCheckOutput(["simg2img", str(sparse_image), str(raw_image)])
    return [common.BlockDifference("vendor", images.FileImage(raw_image), src=None)]


def FullOTA_GetBlockDifferences(info):
    return vendor_block_difference(info.input_tmp)


def IncrementalOTA_GetBlockDifferences(info):
    return vendor_block_difference(info.target_tmp)


def add_board_images(info, input_zip):
    for directory, partition in (("RADIO", "dtb"), ("IMAGES", "dtbo"), ("IMAGES", "vbmeta")):
        filename = f"{partition}.img"
        common.ZipWriteStr(info.output_zip, filename, input_zip.read(f"{directory}/{filename}"))
        info.script.Print(f"Updating {partition} image...")
        info.script.AppendExtra(f'package_extract_file("{filename}", "/dev/block/by-name/{partition}");')


def FullOTA_InstallEnd(info):
    add_board_images(info, info.input_zip)


def IncrementalOTA_InstallEnd(info):
    add_board_images(info, info.target_zip)
