# Evolution X for Samsung Galaxy Tab A 10.1 LTE

Unofficial Evolution X 7.9.10 (Android 13) for the **SM-T515 (gta3xl)**. The ROM uses an ARM64 Exynos 7904 kernel and 32-bit ARM Android userspace to support Samsung’s graphics stack.

[Download the full TWRP ZIP and SHA-256 checksum](https://github.com/iWebbIO/evolution-x-gta3xl/releases/tag/v7.9.10-gta3xl.1)

The ZIP includes the ROM, the Wi-Fi firmware compatibility fix, Google Play and the Google app suite, and the compatible Pixel Launcher. Wi-Fi reconnect, Pixel Launcher home and the app drawer, and voice calling with Google Phone’s in-call controls worked on the development tablet. Cellular data remains untested. Settings can crash when opening **App info**.

This development build uses Android test keys, permissive SELinux, and verified boot descriptors for boot and the device trees only.

## Install with TWRP

1. Check that the tablet is an **SM-T515** with an unlocked bootloader, Samsung firmware **T515XXU8CVL1**, and the **TWRP 3.5.2_9-0** recovery used for this port. Keep a copy of stock firmware and back up your data.
2. Check the downloaded ZIP against the release checksum. Copy the ZIP to a microSD card that TWRP can read. For a first install from stock, use **Wipe → Format Data** in TWRP. Formatting erases apps, settings and files in internal storage.
3. Use **Install** in TWRP to flash the full ZIP. This is an unsigned development installer. It writes system, product, vendor, boot, DTB, DTBO and vbmeta and keeps the installed recovery.
4. Reboot to System. On a clean setup, select **Pixel Launcher**, **Phone by Google** and **Google Messages** under **Settings → Apps → Default apps** as needed.

The assembled ZIP was checked offline. The full ZIP still needs a clean-install test on hardware. The listed device results came from installing and verifying its components on the development tablet.

## Source and build

- [Device bring-up and build instructions](evolution-x/README.md)
- [Kernel and Android compatibility patches](evolution-x/patches/)
- [Stock partition and driver analysis](driver-analysis/README.md)
