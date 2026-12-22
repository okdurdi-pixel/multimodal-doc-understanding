"""Layout analysis over OCR blocks: header/footer/heading classification,
column detection, and reading order.

Reading order algorithm: full-width blocks (spanning >60% of page width)
act as horizontal separators that split the page into bands. Inside a band,
blocks are clustered into columns by x-overlap; if two or more columns
overlap vertically, order is column-major (finish left column, then right),
otherwise top-to-bottom. This handles the common two-column report and the
single-column invoice without a learned model.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Block, Document

HEADER_BAND = 64.0   # points from top edge
FOOTER_BAND = 64.0   # points from bottom edge
FULL_WIDTH_RATIO = 0.60


@dataclass
class ClassifiedBlock:
    block: Block
    role: str  # header|footer|heading|body|table_cell|image
    column: int = 0


def classify(block: Block, doc: Document) -> str:
    if block.kind_hint == "image":
        return "image"
    if block.kind_hint == "table_cell":
        return "table_cell"
    if block.y1 <= HEADER_BAND:
        return "header"
    if block.y0 >= doc.page_height - FOOTER_BAND:
        return "footer"
    if block.font_size >= 14 or (block.text.isupper() and 0 < len(block.text) <= 60
                                 and block.font_size >= 12):
        return "heading"
    if block.kind_hint == "heading":
        return "heading"
    return "body"


def _x_overlap(a: Block, b: Block) -> float:
    return max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0))


def detect_columns(blocks: list[Block]) -> list[list[Block]]:
    """Cluster blocks into columns by horizontal overlap with column span."""
    columns: list[list[Block]] = []
    spans: list[tuple[float, float]] = []
    for b in sorted(blocks, key=lambda b: (b.x0, b.y0)):
        placed = False
        for i, (sx0, sx1) in enumerate(spans):
            overlap = max(0.0, min(b.x1, sx1) - max(b.x0, sx0))
            if overlap > 0.4 * min(b.width, sx1 - sx0):
                columns[i].append(b)
                spans[i] = (min(sx0, b.x0), max(sx1, b.x1))
                placed = True
                break
        if not placed:
            columns.append([b])
            spans.append((b.x0, b.x1))
    order = sorted(range(len(columns)), key=lambda i: spans[i][0])
    return [columns[i] for i in order]


def _columns_overlap_vertically(columns: list[list[Block]]) -> bool:
    if len(columns) < 2:
        return False
    ranges = [(min(b.y0 for b in c), max(b.y1 for b in c)) for c in columns]
    for i in range(len(ranges)):
        for j in range(i + 1, len(ranges)):
            if min(ranges[i][1], ranges[j][1]) - max(ranges[i][0], ranges[j][0]) > 20:
                return True
    return False


def reading_order(doc: Document) -> list[ClassifiedBlock]:
    """Headers first, then body in reading order, then footers, per page."""
    out: list[ClassifiedBlock] = []
    for page in doc.pages():
        blocks = doc.blocks_on(page)
        classified = [(b, classify(b, doc)) for b in blocks]
        headers = sorted([b for b, r in classified if r == "header"], key=lambda b: (b.y0, b.x0))
        footers = sorted([b for b, r in classified if r == "footer"], key=lambda b: (b.y0, b.x0))
        body = [(b, r) for b, r in classified if r not in ("header", "footer", "table_cell")]
        table_cells = sorted([b for b, r in classified if r == "table_cell"],
                             key=lambda b: (b.y0, b.x0))
        role_of = {b.id: r for b, r in body}
        # Split body into bands at full-width blocks.
        full = sorted([b for b, _ in body if b.width > FULL_WIDTH_RATIO * doc.page_width],
                      key=lambda b: b.y0)
        bands: list[list[Block]] = []
        separators: list[Block] = []
        remaining = [b for b, _ in body if b not in full]
        cursor = -1.0
        for sep in full:
            bands.append([b for b in remaining if cursor < b.cy < sep.cy])
            separators.append(sep)
            cursor = sep.cy
        bands.append([b for b in remaining if b.cy > cursor])
        ordered: list[tuple[Block, int]] = []
        for i, band in enumerate(bands):
            if band:
                columns = detect_columns(band)
                if _columns_overlap_vertically(columns):
                    for ci, col in enumerate(columns):
                        ordered += [(b, ci) for b in sorted(col, key=lambda b: (b.y0, b.x0))]
                else:
                    ordered += [(b, 0) for b in sorted(band, key=lambda b: (b.y0, b.x0))]
            if i < len(separators):
                ordered.append((separators[i], 0))
        if table_cells:
            # Tables read row-major as one unit, inserted where the table
            # starts vertically — never column-split cell by cell.
            top = min(b.y0 for b in table_cells)
            idx = sum(1 for b, _ in ordered if b.cy < top)
            ordered[idx:idx] = [(b, 0) for b in table_cells]
            role_of.update({b.id: "table_cell" for b in table_cells})
        out += [ClassifiedBlock(b, "header") for b in headers]
        out += [ClassifiedBlock(b, role_of[b.id], col) for b, col in ordered]
        out += [ClassifiedBlock(b, "footer") for b in footers]
    return out


def layout_summary(doc: Document) -> dict:
    ordered = reading_order(doc)
    roles: dict[str, int] = {}
    for cb in ordered:
        roles[cb.role] = roles.get(cb.role, 0) + 1
    return {"pages": len(doc.pages()), "blocks": len(doc.blocks), "roles": roles,
            "columns": max((cb.column for cb in ordered), default=0) + 1}
