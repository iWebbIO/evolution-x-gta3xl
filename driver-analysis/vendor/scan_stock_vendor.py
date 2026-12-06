#!/usr/bin/env python3
"""Inventory Samsung vendor hardware interfaces from read-only mounted images."""

import argparse
import csv
import hashlib
import json
import os
import re
import shlex
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree

from elftools.common.exceptions import ELFError
from elftools.elf.elffile import ELFFile


HARDWARE_PATH = re.compile(
    rb"(?:/dev/|/sys/|/vendor/firmware/|/vendor/etc/)[A-Za-z0-9._/%@+=:-]{2,240}"
)


def files_below(root, skip_top_level=()):
    for directory, subdirectories, files in os.walk(root):
        if Path(directory) == root:
            subdirectories[:] = [name for name in subdirectories if name not in skip_top_level]
        subdirectories.sort()
        symlinks = [name for name in subdirectories if (Path(directory) / name).is_symlink()]
        subdirectories[:] = [name for name in subdirectories if name not in symlinks]
        for name in sorted(files + symlinks):
            yield Path(directory) / name


def relative(path, root, partition):
    return f"/{partition}/{path.relative_to(root).as_posix()}"


def inspect_vendor_file(path, root):
    destination = relative(path, root, "vendor")
    if path.is_symlink():
        return [destination, "symlink", "", "", os.readlink(path)]
    if not path.is_file():
        return [destination, "special", "", "", ""]
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return [destination, "file", path.stat().st_size, digest, ""]


def undefined_symbols(elf):
    symbols = elf.get_section_by_name(".dynsym")
    if symbols is None:
        return []
    version_table = elf.get_section_by_name(".gnu.version")
    version_needs = elf.get_section_by_name(".gnu.version_r")
    versions = {}
    if version_needs is not None:
        for library, required in version_needs.iter_versions():
            for version in required:
                versions[version.entry.vna_other] = (library.name, version.name)

    imports = []
    for index, symbol in enumerate(symbols.iter_symbols()):
        if not symbol.name or symbol.entry.st_shndx != "SHN_UNDEF":
            continue
        library, version = "", ""
        if version_table is not None:
            version_index = version_table.get_symbol(index).entry.ndx
            if isinstance(version_index, int):
                library, version = versions.get(version_index & 0x7FFF, ("", ""))
        imports.append((symbol.name, symbol.entry.st_info.bind, library, version))
    return imports


def inspect_elf(path, record_imports=False):
    with path.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            return None
        stream.seek(0)
        elf = ELFFile(stream)
        soname, needed, search_paths = "", [], []
        dynamic = elf.get_section_by_name(".dynamic")
        if dynamic is not None:
            for tag in dynamic.iter_tags():
                if tag.entry.d_tag == "DT_NEEDED":
                    needed.append(tag.needed)
                elif tag.entry.d_tag == "DT_SONAME":
                    soname = tag.soname
                elif tag.entry.d_tag in ("DT_RPATH", "DT_RUNPATH"):
                    search_paths.append(getattr(tag, tag.entry.d_tag[3:].lower()))
        module = elf.get_section_by_name(".modinfo")
        return {
            "bits": elf.elfclass,
            "machine": elf.header.e_machine,
            "type": elf.header.e_type,
            "soname": soname,
            "needed": needed,
            "search_paths": search_paths,
            "imports": undefined_symbols(elf) if record_imports else [],
            "module": module.data().decode("utf-8", "replace").strip("\0").split("\0") if module else [],
        }


def interface_paths(path):
    with path.open("rb") as stream:
        return sorted({match[0].decode("ascii") for match in HARDWARE_PATH.finditer(stream.read())})


def record_provider(providers, path, elf, names):
    for name in filter(None, names):
        providers[(elf["bits"], elf["machine"], name)].add(path)


def logical_lines(text):
    buffer = ""
    start = 1
    for line_number, line in enumerate(text.splitlines(), 1):
        if not buffer:
            start = line_number
        buffer += line
        if (len(buffer) - len(buffer.rstrip("\\"))) % 2:
            buffer = buffer[:-1]
            continue
        yield start, buffer
        buffer = ""
    if buffer:
        yield start, buffer


def read_init_services(file, source, errors):
    services = []
    current = None
    for line_number, line in logical_lines(file.read_text(errors="replace")):
        first = line.lstrip().split(None, 1)
        if not first or first[0].startswith("#"):
            continue
        if first[0] in ("service", "on", "import"):
            current = None
        if current is None and first[0] != "service":
            continue
        try:
            parts = shlex.split(line, comments=True)
        except ValueError as error:
            errors.append({"file": source, "line": line_number, "error": str(error)})
            continue
        if not parts:
            continue
        if parts[0] == "service" and len(parts) >= 3:
            current = {"source": source, "line": line_number, "name": parts[1], "command": parts[2:], "options": []}
            services.append(current)
        elif current:
            current["options"].append(parts)
    return services


