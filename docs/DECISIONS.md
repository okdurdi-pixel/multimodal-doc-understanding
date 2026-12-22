# Doclens decisions

Short records of choices that shaped the code, with the alternative that
was rejected and why. Format: context, decision, consequence.

## 1. Simulated OCR input, labelled everywhere

Context: the interesting logic starts after OCR; bundling an OCR engine or
claiming VLM behaviour would obscure it and overclaim.
Decision: hand-authored block fixtures imitating OCR output (including
errors), labelled `simulated-ocr` in code, demo output, README, and web UI.
Consequence: geometry/confidence logic is testable offline; real-OCR
integration is an explicit adapter task.

## 2. Geometry for reading order, not a learned model

Context: two-column pages interleave under naive y-sorting.
Decision: band splitting at full-width blocks + x-overlap column
clustering, column-major when columns overlap vertically; tables inserted
row-major as one unit.
Consequence: deterministic and explainable; exotic layouts are the known
limit, documented in ARCHITECTURE.md.

## 3. Corrections only below 0.75 confidence, always logged

Context: OCR errors (`Inv0ice`, `Tota1`) break extraction, but rewriting
clean text destroys evidence.
Decision: confidence-gated correction from a small confusion model; raw
text preserved on fields and in the correction log; a test asserts
high-confidence text is untouched.
Consequence: auditability over silent cleanup.

## 4. Spatial neighbour for split label/value pairs

Context: in two-column forms, reading order puts all labels before all
values, so "next block" is the wrong value.
Decision: label-only blocks take the nearest block to their right on the
same row.
Consequence: form extraction works across columns; regression-tested.

## 5. Routing by measured signals with reasons

Context: vision models are the expensive path; "always vision" wastes
budget, "never vision" fails on degraded scans.
Decision: score average confidence, low-confidence fraction, image area,
and table density into text/hybrid/vision with relative cost units and
human-readable reasons.
Consequence: escalation is auditable per document; thresholds are tunable
policy, not hidden model behaviour.

## 6. Layout-aware chunks carrying confidence

Context: fixed-size chunking splits tables and mixes sections; noisy OCR
chunks pollute retrieval.
Decision: heading-scoped section chunks, tables whole as markdown,
headers/footers dropped, mean confidence per chunk.
Consequence: retrieval can filter/down-weight; chunk count varies with
layout, by design.

## 7. Report fixture metrics as-is

Context: field precision is 0.778 because two correct extractions are not
in the gold set.
Decision: publish the number with the explanation instead of tuning gold
or extraction to flatter it.
Consequence: the metric stays meaningful as a regression gate.
