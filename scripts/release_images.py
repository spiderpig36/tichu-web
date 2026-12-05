"""Publish immutable tag-versioned web images and their GitHub Release metadata."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib
import urllib.error
import urllib.parse
import urllib.request

IMAGES = ["tichu-backend", "tichu-frontend"]
ACCEPT = "application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json"


def version_from_tag(tag):
    """Normalize a stable release tag to its container version.

    Args:
        tag: Git tag in vMAJOR.MINOR.PATCH format.
    Returns:
        Container version without the v prefix.
    Raises:
        ValueError: When the tag is not an exact stable version.
    """
    if not re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag):
        raise ValueError("Expected a release tag such as v1.2.3")
    return tag[1:]


def github(method, path, payload=None):
    """Call GitHub using the current job's scoped credential.

    Args:
        method: HTTP method.
        path: REST API path.
        payload: Optional JSON body.
    Returns:
        Decoded JSON response.
    Raises:
        urllib.error.HTTPError: When GitHub rejects the operation.
    """
    headers = {"Accept": "application/vnd.github+json", "Content-Type": "application/json", "User-Agent": "tichu-web-release"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    request = urllib.request.Request("https://api.github.com" + path, method=method, headers=headers, data=json.dumps(payload).encode() if payload is not None else None)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def registry_manifest(image, reference):
    """Read a public GHCR manifest and its canonical digest.

    Args:
        image: Image name within spiderpig36's GHCR namespace.
        reference: Tag or SHA-256 digest.
    Returns:
        Manifest document, canonical digest, and anonymous request headers.
    Raises:
        urllib.error.HTTPError: When the image reference is inaccessible or absent.
    """
    repository = "spiderpig36/" + image
    query = urllib.parse.urlencode({"service": "ghcr.io", "scope": "repository:" + repository + ":pull"})
    with urllib.request.urlopen("https://ghcr.io/token?" + query, timeout=30) as response:
        token = json.load(response)["token"]
    headers = {"Authorization": "Bearer " + token, "Accept": ACCEPT}
    request = urllib.request.Request(f"https://ghcr.io/v2/{repository}/manifests/{reference}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response), response.headers["Docker-Content-Digest"], headers


def existing_release(tag, revision):
    """Detect a completed release without rebuilding or replacing its images.

    Args:
        tag: Stable release tag.
        revision: Current source commit SHA.
    Returns:
        Whether the exact release has already been published.
    Raises:
        ValueError: When the tag belongs to different published source content.
        urllib.error.HTTPError: When GitHub cannot be inspected.
    """
    version = version_from_tag(tag)
    try:
        release = github("GET", "/repos/spiderpig36/tichu-web/releases/tags/" + tag)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise
    if release["draft"]:
        return False
    asset = next((asset for asset in release["assets"] if asset["name"] == "release.json"), None)
    if asset is None:
        raise ValueError("Existing published release has no immutable pipeline metadata")
    with urllib.request.urlopen(asset["browser_download_url"], timeout=30) as response:
        metadata = json.load(response)
    lock_hash = hashlib.sha256(Path("backend/uv.lock").read_bytes()).hexdigest()
    if metadata["revision"] != revision or metadata["version"] != version or metadata["lockfile_sha256"] != lock_hash:
        raise ValueError("Existing release belongs to different source or locked dependencies")
    return True


def publish_images(tag, revision):
    """Publish both already-built images without overwriting an existing version.

    Args:
        tag: Stable release tag.
        revision: Source commit SHA used in the candidate tags.
    Raises:
        ValueError: When a version tag already points to different image content.
        subprocess.CalledProcessError: When Docker inspection or publication fails.
    """
    version = version_from_tag(tag)
    references = {}
    for image in IMAGES:
        candidate = f"ghcr.io/spiderpig36/{image}:ci-{revision}"
        configuration = json.loads(subprocess.check_output(["docker", "image", "inspect", candidate], text=True))[0]
        try:
            manifest, digest, headers = registry_manifest(image, version)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            manifest = None
        if manifest is not None:
            if "manifests" in manifest:
                child = next(item["digest"] for item in manifest["manifests"] if item.get("platform", {}).get("architecture") == "amd64" and item.get("platform", {}).get("os") == "linux")
                manifest, _, _ = registry_manifest(image, child)
            if manifest["config"]["digest"] != configuration["Id"]:
                raise ValueError("Image version is already published with different content: " + image)
            references[image] = f"ghcr.io/spiderpig36/{image}@{digest}"
            continue
        target = f"ghcr.io/spiderpig36/{image}:{version}"
        subprocess.run(["docker", "tag", candidate, target], check=True)
        subprocess.run(["docker", "push", target], check=True)
        _, digest, _ = registry_manifest(image, version)
        references[image] = f"ghcr.io/spiderpig36/{image}@{digest}"
    lock = Path("backend/uv.lock")
    engine = next(package for package in tomllib.loads(lock.read_text())["package"] if package["name"] == "tichu")
    metadata = {"tag": tag, "version": version, "revision": revision, "engine": {"version": engine["version"], "wheels": [{"url": wheel["url"], "hash": wheel["hash"]} for wheel in engine["wheels"]]}, "lockfile_sha256": hashlib.sha256(lock.read_bytes()).hexdigest(), "images": references}
    output = Path("release-assets")
    output.mkdir(exist_ok=True)
    (output / "release.json").write_text(json.dumps(metadata, sort_keys=True, indent=2) + "\n")
    shutil.copyfile(lock, output / "uv.lock")
    (output / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in sorted(output.iterdir()) if path.name != "SHA256SUMS"))


def publish_release(tag):
    """Publish immutable web release metadata after both registry images exist.

    Args:
        tag: Stable release tag.
    Raises:
        ValueError: When an existing asset differs from the prepared metadata.
        urllib.error.HTTPError: When GitHub rejects an upload.
    """
    base = "/repos/spiderpig36/tichu-web/releases"
    try:
        release = github("GET", base + "/tags/" + tag)
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        release = github("POST", base, {"tag_name": tag, "name": tag, "draft": True, "generate_release_notes": True})
    assets = {asset["name"]: asset for asset in release["assets"]}
    for path in sorted(Path("release-assets").iterdir()):
        digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name in assets:
            if assets[path.name].get("digest") != digest:
                raise ValueError("Release metadata cannot be replaced with different content")
            continue
        if not release["draft"]:
            raise ValueError("A published release is missing an expected metadata asset")
        url = release["upload_url"].split("{", 1)[0] + "?" + urllib.parse.urlencode({"name": path.name})
        request = urllib.request.Request(url, method="POST", data=path.read_bytes(), headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/octet-stream", "User-Agent": "tichu-web-release"})
        with urllib.request.urlopen(request, timeout=60) as response:
            if json.load(response).get("digest") != digest:
                raise ValueError("Uploaded web release metadata checksum mismatch")
    if release["draft"]:
        github("PATCH", base + "/" + str(release["id"]), {"draft": False})
    print("Published web release " + tag + "; select its image version in Argo CD.")


def main():
    """Validate release identity, publish images, or publish their metadata.

    Raises:
        ValueError: When release identity or immutable content is invalid.
        subprocess.CalledProcessError: When Docker fails.
        urllib.error.HTTPError: When publication fails.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["identity", "images", "release"])
    parser.add_argument("--tag", default=os.environ.get("RELEASE_TAG", ""))
    arguments = parser.parse_args()
    revision = os.environ["GITHUB_SHA"]
    if arguments.command == "identity":
        version = version_from_tag(arguments.tag) if arguments.tag else "ci-" + revision
        published = existing_release(arguments.tag, revision) if arguments.tag else False
        print("version=" + version)
        print("already_published=" + str(published).lower())
    elif arguments.command == "images":
        publish_images(arguments.tag, revision)
    else:
        publish_release(arguments.tag)


if __name__ == "__main__":
    main()
