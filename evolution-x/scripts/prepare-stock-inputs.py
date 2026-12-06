#!/usr/bin/env python3
"""Install verified Samsung partition inputs for the GTA3XL first build."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from pathlib import Path

VENDOR_SHA256 = "617d32c83eaedc7bf729a5759973bdf17e640e036a69c73a70a388a6e9648672"
STOCK_SHA256 = "0b625db0411919df209b290d4103f1c3a19a0b9bd1012e485ac7373c3b54b957"
VENDOR_PARTITION_SIZE = "343932928"
ENCODED_CSC_FILES = ("cscfeature.xml", "cscfeature_network.xml")


def verify_sha256(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise SystemExit(f"SHA-256 mismatch for {path}")


def write_omc_makefiles(vendor):
    omc = vendor / "product" / "omc"
    prebuilt_rules = ["LOCAL_PATH := $(call my-dir)", "ifeq ($(TARGET_DEVICE),gta3xl)"]
    packages = []
    # Samsung's CSC payloads have XML filenames but are stored in encoded form.
    for filename in ENCODED_CSC_FILES:
        for path in sorted(omc.glob(f"*/conf/{filename}")):
            sales_code = path.parent.parent.name
            module = f"gta3xl_omc_{sales_code}_{path.stem}"
            packages.append(module)
            prebuilt_rules.extend((
                "",
                "include $(CLEAR_VARS)",
                f"LOCAL_MODULE := {module}",
                "LOCAL_MODULE_CLASS := ETC",
                f"LOCAL_MODULE_STEM := {filename}",
                f"LOCAL_SRC_FILES := {path.relative_to(vendor).as_posix()}",
                f"LOCAL_MODULE_PATH := $(TARGET_OUT_PRODUCT)/omc/{sales_code}/conf",
                "include $(BUILD_PREBUILT)",
            ))
    prebuilt_rules.extend(("", "endif", ""))
    (vendor / "Android.mk").write_text("\n".join(prebuilt_rules))
    excluded = " ".join(f"%/{filename}" for filename in ENCODED_CSC_FILES)
    (vendor / "gta3xl-vendor.mk").write_text(
        "PRODUCT_BUILD_VENDOR_IMAGE := false\n"
        f"PRODUCT_COPY_FILES += $(filter-out {excluded},$(call find-copy-subdir-files,*,"
        "vendor/samsung/gta3xl/product/omc,$(TARGET_COPY_OUT_PRODUCT)/omc))\n"
        "PRODUCT_PACKAGES += " + " \\\n    ".join(packages) + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("android_root", type=Path)
    parser.add_argument("vendor_image", type=Path)
    parser.add_argument("stock_reference", type=Path)
    args = parser.parse_args()

    verify_sha256(args.vendor_image, VENDOR_SHA256)
    verify_sha256(args.stock_reference, STOCK_SHA256)
    vendor = args.android_root / "vendor" / "samsung" / "gta3xl"
    prebuilt = vendor / "prebuilt"
    prebuilt.mkdir(parents=True, exist_ok=True)
    image = prebuilt / "vendor.img"
    avb = args.android_root / "external" / "avb"
    avbtool = [sys.executable, avb / "avbtool.py"]
    with TemporaryDirectory(prefix="vendor-", dir=prebuilt) as temporary_dir:
        temporary = Path(temporary_dir) / image.name
        shutil.copyfile(args.vendor_image, temporary)
        subprocess.run([*avbtool, "erase_footer", "--image", temporary], check=True)
        subprocess.run(
            [*avbtool, "add_hashtree_footer", "--image", temporary,
             "--partition_size", VENDOR_PARTITION_SIZE, "--partition_name", "vendor",
             "--hash_algorithm", "sha256", "--do_not_generate_fec",
             "--algorithm", "SHA256_RSA4096", "--key", avb / "test/data/testkey_rsa4096.pem"],
            check=True,
        )
        subprocess.run([*avbtool, "verify_image", "--image", temporary], check=True)
        temporary.replace(image)

    with tarfile.open(args.stock_reference) as archive:
        members = [
            member for member in archive
            if member.name == "product/omc" or member.name.startswith("product/omc/")
        ]
        archive.extractall(vendor, members=members, filter="data")

    omc = vendor / "product" / "omc"
    if (omc / "CSCVersion.txt").read_text().strip() != "T515OJM8CVC1":
        raise SystemExit("Incorrect OJM CSC version")
    if (omc / "sales_code.dat").read_text().strip() != "MID":
        raise SystemExit("Incorrect default OJM sales code")

    (vendor / "BoardConfigVendor.mk").write_text(
        "BOARD_PREBUILT_VENDORIMAGE := vendor/samsung/gta3xl/prebuilt/vendor.img\n"
    )
    write_omc_makefiles(vendor)
    print(f"Installed the verified stock vendor image and OJM carrier files in {vendor}")


if __name__ == "__main__":
    main()
