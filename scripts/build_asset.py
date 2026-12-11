#!/usr/bin/env python3
"""Build verified, minimal Hugging Face model archives for GitHub Releases."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog.json"
STAGING = ROOT / "staging"
ASSETS = ROOT / "assets"
TTS_LOCAL = ROOT.parent / "models/Qwen3-TTS-0.6B-Base-8bit"
CHUNK = 8 * 1024 * 1024
WORKERS = 4
TRIES = 4
TIMEOUT = 60
LARGE_FILE = 24 * 1024 * 1024
USER_AGENT = "open-model-zoo/1.0 (verified HF model release packager)"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_blob_sha1(path: Path) -> str:
    """Verify small non-LFS files against Hugging Face's Git blob ID."""
    digest = hashlib.sha1(b"blob " + str(path.stat().st_size).encode() + b"\0")
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_path(value: str) -> Path:
    path = Path(value)
    if not value or path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError(f"unsafe relative path: {value!r}")
    return path


def request_json(url: str) -> dict:
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": USER_AGENT}),
                timeout=TIMEOUT,
            ) as response:
                return json.load(response)
        except (OSError, ValueError):
            if attempt == TRIES - 1:
                raise
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def source_metadata(entry: dict) -> dict:
    repo = urllib.parse.quote(entry["repo_id"], safe="/")
    url = f"https://huggingface.co/api/models/{repo}/revision/{entry['revision']}?blobs=true"
    model = request_json(url)
    if model.get("sha") != entry["revision"] or model.get("gated") not in (False, None):
        raise ValueError("source revision changed or model became gated")
    license_tag = model.get("cardData", {}).get("license")
    if license_tag != entry.get("source_card_license", entry["license"]):
        raise ValueError(f"license mismatch: catalog={entry.get('source_card_license', entry['license'])}, HF={license_tag}")
    return model


def resolve_url(entry: dict, name: str) -> str:
    repo = urllib.parse.quote(entry["repo_id"], safe="/")
    file_path = urllib.parse.quote(name, safe="/")
    return f"https://huggingface.co/{repo}/resolve/{entry['revision']}/{file_path}?download=true"


def download_small(url: str, destination: Path, size: int) -> None:
    temp = destination.with_name(destination.name + ".part")
    for attempt in range(TRIES):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response, temp.open("wb") as output:
                shutil.copyfileobj(response, output, 1024 * 1024)
            if temp.stat().st_size != size:
                raise ValueError("size mismatch")
            os.replace(temp, destination)
            return
        except (OSError, ValueError):
            if attempt == TRIES - 1:
                raise
            time.sleep(2 ** attempt)


def download_chunk(url: str, fd: int, start: int, end: int, total: int) -> tuple[int, int, str]:
    expected_length = end - start + 1
    last_error = None
    for attempt in range(TRIES):
        try:
            request = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept-Encoding": "identity",
                "Range": f"bytes={start}-{end}",
            })
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                content_range = response.headers.get("Content-Range", "")
                expected_range = f"bytes {start}-{end}/{total}"
                if response.status != 206 or content_range != expected_range:
                    raise ValueError("server did not honor expected byte range")
                data = response.read(expected_length + 1)
                if len(data) != expected_length:
                    raise ValueError("incomplete byte range")
            offset = start
            view = memoryview(data)
            while view:
                written = os.pwrite(fd, view, offset)
                if written <= 0:
                    raise OSError("range write stopped")
                offset += written
                view = view[written:]
            return start, end, hashlib.sha256(data).hexdigest()
        except (OSError, ValueError) as error:
            last_error = error
            if attempt == TRIES - 1:
                break
            time.sleep(2 ** attempt)
    raise RuntimeError(f"range download failed at bytes {start}-{end}: {type(last_error).__name__}")


