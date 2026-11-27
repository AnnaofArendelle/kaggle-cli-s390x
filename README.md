# Kaggle CLI for Linux s390x

[![s390x build](https://github.com/AnnaofArendelle/kaggle-cli-s390x/actions/workflows/build.yml/badge.svg)](https://github.com/AnnaofArendelle/kaggle-cli-s390x/actions/workflows/build.yml)

Unofficial s390x builds and offline dependency bundles for the [official Kaggle CLI](https://github.com/Kaggle/kaggle-cli). This repository builds the upstream source without modifying it and verifies installation on Linux s390x. It is not affiliated with Kaggle.

Kaggle's CLI wheel is architecture-independent (`py3-none-any`). The s390x-specific deliverable here is a **CPython 3.12 offline wheelhouse containing the CLI and its compatible runtime dependencies**, tested in an isolated s390x environment. The CLI submits work to Kaggle's cloud; it does not run GPU models on your local s390x CPU.

## Download and install

Open [Releases](https://github.com/AnnaofArendelle/kaggle-cli-s390x/releases) and select the newest successful upstream snapshot. Download the `*-s390x-cp312.tar.gz` bundle and `SHA256SUMS`. Verify the archive against the matching entry in `SHA256SUMS` before extracting it.

The offline bundle targets **Linux s390x, CPython 3.12, glibc**, tested on Ubuntu 24.04. Other Python versions or older Linux distributions may need different dependencies. It is not a standalone executable and does not include Python.

```sh
# Install Python 3.12 and venv using your distribution's package manager first.
# Extract the downloaded *-s390x-cp312.tar.gz archive, then:
cd kaggle-cli-s390x
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheels -r requirements.txt
.venv/bin/kaggle --version
.venv/bin/kaggle auth login --no-launch-browser
```

Open the printed authorization URL in your browser, sign in to your own Kaggle account, and paste the one-time code into your terminal. No Kaggle credentials are included in releases or required by Actions.

If network installation is preferred, the upstream package can also be installed directly on s390x:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install kaggle six
```

The explicit `six` dependency handles the undeclared import encountered in the initial Kaggle 2.2.5 clean-install test. This is an installation compatibility addition; the upstream wheel source is unchanged.

## Automatic upstream tracking

- There is **no scheduled polling**. Checks start on a manual **Run workflow**, a build-configuration push to this repository, or an authenticated `repository_dispatch` event of type `upstream-updated`.
- Each triggered check resolves the official `Kaggle/kaggle-cli` main branch to one full commit SHA. A previously unpublished commit triggers a build even if the upstream package version is unchanged.
- Source is downloaded from that immutable official commit; new builds do not just re-download the current PyPI package.
- An Ubuntu 24.04 container runs as **linux/s390x under QEMU** on a GitHub-hosted runner. The script asserts the architecture before building.
- The workflow builds the universal CLI wheel and downloads compatible s390x dependency wheels. If a required binary wheel is unavailable, the build fails visibly rather than silently substituting another architecture.
- A clean second virtual environment installs entirely offline and checks imports/native serialization, dependency consistency, CLI startup, OAuth login help, quota help and task submission help.
- Only successful builds are published, using `upstream-<full SHA>` release tags. Main-branch snapshots are marked **prereleases**, not official stable Kaggle releases.
- Release tags in this build-recipe repository target the default branch at publication time. The immutable **upstream source SHA** and exact **builder workflow commit** are recorded separately in `manifest.json`. Using the branch name avoids GitHub's workflow-permission restriction when the build recipe advances during a run.
- Failed or interrupted builds are retried by subsequent runs. Already completed releases are skipped. Releases contain source, the CLI wheel, the offline bundle, an upstream license, build metadata and SHA-256 checksums.

**The event receiver is configured, but an automatic upstream event sender is not connected.** GitHub does not forward another repository's `push` or `release` events to this repository. A genuine push-based integration requires the upstream maintainers to configure a webhook/workflow, or an authorized external notification service. An external poller still constitutes polling even if it dispatches only after detecting changes. Forking or starring the upstream repository does not enable cross-repository push triggers.

An authorized sender can notify this repository using the [repository dispatch API](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event):

```sh
gh api --method POST repos/AnnaofArendelle/kaggle-cli-s390x/dispatches \
  -f event_type=upstream-updated
```

The sender needs credentials authorized to dispatch to this repository (for example, a fine-grained token with repository Contents write permission). Do not place sender credentials in public files or in the upstream build environment. The receiver ignores the event payload and independently resolves the official upstream main branch, so a notification cannot select arbitrary build source. Publication itself uses the job-scoped `GITHUB_TOKEN` and needs no custom repository secret. Until a sender is connected, use **Run workflow** for upstream checks.

## QEMU and Actions usage

This workflow uses Docker's [setup-qemu-action](https://github.com/docker/setup-qemu-action) for user-mode cross-architecture emulation. Its work is limited to building, testing and publishing this repository's software. That purpose is consistent with the software-project uses described in the [GitHub Actions additional terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions). The workflow does not start unrelated computation or persistent services.


Action revisions and the Ubuntu/QEMU image digests are pinned. Package versions are resolved at build time and recorded in the bundle and manifest. Apt repositories, Python dependencies and hosted runners can change; this pipeline is traceable, not guaranteed bit-for-bit reproducible. A successful commit is not automatically rebuilt for dependency-only updates. To refresh dependencies or rebuild after changing this pipeline, select **Run workflow → force**; this deliberately replaces the assets for the current upstream SHA and records the new dependency versions. Raise the CPython target deliberately if upstream stops supporting Python 3.12.

CI does not log in to Kaggle or start GPU/TPU tasks. Account access, remaining quota and hardware availability require separate user authentication and live checks.

## Build on a native s390x host

Requires Python 3.12 with pip and venv support. Use fresh source/output directories:

```sh
python3.12 -m venv .build-venv
.build-venv/bin/python -m pip install --upgrade pip
# Replace the SHA with a full commit from the official upstream repository.
UPSTREAM_SHA=09aeefa111fa702b91f923b7858289c7f1e47b7b
python3.12 scripts/fetch_upstream.py --commit "$UPSTREAM_SHA" --source work/upstream --output output
.build-venv/bin/python scripts/build.py --commit "$UPSTREAM_SHA" --source work/upstream --output output
```

The initial `bootstrap-pypi-2.2.5` release preserves the wheel originally built from the official PyPI source distribution and validated natively on s390x. It is a separate provenance path from the automated main-branch snapshots.

## License

Apache-2.0; see [LICENSE](LICENSE). The original upstream license is also included in every automated release and offline bundle. This repository does not redistribute Kaggle account tokens or Google credentials. Dependency wheels retain their individual bundled licenses.
