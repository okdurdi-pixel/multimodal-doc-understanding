"""Field-level extraction evaluation: precision / recall / F1 against
hand-labelled gold fields, plus reading-order accuracy on the report
fixture. Numbers describe these fixtures only."""
from __future__ import annotations

from dataclasses import dataclass

from .models import Document, Field
from .pipeline import process
from .samples import INVOICE_GOLD, REPORT_READING_ORDER, invoice_doc, report_doc


@dataclass
class FieldEval:
    precision: float
    recall: float
    f1: float
    correct: list[str]
    wrong: list[str]
    missing: list[str]
    spurious: list[str]


def evaluate_fields(predicted: list[Field], gold: dict[str, str]) -> FieldEval:
    pred = {f.name: f.value for f in predicted}
    correct = [k for k in gold if pred.get(k) == gold[k]]
    wrong = [k for k in gold if k in pred and pred[k] != gold[k]]
    missing = [k for k in gold if k not in pred]
    spurious = [k for k in pred if k not in gold]
    precision = len(correct) / len(pred) if pred else 0.0
    recall = len(correct) / len(gold) if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return FieldEval(round(precision, 3), round(recall, 3), round(f1, 3),
                     correct, wrong, missing, spurious)


def reading_order_accuracy(doc: Document, gold_order: list[str]) -> float:
    """Fraction of adjacent gold pairs preserved in predicted order."""
    result = process(doc)
    pos = {cb.block.id: i for i, cb in enumerate(result.ordered)}
    pairs = [(gold_order[i], gold_order[i + 1]) for i in range(len(gold_order) - 1)]
    kept = sum(1 for a, b in pairs if a in pos and b in pos and pos[a] < pos[b])
    return kept / len(pairs) if pairs else 0.0


def run_evaluation() -> dict:
    invoice = process(invoice_doc())
    field_eval = evaluate_fields(invoice.fields, INVOICE_GOLD)
    return {
        "field_precision": field_eval.precision,
        "field_recall": field_eval.recall,
        "field_f1": field_eval.f1,
        "correct_fields": field_eval.correct,
        "wrong_fields": field_eval.wrong,
        "missing_fields": field_eval.missing,
        "spurious_fields": field_eval.spurious,
        "reading_order_accuracy": reading_order_accuracy(report_doc(), REPORT_READING_ORDER),
        "note": "simulated-OCR fixtures, hand-labelled; not a real-world benchmark",
    }
