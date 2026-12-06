# Evolution X bring-up for the Galaxy Tab A SM-T515

The target is `evolution_gta3xl-userdebug`, using archived Evolution X Android 13. It pairs an AArch64 Exynos 7904 kernel with ARMv7 Android userspace so the stock 32-bit in-process graphics mapper can load. The hardware reference is Samsung Android 11 build `T515XXU8CVL1`, OJM multi-CSC `T515OJM8CVC1`, with `MID` as the reference sales code. [Stock analysis](../driver-analysis/README.md)

The [current release](../README.md) packages the latest Android filesystem, Samsung vendor and product partition data, and the tested Wi-Fi-capable boot image with the matching DTB, DTBO and vbmeta. This supersedes the initial boot-looping test packages in the local output directory.

## Build state

- The release kernel uses Samsung Exynos 7904 community source at `03c5c9aa790ef39b88b25f37182404b64dc64246`, Android GCC 4.9, and the [release kernel configuration](device/samsung/gta3xl/kernel/release.config). The [SCSC patch](patches/kernel_samsung_gta3xl-scsc-mxconf-layout.patch) restores the 176-byte configuration expected by Wi-Fi firmware. The build includes the permissive bring-up code with the automatic recovery timer disabled. [GTA3XL kernel source](https://github.com/samsung-exynos7904-devs/android_kernel_samsung_gta3xl/tree/03c5c9aa790ef39b88b25f37182404b64dc64246)
- The release uses the stock SM-T515 DTB and DTBO tables from `T515XXU8CVL1`. The release board payloads are validated against the shipped vbmeta.
- The active source checkout is at `/mnt/gta3xl-build/android` in the `GTA3XL-Build` WSL distribution. Its native ext4 virtual disk is at `D:\tab-a-evolution-x\wsl\ext4.vhdx`. The Android build uses archived Evolution X 7.9.10 (Android 13). The release assembly adds Google apps from the tested recovery payloads. [Archived manifest](https://github.com/Albinoman887/manifest-evo/tree/0f973b3593406ec7689e721b3947035d2119eb62) · [Archived Evolution X vendor configuration](https://github.com/Evolution-X-AOSP/vendor_evolution/tree/1bee515b60e5e0b5d0d7da20e94b6bda57eea046)
- The local `D:\tab-a-evolution-x\stock-vendor-and-ojm-reference.tar.gz` contains 977 verified vendor files and symlinks, plus 18 CSC profiles under `product/omc`. The product image includes those profiles. The release reuses the checked full product and vendor payloads from the base recovery ZIP.
- The product enables Android's low-RAM profile for the 2 GB configuration. The legacy kernel exposes memory cgroups and zRAM. It lacks PSI, so the build configures lmkd accordingly and retains Samsung's initial zRAM settings. [Android low memory killer](https://source.android.com/docs/core/perf/lmkd)
- Face Unlock is disabled because its proprietary libraries require ARM64 userspace. ThemePicker is included without Google's PixelThemesStub dependency.
- The device overlay restores radio 1.4 and SAP 1.2 for `slot1` and corrects the kernel, tags and recovery-ramdisk load addresses against the original boot headers. The generated boot and recovery images passed the SM-T515 header checks.

## Local build scripts

Run the Android build in `GTA3XL-Build` as `gta3xl`. The loop-backed scratch disk was retired after the source cache and build inputs were verified on the native WSL disk. The kernel configuration, toolchain revisions and compiled payloads are under `D:\tab-a-evolution-x\board`. The pinned kernel source archive and original stock image extracts are in `D:\tab-a-kernel-analysis` and `D:\tab-a-vendor-analysis-T515XXU8CVL1`.

The active checkout writes `native-source-sync.log` and `rom-build.log` under `D:\tab-a-evolution-x`. The source object store was migrated before resuming the sync so the existing downloads could be reused.

- [Prepare the Repo manifest](scripts/prepare-manifest.py) after initializing the archived manifest. It selects the public archive remotes, pins the Evolution X product and framework sources, and adds the source policy dependency for Exynos.
- [Prepare the SM-T515 device tree](scripts/prepare-device.py) in the source checkout. It overlays the Evolution X product onto the pinned `gta3xl` tree.
- [Compile the ARM64 kernel and DT payloads](scripts/build-kernel.sh) in the build root. The root must contain `kernel/source` and the installed Clang and Android GCC 4.9 toolchains under `toolchains`.
- [Stage the stock reference](scripts/stage-stock-vendor.py) from mounted stock images and the verified inventory.
- [Install the stock vendor and OJM files](scripts/prepare-stock-inputs.py) and [stage the compiled board inputs](scripts/prepare-board-inputs.py) in the Android checkout. The development base DTB removes the inherited permissive SELinux boot argument. Both LTE overlays remain byte-identical to stock.
- [Build the ROM](scripts/build-rom.sh) after source sync. The script checks the compiled images against the PIT and verifies the AVB chain. After checking the ZIP integrity and the GTA3XL recovery metadata, it exports the test ZIP and its SHA-256 checksum to `D:\tab-a-evolution-x\install`.

For the release build, apply the [Android compatibility patches](patches/) to their corresponding Android projects and use the [GTA3XL local manifest](gta3xl.xml) or the [fully pinned checkout manifest](resolved-manifest.xml). Run `bash scripts/build-kernel.sh BUILD_ROOT --release` against the pinned kernel tree to use the release configuration and timer-disabled bring-up code. The [release assembly script](scripts/assemble-release.py) combines a disposable expanded copy of the latest system image, the base recovery ZIP, the tested board images, both Google recovery archives and the Pixel recents overlay. Run it in Linux or WSL with Python 3.11+ and e2fsprogs. Expand the Android sparse system image with `simg2img` first. The script writes the Google apps and Settings layout flag into the ext4 image, verifies the files and their SELinux labels, then packages the result for TWRP.

The [implementation plan](../docs/superpowers/plans/2026-12-05-evolution-x-gta3xl.md) records the initial bring-up.
