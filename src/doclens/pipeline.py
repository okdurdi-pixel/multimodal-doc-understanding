"""Chunking by layout for RAG, VLM/LLM routing, and the full pipeline."""
from __future__ import annotations
from dataclasses import dataclass, field

from .extract import Correction, confidence_report, correct_block, extract_fields
from .layout import ClassifiedBlock, layout_summary, reading_order
from .models import Chunk, Document, Field
from .table import TableGrid, extract_table


def chunk_document(ordered: list[ClassifiedBlock], tables: list[TableGrid],
                   max_chars: int = 900) -> list[Chunk]:
    """Layout-aware chunks: a heading starts a section, tables stay whole,
    headers/footers are dropped, and every chunk carries its heading and
    mean OCR confidence so retrieval can filter or down-weight noisy text."""
    chunks: list[Chunk] = []
    heading = ""
    buf: list[ClassifiedBlock] = []

    def flush():
        if not buf:
            return
        text = "\n".join(correct_block(cb.block)[0] for cb in buf)
        prefix = f"[{heading}] " if heading else ""
        # Split oversized sections on block boundaries, keeping the heading.
        parts: list[list[ClassifiedBlock]] = [[]]
        size = 0
        for cb in buf:
            if size + len(cb.block.text) > max_chars and parts[-1]:
                parts.append([]); size = 0
            parts[-1].append(cb); size += len(cb.block.text) + 1
        for part in parts:
            chunks.append(Chunk(
                id=f"chunk-{len(chunks) + 1}", kind="section", page=part[0].block.page,
                heading=heading,
                text=prefix + "\n".join(correct_block(cb.block)[0] for cb in part),
                block_ids=[cb.block.id for cb in part],
                avg_confidence=round(sum(cb.block.confidence for cb in part) / len(part), 3)))
        buf.clear()

    for cb in ordered:
        if cb.role in ("header", "footer", "image", "table_cell"):
            continue
        if cb.role == "heading":
            flush()
            heading = correct_block(cb.block)[0]
            continue
        buf.append(cb)
    flush()
    for table in tables:
        if table.rows:
            flat = [c for row in table.cell_confidences for c in row if c > 0]
            chunks.append(Chunk(
                id=f"chunk-{len(chunks) + 1}", kind="table", page=table.page,
                heading=heading, text=table.to_markdown(),
                avg_confidence=round(sum(flat) / len(flat), 3) if flat else 0.0))
    return chunks


@dataclass
class RoutingDecision:
    route: str  # "text" | "vision" | "hybrid"
    reasons: list[str]
    # Relative cost units defined here (text=1/page baseline). These are
    # planning units for comparing routes, not prices from any provider.
    relative_cost_units: float


def route_document(doc: Document, tables: list[TableGrid]) -> RoutingDecision:
    """Decide text-LLM vs vision-model processing from measurable signals.

    Vision is expensive and slow; text is cheap but blind to layout the OCR
    already lost. Route to vision only when OCR confidence is poor, images
    carry content, or table structure is dense enough that cell geometry
    alone is likely to mislead.
    """
    if not doc.blocks:
        return RoutingDecision("text", ["no blocks to process"], 1.0)
    report = confidence_report(doc.blocks)
    reasons: list[str] = []
    image_blocks = [b for b in doc.blocks if b.kind_hint == "image"]
    image_area = sum(b.width * b.height for b in image_blocks)
    page_area = doc.page_width * doc.page_height * max(1, len(doc.pages()))
    image_ratio = image_area / page_area if page_area else 0.0
    table_cells = sum(t.n_rows * t.n_cols for t in tables)
    score = 0
    if report["avg"] < 0.80:
        score += 2; reasons.append(f"avg OCR confidence {report['avg']} < 0.80")
    if report["low_fraction"] > 0.25:
        score += 2; reasons.append(f"{report['low_fraction']:.0%} of blocks below 0.75 confidence")
    if image_ratio > 0.15:
        score += 2; reasons.append(f"images cover {image_ratio:.0%} of page area")
    if table_cells > 60:
        score += 1; reasons.append(f"dense table structure ({table_cells} cells)")
    if not reasons:
        reasons.append(f"avg OCR confidence {report['avg']}, no significant image content")
    if score >= 4:
        return RoutingDecision("vision", reasons, 8.0)
    if score >= 2:
        return RoutingDecision("hybrid", reasons + ["text extraction + vision check on low-confidence pages"], 3.5)
    return RoutingDecision("text", reasons, 1.0)


@dataclass
class PipelineResult:
    document_id: str
    source: str
    layout: dict
    ordered: list[ClassifiedBlock]
    tables: list[TableGrid]
    fields: list[Field]
    corrections: list[Correction]
    chunks: list[Chunk]
    routing: RoutingDecision
    confidence: dict = field(default_factory=dict)


def process(doc: Document) -> PipelineResult:
    ordered = reading_order(doc)
    tables: list[TableGrid] = []
    for page in doc.pages():
        cells = [cb.block for cb in ordered if cb.role == "table_cell" and cb.block.page == page]
        if cells:
            tables.append(extract_table(cells, page))
    fields, corrections = extract_fields(ordered)
    return PipelineResult(
        document_id=doc.id, source=doc.source, layout=layout_summary(doc),
        ordered=ordered, tables=tables, fields=fields, corrections=corrections,
        chunks=chunk_document(ordered, tables),
        routing=route_document(doc, tables),
        confidence=confidence_report(doc.blocks))
