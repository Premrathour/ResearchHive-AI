import re
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import UUID, uuid5

from app.rag.embeddings import Encoder, IndexUnavailable


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)).strip()


@dataclass(frozen=True)
class Chunk:
    id: UUID
    index: int
    page: int | None
    original: str

    @property
    def text(self) -> str:
        return clean(self.original)


def split_page(
    text: str, owner: UUID, page: int | None, encoder: Encoder, size: int, overlap: int
) -> Iterator[Chunk]:
    """Split on tokenizer offsets, preferring paragraph breaks in the last quarter."""
    budget = min(size - 2, encoder.limit)
    if budget <= overlap:
        raise IndexUnavailable("Overlap exceeds tokenizer capacity")
    tokens = encoder.offsets(text)
    start = index = 0
    while start < len(tokens):
        stop = min(start + budget, len(tokens))
        if stop < len(tokens):
            minimum = start + max(overlap + 1, 3 * budget // 4)
            for end in range(stop, minimum - 1, -1):
                if "\n\n" in text[tokens[end - 1][1] : tokens[end][0]].replace("\r", ""):
                    stop = end
                    break
        # A fresh substring may tokenize differently at a wordpiece boundary.
        while stop > start:
            original = text[tokens[start][0] : tokens[stop - 1][1]]
            length = len(encoder.offsets(clean(original)))
            if length <= budget:
                break
            stop -= max(1, length - budget)
        if stop <= start:
            raise IndexUnavailable("Cannot fit chunk in tokenizer budget")
        if clean(original):
            yield Chunk(uuid5(owner, f"{page}:{index}:{original}"), index, page, original)
            index += 1
        if stop == len(tokens):
            return
        start = max(start + 1, stop - overlap)
