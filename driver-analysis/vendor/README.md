# SM-T515 stock hardware interfaces

The Galaxy Tab A 10.1 LTE (`gta3xl`, Exynos 7904) stock build `T515XXU8CVL1` uses Android 11 ARM32 userspace with an AArch64 kernel. The analysis used the downloaded Iraq `MID` package and its OJM multi-CSC `T515OJM8CVC1`. The stock vendor manifest targets FCM level 3, the first API level is 28, and `/vendor/default.prop` specifies VNDK 30.

## Evidence from the stock archive

| Report | Coverage |
|---|---|
| [Vendor files](vendor-files.csv) | All 977 vendor entries below the filesystem root. SHA-256 for 795 regular files and targets for 182 symlinks. |
| [Vendor ELF objects](vendor-elf.json) | 409 ELF32 `EM_ARM` objects, with ELF type, SONAME, dynamic dependencies, and search-path metadata. |
| [Stock dependency candidates](elf-stock-dependencies.csv) | 4,129 `DT_NEEDED` edges. Every edge has a same-ABI provider by name in the scanned stock filesystem. |
| [Dynamic symbol imports](elf-symbol-imports.csv) | 37,026 per-object undefined dynamic symbol entries, with weak/strong binding and GNU version requirements when present. |
| [Hardware and configuration path references](elf-hardware-paths.csv) | 550 per-object literal path references. Paths with wildcards, format placeholders or OEM variants can appear even when the tablet never uses them. |
| [HAL declarations](vintf-hals.json) | 79 entries from vendor VINTF manifests/matrix and 358 from the framework XML scanned with them. Use `document` and `source` to distinguish provided interfaces from matrix requirements and repeated fragments. |
| [Init service declarations](init-services.json) | 87 vendor and 104 system service definitions with arguments and service options. Init actions and property triggers remain in the original RC files. |
| [Parser diagnostics](scan-errors.json) | Zero errors across the scanned scope. |

