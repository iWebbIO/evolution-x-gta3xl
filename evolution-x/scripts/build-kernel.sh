#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 && ( $# != 2 || $2 != --release ) ]]; then
    echo "Usage: bash build-kernel.sh BUILD_ROOT [--release]" >&2
    exit 2
fi

build_root=$(realpath "$1")
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
toolchains="$build_root/toolchains"
source_dir="$build_root/kernel/source"
out_dir="$build_root/kernel/out-gcc"
if [[ ${2:-} == --release ]]; then
    out_dir="$build_root/kernel/out-release"
fi
clang="$toolchains/clang-r416183b/bin/clang"
cross64="$toolchains/gcc64/bin/aarch64-linux-android-"
cross32="$toolchains/gcc32/bin/arm-linux-androideabi-"
jobs=${JOBS:-$(nproc)}

test -x "$clang"
test -x "${cross64}ld"
test -x "${cross32}ld"
test -x "${cross64}gcc-4.9.x"
mkdir -p "$out_dir"

patches=("$script_dir/../patches/kernel_samsung_gta3xl-scsc-mxconf-layout.patch")
if [[ ${2:-} == --release ]]; then
    diagnostics="$script_dir/../diagnostics"
    patches+=("$diagnostics/sec_reboot-force-recovery.patch" "$diagnostics/selinuxfs-force-permissive.patch")
    cp "$diagnostics/evo_diag.c" "$source_dir/init/evo_diag.c"
    if ! grep -Fxq 'obj-y += evo_diag.o' "$source_dir/init/Makefile"; then
        printf '%s\n' 'obj-y += evo_diag.o' >> "$source_dir/init/Makefile"
    fi
elif grep -Fxq 'obj-y += evo_diag.o' "$source_dir/init/Makefile"; then
    echo "The kernel tree includes release bring-up code. Use --release or a clean source tree." >&2
    exit 2
fi
for patch in "${patches[@]}"; do
    if ! git -C "$source_dir" apply --reverse --check "$patch" 2>/dev/null; then
        git -C "$source_dir" apply "$patch"
    fi
done

make_args=(
    -C "$source_dir" O="$out_dir"
    ARCH=arm64 CC="${cross64}gcc-4.9.x" HOSTCC="$clang"
    CROSS_COMPILE="$cross64" CROSS_COMPILE_ARM32="$cross32"
    HOSTCFLAGS=-fcommon
)
if [[ ${2:-} == --release ]]; then
    cp "$script_dir/../device/samsung/gta3xl/kernel/release.config" "$out_dir/.config"
    make "${make_args[@]}" olddefconfig
else
    make "${make_args[@]}" exynos7885-gta3xl_defconfig
fi
make "${make_args[@]}" -j"$jobs" Image
make "${make_args[@]}" -j"$jobs" \
    exynos/exynos7885.dtb \
    exynos/dtbo/exynos7904-gta3xl_eur_open_03.dtbo \
    exynos/dtbo/exynos7904-gta3xl_eur_open_04.dtbo
file "$out_dir/arch/arm64/boot/Image" "$out_dir/vmlinux"
