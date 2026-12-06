#!/usr/bin/env python3
"""Verify the extracted SM-T515 vendor files and stage a local reference."""

import argparse
import csv
import hashlib
import os
import tarfile
from pathlib import Path, PurePosixPath


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_root", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    with args.inventory.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    vendor = args.stock_root / "vendor"
    omc = args.stock_root / "product" / "omc"
    if (omc / "CSCVersion.txt").read_text().strip() != "T515OJM8CVC1":
        raise SystemExit("Expected Samsung OJM build T515OJM8CVC1")
    if (omc / "sales_code.dat").read_text().strip() != "MID":
        raise SystemExit("Expected MID as the stock sales code")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".partial")
    try:
        with tarfile.open(temporary, "w:gz", compresslevel=3, dereference=False) as archive:
            for row in rows:
                android_path = PurePosixPath(row["path"])
                if android_path.parts[:2] != ("/", "vendor") or ".." in android_path.parts:
                    raise ValueError(f"Outside the vendor partition: {android_path}")
                stock_file = vendor.joinpath(*android_path.parts[2:])
                if row["kind"] == "file":
                    if stock_file.is_symlink() or stock_file.stat().st_size != int(row["bytes"]):
                        raise ValueError(f"Unexpected file or size: {android_path}")
                    with stock_file.open("rb") as stream:
                        if hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]:
                            raise ValueError(f"Stock hash mismatch: {android_path}")
                elif row["kind"] == "symlink":
                    if os.readlink(stock_file) != row["link_target"]:
                        raise ValueError(f"Stock link mismatch: {android_path}")
                else:
                    raise ValueError(f"Unexpected object type: {row['kind']}")
                archive.add(stock_file, arcname=str(android_path).lstrip("/"), recursive=False)
            archive.add(omc, arcname="product/omc")
        temporary.replace(args.output)
    finally:
        temporary.unlink(missing_ok=True)

    print(f"Verified {len(rows)} vendor entries and staged OJM/MID at {args.output}")


if __name__ == "__main__":
    main()
