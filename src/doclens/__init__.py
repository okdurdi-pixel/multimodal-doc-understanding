"""Doclens — document-understanding pipeline over (simulated) OCR blocks:
layout analysis and reading order, table grid inference, key-value
extraction with OCR-confidence correction, layout-aware RAG chunking,
text/vision routing, and field-level evaluation. No OCR or VLM runs here."""
from .evaluation import evaluate_fields, reading_order_accuracy, run_evaluation
from .extract import confidence_report, correct_block, extract_fields
from .layout import classify, detect_columns, layout_summary, reading_order
from .models import Block, Chunk, Document, Field
from .pipeline import chunk_document, process, route_document
from .samples import degraded_scan_doc, invoice_doc, report_doc
from .table import extract_table

__version__ = "0.1.0"
__all__ = ["evaluate_fields", "reading_order_accuracy", "run_evaluation",
           "confidence_report", "correct_block", "extract_fields", "classify",
           "detect_columns", "layout_summary", "reading_order", "Block",
           "Chunk", "Document", "Field", "chunk_document", "process",
           "route_document", "degraded_scan_doc", "invoice_doc", "report_doc",
           "extract_table"]