def read_vintf(file, source):
    root = ElementTree.parse(file).getroot()
    result = []
    for hal in root.findall("hal"):
        transport = hal.find("transport")
        result.append({
            "source": source,
            "document": root.tag,
            "type": root.get("type"),
            "target_level": root.get("target-level"),
            "level": root.get("level"),
            "format": hal.get("format", "hidl"),
            "optional": hal.get("optional"),
            "name": hal.findtext("name"),
            "transport": transport.text if transport is not None else None,
            "transport_arch": transport.get("arch") if transport is not None else None,
            "versions": [version.text for version in hal.findall("version")],
            "fqnames": [fqname.text for fqname in hal.findall("fqname")],
            "interfaces": [
                {
                    "name": interface.findtext("name"),
                    "instances": [instance.text for instance in interface.findall("instance")],
                    "regex_instances": [instance.text for instance in interface.findall("regex-instance")],
                }
                for interface in hal.findall("interface")
            ],
        })
    return result


def write_csv(destination, fields, rows):
    with destination.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(fields)
        writer.writerows(rows)


def write_json(destination, data):
    destination.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path, required=True, help="mounted root of the vendor partition")
    parser.add_argument("--system", type=Path, required=True, help="directory corresponding to /system in the mounted system partition")
    parser.add_argument("--product", type=Path, help="mounted root of the stock product partition")
    parser.add_argument("--apex", type=Path, action="append", default=[], help="mounted APEX directory named after its package")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    providers = defaultdict(set)
    objects, files, services, vintf, references, errors, imports = [], [], [], [], [], [], []
    roots = [("vendor", args.vendor), ("system", args.system)]
    if args.product:
        roots.append(("product", args.product))
    roots.extend((f"apex/{root.name}", root) for root in args.apex)
    for partition, root in roots:
        if not root.is_dir():
            parser.error(f"{partition} directory is missing: {root}")
        local_objects, local_links = {}, []
        skip_top_level = ("apex",) if partition == "system" and args.apex else ()
        for file in files_below(root, skip_top_level):
            source = relative(file, root, partition)
            if partition == "vendor":
                files.append(inspect_vendor_file(file, root))
            if file.is_symlink():
                local_links.append(file)
                continue
            if not file.is_file():
                continue

            if file.suffix == ".rc" and file.relative_to(root).parts[:2] == ("etc", "init"):
                services.extend(read_init_services(file, source, errors))
            if file.suffix == ".xml" and file.relative_to(root).parts[:2] == ("etc", "vintf"):
                try:
                    vintf.extend(read_vintf(file, source))
                except ElementTree.ParseError as error:
                    errors.append({"file": source, "error": str(error)})

            is_shared_library = file.name.endswith(".so") or ".so." in file.name
            if partition != "vendor" and not is_shared_library:
                continue
            try:
                elf = inspect_elf(file, record_imports=partition == "vendor")
            except ELFError as error:
                errors.append({"file": source, "error": str(error)})
                continue
            if elf is None:
                continue
            local_objects[file] = elf
            if elf["type"] == "ET_DYN":
                record_provider(providers, source, elf, (file.name, elf["soname"]))
            if partition == "vendor":
                imports.extend((source, *item) for item in elf.pop("imports"))
                objects.append({"path": source, **elf})
                references.extend((source, path) for path in interface_paths(file))

        for link in local_links:
            target = Path(os.readlink(link))
            if target.is_absolute():
                if not target.is_relative_to(f"/{partition}"):
                    continue
                target = root / target.relative_to(f"/{partition}")
            else:
                target = Path(os.path.normpath(link.parent / target))
            if target in local_objects and local_objects[target]["type"] == "ET_DYN":
                record_provider(providers, relative(link, root, partition), local_objects[target], (link.name,))

    if not files or not objects:
        parser.error("mounted vendor image contained no files or ELF objects")

    dependencies = []
    for elf in objects:
        for needed in elf["needed"]:
            group = (elf["bits"], elf["machine"], needed)
            dependencies.append([
                elf["path"], elf["bits"], elf["machine"], needed, ";".join(sorted(providers.get(group, ()))),
            ])

    write_csv(args.output / "vendor-files.csv", ["path", "kind", "bytes", "sha256", "link_target"], files)
    write_csv(args.output / "elf-stock-dependencies.csv", ["consumer", "bits", "machine", "needed", "stock_candidates"], dependencies)
    write_csv(args.output / "elf-symbol-imports.csv", ["consumer", "symbol", "binding", "version_provider", "version"], imports)
    write_csv(args.output / "elf-hardware-paths.csv", ["consumer", "literal_path"], references)
    write_json(args.output / "vendor-elf.json", objects)
    write_json(args.output / "init-services.json", services)
    write_json(args.output / "vintf-hals.json", vintf)
    write_json(args.output / "scan-errors.json", errors)
    print(f"{len(files)} vendor entries, {len(objects)} vendor ELF objects, {len(dependencies)} dependency edges, "
          f"{len(imports)} symbol imports, {len(references)} path literals, {len(services)} init services, "
          f"{len(vintf)} VINTF HAL declarations, {len(errors)} parse errors")


if __name__ == "__main__":
    main()
