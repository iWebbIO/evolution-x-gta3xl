#!/usr/bin/env python3
"""Verify GTA3XL image geometry and Android Verified Boot metadata."""

import argparse
import csv
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

PARTITIONS = {
    "boot.img": "BOOT",
    "recovery.img": "RECOVERY",
    "dtb.img": "DTB",
    "dtbo.img": "DTBO",
    "system.img": "SYSTEM",
    "vendor.img": "VENDOR",
    "product.img": "PRODUCT",
    "vbmeta.img": "VBMETA",
}


def expanded_size(image):
    with image.open("rb") as stream:
        header = stream.read(28)
    if header[:4] != b"\x3a\xff\x26\xed":
        return image.stat().st_size
    _, major, _, file_header, chunk_header, block_size, blocks, _, _ = struct.unpack(
        "<I4H4I", header
    )
    if major != 1 or file_header < 28 or chunk_header < 12 or not block_size or not blocks:
        raise ValueError(f"Invalid Android sparse header in {image}")
    return block_size * blocks


def verify_boot_header(image, recovery):
    with image.open("rb") as stream:
        header = stream.read(48)
    if header[:8] != b"ANDROID!":
        raise ValueError(f"Invalid Android boot signature in {image}")
    kernel_size, kernel_address, ramdisk_size, ramdisk_address, _, _, tags, page, version = (
        struct.unpack_from("<9I", header, 8)
    )
    if (kernel_address, tags, page, version) != (0x10008000, 0x10000100, 2048, 1):
        raise ValueError(f"Unexpected SM-T515 boot header in {image}")
    if not kernel_size or bool(ramdisk_size) != recovery:
        raise ValueError(f"Unexpected ramdisk layout in {image}")
    if recovery and ramdisk_address != 0x11000000:
        raise ValueError(f"Unexpected recovery ramdisk address in {image}")


def verify_ota(package, product_out):
    with zipfile.ZipFile(package) as archive:
        metadata = archive.read("META-INF/com/android/metadata").splitlines()
        if b"pre-device=gta3xl" not in metadata:
            raise ValueError(f"Invalid recovery device metadata in {package}")
        installer = archive.read("META-INF/com/google/android/updater-script").decode()
        for partition in ("system", "product", "vendor"):
            for suffix in ("transfer.list", "new.dat.br", "patch.dat"):
                archive.getinfo(f"{partition}.{suffix}")
            if f'/by-name/{partition}", package_extract_file("{partition}.transfer.list")' not in installer:
                raise ValueError(f"Recovery package does not update {partition}")
        for partition in ("boot", "dtb", "dtbo", "vbmeta"):
            name = f"{partition}.img"
            if archive.read(name) != (product_out / name).read_bytes():
                raise ValueError(f"Recovery package contains the wrong {name}")
            if f'package_extract_file("{name}", ' not in installer:
                raise ValueError(f"Recovery package does not install {name}")
        corrupt_file = archive.testzip()
        if corrupt_file:
            raise ValueError(f"Corrupt recovery package entry {corrupt_file}")
    print(f"Verified GTA3XL recovery package payloads in {package}")


def verify_images(image_dir, pit, avbtool):
    with pit.open(newline="") as stream:
        sizes = {
            row["partition"]: int(row["block_count"]) * 512
            for row in csv.DictReader(stream, delimiter="\t")
        }
    for name, partition in PARTITIONS.items():
        size = expanded_size(image_dir / name)
        limit = sizes[partition]
        if not 0 < size <= limit:
            raise SystemExit(f"{name} uses {size} bytes, PIT limit is {limit}")
        print(f"{name} uses {size:,} of {limit:,} bytes")

    verify_boot_header(image_dir / "boot.img", recovery=False)
    verify_boot_header(image_dir / "recovery.img", recovery=True)

    subprocess.run(
        [sys.executable, avbtool, "verify_image", "--follow_chain_partitions",
         "--image", image_dir / "vbmeta.img"],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product_out", type=Path)
    parser.add_argument("pit", type=Path)
    parser.add_argument("avbtool", type=Path)
    parser.add_argument("--ota", type=Path)
    parser.add_argument("--target-files", type=Path)
    args = parser.parse_args()
    if bool(args.ota) != bool(args.target_files):
        parser.error("--ota and --target-files must be supplied together")
    if args.ota:
        # Releasetools can regenerate AVB footers while assembling target-files.
        with TemporaryDirectory(prefix="verify-ota-", dir=args.product_out) as scratch:
            image_dir = Path(scratch)
            with zipfile.ZipFile(args.target_files) as archive:
                for name in PARTITIONS:
                    directory = "RADIO" if name == "dtb.img" else "IMAGES"
                    with archive.open(f"{directory}/{name}") as source, (image_dir / name).open("wb") as destination:
                        shutil.copyfileobj(source, destination, length=1024 * 1024)
            verify_images(image_dir, args.pit, args.avbtool)
            verify_ota(args.ota, image_dir)
    else:
        verify_images(args.product_out, args.pit, args.avbtool)


if __name__ == "__main__":
    main()
