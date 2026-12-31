"""Fixed evidence and independently labelled claim checks. No external data."""

import hashlib
from pathlib import Path
from typing import Literal, Self

import pymupdf
from pydantic import BaseModel, ConfigDict, model_validator

DATA = Path(__file__).parent / "datasets/custom-v1.json"
LABELS = ("supported", "contradicted", "insufficient_evidence")


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    category: str
    question: str
    relevant: list[str]
    expected_findings: list[str]
    expected_citations: list[str]
    claim: str
    verification_evidence: list[str]
    label: Literal["supported", "contradicted", "insufficient_evidence"]
    conflicts: list[str]


class Dataset(BaseModel):
    version: str
    documents: dict[str, list[str]]
    cases: list[Case]

    @property
    def pages(self) -> dict[str, str]:
        return {
            f"{doc}:{i}": text
            for doc, pages in self.documents.items()
            for i, text in enumerate(pages, 1)
        }

    @model_validator(mode="after")
    def validate_cases(self) -> Self:
        if len({c.id for c in self.cases}) != len(self.cases):
            raise ValueError("Duplicate case ID")
        for c in self.cases:
            if (
                not c.verification_evidence
                or not set(c.relevant + c.verification_evidence) <= set(self.pages)
                or not set(c.expected_citations) <= set(c.relevant)
                or not set(c.conflicts) <= set(c.verification_evidence)
                or bool(c.conflicts) != (c.label == "contradicted")
                or len(c.expected_findings) != len(c.expected_citations)
            ):
                raise ValueError(f"Invalid labels for {c.id}")
        return self


def load() -> tuple[Dataset, str]:
    raw = DATA.read_bytes().replace(b"\r\n", b"\n")
    return Dataset.model_validate_json(raw), hashlib.sha256(raw).hexdigest()


def pdf(name: str, pages: list[str]) -> bytes:
    with pymupdf.open() as doc:
        doc.set_metadata({"title": name})
        for text in pages:
            if doc.new_page().insert_textbox((35, 35, 550, 800), text, fontsize=10) < 0:
                raise ValueError("Page overflow")
        return doc.tobytes(no_new_id=True)
