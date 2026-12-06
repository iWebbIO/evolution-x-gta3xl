#!/usr/bin/env python3
"""Build the SM-T515 TWRP ZIP from local, device-verified ROM inputs."""

import argparse
import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

SYSTEM_SIZE = 3_196_059_648
UPDATER = "META-INF/com/google/android/"
SYSTEM_FLAG = b"persist.sys.fflag.override.settings_support_large_screen=false"
BOARD_IMAGES = {
    "boot": "4c17a066b0dc67c5a85659a8e69c6f60d8099bff91830bc6e415ecb464281449",
    "dtb": "062ee00b89f2ea645b6e7dd9b2eb704222eae76872dc141be745eb1c3e41c234",
    "dtbo": "4a5291defb9452f5d5062b88b5ca4204ff5b0d1f76b481e08ef8812e466348dd",
    "vbmeta": "68d9c56937be54aff83d0e95eab964c291c2097e022934892540286710d22dfe",
}


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return digest(stream)


def debugfs(image, *arguments, cwd=None):
    result = subprocess.run(
        ["debugfs", *arguments, str(image)], cwd=cwd, check=True, capture_output=True
    )
    if re.search(rb"^(?!debugfs ).\S*", result.stderr, re.M):
        raise RuntimeError(result.stderr.decode(errors="replace"))
    return result.stdout


def stage_gapps(archive_path, staging, files):
    with ZipFile(archive_path) as archive:
        for info in archive.infolist():
            parts = PurePosixPath(info.filename).parts
            if parts[:2] != ("payload", "system_ext") or info.is_dir():
                continue
            if any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part) or part == ".." for part in parts):
                raise ValueError(f"Unexpected path in GApps ZIP: {info.filename}")
            destination = "/system/" + "/".join(parts[1:])
            with archive.open(info) as reader, tempfile.NamedTemporaryFile(
                dir=staging, delete=False
            ) as writer:
                shutil.copyfileobj(reader, writer)
            files[destination] = Path(writer.name)


def install_system_files(image, staging, args):
    files = {}
    stage_gapps(args.google_core, staging, files)
    stage_gapps(args.google_suite, staging, files)
    files["/system/system_ext/overlay/PixelRecentsStatic.apk"] = args.pixel_recents.resolve()

    prop = "/system/build.prop"
    original = debugfs(image, "-R", f"cat {prop}")
    if not original.startswith(b"#"):
        raise ValueError("Invalid system build.prop")
    if SYSTEM_FLAG not in original.splitlines():
        if b"persist.sys.fflag.override.settings_support_large_screen=" in original:
            raise ValueError("The base image already overrides the Settings layout")
        updated = staging / "build.prop"
        updated.write_bytes(original.rstrip(b"\n") + b"\n" + SYSTEM_FLAG + b"\n")
        files[prop] = updated

    existing_dirs = {
        "/system/system_ext/app",
        "/system/system_ext/etc",
        "/system/system_ext/priv-app",
    }
    commands = []
    new_dirs = set()
    for dest, source in sorted(files.items()):
        parents = list(PurePosixPath(dest).parents)
        for parent in reversed(parents):
            directory = str(parent)
            if directory in existing_dirs or not directory.startswith("/system/system_ext/"):
                continue
            listing = ""
            if str(parent.parent) not in new_dirs:
                listing = debugfs(image, "-R", f"ls {parent.parent}").decode()
            if f" {parent.name} " not in listing and not re.search(
                rf"\(\d+\) {re.escape(parent.name)}(?:\s|$)", listing
            ):
                commands.extend((
                    f"mkdir {directory}",
                    f"set_inode_field {directory} mode 040755",
                    f"ea_set {directory} security.selinux u:object_r:system_file:s0\\000",
                ))
                new_dirs.add(directory)
            existing_dirs.add(directory)
        if dest == prop:
            commands.append(f"rm {dest}")
        commands.extend((
            f'write "{source}" {dest}',
            f"set_inode_field {dest} mode {'0100600' if dest == prop else '0100644'}",
            f"ea_set {dest} security.selinux u:object_r:system_file:s0\\000",
        ))
    batch = staging / "debugfs.commands"
    batch.write_text("\n".join(commands) + "\n")
    debugfs(image, "-w", "-f", str(batch))

    readback = staging / "readback"
    for dest, source in sorted(files.items()):
        debugfs(image, "-R", f'dump {dest} "{readback}"')
        if file_digest(source) != file_digest(readback):
            raise ValueError(f"System file failed readback: {dest}")
        attrs = debugfs(image, "-R", f"ea_list {dest}")
        if b'security.selinux (26) = "u:object_r:system_file:s0\\000"' not in attrs:
            raise ValueError(f"Incorrect SELinux label on {dest}")
    subprocess.run(["e2fsck", "-fn", str(image)], check=True)


