#!/usr/bin/env python3
"""Doclens demo over simulated-OCR fixtures (labelled as such in output)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from doclens import degraded_scan_doc, invoice_doc, process, report_doc, run_evaluation  # noqa: E402


def show(doc) -> None:
    r = process(doc)
    print(f"\n=== {r.document_id} (source: {r.source}) layout={r.layout} confidence={r.confidence}")
    print("reading order:", " -> ".join(f"{cb.block.id}[{cb.role}]" for cb in r.ordered))
    for t in r.tables:
        print(f"table {t.n_rows}x{t.n_cols} header={t.header}")
        print(t.to_markdown())
        print("amount column total:", t.column_totals(3))
    for f in r.fields:
        print(f"field {f.name} = {f.value} (conf {f.confidence}, from {f.source_block}"
              f"{', corrected' if f.corrected else ''})")
    for c in r.corrections:
        print(f"correction {c.block_id}: {c.raw!r} -> {c.corrected!r} ({c.reason})")
    for ch in r.chunks:
        print(f"{ch.id} [{ch.kind}] heading={ch.heading!r} conf={ch.avg_confidence} "
              f"chars={len(ch.text)}: {ch.text[:110].replace(chr(10), ' | ')}")
    print(f"routing: {r.routing.route} cost_units={r.routing.relative_cost_units} "
          f"reasons={r.routing.reasons}")


def main() -> None:
    print("Doclens demo — input is simulated OCR blocks, not a real OCR engine")
    for make in (invoice_doc, report_doc, degraded_scan_doc):
        show(make())
    print("\nEvaluation:", run_evaluation())


if __name__ == "__main__":
    main()
