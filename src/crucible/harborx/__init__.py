"""Crucible's Harbor 0.26.0 integration layer (Phase C).

Crucible never runs agents or sandboxes itself: every trial is a real `harbor` CLI job. This
package only (1) packages tasks, (2) runs `harbor lint` / `harbor run` / `harbor job regrade`
with argument arrays, (3) ingests Harbor's own result files, and (4) turns them into
certification gates.

Modules:
  cli      - locate and invoke the pinned Harbor executable (argv only, logs kept, creds scrubbed)
  lint     - `harbor lint --select ALL --json` as a mandatory gate
  jobs     - `harbor run` / `harbor job regrade` and result ingestion
  dataset  - local dataset assembly and the Crucible-side aggregator
  gates    - certification gates built from ingested Harbor evidence
  factory  - repo -> profiled, packaged, linted Harbor task with a provenance manifest
"""
PINNED_HARBOR = "0.26.0"