def download_large(url: str, destination: Path, size: int, expected_sha: str) -> None:
    """Download ranges and resume only chunks whose saved SHA-256 still matches."""
    temp = destination.with_name(destination.name + ".part")
    checkpoint = destination.with_name(destination.name + ".part.chunks.json")
    saved = {}
    if temp.is_file() and temp.stat().st_size == size and checkpoint.is_file():
        try:
            state = json.loads(checkpoint.read_text())
            if state.get("size") == size and state.get("source_sha256") == expected_sha:
                saved = state.get("chunks", {})
        except (OSError, ValueError):
            pass
    if not isinstance(saved, dict):
        saved = {}
    fd = os.open(temp, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        os.ftruncate(fd, size)
        valid = {}
        ranges = [(start, min(start + CHUNK, size) - 1)
                  for start in range(0, size, CHUNK)]
        for start, end in ranges:
            key = str(start)
            record = saved.get(key)
            if not isinstance(record, dict) or record.get("end") != end:
                continue
            length = end - start + 1
            content = os.pread(fd, length, start)
            if len(content) == length and hashlib.sha256(content).hexdigest() == record.get("sha256"):
                valid[key] = record
        if valid:
            print(f"    resumed {sum(x['end'] - int(k) + 1 for k, x in valid.items()) / 1e6:.1f} MB of verified chunks", flush=True)

        def save_checkpoint() -> None:
            state = {"size": size, "source_sha256": expected_sha, "chunks": valid}
            path = checkpoint.with_name(checkpoint.name + ".tmp")
            path.write_text(json.dumps(state, separators=(",", ":")))
            os.replace(path, checkpoint)

        save_checkpoint()
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            futures = [pool.submit(download_chunk, url, fd, start, end, size)
                       for start, end in ranges if str(start) not in valid]
            for future in as_completed(futures):
                start, end, chunk_sha = future.result()
                valid[str(start)] = {"end": end, "sha256": chunk_sha}
                save_checkpoint()
        os.fsync(fd)
    finally:
        os.close(fd)
    if sha256(temp) != expected_sha:
        raise ValueError(f"full SHA-256 mismatch: {destination.name}")
    os.replace(temp, destination)
    checkpoint.unlink(missing_ok=True)


def ensure_file(entry: dict, sibling: dict, target: Path) -> dict:
    name = sibling["rfilename"]
    size = sibling.get("size")
    expected_sha = (sibling.get("lfs") or {}).get("sha256")
    expected_blob = sibling.get("blobId") if not expected_sha else None
    if not isinstance(size, int) or size < 0:
        raise ValueError(f"HF did not provide size for {name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    def verified(path: Path) -> bool:
        if not path.is_file() or path.stat().st_size != size:
            return False
        if expected_sha:
            return sha256(path) == expected_sha
        if expected_blob and re.fullmatch(r"[0-9a-f]{40}", expected_blob):
            return git_blob_sha1(path) == expected_blob
        raise ValueError(f"no upstream checksum for {name}")

    if verified(target):
        return {"path": name, "size": size, "sha256": sha256(target),
                "source_sha256": expected_sha, "source_git_blob_sha1": expected_blob}

    # The existing local TTS checkpoint is reused only after checking size and
    # official LFS SHA-256. No private reference audio is touched.
    if entry["slug"] == "qwen3-tts-0-6b":
        local = TTS_LOCAL / safe_path(name)
        if verified(local):
            shutil.copyfile(local, target)
            return {"path": name, "size": size, "sha256": sha256(target),
                    "source_sha256": expected_sha, "source_git_blob_sha1": expected_blob,
                    "reused_local_verified_copy": True}

    url = resolve_url(entry, name)
    print(f"  fetching {name} ({size / 1e6:.1f} MB)", flush=True)
    if size >= LARGE_FILE:
        if not expected_sha:
            raise ValueError(f"large file has no upstream SHA-256: {name}")
        download_large(url, target, size, expected_sha)
    else:
        download_small(url, target, size)
    actual_sha = sha256(target)
    if not verified(target):
        target.unlink()
        raise ValueError(f"upstream checksum mismatch: {name}")
    return {"path": name, "size": size, "sha256": actual_sha,
            "source_sha256": expected_sha, "source_git_blob_sha1": expected_blob}


def build(entry: dict, limit: int) -> Path:
    slug = entry["slug"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        raise ValueError(f"invalid slug {slug!r}")
    print(f"Building {slug} from {entry['repo_id']}@{entry['revision'][:12]}", flush=True)
    source = source_metadata(entry)
    base_model = entry.get("base_model")
    if base_model:
        base_repo = urllib.parse.quote(base_model["repo_id"], safe="/")
        base_info = request_json(
            f"https://huggingface.co/api/models/{base_repo}/revision/{base_model['revision']}")
        if (base_info.get("sha") != base_model["revision"]
                or base_info.get("gated") not in (False, None)
                or base_info.get("cardData", {}).get("license") != base_model["license"]):
            raise ValueError(f"base model provenance mismatch for {slug}")
    siblings = {s["rfilename"]: s for s in source.get("siblings", [])}
    requested = []
    for pattern in entry["files"]:
        safe_path(pattern)
        if pattern.endswith("/"):
            matches = sorted(name for name in siblings if name.startswith(pattern))
            if not matches:
                raise ValueError(f"no files under selected prefix: {pattern}")
            requested.extend(matches)
        else:
            requested.append(pattern)
    requested = list(dict.fromkeys(requested))
    for legal_name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "NOTICE", "NOTICE.txt", "NOTICE.md"):
        if legal_name in siblings and legal_name not in requested:
            requested.append(legal_name)
    if "README.md" not in requested or "README.md" not in siblings:
        raise ValueError("official README.md is required in every asset")
    for name in requested:
        safe_path(name)
        if name not in siblings:
            raise ValueError(f"file missing at pinned source revision: {name}")
    has_source_license = any(name in requested for name in ("LICENSE", "LICENSE.txt", "LICENSE.md"))
    supplemental = None
    supplemental_source = None
    if not has_source_license:
        if entry["license"] == "apache-2.0":
            supplemental = ("LICENSE-APACHE-2.0.txt", ROOT / "licenses/Apache-2.0.txt")
            supplemental_source = "https://www.apache.org/licenses/LICENSE-2.0.txt"
        elif entry["license"] == "mit" and entry.get("supplemental_license_file"):
            supplemental = ("LICENSE-MIT.txt", ROOT / safe_path(entry["supplemental_license_file"]))
            supplemental_source = entry["supplemental_license_source"]
        else:
            raise ValueError(f"no bundled license text for {slug}")
        if not supplemental[1].is_file():
            raise FileNotFoundError(supplemental[1])
    estimated = sum(siblings[name].get("size", 0) for name in requested)
    if supplemental:
        estimated += supplemental[1].stat().st_size
    additional_licenses = entry.get("additional_licenses", [])
    additional_names = []
    for item in additional_licenses:
        archive_path = str(safe_path(item["archive_path"]))
        source_path = ROOT / safe_path(item["file"])
        if (archive_path in requested or archive_path in additional_names
                or archive_path == "SOURCE.json" or not source_path.is_file()):
            raise ValueError(f"invalid additional license for {slug}: {archive_path}")
        additional_names.append(archive_path)
        estimated += source_path.stat().st_size
    if estimated + len(requested) * 4096 + 65536 >= limit:
        raise ValueError(f"{slug}: estimated archive size exceeds {limit} bytes")
    stage = STAGING / slug
    stage.mkdir(parents=True, exist_ok=True)
    files = [ensure_file(entry, siblings[name], stage / safe_path(name)) for name in requested]
    if supplemental:
        name, source_path = supplemental
        destination = stage / name
        shutil.copyfile(source_path, destination)
        files.append({"path": name, "size": destination.stat().st_size,
                      "sha256": sha256(destination), "license_text_source": supplemental_source})
    for item in additional_licenses:
        name = str(safe_path(item["archive_path"]))
        source_path = ROOT / safe_path(item["file"])
        destination = stage / safe_path(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination)
        files.append({"path": name, "size": destination.stat().st_size,
                      "sha256": sha256(destination), "license_text_source": item["source_url"]})
    manifest = {
        "source": "Hugging Face",
        "repo_id": entry["repo_id"],
        "revision": entry["revision"],
        "source_url": f"https://huggingface.co/{entry['repo_id']}/tree/{entry['revision']}",
        "base_model": ({**base_model, "source_url": f"https://huggingface.co/{base_model['repo_id']}/tree/{base_model['revision']}"}
                       if base_model else None),
        "license": entry["license"],
        "source_card_license": entry.get("source_card_license", entry["license"]),
        "license_file": next(f["path"] for f in files if f["path"] in
                             ("LICENSE", "LICENSE.txt", "LICENSE.md", "LICENSE-APACHE-2.0.txt", "LICENSE-MIT.txt")),
        "packaged_at_utc": datetime.now(timezone.utc).isoformat(),
        "files": files,
        "note": "Independent mirror of selected upstream files; not an original model release.",
    }
    manifest_path = stage / "SOURCE.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    ASSETS.mkdir(exist_ok=True)
    output = ASSETS / f"{slug}-{entry['revision'][:12]}.tar"
    temp = output.with_suffix(".tar.part")
    with tarfile.open(temp, "w") as tar:
        for name in requested + ([supplemental[0]] if supplemental else []) + additional_names + ["SOURCE.json"]:
            path = stage / safe_path(name)
            tar.add(path, arcname=name, recursive=False)
    actual = temp.stat().st_size
    if actual >= limit:
        temp.unlink()
        raise ValueError(f"{slug}: archive is {actual} bytes, above {limit}")
    os.replace(temp, output)
    print(f"  ready: {output.name} ({actual / 1e6:.1f} MB, SHA-256 {sha256(output)})", flush=True)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("slug", nargs="?", help="one catalog slug")
    selection.add_argument("--all", action="store_true", help="build every catalog entry")
    args = parser.parse_args()
    catalog = json.loads(CATALOG.read_text())
    entries = catalog["models"]
    names = [entry["slug"] for entry in entries]
    if len(names) != len(set(names)):
        raise ValueError("duplicate slug in catalog")
    selected = entries if args.all else [entry for entry in entries if entry["slug"] == args.slug]
    if not selected:
        parser.error(f"unknown slug {args.slug!r}; choices: {', '.join(names)}")
    for entry in selected:
        build(entry, catalog["asset_limit_bytes"])


if __name__ == "__main__":
    main()
