#!/usr/bin/env python3
"""Adapt the archived Evolution X 13 manifest for the SM-T515 bring-up."""

import argparse
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ARCHIVE_MANIFEST = "0f973b3593406ec7689e721b3947035d2119eb62"
ARCHIVE_REMOTE = "https://github.com/Evolution-X-AOSP"
ARCHIVE_REFS = {
    "frameworks/base": "8baa1bc719b38f8f026a586165a2cb4abf7c13ad",
    "packages/apps/Evolver": "752c0db402a3e3a6ea99179000999de54822b14a",
    "vendor/evolution": "1bee515b60e5e0b5d0d7da20e94b6bda57eea046",
    "vendor/pixel-framework": "0cea3d024cb4c3193680e77c4931e903f11cd812",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("android_root", type=Path)
    args = parser.parse_args()
    repo_dir = args.android_root / ".repo"
    manifest_path = repo_dir / "manifests" / "evolution.xml"
    revision = subprocess.check_output(
        ["git", "-C", str(manifest_path.parent), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != ARCHIVE_MANIFEST:
        raise SystemExit(f"Expected archived manifest {ARCHIVE_MANIFEST}, found {revision}")

    upstream = ET.parse(manifest_path).getroot()
    local = ET.Element("manifest")
    ET.SubElement(
        local, "remote", name="evo-a13-archive", fetch=ARCHIVE_REMOTE,
        revision="refs/heads/tiramisu",
    )
    for project in upstream.findall("project"):
        path = project.attrib["path"]
        name = project.attrib["name"]
        if path in {"manifest", "vendor/gms"}:
            ET.SubElement(local, "remove-project", name=name, path=path)
        elif project.get("remote") == "evo":
            attributes = {"name": name, "path": path, "remote": "evo-a13-archive"}
            if path in ARCHIVE_REFS:
                attributes["revision"] = ARCHIVE_REFS[path]
                attributes["upstream"] = "refs/heads/tiramisu"
            ET.SubElement(local, "extend-project", attributes)

    ET.SubElement(
        local, "project", name="vendor_bcr", path="vendor/bcr",
        remote="evo-a13-archive", revision="941fb4289fac484611be3888268758b749ddc8be",
        upstream="refs/heads/tiramisu",
    )
    ET.SubElement(
        local, "project", name="android_device_samsung_slsi_sepolicy", path="device/samsung_slsi/sepolicy",
        remote="lineage", revision="52e4e8929d4c0c14a213b09c448d09717940c091",
        upstream="refs/heads/lineage-20",
    )

    output = repo_dir / "local_manifests" / "gta3xl.xml"
    output.parent.mkdir(exist_ok=True)
    ET.indent(local, space="  ")
    ET.ElementTree(local).write(output, encoding="utf-8", xml_declaration=True)
    print(output)


if __name__ == "__main__":
    main()
