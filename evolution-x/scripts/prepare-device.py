#!/usr/bin/env python3
"""Install the GTA3XL Evolution X overlay onto the pinned community tree."""

import argparse
import filecmp
import shutil
import subprocess
from pathlib import Path

DEVICE_COMMIT = "e15689a5436f6d742f5808904e1e5029d0115b21"
DEVICE_REPO = "https://github.com/samsung-exynos7904-devs/android_device_samsung_gta3xl"
OVERLAY = Path(__file__).resolve().parents[1] / "device" / "samsung" / "gta3xl"


def copy_if_changed(source, destination):
    if not Path(destination).is_file() or not filecmp.cmp(source, destination, shallow=False):
        shutil.copy2(source, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("android_root", type=Path)
    args = parser.parse_args()
    device = args.android_root / "device" / "samsung" / "gta3xl"
    if not device.exists():
        device.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth=1", "-b", "lineage-20", DEVICE_REPO, device], check=True)
    revision = subprocess.check_output(["git", "-C", device, "rev-parse", "HEAD"], text=True).strip()
    if revision != DEVICE_COMMIT:
        raise SystemExit(f"Expected GTA3XL device revision {DEVICE_COMMIT}, found {revision}")

    manifest_path = device / "hidl" / "manifest.xml"
    manifest = manifest_path.read_text()
    disabled = (
        '    <hal format="hidl" override="true">\n'
        '        <name>android.hardware.radio</name>\n'
        '        <transport>hwbinder</transport>\n'
        '    </hal>\n'
    )
    radio_instances = (
        '    <hal format="hidl" override="true">\n'
        '        <name>android.hardware.radio</name>\n'
        '        <transport>hwbinder</transport>\n'
        '        <fqname>@1.2::ISap/slot1</fqname>\n'
        '        <fqname>@1.4::IRadio/slot1</fqname>\n'
        '    </hal>\n'
    )
    if disabled * 2 in manifest and manifest.count(disabled) == 2:
        manifest_path.write_text(manifest.replace(disabled * 2, radio_instances))
    elif manifest.count(radio_instances) != 1 or disabled in manifest:
        raise SystemExit("Unexpected radio declarations in the community manifest")

    board_path = device / "BoardConfig.mk"
    original_board = board_path.read_text()
    board = original_board.replace("BOARD_KERNEL_BASE := 0x10008000", "BOARD_KERNEL_BASE := 0x10000000")
    boot_args = (
        "BOARD_MKBOOTIMG_ARGS := --header_version $(BOARD_BOOTIMG_HEADER_VERSION) \\\n"
        "    --kernel_offset 0x00008000 --tags_offset 0x00000100 --ramdisk_offset 0x01000000\n"
    )
    upstream_boot_args = (
        "BOARD_MKBOOTIMG_ARGS += --header_version $(BOARD_BOOTIMG_HEADER_VERSION)\n"
        "BOARD_MKBOOTIMG_ARGS := --dtb_offset $(BOARD_DTB_OFFSET)\n"
        "BOARD_MKBOOTIMG_ARGS += --tags_offset $(BOARD_KERNEL_TAGS_OFFSET)\n"
        "BOARD_MKBOOTIMG_ARGS := --ramdisk_offset $(BOARD_RAMDISK_OFFSET)\n"
    )
    board = board.replace(upstream_boot_args, boot_args)
    if board.count(boot_args) != 1:
        raise SystemExit("Unexpected community boot image arguments")
    if "TARGET_KERNEL_CLANG_COMPILE := false" not in board:
        board = board.replace(
            "TARGET_KERNEL_ARCH := arm64\n",
            "TARGET_KERNEL_ARCH := arm64\nTARGET_KERNEL_CLANG_COMPILE := false\n",
        )
    if "TARGET_KERNEL_DTB :=" not in board:
        board = board.replace(
            "TARGET_KERNEL_CLANG_COMPILE := false\n",
            "TARGET_KERNEL_CLANG_COMPILE := false\n"
            "TARGET_KERNEL_DTB := exynos/exynos7885.dtb \\\n"
            "    exynos/dtbo/exynos7904-gta3xl_eur_open_03.dtbo \\\n"
            "    exynos/dtbo/exynos7904-gta3xl_eur_open_04.dtbo\n",
        )
    board = board.replace("BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --algorithm NONE\n", "")
    bringup = "include $(DEVICE_PATH)/BoardConfigBringup.mk\n"
    if bringup not in board:
        board += "\n" + bringup
    if board != original_board:
        board_path.write_text(board)

    shutil.copytree(OVERLAY, device, dirs_exist_ok=True, copy_function=copy_if_changed)
    apps_dir = args.android_root / "packages" / "apps"
    # The service requires proprietary libraries available only for ARM64 userspace.
    face_unlock = apps_dir / "FaceUnlockService" / "app" / "src" / "main" / "Android.bp"
    face_config = face_unlock.read_text()
    service = '    name: "FaceUnlockService",\n'
    disabled_service = service + "    enabled: false,\n"
    if disabled_service not in face_config:
        face_unlock.write_text(face_config.replace(service, disabled_service))

    # Keep ThemePicker available on the build that omits the Pixel app bundle.
    theme_picker = apps_dir / "ThemePicker" / "Android.bp"
    theme_config = theme_picker.read_text()
    if '        "PixelThemesStub",\n' in theme_config:
        theme_picker.write_text(theme_config.replace('        "PixelThemesStub",\n', ""))

    version_path = args.android_root / "vendor" / "evolution" / "config" / "version.mk"
    if version_path.is_file():
        version = version_path.read_text()
        old_date = (
            "EVO_BUILD_DATE_UTC := $(shell date -d '$(EVO_DATE_YEAR)-$(EVO_DATE_MONTH)-"
            "$(EVO_DATE_DAY) $(EVO_DATE_HOUR):$(EVO_DATE_MINUTE) UTC' +%s)"
        )
        new_date = "EVO_BUILD_DATE_UTC := $(shell date -u +%s)"
        if old_date in version:
            version_path.write_text(version.replace(old_date, new_date))

    print(f"Installed evolution_gta3xl-userdebug in {device}")


if __name__ == "__main__":
    main()
