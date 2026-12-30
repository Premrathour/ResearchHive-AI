"""CPU encoders. Model downloads are deliberately outside the request path."""

import hashlib
import math
import re
from functools import cached_property
from typing import Protocol

from app.config import Settings

DIMENSION = 384
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class IndexUnavailable(Exception):
    pass


class Encoder(Protocol):
    @property
    def limit(self) -> int: ...
    def offsets(self, text: str) -> list[tuple[int, int]]: ...
    def documents(self, texts: list[str]) -> list[list[float]]: ...
    def query(self, text: str) -> list[float]: ...


def normalize(vector: list[float]) -> list[float]:
    length = math.hypot(*vector)
    if len(vector) != DIMENSION or not math.isfinite(length) or length == 0:
        raise IndexUnavailable("Invalid embedding dimension or norm")
    return [value / length for value in vector]


class MockEncoder:
    """Deterministic token overlap baseline, never presented as semantic inference."""

    limit = 510

    def offsets(self, text: str) -> list[tuple[int, int]]:
        return [match.span() for match in re.finditer(r"\w+|[^\w\s]", text)]

    def query(self, text: str) -> list[float]:
        vector = [0.0] * DIMENSION
        for word in re.findall(r"\w+", text.casefold()) or [text]:
            digest = hashlib.blake2s(word.encode(), digest_size=4).digest()
            vector[int.from_bytes(digest) % DIMENSION] += 1
        return normalize(vector)

    def documents(self, texts: list[str]) -> list[list[float]]:
        return [self.query(text) for text in texts]


class BGEEncoder:
    def __init__(self, settings: Settings):
        self.settings = settings

    @cached_property
    def model(self):
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(
                self.settings.embedding_model,
                device=self.settings.embedding_device,
                local_files_only=True,
                trust_remote_code=False,
                model_kwargs={"use_safetensors": True},
            )
        except Exception:
            raise IndexUnavailable("Install the bge extra and cache BGE weights first") from None
        if model.get_sentence_embedding_dimension() != DIMENSION or not model.tokenizer.is_fast:
            raise IndexUnavailable("BGE requires a 384-dimensional model and fast tokenizer")
        return model

    @property
    def limit(self) -> int:
        tokenizer = self.model.tokenizer
        special = tokenizer.num_special_tokens_to_add(pair=False)
        return (
            min(self.settings.chunk_size, self.model.max_seq_length, tokenizer.model_max_length)
            - special
        )

    def offsets(self, text: str) -> list[tuple[int, int]]:
        return self.model.tokenizer(
            text,
            add_special_tokens=False,
            truncation=False,
            return_offsets_mapping=True,
            verbose=False,
        )["offset_mapping"]

    def documents(self, texts: list[str]) -> list[list[float]]:
        try:
            rows = self.model.encode(
                texts,
                batch_size=self.settings.embedding_batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            return [normalize(row.tolist()) for row in rows]
        except IndexUnavailable:
            raise
        except Exception:
            raise IndexUnavailable("CPU encoding failed") from None

    def query(self, text: str) -> list[float]:
        prefixed = QUERY_PREFIX + text
        offsets = self.offsets(prefixed)
        tokenizer = self.model.tokenizer
        max_input = min(self.model.max_seq_length, tokenizer.model_max_length)
        if len(offsets) + tokenizer.num_special_tokens_to_add(pair=False) > max_input:
            raise ValueError("Query exceeds BGE's token limit")
        return self.documents([prefixed])[0]
