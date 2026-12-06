#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: bash build-kernel.sh BUILD_ROOT" >&2
    exit 2
fi

build_root=$(realpath "$1")
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
toolchains="$build_root/toolchains"
source_dir="$build_root/kernel/source"
out_dir="$build_root/kernel/out-gcc"
clang="$toolchains/clang-r416183b/bin/clang"
cross64="$toolchains/gcc64/bin/aarch64-linux-android-"
cross32="$toolchains/gcc32/bin/arm-linux-androideabi-"
jobs=${JOBS:-$(nproc)}

test -x "$clang"
test -x "${cross64}ld"
test -x "${cross32}ld"
test -x "${cross64}gcc-4.9.x"
mkdir -p "$out_dir"

wifi_patch="$script_dir/../patches/kernel_samsung_gta3xl-scsc-mxconf-layout.patch"
if ! git -C "$source_dir" apply --reverse --check "$wifi_patch" 2>/dev/null; then
    git -C "$source_dir" apply "$wifi_patch"
fi

make_args=(
    -C "$source_dir" O="$out_dir"
    ARCH=arm64 CC="${cross64}gcc-4.9.x" HOSTCC="$clang"
    CROSS_COMPILE="$cross64" CROSS_COMPILE_ARM32="$cross32"
    HOSTCFLAGS=-fcommon
)
make "${make_args[@]}" exynos7885-gta3xl_defconfig
make "${make_args[@]}" -j"$jobs" Image
make "${make_args[@]}" -j"$jobs" \
    exynos/exynos7885.dtb \
    exynos/dtbo/exynos7904-gta3xl_eur_open_03.dtbo \
    exynos/dtbo/exynos7904-gta3xl_eur_open_04.dtbo
file "$out_dir/arch/arm64/boot/Image" "$out_dir/vmlinux"
