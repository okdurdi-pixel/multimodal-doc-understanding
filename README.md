# Doclens — document understanding over OCR blocks

![Python](https://img.shields.io/badge/python-3.10%2B-18181b)
![Dependencies](https://img.shields.io/badge/runtime%20deps-none-b45309)
![Tests](https://img.shields.io/badge/tests-25%20passing-b45309)
![License](https://img.shields.io/badge/license-MIT-18181b)

A document-understanding pipeline that starts where OCR output ends: given
text blocks with coordinates and confidences, Doclens reconstructs layout
and reading order, infers table grids, extracts key-value fields, corrects
low-confidence OCR errors (logged, never silent), chunks by layout for RAG,
and decides whether a document needs a vision model or can stay on the cheap
text path.

**Honesty note.** Input is *simulated OCR*: hand-authored blocks that imitate
OCR output, including realistic errors (`Inv0ice`, `Tota1`, `payrnent`). No
OCR engine and no vision/LLM model runs in this repo, and nothing claims
otherwise. The routing decision is computed from measurable signals; acting
on it (calling a VLM) is the integrator's job. Evaluation numbers measure
this pipeline on the bundled fixtures only.

## Why this exists

"Send the PDF to a vision model" is expensive, slow, and un-auditable.
Production document pipelines are mostly geometry and confidence management:

- OCR returns blocks in scan order, not reading order — two-column pages
  come back interleaved unless layout analysis fixes them.
- Tables arrive as loose cells; the grid has to be inferred from coordinates.
- Fields hide in label/value pairs that OCR may split across columns.
- Low-confidence tokens poison extraction and retrieval unless handled
  explicitly — and corrections must be auditable.
- Vision models should be spent only where text actually fails.

Doclens implements each layer as small, tested, stdlib-only Python.

## Feature matrix

| Capability | Implementation | Where |
|---|---|---|
| Layout classification | header/footer bands, heading by font size, table/image roles | `layout.py` |
| Column detection | x-overlap clustering of blocks into columns | `layout.py` |
| Reading order | full-width separators split bands; column-major inside bands; tables row-major as one unit | `layout.py` |
| Table extraction | row inference by y-overlap, column inference by x-overlap, empty cells preserved, markdown export, numeric column totals | `table.py` |
| Key-value extraction | label patterns for invoice/date/total/tax/email/phone/customer; `Label: value` and label-block + spatial-neighbour value | `extract.py` |
| OCR confidence handling | corrections only below 0.75 confidence; domain dictionary + 0/O, 1/l confusion; every correction logged with raw text | `extract.py` |
| RAG chunking | heading-scoped sections, tables kept whole, header/footer dropped, per-chunk mean confidence | `pipeline.py` |
| Text/vision routing | scored from avg confidence, low-confidence fraction, image area, table density; reasons + relative cost units | `pipeline.py` |
| Evaluation | field-level precision/recall/F1 vs hand-labelled gold; reading-order pair accuracy | `evaluation.py` |
| Web demo | self-contained `web/index.html`: page overlay, order numbers, fields, routing | `web/` |

## Architecture

```mermaid
flowchart LR
    OCR[OCR blocks<br/>simulated fixtures] --> L[Layout + reading order]
    L --> T[Table grid inference]
    L --> F[Field extraction]
    F --> C[Confidence correction<br/>logged]
    L --> K[Layout-aware chunking]
    T --> K
    L --> R[Routing: text / hybrid / vision]
    F --> E[Field P/R/F1 evaluation]
```

```mermaid
sequenceDiagram
    participant D as Document (OCR blocks)
    participant L as Layout
    participant T as Table extractor
    participant F as Field extractor
    participant P as Pipeline
    D->>L: blocks with boxes + confidence
    L-->>P: classified blocks in reading order
    P->>T: table_cell blocks
    T-->>P: grid + header + cell confidences
    P->>F: ordered blocks
    F-->>P: fields + correction log
    P->>P: chunk by heading/table, score routing
    P-->>D: PipelineResult (layout, tables, fields, chunks, routing)
```

## Quickstart

No dependencies beyond Python 3.10+.

```bash
git clone <this-repo> && cd multimodal-doc-understanding
python3 demo.py                      # invoice, two-column report, degraded scan
python3 -m unittest discover -s tests -v
make web                             # http://localhost:8000 — interactive demo
```

Use it as a library:

```python
import sys; sys.path.insert(0, "src")
from doclens import invoice_doc, process

result = process(invoice_doc())
print(result.layout)                 # roles, columns, pages
print([(f.name, f.value) for f in result.fields])
print(result.tables[0].to_markdown())
print(result.routing.route, result.routing.reasons)   # 'text', [...]
```

Feed real OCR by constructing `Document`/`Block` objects from your engine's
output (text, box, confidence, page, font size if available) — that adapter
is intentionally the only integration surface.

## Demo output (captured)

Real output from `python3 demo.py` in this repo, trimmed:

```text
Doclens demo — input is simulated OCR blocks, not a real OCR engine

=== invoice-1042 (source: simulated-ocr) layout={'pages': 1, 'blocks': 29, 'roles': {'header': 2, 'body': 10, 'table_cell': 16, 'footer': 1}, 'columns': 2} confidence={'avg': 0.916, 'low_fraction': 0.103, 'min': 0.58, 'low_blocks': ['f1', 's3', 'n1']}
reading order: h1[header] -> h2[header] -> f4[body] -> f5[body] -> f6[body] -> f1[body] -> f2[body] -> f3[body] -> t00[table_cell] -> t01[table_cell] -> t02[table_cell] -> t03[table_cell] -> t10[table_cell] -> t11[table_cell] -> t12[table_cell] -> t13[table_cell] -> t20[table_cell] -> t21[table_cell] -> t22[table_cell] -> t23[table_cell] -> t30[table_cell] -> t31[table_cell] -> t32[table_cell] -> t33[table_cell] -> s1[body] -> s2[body] -> s3[body] -> n1[body] -> ft1[footer]
table 4x4 header=['Description', 'Qty', 'Unit Price', 'Amount']
| Description | Qty | Unit Price | Amount |
|---|---|---|---|
| Analytics Suite | 2 | 499.00 | 998.00 |
| Support Plan | 4 | 99.00 | 396.00 |
| Training Day | 1 | 399.00 | 399.00 |
amount column total: 1793.0
field customer = Cedar Labs (conf 0.96, from f4)
field email = accounts@cedarlabs.example (conf 0.93, from f5)
field phone = +91 72040 00000 (conf 0.91, from f6)
field invoice_number = INV-2024-1042 (conf 0.62, from f1, corrected)
field invoice_date = 2024-11-03 (conf 0.95, from f2)
field due_date = 2024-12-03 (conf 0.94, from f3)
field subtotal = $1793.00 (conf 0.95, from s1)
field tax = $179.30 (conf 0.92, from s2)
field total = $1972.30 (conf 0.58, from s3, corrected)
correction f1: 'Inv0ice' -> 'Invoice' (domain dictionary (low confidence))
correction s3: 'Tota1:' -> 'Total:' (domain dictionary (low confidence))
...

=== degraded-agreement (source: simulated-ocr) layout={'pages': 1, 'blocks': 6, 'roles': {'heading': 1, 'body': 4, 'image': 1}, 'columns': 1} confidence={'avg': 0.59, 'low_fraction': 1.0, 'min': 0.4, 'low_blocks': ['d1', 'd2', 'd3', 'd4', 'img1', 'd5']}
reading order: d1[heading] -> d2[body] -> d3[body] -> d4[body] -> img1[image] -> d5[body]
field invoice_date = 2024-10-01 (conf 0.68, from d5)
correction d3: 'custorner' -> 'customer' (domain dictionary (low confidence))
correction d3: 'payrnent' -> 'payment' (domain dictionary (low confidence))
chunk-1 [section] heading='Scanned Agreement' conf=0.608 chars=208: [Scanned Agreement] This agreernent is rnade between the parties named below. | The customer agrees to the payme
routing: vision cost_units=8.0 reasons=['avg OCR confidence 0.59 < 0.80', '100% of blocks below 0.75 confidence', 'images cover 32% of page area']

Evaluation: {'field_precision': 0.778, 'field_recall': 1.0, 'field_f1': 0.875, 'correct_fields': ['invoice_number', 'invoice_date', 'due_date', 'email', 'subtotal', 'tax', 'total'], 'wrong_fields': [], 'missing_fields': [], 'spurious_fields': ['customer', 'phone'], 'reading_order_accuracy': 1.0, 'note': 'simulated-OCR fixtures, hand-labelled; not a real-world benchmark'}
```

## Evaluation and local benchmark (labelled)

- **Field extraction on the invoice fixture: precision 0.778, recall 1.000,
  F1 0.875** against 7 hand-labelled gold fields. All 7 gold fields are
  extracted correctly (including `total = $1972.30`, recovered after the
  logged `Tota1:` correction); precision is below 1 because `customer` and
  `phone` are also extracted and are not in the gold set — they are correct
  extractions, counted as spurious by the metric. That is the metric working
  as defined, reported as-is.
- **Reading-order accuracy: 1.000** (adjacent-pair preservation) on the
  two-column report fixture.
- **Routing:** clean invoice → `text`; degraded scan (avg confidence 0.59,
  image region 32% of page) → `vision`, with reasons.
- **Latency:** median `process(invoice_doc())` ≈ 2 ms over 200 runs measured
  locally in the build workspace on shared CPU (means were higher under load;
  only the median is quoted). Geometry pipelines are cheap next to OCR/VLM
  calls, which is the point of routing.
- **Tests:** 25 unit tests, all passing, including empty-table, empty-doc,
  multi-page, adjacent-label, and high-confidence-never-corrected cases.

These are fixture numbers. They demonstrate the mechanics and catch
regressions; they are not a claim about arbitrary real-world documents.

## Tradeoffs

| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Input | OCR blocks (simulated) | run a real OCR/VLM | isolates the geometry/confidence logic; adapter surface is explicit and labelled |
| Reading order | band + column geometry | learned layout model | deterministic, explainable, no weights; fails gracefully on exotic layouts |
| Corrections | low-confidence only, logged | rewrite everything / never | high-confidence text is evidence; silent edits destroy auditability |
| Field extraction | label patterns + spatial neighbour | LLM extraction | free, fast, testable; patterns are the honest scope limit |
| Routing | signal-scored decision | always vision | vision cost should follow measured need, with reasons attached |
| Chunking | layout-aware, confidence-carrying | fixed-size windows | tables and sections survive; retrieval can filter noisy chunks |

## Production mapping

| Here | Production equivalent |
|---|---|
| Simulated OCR fixtures | Tesseract / cloud OCR / document-AI API emitting blocks + confidence |
| Geometric layout analysis | Layout model (e.g. LayoutLM-style) or vendor layout API, same output contract |
| Table grid inference | Table-structure model where ruling lines / merged cells matter |
| Label-pattern extraction | Schema-guided LLM extraction with the same field-level eval |
| Correction log | Human-review queue for low-confidence fields above a value threshold |
| Routing score | Cost/latency policy: text LLM default, VLM escalation, sampled QA |
| Chunk confidence | Retrieval filter / reranker feature; drop or flag low-confidence chunks |
| Fixture P/R/F1 | Labelled document set per document type, gated in CI |

## Security and data handling

- No network calls, no keys, no external assets in the Python package; the
  web demo loads only fonts and runs locally.
- Documents may contain PII (the fixtures use `.example` addresses and a
  placeholder phone number). In production, keep OCR output in your own
  boundary, redact before any LLM/VLM call, and log field values at the
  minimum level your audit needs.
- Corrections never overwrite raw text in the result: `Field.raw` and the
  correction log preserve the original OCR output.
- Routing reasons are returned with every decision, so cost escalation is
  auditable per document.

## Roadmap

- [ ] Real OCR adapter (Tesseract TSV / cloud OCR JSON) behind the same `Block` contract
- [ ] Merged-cell and multi-line cell handling in table inference
- [ ] Form checkbox / signature-region detection from image blocks
- [ ] Per-field confidence calibration against a larger labelled set
- [ ] Optional VLM escalation client honouring the routing decision
- [ ] Reading-order evaluation on multi-column pages with figures and captions

## Interview Q&A

**1. Why not send every page to a vision model?**
Cost, latency, and auditability. Most pages are clean text; geometry plus
confidence tells you which ones aren't. Doclens routes the clean invoice to
text and the degraded scan (avg confidence 0.59, large image region) to
vision, with reasons. Vision becomes an escalation path, not the default.

**2. How does reading order work for two columns?**
Full-width blocks split the page into bands. Inside a band, blocks are
clustered into columns by x-overlap; if columns overlap vertically, order is
column-major. Tables are inserted row-major as one unit so cells never get
column-split. Headers and footers are classified by position and pinned to
the ends.

**3. How do you handle OCR errors without corrupting good text?**
Corrections apply only below 0.75 confidence, from a small confusion model
(domain dictionary, 0/O, 1/l), and every correction is logged with the raw
token. A test asserts high-confidence text is never rewritten. Extracted
fields keep their raw source text and confidence for review.

**4. Label and value are in different columns — how is the field found?**
Spatially, not by reading order. A label-only block looks for the nearest
block to its right on the same row. Reading order would put a whole label
column before the value column; geometry doesn't have that problem. There's
a regression test for exactly this.

**5. How is extraction quality measured?**
Field-level precision/recall/F1 against hand-labelled gold, plus
reading-order pair accuracy. On the invoice fixture that's P 0.778 / R 1.000
/ F1 0.875 — precision is docked for two correct-but-unlabelled fields,
which I report rather than tune away. In production this becomes a labelled
set per document type, gated in CI.

## Repository layout

```text
src/doclens/   models.py layout.py table.py extract.py pipeline.py
               samples.py evaluation.py
tests/         25 unit tests (unittest, stdlib)
web/index.html self-contained interactive demo
demo.py        CLI demo over the three fixtures + evaluation
docs/          ARCHITECTURE.md, DECISIONS.md
```

## License

MIT — see `LICENSE`. Built by Om Durdi.
