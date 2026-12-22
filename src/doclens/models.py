"""Core types. Input is *simulated OCR*: blocks with coordinates and
per-block confidence, as an OCR engine (Tesseract, a cloud OCR API, a VLM)
would emit. No OCR or vision model runs in this repo, and nothing here
claims otherwise — the pipeline starts where OCR output ends."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Block:
    id: str
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    confidence: float = 0.95  # OCR confidence 0..1
    page: int = 1
    font_size: float = 11.0
    kind_hint: str = "text"  # text|heading|table_cell|image|unknown (engine hint, may be wrong)

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Document:
    id: str
    blocks: list[Block]
    page_width: float = 612.0   # US Letter points
    page_height: float = 792.0
    source: str = "simulated-ocr"  # honest label; real OCR would name the engine

    def pages(self) -> list[int]:
        return sorted({b.page for b in self.blocks})

    def blocks_on(self, page: int) -> list[Block]:
        return [b for b in self.blocks if b.page == page]


@dataclass
class Field:
    name: str
    value: str
    confidence: float
    source_block: str
    raw: str = ""
    corrected: bool = False


@dataclass
class Chunk:
    id: str
    text: str
    kind: str  # "section" | "table" | "kv"
    page: int
    heading: str = ""
    block_ids: list[str] = field(default_factory=list)
    avg_confidence: float = 1.0
