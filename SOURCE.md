# Source provenance

## Vendored node

* Source: https://github.com/bitcoinknots/bitcoin
* Commit: `b4c8f9f4aa5715c98d0d550fc1395c2cc7a416f1`
* Upstream tag reported by the StartOS README: `v29.5.1.knots20260508`
* Archive: `vendor/bitcoin-knots-b4c8f9f4.tar.gz`
* SHA-256: `1aa37d87d35657c88d96e2bf9c0a2e5adceb512e9d7938fa7db2a8582a9bda3f`

The archive is the GitHub-generated source archive for that commit. Its
original COPYING and other attribution files are retained.

## Packaging references

* https://github.com/paulscode/umbrel-store at
  `eebeccb0d0a745be2595a93dc7bb545cf623c6d4`
* https://github.com/paulscode/knots-blake2b-startos at
  `18657b40d2bd9363dc9b9444932aca6555185084`
* https://github.com/knettermangh/umbrel at
  `6065093ad33070132f0b68d2618e02a54331766b`

The Umbrel build script references the StartOS Docker build context and the
Umbrel store supplies separate Compose wiring. The StartOS Dockerfile pins
the node commit above. The `knettermans-knots` manifest references
`ghcr.io/knettermangh/knettermans-knots:29.5.1.1`. Its app directory does not
contain a source lockfile. The adjacent `knatum-knots/UPSTREAM.lock` names
`paulscode/umbrel-bitcoin-blake2b` commit
`3c7603b06b921a7d9c3cae52c259a18d7ebd82e7` and the PaulsCode node image
`29.5.1.0`. This does not independently establish the contents of the
`knettermans-knots` image.

The StartOS documentation reports a BLAKE2b activation at height 961640,
and coinbase maturity changes at heights 973440 and 979919. These are
upstream documentation claims. Independent consensus verification and
end-to-end chain validation remain outstanding.
