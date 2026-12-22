# Doclens architecture

## Purpose

Given OCR blocks (text, bounding box, confidence, page), reconstruct
layout and reading order, infer table grids, extract key-value fields with
auditable OCR correction, chunk by layout for RAG, and decide text vs
hybrid vs vision processing from measured signals.

Input in this repo is simulated OCR (hand-authored fixtures, labelled in
code, output, and docs). The `Block`/`Document` contract is the adapter
surface for a real OCR engine.

## Components

| Module | Responsibility | Key types |
|---|---|---|
| `models.py` | Input/output contract | `Block`, `Document`, `Field`, `Chunk` |
| `layout.py` | Role classification, column detection, reading order | `ClassifiedBlock` |
| `table.py` | Grid inference from cell coordinates, markdown, column totals | `TableGrid` |
| `extract.py` | Confidence-gated correction, key-value field extraction | `Correction`, `Field` |
| `pipeline.py` | Layout-aware chunking, routing decision, orchestration | `PipelineResult`, `RoutingDecision` |
| `samples.py` | Simulated-OCR fixtures + hand-labelled gold | invoice/report/degraded docs |
| `evaluation.py` | Field P/R/F1, reading-order pair accuracy | `FieldEval` |

## Reading order algorithm

1. Classify: header/footer by page bands, image/table_cell by hint,
   heading by font size, else body.
2. Full-width blocks (>60% page width) split the body into horizontal
   bands as separators.
3. Inside a band, cluster blocks into columns by x-overlap. If columns
   overlap vertically, order is column-major; otherwise top-to-bottom.
4. Table cells are removed from band ordering and re-inserted row-major as
   one unit at the table's vertical position, so a table is never
   column-split cell by cell.
5. Headers first, footers last, per page.

## Field extraction

Label patterns per field; two shapes are supported: `Label: value` in one
block, and a label-only block whose value is the nearest block to its right
on the same row (spatial neighbour — reading order would separate label and
value columns). Amounts/dates/emails are normalised; `total` uses a
lookbehind so `Subtotal:` never matches it (regression-tested via the
invoice fixture).

## Confidence policy

Corrections apply only below 0.75 confidence, from a domain dictionary and
digit/letter confusion rules, and every correction is logged with raw and
corrected text. Fields retain raw source text and confidence. Chunks carry
mean confidence so retrieval can filter noisy text.

## Routing

Scored from average confidence, low-confidence fraction, image area ratio,
and table density. `text` (1.0 relative cost unit), `hybrid` (3.5), or
`vision` (8.0), always with reasons. Cost units are planning units defined
in code, not provider prices.

## Invariants

- High-confidence text is never rewritten (tested).
- Raw OCR text is preserved alongside every correction and field.
- Empty documents and empty tables return empty results, not exceptions.
- Source is labelled `simulated-ocr` end to end.

## Failure modes

- Exotic layouts (sidebars, pull quotes, rotated text) can mis-order;
  geometry has no semantic model to fall back on.
- Table inference assumes cell blocks; merged cells and missing cell
  segmentation need a structure model.
- Label patterns miss unseen field names; schema-guided LLM extraction is
  the production step, evaluated the same way.
