#!/usr/bin/env bash
set -eo pipefail

if [[ $# != 2 ]]; then
    echo "Usage: bash build-rom.sh BUILD_ROOT LOG_DIR" >&2
    exit 2
fi

build_root=$(realpath "$1")
log_dir=$(realpath "$2")
script_dir=$(dirname "$(realpath "$0")")
pit="$script_dir/../../driver-analysis/partitions.tsv"
export PATH="$build_root/host-tools/root/usr/bin:$PATH"
export LC_ALL=C.UTF-8
cd "$build_root/android"

{
    python3 "$script_dir/prepare-device.py" "$PWD"
    source build/envsetup.sh
    lunch evolution_gta3xl-userdebug

    install_dir="$log_dir/install"
    mkdir -p "$install_dir"
    staging_dir=$(mktemp -d "$install_dir/.gta3xl-XXXXXX")
    trap 'rm -f -- "$staging_dir"/*.zip "$staging_dir"/*.sha256; rmdir -- "$staging_dir"' EXIT
    m -j"${JOBS:-3}" bootimage recoveryimage dtbimage systemimage productimage vendorimage vbmetaimage evolution

    mapfile -d '' -t packages < <(find "$ANDROID_PRODUCT_OUT" -maxdepth 1 -type f \
        -name 'evolution_gta3xl-ota-*-unsigned.zip' -newer "$staging_dir" -print0)
    if [[ ${#packages[@]} != 1 ]]; then
        echo 'Expected one newly built Evolution X package for gta3xl.' >&2
        exit 1
    fi

    package=${packages[0]}
    package_name=$(basename "$package")
    cp -- "$package" "$staging_dir/$package_name"
    target_dir="$ANDROID_PRODUCT_OUT/obj/PACKAGING/target_files_intermediates"
    mapfile -d '' -t target_files < <(find "$target_dir" -maxdepth 1 -type f \
        -name 'evolution_gta3xl-target_files-*.zip' -print0)
    if [[ ${#target_files[@]} != 1 ]]; then
        echo 'Expected one GTA3XL target-files archive.' >&2
        exit 1
    fi
    python3 "$script_dir/verify-output.py" "$ANDROID_PRODUCT_OUT" "$pit" external/avb/avbtool.py \
        --ota "$staging_dir/$package_name" --target-files "${target_files[0]}"
    (cd "$staging_dir" && sha256sum "$package_name" > "$package_name.sha256")
    mv -- "$staging_dir/$package_name" "$staging_dir/$package_name.sha256" "$install_dir/"
    echo "Verified test ZIP: $install_dir/$package_name"
} 2>&1 | tee "$log_dir/rom-build.log"
