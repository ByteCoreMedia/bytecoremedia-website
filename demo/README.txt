BYTECORE GOVERNED GATEWAY — STATIC EVALUATOR BUNDLE

This is a deterministic, synthetic reference presentation. It is static data,
not a live model call, live authority service, production deployment, or
executed action.

OPEN

Open index.html directly in a modern browser. No server, Python installation,
network connection, external asset, cookie, or telemetry service is required.

FILES

index.html             Accessible zero-backend evaluator presentation
assets/site.css        Responsive dark-mode presentation styles
assets/demo.js         Selector and rendering only; contains no outcome logic
data/scenarios.json    Canonical seven-scenario presentation manifest
manifest.json          Canonical payload inventory and SHA-256 identities
README.txt             This evaluator handoff note

INTEGRITY

Presentation manifest digest:
ea390c75300417a03740526c49e6035beae1cbe4d8ba8b5d75b4ee0b0a9998a9

manifest.json inventories every independently hashable payload file. The
builder and validator additionally report the SHA-256 identity of manifest.json
itself, avoiding a circular self-hash inside that file.

From an installed bytecore-governed-gateway package, validate with:

bytecore-gateway validate-static-demo --input <bundle-directory>

BOUNDARY

Canonical hashes establish deterministic integrity relationships, not
authenticated identity, verified truth, trusted time, revocation freshness,
signatures, external attestation, regulatory compliance, or execution.
