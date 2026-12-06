#!/usr/bin/env python3
"""Stage the compiled GTA3XL kernel and device trees for the Android build."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("android_root", type=Path)
    parser.add_argument("kernel_output", type=Path)
    args = parser.parse_args()
    dts = args.kernel_output / "arch" / "arm64" / "boot" / "dts" / "exynos"
    device = args.android_root / "device" / "samsung" / "gta3xl"
    prebuilts = device / "prebuilt"
    tree = prebuilts / "exynos"
    overlay = tree / "dtbo"
    overlay.mkdir(parents=True, exist_ok=True)
    base = tree / "exynos7885.dtb"
    shutil.copyfile(dts / base.name, base)
    for rev in ("03", "04"):
        name = f"exynos7904-gta3xl_eur_open_{rev}.dtbo"
        shutil.copyfile(dts / "dtbo" / name, overlay / name)

    image = args.kernel_output / "arch" / "arm64" / "boot" / "Image"
    with image.open("rb") as stream:
        stream.seek(56)
        if stream.read(4) != b"ARM\x64":
            raise SystemExit("Expected a raw ARM64 Linux Image")
    shutil.copyfile(image, prebuilts / "Image")

    read_bootargs = ["fdtget", str(base), "/chosen", "bootargs"]
    bootargs = subprocess.check_output(read_bootargs, text=True).split()
    bootargs = [arg for arg in bootargs if not arg.startswith("androidboot.selinux=")]
    subprocess.run(
        ["fdtput", "-t", "s", str(base), "/chosen", "bootargs", " ".join(bootargs)], check=True
    )
    pack = args.android_root / "system" / "libufdt" / "utils" / "src" / "mkdtboimg.py"
    for output, config in (("dt.img", "exynos7885.cfg"), ("dtbo.img", "gta3xl.cfg")):
        subprocess.run(
            [sys.executable, pack, "cfg_create", prebuilts / output,
             device / "kernel" / config, "-d", prebuilts],
            check=True,
        )

    print(f"Installed the compiled kernel and DT payloads in {prebuilts}")


if __name__ == "__main__":
    main()