The dependency index records possible providers by ELF class, architecture, basename or SONAME. Multiple results can reflect different stock linker namespaces. The flat stock APEX directory `/system/apex/com.android.vndk.current` declares the package name `com.android.vndk.v30` in its manifest. `DT_NEEDED` omits property-selected or dynamically loaded libraries, including `libsec-ril.so`, which is selected by `vendor.sec.rild.libpath`. Compare symbol requirements and namespace accessibility against the chosen Evolution X build. [AOSP linker namespaces](https://source.android.com/docs/core/architecture/vndk/linker-namespace) · [AOSP VNDK](https://source.android.com/docs/core/architecture/vndk)

The only standalone kernel module found in the AP system filesystem was `/lib/modules/kutf.ko`. It is ELF64 AArch64, reports `license=GPL`, `intree=Y`, no module dependencies and vermagic `4.4.177-22626479 SMP preempt mod_unload modversions aarch64`. Its SHA-256 is `32236abe03218efd45715e59aa0f32cd0d9e31c324f6e513ee6bd791a6a0ae4b`. Neither vendor nor the OJM product filesystem contains a standalone module. The boot configuration sets `CONFIG_MALI_KUTF=m` and `CONFIG_GATOR=m`. A separate Gator module was absent in the scanned filesystems.

## Bring-up groups

Use the named files as anchors for a device-tree extraction list. Add their same-ABI dependencies, config includes and runtime-loaded libraries from the stock evidence, then verify the resulting list against the target platform. Keep separate groups for independent bring-up and hardware regression checks.

| Hardware | Stock interface and anchors | Required validation on the SM-T515 |
|---|---|---|
| Panel, graphics and GPU | HIDL graphics allocator 2.0, composer 2.1 and mapper 2.0 passthrough. The manifest declares mapper transport `32+64`. This vendor image ships the 32-bit implementation. `/vendor/lib/hw/{gralloc,hwcomposer}.exynos7904.so`, `vulkan.universal7904.so`, `/vendor/lib/egl/libGLES_mali.so` and the Exynos display/HWC libraries. The Mali library carries a `/dev/mali` literal. | Verify compositor and allocator startup, EGL acceleration, Vulkan feature reporting, rendering under load, rotation, brightness and suspend/resume. A 64-bit framework process needs a compatible mapper and graphics path. |
| Cameras | HIDL camera provider 2.6 and Samsung provider 4.0 both use `legacy/0`. Relevant files include `/vendor/bin/hw/vendor.samsung.hardware.camera.provider@4.0-service`, `/vendor/lib/hw/camera.exynos7904.so`, `libexynoscamera3.so`, camera provider/device shared libraries, `fimc_is_lib.bin`, `fimc_is_rta.bin`, `setfile_4ha.bin`, `setfile_5e9.bin` and `media_profiles_V1_0.xml`. | Stream and capture on both cameras, record video with sound, verify supported resolutions and autofocus, and check restart after suspend. |
| Media codecs | HIDL OMX 1.0 and Codec2 1.0 default stores. `/vendor/lib/omx/libOMX.Exynos.*.so`, `/vendor/lib/libExynosOMX_*.so`, `libcodec2_sec_*.so`, `/vendor/etc/media_codecs*.xml`, and `/vendor/firmware/mfc_fw.bin`. | Verify actual hardware codec selection, high-resolution playback and H.264 encode/decode. Verify protected playback separately where supported. |
| Audio and microphones | HIDL audio/effects 4.0, Samsung audio 1.0 and legacy Exynos primary HAL `/vendor/lib/hw/audio.primary.exynos7904.so`. Use the stock `audio_*configuration*.xml`, `mixer_paths*.xml`, `mixer_gains*.xml`, `libaudio-ril.so` and the audio firmware listed in `/vendor/firmware/`. OJM includes MID-specific `/omc/MID/etc/CP_OMC_AUDIO_SLSI.bin`. | Exercise speaker, headset, microphone, volume transitions, Bluetooth routes and USB audio. Test in-call audio where provisioned. |
| Wi-Fi, AP and Bluetooth | Wi-Fi HIDL 1.4, hostapd 1.2, supplicant 1.3, Bluetooth HCI 1.0 and Samsung Wi-Fi/Bluetooth interfaces. `/vendor/lib/libwifi-hal.so`, `libbt-vendor.so`, `/vendor/bin/hw/{hostapd,wpa_supplicant}`, `/vendor/etc/wifi/mx140*.bin`, `mx140*.hcf`, Wi-Fi overlays and `bt_did.conf`. Stock init refers to the `scsc_wlan` and `scsc_mx` kernel interfaces. | Test supported bands, hotspot, Wi-Fi Direct, Bluetooth LE discovery/pairing, A2DP, Wi-Fi/Bluetooth coexistence and resume. Preserve calibration and regulatory configuration. |
| LTE, SIM and IMS | HIDL radio 1.4 `IRadio/slot1`, radio SAP 1.2 `slot1`, radio config 1.1, Samsung radio 2.1, and Samsung IMS/ePDG bridge declarations. `/vendor/bin/hw/rild`, `/vendor/lib/libsec-ril.so`, `libsecril-client.so`, `libril.so`, `/vendor/etc/init/init.vendor.ril*.rc`, MTU/PDP/PLMN files, signed stock CP and matching MID product carrier inputs. RIL contains `/dev/umts_ipc0` and `/dev/umts_rfs0` literals. | Read SIM state and verify registration, mobile data after reboot and airplane-mode cycling, calls/SMS and IMS/VoLTE where the stock provisioning and carrier support them. Record LTE data and IMS as separate results. |
| GNSS | HIDL GNSS 2.1 and 1.1, Samsung GNSS 2.0, `/vendor/bin/hw/gps.sh`, `gpsd`, `/vendor/lib/hw/android.hardware.gnss@2.1-impl.so` and `/vendor/etc/gnss/gps.cfg`. `gpsd` contains a `/dev/gnss_ipc` literal. | Test cold/warm fix, satellite visibility, assisted GPS and fix after airplane mode and suspend. |
| Touch and motion | HIDL sensors 1.0, `/vendor/lib/hw/sensors.universal7904.so`, Samsung sysinput 1.1 and `/vendor/bin/hw/vendor.samsung.hardware.sysinput@1.1-service`. Vendor feature declarations include accelerometer and multitouch. The sensors HAL carries `/dev/input` and `/sys/class/sensors/` literals. | Check multitouch, edge input, wake, rotation and the actual sensor list and rates. Compare common-HAL declarations with stock hardware before advertising capabilities. |
| Charging, thermal, lights and power | HIDL health 2.0/2.1, thermal 1.0/2.0, AIDL power/lights, `/vendor/bin/hw/android.hardware.health@2.1-service-samsung`, `android.hardware.power.samsung-service`, `/vendor/lib/hw/thermal.universal7904.so`, and vendor init/ueventd rules. | Check battery readings, powered-off charging, brightness, throttling under sustained load, idle drain, wake and resume. |
| USB, storage and boot-time config | HIDL USB 1.1 `/vendor/bin/hw/android.hardware.usb@1.1-service.exynos7885`, `/vendor/etc/init/init.exynos7904.usb.rc`, `fstab.exynos7904`, `ueventd.rc` and USB feature declarations. | Check ADB, MTP, OTG, microSD and encrypted userdata across cold boots. Update fstab, init and SELinux rules for the branch and partition layout. |
| Secure hardware services | Gatekeeper 1.0, Keymaster 4.0, Trustonic TEE and registry services alongside Samsung security declarations. Use the actual VINTF, init and dependency evidence to identify platform interfaces. | Verify screen lock, encryption, key generation and supported secure services on the target build. |

The framework compatibility matrix and vendor manifest must be evaluated against the selected branch. The stock FCM level 3, legacy HIDL HALs and VNDK 30 are independent of whether the kernel boots. Use branch-specific VINTF checks and a live service list before declaring those interfaces supported. [AOSP FCM lifecycle](https://source.android.com/docs/core/architecture/vintf/fcm)

## Extraction and reproduction

| Source | SHA-256 of archived input |
|---|---|
| Firmware ZIP | `30d0c7409ca0d3b0912af4592c7aa0e2f898b6187385a1d99b27b843846f0f1b` |
| AP `vendor.img.lz4` | `2bec5c3aa4aec6344dff4a351b041a0b8de7b346aaeafb4d7204bdd009c6e4ca` |
| AP `system.img.lz4` | `9b80f893f1ba619e5f8ef57ba24d46c4f89a412481ffae1841b6302ac13c48f2` |

AP `vendor.img.lz4` supplies stock hardware blobs, HALs, defaults, firmware and per-device policies. AP `system.img.lz4` supplies the matching framework, system_ext files and stock VNDK/APEX providers to compare with the new platform. CSC `product.img.lz4` supplies the regional OMC carrier inputs. Keep the matching signed modem firmware from CP as part of the stock reference. Device-specific calibration and account material require handling on the device and were outside this archive scan.

The AP images were LZ4-decoded and expanded with `simg2img` before mounting their ext4 filesystems read-only. Point the scanner at the Android `/system` directory within the system-as-root mount. With Python 3.11+ and `pyelftools` installed, run the following against the mounted stock filesystems. The stock system's flattened APEX directories are included automatically.

```bash
python3 scan_stock_vendor.py \
  --vendor /mnt/stock-vendor \
  --system /mnt/stock-system/system \
  --product /mnt/stock-product \
  --output ./stock-vendor-evidence
```

These are static findings from the exact firmware inputs. The stock vendor userspace ABI, observable hardware interface names and extraction boundaries are established. Port-side ABI checks, VINTF and SELinux integration, and the hardware tests above are still required.
