# Galaxy Tab A SM-T515 stock driver analysis

The reference is the Galaxy Tab A 10.1 (2019) LTE, device `gta3xl`, Exynos 7904. The analyzed archive is `SM-T515_MID_T515XXU8CVL1_T515OJM8CVC1.zip`, with Android 11 build and baseband `T515XXU8CVL1`, bootloader binary 8, and OJM multi-CSC `T515OJM8CVC1` with `MID` as its default sales code.

SHA-256 `30d0c7409ca0d3b0912af4592c7aa0e2f898b6187385a1d99b27b843846f0f1b`.

This is the static hardware baseline for a source-built Evolution X target. The analysis identifies kernel driver candidates and proprietary Android components. Boot, HAL registration and peripheral behavior have yet to be verified on a tablet.

## Kernel and board

- The stock `boot` and `recovery` images both use Android boot header v1 and 2,048-byte pages. They contain an identical ARM64 Linux `4.4.177-22626479` kernel. Stock boot has a zero-byte ramdisk. Recovery contains an 11,243,119-byte ramdisk and a 178,140-byte DT overlay table.
- The AP archive supplies separate `dt.img` and `dtbo.img` images. The base table has one DTB. Both stock overlays applied successfully to that base offline. The overlay entries also match the entries embedded in recovery byte for byte. The merged model strings are `GTA3XL EUR OPEN 02` and `GTA3XL EUR OPEN 03`. The two entries have different SX9330/SX9360 sensor nodes, and only the first has two SMA1301 amplifier nodes. Carry both stock variants into the board comparison and confirm the tablet's active variant at runtime.
- The embedded kernel configuration has 1,551 enabled `=y` symbols. Of those, 740 match Kconfig definitions under `drivers/` or `sound/` in the community kernel. Both stock `=m` symbols, `CONFIG_MALI_KUTF` and `CONFIG_GATOR`, also match. The stock system ships `kutf.ko`. The configured Gator module has no confirmed packaged file in the examined partitions. The community defconfig explicitly selects both options as built in.
- The device-tree inventory contains 146 distinct compatible strings, of which 128 have an exact quoted-string match in the pinned community kernel's driver or architecture C sources. A match is a source lead. Multiple implementations, aliases, conditionally built drivers and physical board variants require checking the selected configuration and live binding.
- The stock PIT has 38 entries and separate `SYSTEM`, `VENDOR`, `PRODUCT`, `RADIO`, `DTB` and `DTBO` partitions. It gives 3,196,059,648 bytes for system, 343,932,928 for vendor and 327,155,712 for product using 512-byte blocks. Use these as storage limits when evaluating generated images.
- The stock recovery ramdisk's `system/etc/recovery.fstab` maps system, vendor and product as ext4, and lists separate by-name entries for the modem and both device-tree partitions. Compare that layout with the PIT and Android's vendor fstab when implementing recovery and mounting userdata.

| Subsystem | Stock evidence | First device acceptance check |
| --- | --- | --- |
| Panel, touch and GPU | HX8279D LTE panel, Exynos DSI/DECON, STM FTS1BA90A touch and Mali Midgard r26p0 selected in the kernel | Native 1920 × 1200 mode, brightness, multitouch, rotation, suspend/resume and accelerated composition |
| Camera and codecs | FIMC-IS2, 4HA and 5E9 sensor nodes, DW9808 actuator, rear EEPROM and Exynos MFC/SMFC | Both cameras, rear autofocus, still and video recording, preview rotation and hardware decode |
| Audio | Exynos 7885 COD3035X machine/codec support, TFA9896, and variant-dependent SMA1301 nodes | Speaker channels, microphone, wired headset, Bluetooth audio and call audio where supported on stock |
| Wi-Fi, Bluetooth and GNSS | Samsung SCSC WLAN and BT, combined Wi-Fi/BT node, GNSS shared memory driver and GNSS data nodes | 2.4 and 5 GHz association, reconnect, hotspot, Bluetooth pairing/audio and cold GNSS fix |
| Cellular and regional support | Samsung SIPC modem interface, distinct `RADIO` image and MID product profile | SIM detection, LTE registration/data, APN selection, SMS and stock-supported voice/IMS features on a MID SIM |
| Sensors, charging and USB | LIS2DS accelerometer configuration, variant-dependent SX9330/SX9360, Samsung battery stack, S2MU005 charging and S2MM005 USB-PD controller | Rotation, sensor events, battery reporting, charging, USB device/host roles and cable reconnect |
| Storage and power | Exynos DesignWare MMC, ext4 and F2FS encryption support, stock PIT geometry | Internal storage, microSD, compatible userdata setup, reboot and repeated deep sleep/wake |

## Android vendor and regional firmware

