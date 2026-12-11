#!/usr/bin/env python3
"""Audit published model archives and multipart manifests against GitHub digests."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile

from mirror_large import (ROOT, entry_for_slug, gh, manifest_name,
                          release_assets, sha256_file)
from restore_large import validate_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="Linxiushen/open-model-zoo")
    parser.add_argument("--small-tags", nargs="+", default=["v0.1", "v0.2", "v0.3"])
    parser.add_argument("--large-tags", nargs="+", default=["v0.2", "v0.3"])
    args = parser.parse_args()

    small = json.loads((ROOT / "catalog.json").read_text())["models"]
    large = json.loads((ROOT / "large-catalog.json").read_text())["models"]
    checksums = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if name in checksums:
            raise ValueError(f"duplicate checksum: {name}")
        checksums[name] = digest

    by_tag = {tag: release_assets(args.repo, tag)
              for tag in set(args.small_tags + args.large_tags)}
    small_bytes = 0
    expected_small = set()
    for model in small:
        name = f"{model['slug']}-{model['revision'][:12]}.tar"
        expected_small.add(name)
        matches = [(tag, by_tag[tag][name]) for tag in args.small_tags
                   if name in by_tag[tag]]
        if len(matches) != 1 or name not in checksums:
            raise ValueError(f"missing or duplicate small asset: {name}")
        _, asset = matches[0]
        if (asset.get("state") != "uploaded"
                or asset.get("digest") != f"sha256:{checksums[name]}"
                or asset.get("size", 0) <= 0):
            raise ValueError(f"small asset failed digest check: {name}")
        small_bytes += asset["size"]
    if set(checksums) != expected_small:
        raise ValueError("SHA256SUMS.txt differs from the small model catalog")

    large_bytes = 0
    part_names = set()
    with tempfile.TemporaryDirectory(prefix="open-model-zoo-audit-") as work:
        for model in large:
            entry = entry_for_slug(model["slug"])
            name = manifest_name(entry)
            matches = [(tag, by_tag[tag][name]) for tag in args.large_tags
                       if name in by_tag[tag]]
            if len(matches) != 1 or matches[0][1].get("state") != "uploaded":
                raise ValueError(f"large model has no unique completed manifest: {name}")
            tag, asset = matches[0]
            large_assets = by_tag[tag]
            gh("release", "download", tag, "--repo", args.repo,
               "--pattern", name, "--dir", work)
            path = Path(work) / name
            if asset.get("digest") != f"sha256:{sha256_file(path)}":
                raise ValueError(f"manifest digest mismatch: {name}")
            manifest = json.loads(path.read_text())
            validate_manifest(manifest, entry)
            for file in manifest["files"]:
                large_bytes += file["size"]
                for part in file["parts"]:
                    part_name = part["asset_name"]
                    if part_name in part_names:
                        raise ValueError(f"duplicate part: {part_name}")
                    part_names.add(part_name)
                    remote = large_assets.get(part_name)
                    if (not remote or remote.get("state") != "uploaded"
                            or remote.get("size") != part["size"]
                            or remote.get("digest") != f"sha256:{part['sha256']}"):
                        raise ValueError(f"part digest mismatch: {part_name}")

    print(f"Verified {len(small)} small packages ({small_bytes / 1e9:.3f} GB), "
          f"{len(large)} large models ({large_bytes / 1e9:.3f} GB), "
          f"{len(part_names)} large-model parts")


if __name__ == "__main__":
    main()
