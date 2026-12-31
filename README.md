# KnotsVault

Standalone Umbrel packaging for Bitcoin Knots on the BLAKE2b chain.
This is a development draft. No image, release, or Umbrel deployment has been
verified yet.

## Storage

The app starts in pruned mode with a 5,500 MiB target. Full mode retains
historical blocks. Switching from an existing pruned directory to full mode is
refused because deleted blocks cannot be recovered by changing the setting.
For a fresh full installation, set `data/storage.json` to
`{"mode":"full"}` before the first app start.

Compressed archival currently means an **offline cold archive**, not a
continuously running compressed node. Stop the app before packing or restoring.
The utility does not delete the original data. It requires sufficient space
for both copies during conversion. Keep independent wallet backups.

Inside a container using this image with the app data mounted at `/data`, run
`python3 /opt/knotsvault/archive.py pack /data/node /data/archives/node.tar.zst`.
To restore, use `python3 /opt/knotsvault/archive.py restore
/data/archives/node.tar.zst /data/restored-node`. Restore requires a new
destination. After checking the restored data, arrange the restored directory
as `/data/node` while the app remains stopped. The utility never removes an
existing directory or archive.

## Build and release

The workflow builds amd64 and arm64 images, publishes architecture tags and a
multi-architecture manifest to the repository's GHCR namespace, and adds a
version tag for a `v<version>` Git tag. The Umbrel manifest currently points to
`0.1.0`. Publish and verify that tag before installation. Package visibility
must allow the Umbrel device to pull the image.

Normal application builds use the project-owned toolchain image and the
vendored source archive. The first toolchain bootstrap downloads Ubuntu and
its packages from external repositories. Consequently the requested complete
independence from third-party registries and repositories has **not** been
achieved for bootstrap. A fully self-contained toolchain snapshot and a
reproducible bootstrap process remain outstanding.

The application Dockerfile temporarily uses the noble-v1 toolchain tag.
Pin its manifest digest after the first successful build. The bootstrap
workflow reuses existing architecture tags. Increment the toolchain version
and update the digest when its contents change. Development images receive a
0.1.0-dev.<commit> tag. A version tag such as v0.1.0 publishes the corresponding
0.1.0 image for the Umbrel manifest.

## Provenance

See [SOURCE.md](SOURCE.md) for the upstream references, observed pins and
limitations. The unmodified source archive includes its COPYING file and
upstream attribution. No consensus rules have been changed in this draft.

## Verification status

Container builds, chain synchronization, archive round trips on Linux and
Umbrel installation still require testing. The UI reports process state only.
It does not establish that the node has synchronized to the intended chain.