Stock uses a 64-bit kernel with 32-bit ARM vendor userspace. The vendor VINTF manifest targets FCM level 3, the stock vendor declares VNDK 30 and the device's first API level is 28. Graphics mapper 2.0 is a passthrough HAL, which requires a client with the same process ABI as the library. All 4,129 direct ELF dependencies had a same-ABI library candidate in the stock vendor, system, flattened APEX or product images. Confirm linker namespace visibility, symbols and HAL registration on the selected framework branch. [AOSP VINTF match rules](https://source.android.com/docs/core/architecture/vintf/match-rules)

The `CSC` and `HOME_CSC` archives contain the same compressed `product.img.lz4` by SHA-256. Its ext4 image declares `T515OJM8CVC1` and contains 18 sales codes. The MID profile identifies Iraq and contains carrier mapping, network feature flags, IMS updates and an SLSI modem audio payload. The stock `customer.xml` and IMS settings are reference inputs for the port. Registration, provisioning and audio routing still need to be compared on live MID service.

The CP archive supplies `modem.bin.lz4` for `RADIO` and a separate `modem_debug.bin.lz4` for `CP_DEBUG`. The stock modem is the reference firmware for radio compatibility. The port's Linux and Android radio interfaces are separate work from the modem binary itself.

## Source starting point

The community LineageOS 20 device tree pins the same stock fingerprint and uses an ARM userspace with an ARM64 kernel. Its kernel tree contains the GTA3XL defconfig, board overlays, and relevant driver sources. The pinned references are starting points for the Evolution X product, kernel and board configuration. [Device tree at e15689a](https://github.com/samsung-exynos7904-devs/android_device_samsung_gta3xl/tree/e15689a5436f6d742f5808904e1e5029d0115b21) · [Kernel at 03c5c9a](https://github.com/samsung-exynos7904-devs/android_kernel_samsung_gta3xl/tree/03c5c9aa790ef39b88b25f37182404b64dc64246)

The checked device tree's extractor references a missing `proprietary-files.txt` and has sample-library fixups. Its makefiles reference vendor output and external Samsung SELinux policy, and the same organization's common and proprietary vendor repositories have no commits. Reconstruct the blob list from the verified stock package, resolve source dependencies and board DT packaging, then qualify an Evolution X branch against 32-bit vendor ABI, legacy kernel, VINTF and policy requirements. No Evolution X branch has been selected or built for this device. [Common repository](https://github.com/samsung-exynos7904-devs/android_device_samsung_gta3xl-common) · [Vendor repository](https://github.com/samsung-exynos7904-devs/proprietary_vendor_samsung) · [Evolution X manifest](https://github.com/Evolution-X/manifest)

The stock main vendor manifest and the pinned device manifest share 43 HIDL instance declarations after normalizing the two XML representations. Stock also declares `android.hardware.radio@1.4::IRadio/slot1` and `android.hardware.radio@1.2::ISap/slot1`. The two versionless radio override stanzas in the pinned community manifest declare that HAL disabled. Verify the assembled radio manifest and its serving process before using that tree as the LTE baseline. [Community device manifest](https://github.com/samsung-exynos7904-devs/android_device_samsung_gta3xl/blob/e15689a5436f6d742f5808904e1e5029d0115b21/hidl/manifest.xml#L133) · [AOSP manifest override rules](https://source.android.com/docs/core/architecture/vintf/objects)

## Evidence files

- [Firmware and CSC inventory](firmware-and-csc.json) records archive members, image hashes and the MID profile.
- [Stock partition map](partitions.tsv) records the decoded PIT entries.
- [Boot and device-tree metadata](kernel/boot-and-dt.json) records header fields, kernel hashes and overlay IDs.
- [Stock kernel configuration](kernel/stock-kernel.config) is the decompressed configuration embedded in the stock kernel.
- [Kernel driver symbols](kernel/stock-driver-symbols.tsv) maps enabled stock selections to Kconfig definitions and explicit community defconfig selections.
- [Device-tree compatibles](kernel/device-tree-compatibles.tsv) records the base tree, the two overlay trees, the two merged trees and candidate source matches.
- [Vendor analysis](vendor/README.md) records the hardware-specific extraction inputs, HALs, firmware, symbol imports, init services and dependency candidates. It includes a scanner that can reproduce the vendor evidence from the local stock images.

The kernel evidence came from the AP TAR using LZ4, AOSP `unpack_bootimg`, the embedded configuration between `IKCFG_ST` and `IKCFG_ED`, and `fdtoverlay` for both stock DT table entries. The regional evidence came from unwrapping `product.img.lz4`, converting the Android sparse image with `simg2img` and reading the ext4 image with `debugfs`. The PIT was decoded from the package with `samloader print-pit`.
