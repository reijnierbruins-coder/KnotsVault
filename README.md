# KnotsVault

A standalone Umbrel app store for a Bitcoin Knots BLAKE2b node.

## Install

In umbrelOS, open **App Store**, open the menu, select **Community App Stores**
and add the GitHub URL for this repository. Open **KnotsVault** and install
**KnotsVault**. The first launch asks you to choose a storage profile.

## Storage profiles

* **Pruned** uses the node's 5,500 MiB pruning target.
* **Full** retains history. A previously pruned data directory cannot become a
  complete archive without a fresh synchronization.
* **Full archival compressed** retains sealed block files in indexed compressed form.
  The node stays online during conversion. Recent blocks and undo files remain
  uncompressed. Conversion verifies the compressed copy before removing the
  original and requires temporary free space.
* * **Pruned compressed** uses the 5,500 MiB pruning target and compresses eligible sealed block files while syncing and running. Pruned history cannot be recovered by changing profiles.

On a fresh install, select one of the four profiles and press Start / apply profile. The node starts syncing immediately; online compression runs as files become eligible, including during initial sync. The pruning target is not a cap on total app storage. Existing installations retain their saved profile on upgrade.

Returning to an uncompressed profile stops the node and restores the indexed
  files first. This requires sufficient free space. Existing cold archives from
  earlier releases remain supported.

Keep independent wallet backups. The dashboard reports conversion phase and
per-file progress alongside node synchronization and volume statistics.

## Build and release

GitHub Actions builds amd64 and arm64 images, runs storage tests and an archive
round trip, and publishes a multi-architecture GHCR manifest. Development
images are tagged `0.2.0-dev.<commit>`. A Git tag such as `v0.2.0` publishes
the matching `0.2.0` image. The Umbrel manifest uses that release tag.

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