def copy_entry(source, output, name):
    info = source.getinfo(name)
    with source.open(info) as reader, output.open(info, "w") as writer:
        shutil.copyfileobj(reader, writer, 1024 * 1024)


def write_release(ota, image, board, output):
    with ZipFile(ota) as source, ZipFile(output, "w", ZIP_DEFLATED, compresslevel=5) as target:
        script = source.read(UPDATER + "updater-script").decode()
        start = script.index('ui_print("Target:')
        script = (
            'assert(getprop("ro.boot.bootloader") == "T515XXU8CVL1" ||\n'
            '  abort("Requires Samsung SM-T515 bootloader T515XXU8CVL1."));\n'
            'assert(getprop("ro.twrp.version") == "3.5.2_9-0" ||\n'
            '  abort("Requires TWRP 3.5.2_9-0 for the SM-T515."));\n'
            + script[start:]
        )
        script, changed = re.subn(
            r'block_image_update\("/dev/block/platform/13500000.dwmmc0/by-name/system".*?\) \|\|',
            'package_extract_file("system.img", "/dev/block/by-name/system") ||',
            script,
        )
        if changed != 1:
            raise ValueError("Unexpected base OTA system updater")
        for name in BOARD_IMAGES:
            script, changed = re.subn(
                rf'(package_extract_file\("{name}\.img", "[^"]+/by-name/{name}"\));',
                rf'\1 || abort("Failed to write {name}.");',
                script,
            )
            if changed != 1:
                raise ValueError(f"Missing updater write for {name}")
        for name in ("product", "vendor"):
            for suffix in ("new.dat.br", "patch.dat", "transfer.list"):
                copy_entry(source, target, f"{name}.{suffix}")
        copy_entry(source, target, UPDATER + "update-binary")
        target.writestr(UPDATER + "updater-script", script)
        metadata = source.read("META-INF/com/android/metadata")
        target.writestr(
            "META-INF/com/android/metadata",
            b"\n".join(row for row in metadata.split(b"\n") if not row.startswith(b"ota-property-files=")),
            compress_type=ZIP_STORED,
        )
        target.write(image, "system.img")
        for name in BOARD_IMAGES:
            target.write(board / f"{name}.img", f"{name}.img")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ota", type=Path, required=True)
    parser.add_argument("--system", type=Path, required=True, help="Disposable expanded system image, modified in place")
    parser.add_argument("--board", type=Path, required=True, help="Directory with boot, DTB, DTBO and vbmeta images")
    parser.add_argument("--google-core", type=Path, required=True)
    parser.add_argument("--google-suite", type=Path, required=True)
    parser.add_argument("--pixel-recents", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    image = args.system.resolve(strict=True)
    if image.stat().st_size != SYSTEM_SIZE:
        raise ValueError("Supply a full, unsparsed SM-T515 system filesystem")
    for name, expected in BOARD_IMAGES.items():
        if file_digest(args.board / f"{name}.img") != expected:
            raise ValueError(f"Unexpected {name} payload")
    if args.output.exists():
        raise FileExistsError(args.output)
    partial = args.output.with_suffix(".partial")
    with tempfile.TemporaryDirectory(prefix="gta3xl-files-") as staging:
        install_system_files(image, Path(staging), args)
    write_release(args.base_ota, image, args.board, partial)
    if partial.stat().st_size >= 2**31:
        raise ValueError("Release reached the GitHub asset or 32-bit recovery size limit")
    with ZipFile(partial) as archive, ZipFile(args.base_ota) as base, archive.open("system.img") as member:
        if digest(member) != file_digest(image):
            raise ValueError("Packaged system payload differs from the assembled filesystem")
        for name, expected in BOARD_IMAGES.items():
            if hashlib.sha256(archive.read(f"{name}.img")).hexdigest() != expected:
                raise ValueError(f"Packaged {name} payload differs from the verified image")
        for name in ("product", "vendor"):
            for suffix in ("new.dat.br", "patch.dat", "transfer.list"):
                entry = f"{name}.{suffix}"
                with archive.open(entry) as payload, base.open(entry) as original:
                    if digest(payload) != digest(original):
                        raise ValueError(f"Packaged {entry} differs from the verified base OTA")
    partial.rename(args.output)
    print(f"{file_digest(args.output)}  {args.output.name}", flush=True)


if __name__ == "__main__":
    main()
