"""Key-value / form-field extraction and OCR-confidence handling.

Confidence policy: high-confidence text is never rewritten. Low-confidence
tokens (< 0.75) get conservative, logged corrections from a small confusion
model (0/O, 1/l, rn/m, plus a domain dictionary); every correction is
returned alongside the raw text so a reviewer can audit or revert it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .layout import ClassifiedBlock
from .models import Block, Field

LOW_CONFIDENCE = 0.75
DOMAIN_WORDS = {
    "inv0ice": "invoice", "invo1ce": "invoice", "tota1": "total", "am0unt": "amount",
    "subtota1": "subtotal", "payrnent": "payment", "custorner": "customer",
    "addre55": "address", "nurnber": "number", "ba1ance": "balance",
    "quant1ty": "quantity", "pr1ce": "price", "descr1ption": "description",
}


@dataclass
class Correction:
    block_id: str
    raw: str
    corrected: str
    reason: str


def correct_block(block: Block) -> tuple[str, list[Correction]]:
    """Return (possibly corrected text, corrections). No-op at high confidence."""
    if block.confidence >= LOW_CONFIDENCE:
        return block.text, []
    corrections: list[Correction] = []
    out_tokens: list[str] = []
    for token in block.text.split(" "):
        low = token.lower().strip(".,:;")
        if low in DOMAIN_WORDS:
            fixed = DOMAIN_WORDS[low]
            if token[:1].isupper():
                fixed = fixed.capitalize()
            suffix = token[len(token.rstrip(".,:;")):]
            fixed = fixed + suffix
            corrections.append(Correction(block.id, token, fixed, "domain dictionary (low confidence)"))
            out_tokens.append(fixed)
        elif re.fullmatch(r"[A-Za-z]*[01][A-Za-z]+", token):
            fixed = token.replace("0", "o").replace("1", "l")
            corrections.append(Correction(block.id, token, fixed, "digit/letter confusion in alphabetic token"))
            out_tokens.append(fixed)
        elif re.fullmatch(r"[\dOoIl.,$]+", token) and any(c.isdigit() for c in token):
            fixed = token.replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
            if fixed != token:
                corrections.append(Correction(block.id, token, fixed, "letter/digit confusion in numeric token"))
            out_tokens.append(fixed)
        else:
            out_tokens.append(token)
    return " ".join(out_tokens), corrections


# field name -> label patterns (matched case-insensitively, colon optional)
FIELD_LABELS: dict[str, list[str]] = {
    "invoice_number": [r"invoice\s*(?:no\.?|number|#)"],
    "invoice_date": [r"invoice\s*date", r"^date"],
    "due_date": [r"due\s*date"],
    "subtotal": [r"subtotal"],
    "tax": [r"(?:tax|vat|gst)(?:\s*\(\d+%\))?"],
    "total": [r"(?<![a-z])(?:grand\s*)?total(?:\s*due)?", r"amount\s*due", r"balance\s*due"],
    "email": [r"e-?mail"],
    "phone": [r"phone", r"tel"],
    "customer": [r"(?:bill\s*to|customer|client)"],
    "vendor": [r"(?:from|vendor|seller)"],
}
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
AMOUNT_RE = re.compile(r"[$€₹]?\s*[\d,]+\.\d{2}")
DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")


def _normalise(name: str, value: str) -> str:
    value = value.strip().strip(":").strip()
    if name in ("subtotal", "tax", "total"):
        m = AMOUNT_RE.search(value.replace("O", "0"))
        return m.group(0).replace(",", "").replace(" ", "") if m else value
    if name in ("invoice_date", "due_date"):
        m = DATE_RE.search(value)
        return m.group(1) if m else value
    if name == "email":
        m = EMAIL_RE.search(value)
        return m.group(0) if m else value
    return value


def extract_fields(ordered: list[ClassifiedBlock]) -> tuple[list[Field], list[Correction]]:
    """Extract labelled fields from reading-ordered blocks.

    Handles "Label: value" in one block and label/value in adjacent blocks
    (common in two-column forms where OCR splits the pair).
    """
    fields: list[Field] = []
    corrections: list[Correction] = []
    seen: set[str] = set()
    texts: list[tuple[ClassifiedBlock, str]] = []
    for cb in ordered:
        if cb.role in ("header", "footer", "image"):
            continue
        text, corr = correct_block(cb.block)
        corrections += corr
        texts.append((cb, text))
    for _i, (cb, text) in enumerate(texts):
        for name, patterns in FIELD_LABELS.items():
            if name in seen:
                continue
            for pat in patterns:
                m = re.search(rf"{pat}\s*:\s*(.+)$", text, re.IGNORECASE)
                if m and m.group(1).strip():
                    fields.append(Field(name, _normalise(name, m.group(1)),
                                        cb.block.confidence, cb.block.id,
                                        raw=cb.block.text, corrected=text != cb.block.text))
                    seen.add(name)
                    break
                # Label alone in this block: value is the spatial neighbour
                # to its right on the same row (reading order may place a
                # whole label column before the value column).
                if re.fullmatch(rf"{pat}\s*:?", text.strip(), re.IGNORECASE):
                    neighbours = [(o, t) for o, t in texts
                                  if o.block.page == cb.block.page
                                  and o.block.x0 >= cb.block.x1 - 2
                                  and min(o.block.y1, cb.block.y1) - max(o.block.y0, cb.block.y0) > 0]
                    if not neighbours:
                        continue
                    ncb, ntext = min(neighbours, key=lambda o: o[0].block.x0)
                    fields.append(Field(name, _normalise(name, ntext),
                                        min(cb.block.confidence, ncb.block.confidence),
                                        ncb.block.id, raw=ncb.block.text))
                    seen.add(name)
                    break
    # Bare email anywhere is still an email field.
    if "email" not in seen:
        for cb, text in texts:
            m = EMAIL_RE.search(text)
            if m:
                fields.append(Field("email", m.group(0), cb.block.confidence, cb.block.id, raw=cb.block.text))
                break
    return fields, corrections


def confidence_report(blocks: list[Block]) -> dict:
    if not blocks:
        return {"avg": 0.0, "low_fraction": 0.0, "min": 0.0, "low_blocks": []}
    confs = [b.confidence for b in blocks]
    low = [b.id for b in blocks if b.confidence < LOW_CONFIDENCE]
    return {"avg": round(sum(confs) / len(confs), 3),
            "low_fraction": round(len(low) / len(blocks), 3),
            "min": min(confs), "low_blocks": low}
