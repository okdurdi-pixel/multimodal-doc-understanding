"""Simulated OCR samples. Coordinates/confidences are hand-authored to look
like OCR output (including realistic errors: "Inv0ice", "Tota1", a numeric
token read as "1,2O0.00"). They are NOT output of a real OCR engine, and
evaluation numbers computed on them measure this pipeline on these
fixtures only — see README."""
from __future__ import annotations

from .models import Block, Document


def invoice_doc() -> Document:
    b = [
        Block("h1", "ACME SUPPLIES LTD", 48, 28, 300, 48, 0.98, font_size=16),
        Block("h2", "Tax Invoice", 48, 52, 200, 62, 0.97, font_size=11),
        Block("f1", "Inv0ice No: INV-2024-1042", 380, 90, 560, 106, 0.62),
        Block("f2", "Invoice Date: 2024-11-03", 380, 110, 560, 126, 0.95),
        Block("f3", "Due Date: 2024-12-03", 380, 130, 560, 146, 0.94),
        Block("f4", "Bill To: Cedar Labs", 48, 90, 300, 106, 0.96),
        Block("f5", "Email: accounts@cedarlabs.example", 48, 110, 340, 126, 0.93),
        Block("f6", "Phone: +91 72040 00000", 48, 130, 300, 146, 0.91),
        # Table header + 3 rows, cells as separate OCR blocks.
        Block("t00", "Description", 48, 190, 260, 206, 0.97, kind_hint="table_cell"),
        Block("t01", "Qty", 300, 190, 340, 206, 0.96, kind_hint="table_cell"),
        Block("t02", "Unit Price", 380, 190, 470, 206, 0.96, kind_hint="table_cell"),
        Block("t03", "Amount", 490, 190, 560, 206, 0.97, kind_hint="table_cell"),
        Block("t10", "Analytics Suite", 48, 214, 260, 230, 0.95, kind_hint="table_cell"),
        Block("t11", "2", 300, 214, 340, 230, 0.98, kind_hint="table_cell"),
        Block("t12", "499.00", 380, 214, 470, 230, 0.97, kind_hint="table_cell"),
        Block("t13", "998.00", 490, 214, 560, 230, 0.96, kind_hint="table_cell"),
        Block("t20", "Support Plan", 48, 238, 260, 254, 0.94, kind_hint="table_cell"),
        Block("t21", "4", 300, 238, 340, 254, 0.97, kind_hint="table_cell"),
        Block("t22", "99.00", 380, 238, 470, 254, 0.95, kind_hint="table_cell"),
        Block("t23", "396.00", 490, 238, 560, 254, 0.95, kind_hint="table_cell"),
        Block("t30", "Training Day", 48, 262, 260, 278, 0.93, kind_hint="table_cell"),
        Block("t31", "1", 300, 262, 340, 278, 0.96, kind_hint="table_cell"),
        Block("t32", "399.00", 380, 262, 470, 278, 0.94, kind_hint="table_cell"),
        Block("t33", "399.00", 490, 262, 560, 278, 0.94, kind_hint="table_cell"),
        Block("s1", "Subtotal: $1,793.00", 380, 300, 560, 316, 0.95),
        Block("s2", "Tax (10%): $179.30", 380, 320, 560, 336, 0.92),
        Block("s3", "Tota1: $1,972.30", 380, 340, 560, 358, 0.58, font_size=13),
        Block("n1", "Payrnent terms: net 30 days. Late payrnent incurs 1.5% monthly interest.",
              48, 390, 560, 420, 0.66),
        Block("ft1", "Page 1 of 1 — Acme Supplies Ltd", 48, 748, 340, 762, 0.9),
    ]
    return Document("invoice-1042", b)


def report_doc() -> Document:
    """Two-column report: reading order must finish the left column first."""
    b = [
        Block("rh", "QUARTERLY OPERATIONS REVIEW", 48, 30, 420, 50, 0.98, font_size=15),
        Block("rt", "Executive Summary", 48, 84, 560, 104, 0.97, font_size=16),
        Block("l1", "Revenue grew for the third consecutive quarter, driven by enterprise renewals.",
              48, 124, 290, 168, 0.96),
        Block("l2", "Churn fell to 1.8 percent after the onboarding redesign shipped in August.",
              48, 178, 290, 222, 0.95),
        Block("l3", "Support response time improved from nine hours to under four hours.",
              48, 232, 290, 276, 0.94),
        Block("r1", "Risks remain concentrated in two supplier contracts renewing in January.",
              322, 124, 564, 168, 0.95),
        Block("r2", "Hiring is approved for three engineering roles in the Bangalore office.",
              322, 178, 564, 222, 0.96),
        Block("r3", "The next review will cover the annual planning assumptions in detail.",
              322, 232, 564, 276, 0.93),
        Block("rf", "Confidential — internal distribution only", 48, 748, 380, 762, 0.9),
    ]
    return Document("ops-review-q3", b)


def degraded_scan_doc() -> Document:
    """Low-confidence scan with a large image region: should route to vision/hybrid."""
    b = [
        Block("d1", "Scanned Agreement", 48, 84, 400, 108, 0.71, font_size=16),
        Block("d2", "This agreernent is rnade between the parties named below.", 48, 124, 560, 150, 0.55),
        Block("d3", "The custorner agrees to the payrnent schedule in appendix A.", 48, 160, 560, 186, 0.58),
        Block("d4", "Signature and company seal appear in the image region.", 48, 196, 560, 222, 0.62),
        Block("img1", "[image: signature + seal]", 48, 260, 560, 560, 0.40, kind_hint="image"),
        Block("d5", "Date: 2024-10-01", 48, 600, 300, 620, 0.68),
    ]
    return Document("degraded-agreement", b)


SAMPLES = [invoice_doc, report_doc, degraded_scan_doc]

# Hand-labelled expected fields for the invoice fixture (evaluation ground truth).
INVOICE_GOLD = {
    "invoice_number": "INV-2024-1042",
    "invoice_date": "2024-11-03",
    "due_date": "2024-12-03",
    "email": "accounts@cedarlabs.example",
    "subtotal": "$1793.00",
    "tax": "$179.30",
    "total": "$1972.30",
}
REPORT_READING_ORDER = ["rh", "rt", "l1", "l2", "l3", "r1", "r2", "r3", "rf"]
