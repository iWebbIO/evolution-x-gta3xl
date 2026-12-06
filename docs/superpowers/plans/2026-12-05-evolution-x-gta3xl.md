# Evolution X for SM-T515 Implementation Plan

> **For agentic workers:** Use the executing-plans skill to implement and verify each task. Steps use checkbox syntax for tracking.

**Goal** Build a native Evolution X target for the Galaxy Tab A 10.1 (2019) LTE.

**Architecture** Start with Evolution X Android 13, an ARMv7 Android userspace, and the GTA3XL ARM64 kernel. Use the Samsung Android 11 HALs, LTE firmware and regional configuration as inputs and preserve the original partition map.

**Tech stack** Evolution X, Android Repo, AOSP Make and Soong, Linux Kbuild, VINTF, SELinux, and WSL 2.

**Spec** [Stock firmware and hardware evidence](../../../driver-analysis/README.md)

## Global constraints

- Target SM-T515 LTE, codename `gta3xl`, from Samsung build `T515XXU8CVL1` and OJM multi-CSC `T515OJM8CVC1` with `MID` as the reference code.
- Use a dedicated product and keep the stock PIT partition limits.
- Validate both stock board revisions before qualifying a hardware release.
- Use the 2 GB RAM variant as the first performance target. Compare idle and foreground-app memory pressure with stock before changing memory management. [Samsung SM-T515 specifications](https://www.samsung.com/ie/business/tablets/galaxy-tab-a/galaxy-taba-t515-4g-sm-t515nzkdbtu/)

## Review focus

- An archived manifest must resolve Evolution X framework, vendor configuration and Evolver revisions.
- Both LTE overlay entries must use the stock table's revision words and apply to the generated base DTB.
- In-process HALs, including graphics mapper, must match the ARMv7 ABI and linker namespace used by the target.
- The assembled VINTF and SELinux configuration must allow the LTE radio service to register.
- A build that exceeds any stock partition limit must fail before packaging.

## 1. Prepare sources and compile the board kernel

- [ ] Resolve the Android 13 Evolution X manifest and probe archive repositories for their required refs. Pin the resolved sources.
- [x] Build `exynos7885-gta3xl_defconfig` with Kbuild and verify the resulting kernel is AArch64. Check ARM compatibility and binder configuration against the stock evidence.
- [x] Build the Exynos7885 base DTB and the GTA3XL EUR LTE revision 3 and 4+ overlays. Verify the table metadata and apply both overlays offline.

## 2. Assemble the device product

- [x] Define `evolution_gta3xl-userdebug` with the SM-T515 product identity, ARMv7 ABI, ARM64 kernel and stock partition geometry.
- [ ] Stage OJM/MID stock artifacts locally. Select HALs, firmware, configuration and compatible library dependencies from the inventory. Verify hashes against the stock extraction and resolve Android framework dependencies.
- [ ] Reconcile the vendor fstab, init, SELinux and VINTF files with the Android 13 target. Verify that the assembled VINTF manifest declares radio 1.4 and SAP 1.2 for `slot1` and that the corresponding service is packaged.

## 3. Build and qualify

- [ ] Evaluate the product configuration, build target images and run VINTF validation. Check expanded partition sizes against the PIT before producing an installable package.
- [ ] Run the hardware acceptance checks in the stock driver report on the tablet, including MID SIM registration, LTE data and provisioned IMS. Record the board revision and results.
- [ ] On a 2 GB unit, compare idle RAM and app restarts while switching between a browser, camera and video player with stock.
