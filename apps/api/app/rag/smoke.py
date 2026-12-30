"""Optional CPU integration check. Never download model files."""

import argparse
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.config import Settings
from app.rag.chunks import split_page
from app.rag.embeddings import DIMENSION, BGEEncoder, IndexUnavailable


def synthetic_model(directory: str):
    """Small random WordPiece fixture for exercising the CPU stack without pretrained weights."""
    import torch
    from sentence_transformers import SentenceTransformer
    from transformers import BertConfig, BertModel, BertTokenizer

    torch.manual_seed(5)
    vocab = Path(directory) / "vocab.txt"
    words = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", "embedding", "##s", "query"]
    vocab.write_text("\n".join(words), encoding="utf-8")
    BertTokenizer(vocab=str(vocab), model_max_length=128).save_pretrained(directory)
    cfg = BertConfig(
        hidden_size=DIMENSION,
        intermediate_size=512,
        num_attention_heads=6,
        num_hidden_layers=1,
        max_position_embeddings=128,
        vocab_size=len(words),
    )
    BertModel(cfg).save_pretrained(directory)
    return SentenceTransformer(
        directory, device="cpu", local_files_only=True, model_kwargs={"use_safetensors": True}
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", help="Use a small random CPU fixture")
    args = parser.parse_args()
    settings = Settings()
    encoder = BGEEncoder(settings)
    with TemporaryDirectory() as directory:
        if args.synthetic:
            encoder.model = synthetic_model(directory)
        label = "synthetic (random weights)" if args.synthetic else settings.embedding_model
        chunks = list(split_page("embeddings " * 600, uuid4(), 1, encoder, 512, 64))
        if len(chunks) < 2 or any(len(encoder.offsets(c.text)) > encoder.limit for c in chunks):
            raise SystemExit("Tokenizer budget check failed")
        vectors = encoder.documents([c.text for c in chunks])
        vectors.append(encoder.query("query"))
        if len(vectors) != len(chunks) + 1 or any(
            len(v) != DIMENSION or not math.isclose(math.hypot(*v), 1) for v in vectors
        ):
            raise SystemExit("Invalid normalized embeddings")
        print(f"CPU smoke passed for {label}: {len(chunks)} chunks, {DIMENSION} dimensions")


if __name__ == "__main__":
    try:
        main()
    except IndexUnavailable as exc:
        raise SystemExit(str(exc)) from None
