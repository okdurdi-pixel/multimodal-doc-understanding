"""Table structure extraction from cell coordinates.

Rows are inferred by vertical overlap, columns by horizontal overlap with
the running column span. Cells that fall in the same row/column slot are
merged in x order; empty slots stay empty strings so the grid shape is
preserved for downstream consumers. No ruling-line detection is claimed —
input cells come from the (simulated) OCR block stream.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Block


@dataclass
class TableGrid:
    rows: list[list[str]]
    header: list[str] | None
    cell_confidences: list[list[float]]
    page: int

    @property
    def n_rows(self) -> int:
        return len(self.rows)

    @property
    def n_cols(self) -> int:
        return len(self.rows[0]) if self.rows else 0

    def to_markdown(self) -> str:
        if not self.rows:
            return ""
        lines = ["| " + " | ".join(self.rows[0]) + " |",
                 "|" + "---|" * self.n_cols]
        lines += ["| " + " | ".join(r) + " |" for r in self.rows[1:]]
        return "\n".join(lines)

    def column_totals(self, col: int) -> float | None:
        """Sum a numeric column (skipping header); None if any cell non-numeric."""
        total = 0.0
        for row in self.rows[1:]:
            raw = row[col].replace(",", "").replace("$", "").strip()
            try:
                total += float(raw)
            except ValueError:
                return None
        return round(total, 2)


def _overlap_ratio(a0: float, a1: float, b0: float, b1: float) -> float:
    overlap = max(0.0, min(a1, b1) - max(a0, b0))
    return overlap / max(1.0, min(a1 - a0, b1 - b0))


def extract_table(cells: list[Block], page: int = 1) -> TableGrid:
    if not cells:
        return TableGrid([], None, [], page)
    # Rows: group by vertical overlap with the row's y-span.
    row_groups: list[list[Block]] = []
    row_spans: list[tuple[float, float]] = []
    for cell in sorted(cells, key=lambda b: (b.cy, b.x0)):
        placed = False
        for i, (y0, y1) in enumerate(row_spans):
            if _overlap_ratio(cell.y0, cell.y1, y0, y1) > 0.5:
                row_groups[i].append(cell)
                row_spans[i] = (min(y0, cell.y0), max(y1, cell.y1))
                placed = True
                break
        if not placed:
            row_groups.append([cell])
            row_spans.append((cell.y0, cell.y1))
    row_order = sorted(range(len(row_groups)), key=lambda i: row_spans[i][0])
    row_groups = [row_groups[i] for i in row_order]
    # Columns: cluster all cells by horizontal overlap.
    col_spans: list[tuple[float, float]] = []
    col_of: dict[str, int] = {}
    for cell in sorted(cells, key=lambda b: b.x0):
        placed = False
        for i, (x0, x1) in enumerate(col_spans):
            if _overlap_ratio(cell.x0, cell.x1, x0, x1) > 0.4:
                col_of[cell.id] = i
                col_spans[i] = (min(x0, cell.x0), max(x1, cell.x1))
                placed = True
                break
        if not placed:
            col_of[cell.id] = len(col_spans)
            col_spans.append((cell.x0, cell.x1))
    col_order = sorted(range(len(col_spans)), key=lambda i: col_spans[i][0])
    remap = {old: new for new, old in enumerate(col_order)}
    n_cols = len(col_spans)
    rows: list[list[str]] = []
    confs: list[list[float]] = []
    for group in row_groups:
        row = [""] * n_cols
        conf = [0.0] * n_cols
        for cell in sorted(group, key=lambda b: b.x0):
            c = remap[col_of[cell.id]]
            row[c] = f"{row[c]} {cell.text}".strip() if row[c] else cell.text
            conf[c] = max(conf[c], cell.confidence)
        rows.append(row)
        confs.append(conf)
    header = rows[0] if rows and any(not _is_number(v) for v in rows[0] if v) else None
    return TableGrid(rows, header, confs, page)


def _is_number(text: str) -> bool:
    try:
        float(text.replace(",", "").replace("$", "").strip())
        return True
    except ValueError:
        return False
