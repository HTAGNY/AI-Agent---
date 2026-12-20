"""Deterministic paragraph-aware text chunking."""
import re

def chunk_text(text: str, max_chars: int = 1000, overlap_paragraphs: int = 1) -> list[str]:
    if max_chars < 100:
        raise ValueError("max_chars doit être supérieur ou égal à 100.")
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if current:
                chunks.append("\n\n".join(current)); current=[]; current_len=0
            for start in range(0, len(paragraph), max_chars):
                piece = paragraph[start:start + max_chars].strip()
                if piece: chunks.append(piece)
            continue
        extra = len(paragraph) + (2 if current else 0)
        if current and current_len + extra > max_chars:
            chunks.append("\n\n".join(current))
            carry = current[-overlap_paragraphs:] if overlap_paragraphs else []
            current = carry[:]
            current_len = sum(map(len, current)) + max(0, len(current)-1)*2
        current.append(paragraph)
        current_len += len(paragraph) + (2 if len(current) > 1 else 0)
    if current:
        chunks.append("\n\n".join(current))
    return chunks
