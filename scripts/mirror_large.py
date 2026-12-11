#!/usr/bin/env python3
"""Stream a pinned Hugging Face model into verified GitHub Release parts.

Only one part (at most 1.8 GB) occupies disk at a time. A model is complete
only when its manifest asset has been uploaded after every source and Release
checksum has passed validation. Re-running the command reuses matching parts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request

from build_asset import ROOT, USER_AGENT, resolve_url, safe_path, source_metadata

MAX_PART_BYTES = 1_800_000_000
LARGE_CATALOG = ROOT / "large-catalog.json"
APACHE_TEXT = ROOT / "licenses/Apache-2.0.txt"
APACHE_TEXT_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
READ_BYTES = 8 * 1024 * 1024
TRIES = 4
SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
SHA1_RE = re.compile(r"[0-9a-f]{40}\Z")
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
REPO_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
TAG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
LEGAL_RE = re.compile(r"(?:LICENSE|NOTICE)(?:[._-].*)?\Z", re.IGNORECASE)
SUPPLEMENTAL_FILE_RE = re.compile(r"licenses/[A-Za-z0-9][A-Za-z0-9._-]*\Z")
GITHUB_LICENSE_RE = re.compile(
    r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/blob/"
    r"([0-9a-f]{40})/(LICENSE(?:[._-][A-Za-z0-9._-]+)?)\Z",
    re.IGNORECASE,
)


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["gh", *args], text=True, capture_output=True,
                            timeout=3600, check=False)
    if check and result.returncode:
        raise RuntimeError(f"gh {' '.join(args[:2])} failed: {result.stderr.strip()[:600]}")
    return result


def entry_for_slug(slug: str) -> dict:
    if not SLUG_RE.fullmatch(slug):
        raise ValueError("slug must contain only lowercase letters, digits and hyphens")
    catalog = json.loads(LARGE_CATALOG.read_text())
    matches = [m for m in catalog["models"] if m["slug"] == slug]
    if len(matches) != 1:
        raise ValueError(f"expected one catalog entry for {slug!r}")
    entry = matches[0]
    if not SHA1_RE.fullmatch(entry["revision"]):
        raise ValueError("catalog revision must be a full 40-character commit hash")
    if not REPO_RE.fullmatch(entry["repo_id"]):
        raise ValueError("catalog repo_id must be owner/model")
    return entry


def selected_files(entry: dict, source: dict) -> list[dict]:
    siblings = {s["rfilename"]: s for s in source.get("siblings", [])}
    requested: list[str] = []
    for pattern in entry["files"]:
        safe_path(pattern)
        if pattern.endswith("/"):
            matches = sorted(name for name in siblings if name.startswith(pattern))
            if not matches:
                raise ValueError(f"empty upstream directory: {pattern}")
            requested.extend(matches)
        else:
            requested.append(pattern)
    for name in sorted(siblings):
        if LEGAL_RE.fullmatch(name):
            requested.append(name)
    requested = list(dict.fromkeys(requested))
    if "README.md" not in requested:
        raise ValueError("catalog must include the upstream README.md")
    files = []
    for name in requested:
        safe_path(name)
        if name not in siblings:
            raise ValueError(f"missing at pinned source revision: {name}")
        item = siblings[name]
        size = item.get("size")
        if not isinstance(size, int) or size < 0:
            raise ValueError(f"invalid upstream size for {name}")
        source_sha256 = (item.get("lfs") or {}).get("sha256")
        source_blob = item.get("blobId") if not source_sha256 else None
        if source_sha256:
            if not SHA256_RE.fullmatch(source_sha256):
                raise ValueError(f"invalid LFS SHA-256 for {name}")
        elif not source_blob or not SHA1_RE.fullmatch(source_blob):
            raise ValueError(f"no valid upstream checksum for {name}")
        files.append({"path": name, "size": size,
                      "source_sha256": source_sha256,
                      "source_git_blob_sha1": source_blob})
    return files


def upstream_checksum(item: dict) -> tuple[str | None, str | None]:
    source_sha = (item.get("lfs") or {}).get("sha256")
    source_blob = item.get("blobId") if not source_sha else None
    if source_sha and SHA256_RE.fullmatch(source_sha):
        return source_sha, None
    if source_blob and SHA1_RE.fullmatch(source_blob):
        return None, source_blob
    raise ValueError(f"no valid upstream checksum for {item.get('rfilename')}")


def upstream_legal_documents(entry: dict, source: dict, origin: str) -> list[dict]:
    documents = []
    for sibling in source.get("siblings", []):
        name = sibling["rfilename"]
        if not LEGAL_RE.fullmatch(name):
            continue
        size = sibling.get("size")
        if not isinstance(size, int) or not 0 < size <= 2_000_000:
            raise ValueError(f"legal document has unexpected size: {name}")
        source_sha, source_blob = upstream_checksum(sibling)
        with tempfile.TemporaryDirectory(prefix="open-model-zoo-legal-") as work:
            path = Path(work) / "document"
            downloaded_sha = download_part(resolve_url(entry, name), path, 0, size - 1, size)
            data = path.read_bytes()
        if source_sha and downloaded_sha != source_sha:
            raise ValueError(f"upstream legal document SHA-256 mismatch: {name}")
        if source_blob:
            blob = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + data).hexdigest()
            if blob != source_blob:
                raise ValueError(f"upstream legal document Git blob mismatch: {name}")
        documents.append({"origin": origin, "repo_id": entry["repo_id"],
                          "revision": entry["revision"], "path": name,
                          "sha256": downloaded_sha, "text": data.decode("utf-8")})
    return documents


def supplemental_license_spec(spec: dict) -> tuple[str, str, str, str]:
    """Accept one local license and one immutable GitHub source, never arbitrary paths."""
    if not isinstance(spec, dict) or set(spec) != {"file", "source_url"}:
        raise ValueError("supplemental_license requires file and source_url")
    filename, source_url = spec["file"], spec["source_url"]
    if (not isinstance(filename, str) or not SUPPLEMENTAL_FILE_RE.fullmatch(filename)
            or not isinstance(source_url, str)):
        raise ValueError("invalid supplemental license file or source URL")
    match = GITHUB_LICENSE_RE.fullmatch(source_url)
    if not match:
        raise ValueError("supplemental license source must be a pinned GitHub LICENSE URL")
    basename = filename.removeprefix("licenses/")
    output_name = basename if basename.upper().startswith("LICENSE") else f"LICENSE-{basename}"
    if not LEGAL_RE.fullmatch(output_name):
        raise ValueError("invalid supplemental license output name")
    owner, repo, commit, source_file = match.groups()
    raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{commit}/{source_file}"
    return filename, source_url, output_name, raw_url


def supplemental_license_data(filename: str) -> bytes:
    license_dir = ROOT / "licenses"
    path = ROOT / filename
    if (license_dir.is_symlink() or path.is_symlink() or not path.is_file()
            or path.resolve().parent != license_dir.resolve()
            or license_dir.resolve().parent != ROOT.resolve()):
        raise ValueError("supplemental license must be a regular file in licenses/")
    data = path.read_bytes()
    if not 0 < len(data) <= 2_000_000:
        raise ValueError("supplemental license has unexpected size")
    if not valid_mit_text(data.decode("utf-8")):
        raise ValueError("supplemental MIT license lacks copyright or grant text")
    return data


def valid_mit_text(text: str) -> bool:
    lower = text.lower()
    return "copyright" in lower and "permission is hereby granted" in lower


def supplemental_license_document(spec: dict) -> dict:
    filename, source_url, output_name, raw_url = supplemental_license_spec(spec)
    data = supplemental_license_data(filename)
    request = urllib.request.Request(raw_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        source_data = response.read(2_000_001)
    if (len(source_data) > 2_000_000
            or hashlib.sha256(source_data).digest() != hashlib.sha256(data).digest()):
        raise ValueError("supplemental license SHA-256 differs from pinned source")
    return {"origin": "model_repository", "path": output_name,
            "supplemental_file": filename, "source_url": source_url,
            "sha256": hashlib.sha256(data).hexdigest(), "text": data.decode("utf-8")}


def related_model_documents(entry: dict, field: str) -> tuple[list[dict], dict | None]:
    related = entry.get(field)
    if related is None:
        return [], None
    if (not isinstance(related, dict) or not isinstance(related.get("repo_id"), str)
            or not REPO_RE.fullmatch(related["repo_id"])
            or not isinstance(related.get("revision"), str)
            or not SHA1_RE.fullmatch(related["revision"])
            or not isinstance(related.get("license"), str)):
        raise ValueError(f"{field} requires repo_id, full revision, and license")
    related_source = source_metadata(related)
    documents = upstream_legal_documents(related, related_source, field)
    info = {"repo_id": related["repo_id"], "revision": related["revision"],
            "license": related["license"],
            "source_url": f"https://huggingface.co/{related['repo_id']}/tree/{related['revision']}"}
    return documents, info


def legal_and_base(entry: dict, source: dict) -> tuple[list[dict], dict | None, dict | None]:
    documents = upstream_legal_documents(entry, source, "model_repository")
    supplemental = entry.get("supplemental_license")
    if supplemental is not None:
        if (entry["license"] != "mit" or source.get("cardData", {}).get("license") != "mit"
                or any(doc["path"].upper().startswith("LICENSE") for doc in documents)):
            raise ValueError("supplemental license requires a MIT model without upstream LICENSE")
        documents.append(supplemental_license_document(supplemental))
    base_docs, base_info = related_model_documents(entry, "base_model")
    foundation_docs, foundation_info = related_model_documents(entry, "foundation_model")
    documents.extend(base_docs)
    documents.extend(foundation_docs)
    if any(info and info["license"] == "apache-2.0"
           for info in (entry, base_info, foundation_info)):
        if not APACHE_TEXT.is_file() or sha256_file(APACHE_TEXT) != APACHE_TEXT_SHA256:
            raise ValueError("bundled Apache 2.0 license text is missing or changed")
        documents.append({"origin": "standard_license", "path": "Apache-2.0.txt",
                          "sha256": APACHE_TEXT_SHA256,
                          "text": APACHE_TEXT.read_text(encoding="utf-8")})
    mit_origins = set()
    if entry["license"] == "mit":
        mit_origins.add("base_model" if base_info and base_info["license"] == "mit"
                        else "model_repository")
    if base_info and base_info["license"] == "mit":
        mit_origins.add("base_model")
    if foundation_info and foundation_info["license"] == "mit":
        mit_origins.add("foundation_model")
    for origin in mit_origins:
        if not any(doc["origin"] == origin
                   and doc["path"].upper().startswith("LICENSE")
                   and "copyright" in doc["text"].lower() for doc in documents):
            raise ValueError(f"MIT {origin} has no pinned LICENSE and copyright text")
    return documents, base_info, foundation_info


def manifest_name(entry: dict) -> str:
    return f"{entry['slug']}-{entry['revision'][:12]}.manifest.json"


def part_name(entry: dict, file_index: int, path: str, part_index: int) -> str:
    path_hash = hashlib.sha256(path.encode("utf-8")).hexdigest()[:12]
    return (f"{entry['slug']}-{entry['revision'][:12]}-"
            f"f{file_index:04d}-{path_hash}-p{part_index:04d}.bin")


def ensure_release(repo: str, tag: str) -> None:
    if gh("release", "view", tag, "--repo", repo, check=False).returncode == 0:
        return
    result = gh("release", "create", tag, "--repo", repo,
                "--title", f"Open Model Zoo {tag}",
                "--notes", "Verified large-model parts; download the manifest to restore each model.",
                "--latest=false", check=False)
    if result.returncode and gh("release", "view", tag, "--repo", repo,
                                check=False).returncode:
        raise RuntimeError(f"could not create release {tag}: {result.stderr.strip()[:600]}")


def release_assets(repo: str, tag: str) -> dict[str, dict]:
    release = json.loads(gh("api", f"repos/{repo}/releases/tags/{tag}").stdout)
    release_id = release["id"]
    assets: dict[str, dict] = {}
    page = 1
    while True:
        batch = json.loads(gh("api", f"repos/{repo}/releases/{release_id}/assets"
                              f"?per_page=100&page={page}").stdout)
        for asset in batch:
            assets[asset["name"]] = asset
        if len(batch) < 100:
            break
        page += 1
    return assets


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(READ_BYTES), b""):
            digest.update(block)
    return digest.hexdigest()


def download_part(url: str, destination: Path, start: int, end: int,
                  total_size: int) -> str:
    expected_size = end - start + 1
    for attempt in range(TRIES):
        try:
            request = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept-Encoding": "identity",
                "Range": f"bytes={start}-{end}",
            })
            digest = hashlib.sha256()
            count = 0
            with urllib.request.urlopen(request, timeout=90) as response:
                expected_range = f"bytes {start}-{end}/{total_size}"
                if response.status == 206:
                    if response.headers.get("Content-Range") != expected_range:
                        raise ValueError("upstream returned an unexpected byte range")
                elif response.status != 200 or start != 0 or end != total_size - 1:
                    raise ValueError("upstream did not honor the requested byte range")
                with destination.open("wb") as output:
                    while count < expected_size:
                        block = response.read(min(READ_BYTES, expected_size - count))
                        if not block:
                            raise ValueError("upstream part ended early")
                        output.write(block)
                        digest.update(block)
                        count += len(block)
                    if response.read(1):
                        raise ValueError("upstream returned excess bytes")
            if count != expected_size:
                raise ValueError("upstream part size mismatch")
            return digest.hexdigest()
        except (OSError, ValueError):
            destination.unlink(missing_ok=True)
            if attempt == TRIES - 1:
                raise
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def upload(repo: str, tag: str, path: Path) -> None:
    for attempt in range(TRIES):
        result = gh("release", "upload", tag, str(path), "--repo", repo,
                    "--clobber", check=False)
        if result.returncode == 0:
            return
        if attempt == TRIES - 1:
            raise RuntimeError(f"upload failed for {path.name}: {result.stderr.strip()[:600]}")
        time.sleep(2 ** attempt)


def assert_assets(repo: str, tag: str, expected: dict[str, str]) -> None:
    for attempt in range(TRIES):
        actual = release_assets(repo, tag)
        missing = [name for name, digest in expected.items()
                   if name not in actual or actual[name].get("state") != "uploaded"
                   or actual[name].get("digest") != f"sha256:{digest}"]
        if not missing:
            return
        if attempt == TRIES - 1:
            raise ValueError(f"Release asset checksums did not match: {missing[:5]}")
        time.sleep(2 ** attempt)


def completed_manifest(repo: str, tag: str, entry: dict, selected: list[dict],
                       legal_docs: list[dict], base_info: dict | None,
                       foundation_info: dict | None,
                       assets: dict[str, dict],
                       tempdir: Path) -> bool:
    name = manifest_name(entry)
    asset = assets.get(name)
    if not asset or asset.get("state") != "uploaded":
        return False
    gh("release", "download", tag, "--repo", repo,
       "--pattern", name, "--dir", str(tempdir))
    path = tempdir / name
    if asset.get("digest") != f"sha256:{sha256_file(path)}":
        raise ValueError("published manifest checksum differs from GitHub API")
    try:
        manifest = json.loads(path.read_text())
    except (OSError, ValueError):
        return False
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        return False
    if (manifest.get("schema_version") != 1 or not manifest.get("complete")
            or manifest.get("slug") != entry["slug"]
            or manifest.get("repo_id") != entry["repo_id"]
            or manifest.get("revision") != entry["revision"]
            or manifest.get("license") != entry["license"]
            or manifest.get("base_model") != base_info
            or manifest.get("foundation_model") != foundation_info
            or manifest.get("legal_documents") != legal_docs
            or [{key: file.get(key) for key in ("path", "size", "source_sha256",
                                                "source_git_blob_sha1")}
                for file in manifest.get("files", [])] != selected):
        return False
    try:
        parts = {part["asset_name"]: part["sha256"]
                 for item in manifest["files"] for part in item["parts"]}
    except (KeyError, TypeError):
        return False
    return all(name in assets and assets[name].get("state") == "uploaded"
               and assets[name].get("digest") == f"sha256:{digest}"
               for name, digest in parts.items())


def mirror(entry: dict, repo: str, tag: str, part_bytes: int) -> None:
    source = source_metadata(entry)
    files = selected_files(entry, source)
    legal_docs, base_info, foundation_info = legal_and_base(entry, source)
    ensure_release(repo, tag)
    existing = release_assets(repo, tag)
    with tempfile.TemporaryDirectory(prefix="open-model-zoo-") as work:
        tempdir = Path(work)
        if completed_manifest(repo, tag, entry, files, legal_docs, base_info,
                              foundation_info,
                              existing, tempdir):
            print(f"Already complete: {entry['slug']} at {tag}", flush=True)
            return
        expected_assets: dict[str, str] = {}
        completed_files = []
        for file_index, item in enumerate(files):
            name = item["path"]
            size = item["size"]
            full_sha = hashlib.sha256()
            blob_sha = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
            parts = []
            url = resolve_url(entry, name)
            for part_index, start in enumerate(range(0, size, part_bytes)):
                end = min(start + part_bytes, size) - 1
                asset_name = part_name(entry, file_index, name, part_index)
                local_part = tempdir / asset_name
                part_sha = download_part(url, local_part, start, end, size)
                with local_part.open("rb") as content:
                    for block in iter(lambda: content.read(READ_BYTES), b""):
                        full_sha.update(block)
                        blob_sha.update(block)
                parts.append({"asset_name": asset_name, "size": end - start + 1,
                              "sha256": part_sha})
                expected_assets[asset_name] = part_sha
                remote = existing.get(asset_name)
                if not remote or remote.get("state") != "uploaded" or remote.get("digest") != f"sha256:{part_sha}":
                    print(f"Uploading {asset_name} ({(end-start+1)/1e9:.2f} GB)", flush=True)
                    upload(repo, tag, local_part)
                local_part.unlink()
            actual_sha = full_sha.hexdigest()
            if item["source_sha256"] and actual_sha != item["source_sha256"]:
                raise ValueError(f"upstream LFS SHA-256 mismatch: {name}")
            if item["source_git_blob_sha1"] and blob_sha.hexdigest() != item["source_git_blob_sha1"]:
                raise ValueError(f"upstream Git blob SHA-1 mismatch: {name}")
            completed_files.append({**item, "sha256": actual_sha, "parts": parts})
            print(f"Verified source: {name} ({size} bytes)", flush=True)
        assert_assets(repo, tag, expected_assets)
        manifest = {
            "schema_version": 1,
            "complete": True,
            "source": "Hugging Face",
            "slug": entry["slug"],
            "repo_id": entry["repo_id"],
            "revision": entry["revision"],
            "license": entry["license"],
            "base_model": base_info,
            "foundation_model": foundation_info,
            "legal_documents": legal_docs,
            "source_url": f"https://huggingface.co/{entry['repo_id']}/tree/{entry['revision']}",
            "part_limit_bytes": part_bytes,
            "files": completed_files,
        }
        path = tempdir / manifest_name(entry)
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        upload(repo, tag, path)
        assert_assets(repo, tag, {path.name: sha256_file(path)})
        print(f"Complete: {entry['slug']} ({len(expected_assets)} parts)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slug", help="slug from catalog.json")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"),
                        help="GitHub owner/repo (defaults to GITHUB_REPOSITORY)")
    parser.add_argument("--tag", default="v0.2", help="Release tag")
    parser.add_argument("--part-bytes", type=int, default=MAX_PART_BYTES,
                        help="part size, at most 1,800,000,000 bytes")
    parser.add_argument("--plan", action="store_true", help="inspect upstream without uploading")
    args = parser.parse_args()
    if not 0 < args.part_bytes <= MAX_PART_BYTES:
        parser.error("--part-bytes must be between 1 and 1,800,000,000")
    if not TAG_RE.fullmatch(args.tag):
        parser.error("invalid Release tag")
    entry = entry_for_slug(args.slug)
    if args.plan:
        source = source_metadata(entry)
        files = selected_files(entry, source)
        legal_docs, base_info, foundation_info = legal_and_base(entry, source)
        parts = sum((item["size"] + args.part_bytes - 1) // args.part_bytes
                    for item in files)
        print(json.dumps({"slug": args.slug, "repo_id": entry["repo_id"],
                          "revision": entry["revision"], "license": entry["license"],
                          "base_model": base_info, "legal_documents": len(legal_docs),
                          "foundation_model": foundation_info,
                          "files": len(files), "bytes": sum(x["size"] for x in files),
                          "parts": parts}, indent=2))
        return
    if not args.repo or not REPO_RE.fullmatch(args.repo):
        parser.error("--repo must be owner/repo")
    mirror(entry, args.repo, args.tag, args.part_bytes)


if __name__ == "__main__":
    main()
