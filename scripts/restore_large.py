#!/usr/bin/env python3
"""Restore and verify a multipart model from its GitHub Release manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from build_asset import safe_path
from mirror_large import (APACHE_TEXT_SHA256, MAX_PART_BYTES, READ_BYTES, SHA1_RE, SHA256_RE,
                          SLUG_RE, entry_for_slug, gh, manifest_name,
                          part_name, release_assets, sha256_file,
                          supplemental_license_data, supplemental_license_spec,
                          valid_mit_text)

ASSET_RE = re.compile(r"[A-Za-z0-9._-]+\Z")


def validate_manifest(manifest: dict, entry: dict | None = None) -> list[dict]:
    if (manifest.get("schema_version") != 1 or manifest.get("complete") is not True
            or manifest.get("source") != "Hugging Face"):
        raise ValueError("incomplete or unsupported manifest")
    slug, revision = manifest.get("slug"), manifest.get("revision")
    if not isinstance(slug, str) or not SLUG_RE.fullmatch(slug):
        raise ValueError("invalid manifest slug")
    if not isinstance(revision, str) or not SHA1_RE.fullmatch(revision):
        raise ValueError("invalid manifest revision")
    if entry and any(manifest.get(key) != entry[key]
                     for key in ("slug", "repo_id", "revision", "license")):
        raise ValueError("manifest differs from pinned catalog entry")
    for field in ("base_model", "foundation_model"):
        expected = entry.get(field) if entry else None
        actual = manifest.get(field)
        if entry and (actual or None) != (expected or None):
            if not isinstance(actual, dict) or not isinstance(expected, dict):
                raise ValueError(f"manifest {field} differs from catalog")
            if any(actual.get(key) != expected.get(key)
                   for key in ("repo_id", "revision", "license")):
                raise ValueError(f"manifest {field} differs from catalog")
    actual_base = manifest.get("base_model")
    actual_foundation = manifest.get("foundation_model")
    legal = manifest.get("legal_documents")
    if not isinstance(legal, list) or not legal:
        raise ValueError("manifest must contain verified license text")
    supplemental_docs = []
    for doc in legal:
        if not isinstance(doc, dict) or doc.get("origin") not in (
                "model_repository", "base_model", "foundation_model",
                "standard_license"):
            raise ValueError("invalid legal document")
        name, content, digest = doc.get("path"), doc.get("text"), doc.get("sha256")
        if (not isinstance(name, str) or safe_path(name).as_posix() == "."
                or not isinstance(content, str) or not isinstance(digest, str)
                or not SHA256_RE.fullmatch(digest)
                or hashlib.sha256(content.encode("utf-8")).hexdigest() != digest):
            raise ValueError("legal document text or checksum is invalid")
        if "supplemental_file" in doc or "source_url" in doc:
            if doc["origin"] != "model_repository" or manifest.get("license") != "mit":
                raise ValueError("supplemental license requires a MIT model repository")
            filename, source_url, output_name, _ = supplemental_license_spec({
                "file": doc.get("supplemental_file"), "source_url": doc.get("source_url")})
            if name != output_name or not valid_mit_text(content):
                raise ValueError("supplemental license path or copyright text is invalid")
            supplemental_docs.append(doc)
    if len(supplemental_docs) > 1:
        raise ValueError("manifest has multiple supplemental licenses")
    if entry:
        expected = entry.get("supplemental_license")
        if expected is None and supplemental_docs:
            raise ValueError("manifest has an unlisted supplemental license")
        if expected is not None:
            filename, source_url, output_name, _ = supplemental_license_spec(expected)
            if (len(supplemental_docs) != 1
                    or supplemental_docs[0]["supplemental_file"] != filename
                    or supplemental_docs[0]["source_url"] != source_url
                    or supplemental_docs[0]["path"] != output_name
                    or hashlib.sha256(supplemental_license_data(filename)).hexdigest()
                    != supplemental_docs[0]["sha256"]):
                raise ValueError("supplemental license differs from pinned catalog")
    if any(info and info.get("license") == "apache-2.0"
           for info in (manifest, actual_base, actual_foundation)):
        if not any(doc["origin"] == "standard_license" and doc["path"] == "Apache-2.0.txt"
                   and doc["sha256"] == APACHE_TEXT_SHA256
                   for doc in legal):
            raise ValueError("Apache 2.0 text is missing")
    mit_origins = set()
    if manifest.get("license") == "mit":
        mit_origins.add("base_model" if actual_base and actual_base.get("license") == "mit"
                        else "model_repository")
    if actual_base and actual_base.get("license") == "mit":
        mit_origins.add("base_model")
    if actual_foundation and actual_foundation.get("license") == "mit":
        mit_origins.add("foundation_model")
    for origin in mit_origins:
        if not any(doc["origin"] == origin and doc["path"].upper().startswith("LICENSE")
                   and "copyright" in doc["text"].lower() for doc in legal):
            raise ValueError(f"pinned MIT {origin} text with copyright is missing")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("manifest has no files")
    seen_paths: set[str] = set()
    seen_assets: set[str] = set()
    for file_index, item in enumerate(files):
        if not isinstance(item, dict):
            raise ValueError("invalid file record")
        name = item.get("path")
        if not isinstance(name, str) or safe_path(name).as_posix() == ".":
            raise ValueError("unsafe file path")
        if name in seen_paths:
            raise ValueError("duplicate file path")
        seen_paths.add(name)
        size, sha = item.get("size"), item.get("sha256")
        if not isinstance(size, int) or size < 0 or not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
            raise ValueError(f"invalid file size or SHA-256: {name}")
        source_sha = item.get("source_sha256")
        source_blob = item.get("source_git_blob_sha1")
        if source_sha and (not isinstance(source_sha, str) or not SHA256_RE.fullmatch(source_sha)):
            raise ValueError("invalid upstream SHA-256")
        if source_blob and (not isinstance(source_blob, str) or not SHA1_RE.fullmatch(source_blob)):
            raise ValueError("invalid upstream Git blob SHA-1")
        if not source_sha and not source_blob:
            raise ValueError("file lacks an upstream checksum")
        parts = item.get("parts")
        if not isinstance(parts, list):
            raise ValueError("invalid parts list")
        total = 0
        for part_index, part in enumerate(parts):
            if not isinstance(part, dict):
                raise ValueError("invalid part record")
            asset = part.get("asset_name")
            if (not isinstance(asset, str) or not ASSET_RE.fullmatch(asset)
                    or asset != part_name(manifest, file_index, name, part_index)
                    or asset in seen_assets):
                raise ValueError("invalid or duplicate part asset name")
            seen_assets.add(asset)
            part_size, part_sha = part.get("size"), part.get("sha256")
            if (not isinstance(part_size, int) or not 0 < part_size <= MAX_PART_BYTES
                    or not isinstance(part_sha, str) or not SHA256_RE.fullmatch(part_sha)):
                raise ValueError("invalid part size or SHA-256")
            total += part_size
        if total != size:
            raise ValueError(f"part sizes do not reconstruct {name}")
    if any(doc["path"] in seen_paths for doc in supplemental_docs):
        raise ValueError("supplemental license would overwrite a model file")
    return files


def safe_destination(root: Path, name: str) -> Path:
    relative = safe_path(name)
    target = root / relative
    resolved = target.resolve(strict=False)
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"file would escape output directory: {name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def write_text_atomically(target: Path, content: str) -> None:
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                     prefix=".restore-", delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def remote_asset(repo: str, tag: str, name: str, tempdir: Path) -> Path:
    gh("release", "download", tag, "--repo", repo,
       "--pattern", name, "--dir", str(tempdir))
    path = tempdir / name
    if not path.is_file():
        raise ValueError(f"GitHub did not download {name}")
    return path


def restore(manifest: dict, output: Path, *, repo: str | None = None,
            tag: str | None = None, assets_dir: Path | None = None) -> None:
    files = validate_manifest(manifest)
    output.mkdir(parents=True, exist_ok=True)
    root = output.resolve()
    with tempfile.TemporaryDirectory(prefix="open-model-zoo-restore-") as work:
        tempdir = Path(work)
        for item in files:
            target = safe_destination(root, item["path"])
            if target.is_file() and target.stat().st_size == item["size"] and sha256_file(target) == item["sha256"]:
                print(f"Already verified: {item['path']}", flush=True)
                continue
            handle = tempfile.NamedTemporaryFile(dir=target.parent, prefix=".restore-",
                                                 delete=False)
            temp_output = Path(handle.name)
            full_sha = hashlib.sha256()
            blob_sha = hashlib.sha1(b"blob " + str(item["size"]).encode() + b"\0")
            total = 0
            try:
                with handle:
                    for part in item["parts"]:
                        if assets_dir is not None:
                            part_file = assets_dir / part["asset_name"]
                        else:
                            assert repo and tag
                            part_file = remote_asset(repo, tag, part["asset_name"], tempdir)
                        part_sha = hashlib.sha256()
                        count = 0
                        with part_file.open("rb") as content:
                            for block in iter(lambda: content.read(READ_BYTES), b""):
                                handle.write(block)
                                part_sha.update(block)
                                full_sha.update(block)
                                blob_sha.update(block)
                                count += len(block)
                        if count != part["size"] or part_sha.hexdigest() != part["sha256"]:
                            raise ValueError(f"part checksum mismatch: {part['asset_name']}")
                        total += count
                        if assets_dir is None:
                            part_file.unlink()
                    handle.flush()
                    os.fsync(handle.fileno())
                if total != item["size"] or full_sha.hexdigest() != item["sha256"]:
                    raise ValueError(f"reconstructed SHA-256 mismatch: {item['path']}")
                if item.get("source_sha256") and full_sha.hexdigest() != item["source_sha256"]:
                    raise ValueError(f"upstream LFS SHA-256 mismatch: {item['path']}")
                if item.get("source_git_blob_sha1") and blob_sha.hexdigest() != item["source_git_blob_sha1"]:
                    raise ValueError(f"upstream Git blob SHA-1 mismatch: {item['path']}")
                os.replace(temp_output, target)
                print(f"Restored: {item['path']} ({total} bytes)", flush=True)
            finally:
                temp_output.unlink(missing_ok=True)
        for doc in manifest["legal_documents"]:
            if doc["origin"] == "model_repository":
                if "supplemental_file" in doc:
                    write_text_atomically(safe_destination(root, doc["path"]), doc["text"])
                continue  # Other model_repository legal files were restored above.
            subdir = {"base_model": "BASE-MODEL-LEGAL",
                      "foundation_model": "FOUNDATION-MODEL-LEGAL",
                      "standard_license": "LEGAL"}[doc["origin"]]
            target = safe_destination(root, f"{subdir}/{doc['path']}")
            write_text_atomically(target, doc["text"])
        write_text_atomically(safe_destination(root, "SOURCE-MANIFEST.json"),
                              json.dumps(manifest, ensure_ascii=False,
                                         indent=2, sort_keys=True) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", help="catalog slug, required for remote Release restore")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"),
                        help="GitHub owner/repo")
    parser.add_argument("--tag", default="v0.2", help="Release tag")
    parser.add_argument("--manifest", type=Path, help="local manifest for offline restore")
    parser.add_argument("--assets-dir", type=Path, help="directory of local part files")
    parser.add_argument("--output", type=Path, required=True, help="model output directory")
    args = parser.parse_args()
    if args.manifest:
        if not args.assets_dir:
            parser.error("--assets-dir is required with --manifest")
        manifest = json.loads(args.manifest.read_text())
        entry = entry_for_slug(args.slug) if args.slug else None
        validate_manifest(manifest, entry)
        restore(manifest, args.output, assets_dir=args.assets_dir)
        return
    if not args.slug or not args.repo:
        parser.error("--slug and --repo are required for a remote restore")
    entry = entry_for_slug(args.slug)
    with tempfile.TemporaryDirectory(prefix="open-model-zoo-manifest-") as work:
        tempdir = Path(work)
        name = manifest_name(entry)
        path = remote_asset(args.repo, args.tag, name, tempdir)
        asset = release_assets(args.repo, args.tag).get(name)
        if not asset or asset.get("state") != "uploaded" or asset.get("digest") != f"sha256:{sha256_file(path)}":
            raise ValueError("Release manifest checksum did not match GitHub API")
        manifest = json.loads(path.read_text())
        validate_manifest(manifest, entry)
        restore(manifest, args.output, repo=args.repo, tag=args.tag)


if __name__ == "__main__":
    main()
