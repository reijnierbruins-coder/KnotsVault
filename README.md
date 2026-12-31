# KnotsVault

A standalone Umbrel app store for a Bitcoin Knots BLAKE2b node.

## Install

In umbrelOS, open **App Store**, open the menu, select **Community App Stores**
and add the GitHub URL for this repository. Open **KnotsVault** and install
**KnotsVault**. The first launch asks you to choose a storage profile.

## Storage profiles

* **Pruned** keeps a target of 5,500 MiB of block files plus other node data.
  Pruned history cannot be recovered by switching to full mode.
* **Full** retains historical blocks. Choose it on a fresh installation if
  you may want compressed archival storage later.
* **Compressed** stops a pruned or full node and creates a Zstandard cold archive.
  A pruned snapshot retains only its existing history and restores to pruned mode.
  A full snapshot restores to full mode.
  It compares the archive with the stopped data. The original remains until
  you explicitly choose to remove the uncompressed copy. Restoring to the original profile
  recreates the node directory if it was removed, then starts the node.
  The node does not run while in compressed mode.

Archive conversion and restoration can take hours and require space for both
copies. Keep independent wallet backups. The archive is not a substitute for
those backups. Switching a full node to pruned mode can permanently remove
historical blocks. Use a fresh data directory to return to full mode.

The dashboard reports storage operation progress, estimated time remaining,
node details and process state, estimated verification progress, block and
header heights, peer count, block file size and free volume space. Statistics
are available while the node is running. The reported network name does not
independently establish which chain the node has followed.

See [Functionality](docs/functionality.md) for dashboard coverage and limitations.

## Build and release

GitHub Actions builds amd64 and arm64 images, runs storage tests and an archive
round trip, and publishes a multi-architecture GHCR manifest. Development
images are tagged `0.1.3-dev.<commit>`. A Git tag such as `v0.1.3` publishes
the matching `0.1.3` image. The Umbrel manifest uses that release tag.

Normal application builds use the project-owned toolchain image and vendored
source. The first toolchain bootstrap downloads Ubuntu and its packages from
external repositories. The bootstrap is not fully self-contained. The Dockerfile pins the toolchain
manifest digest. The GHCR application
package must be public for anonymous Umbrel installations.

## Provenance

See [SOURCE.md](SOURCE.md) for upstream references, observed pins and
limitations. The unmodified source archive retains its original COPYING and
attribution. No consensus rules have been changed in this project.

## Verification

The build workflow tests the binary version and archive round trip on both
architectures. A real Umbrel installation, live chain synchronization and
independent consensus validation are still required before production use.
