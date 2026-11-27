#!/usr/bin/env python3
"""Resolve official upstream HEAD and skip commits already published successfully."""
import json
import os
import re
import urllib.error
import urllib.request

UPSTREAM = "Kaggle/kaggle-cli"


def api(path, *, missing_ok=False):
    request = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if missing_ok and error.code == 404:
            return None
        raise


def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    sha = api(f"repos/{UPSTREAM}/commits/main")["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Unexpected upstream commit SHA")
    tag = f"upstream-{sha}"
    release = api(f"repos/{repository}/releases/tags/{tag}", missing_ok=True)
    # A draft or incomplete release must be retried, not treated as success.
    required = {"manifest.json", "SHA256SUMS", "BUILD-INFO.md", "LICENSE.txt", f"kaggle-upstream-{sha}.tar.gz"}
    assets = {item["name"] for item in release.get("assets", [])} if release else set()
    complete = (
        release is not None
        and not release["draft"]
        and required <= assets
        and any(name.startswith("kaggle-") and name.endswith(".whl") for name in assets)
        and any(name.endswith("-s390x-cp312.tar.gz") for name in assets)
    )
    force = os.environ.get("FORCE_REBUILD", "false").lower() == "true"
    outputs = {"sha": sha, "tag": tag, "build": str(force or not complete).lower()}
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")
    print(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    main()
