"""Structure-aware text chunking for RAG ingestion.

The chunker has one job: turn extracted text into chunks that stay on sentence
boundaries, remember where they came from (page + heading path), and are safe to
embed.  It is deterministic and pure Python apart from LangChain's recursive
splitter, so it can be unit tested without a database or an LLM.

Layout of a chunk produced by this module::

    Company Policy > 4. Records > 4.2 Retention

    Personnel records are retained for seven years after...

The heading prefix is part of ``content`` on purpose: the existing embedding
and prompt code can stay unchanged, while each chunk still carries its topic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from langchain_text_splitters import RecursiveCharacterTextSplitter

CHUNKER_VERSION = 2

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150
DEFAULT_MIN_CHUNK_CHARS = 200

# Safety guard for pathological input.  The embedding model (nomic-embed-text)
# accepts roughly 2,048 tokens; 2,000 characters is comfortably below that even
# for token-dense tables.  Normal chunks never reach this limit.
MAX_CHUNK_CHARS = 2000

SENTENCE_SEPARATORS = ["\n\n", ". ", "? ", "! ", "\n", " ", ""]

_PAGE_MARKER_RE = re.compile(r"^\s*---\s*Page\s+(\d+)\s*---\s*$", re.IGNORECASE | re.MULTILINE)
_MARKDOWN_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+(.+)$")
_BULLET_RE = re.compile(r"^[-*•Ø▪◦o]\s+", re.IGNORECASE)
_HYPHENATION_RE = re.compile(r"(\w)-\n(\w)")
_TERMINAL_PUNCTUATION = (".", "!", "?", ":", ";")
_DOT_LEADER_RE = re.compile(r"(?:\.\s*){4,}|…{2,}")
_PAGE_REF_RE = re.compile(r"\b(?:page\s*)?\d{1,3}\s*$", re.IGNORECASE)
_SENTENCE_END_RE = re.compile(r"[.!?](?:\s|$)")
_NUMBERED_REF_RE = re.compile(r"\b\d+\.[A-Z]")
_NUMBER_ONLY_RE = re.compile(r"^\d+(?:\.\d+)*[.)]?$")
_SECTION_HEADING_RE = re.compile(
    r"^(Section|Sec.{0,3}on|Chapter|Appendix|Part)\s+[A-Z0-9]",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Heading:
    """A detected structural heading."""

    level: int
    text: str


@dataclass(frozen=True, slots=True)
class TextChunk:
    """A single chunk ready for embedding and persistence."""

    content: str
    heading_path: tuple[str, ...] = field(default_factory=tuple)
    page: int | None = None
    start_offset: int = 0
    is_navigation: bool = False

    @property
    def char_count(self) -> int:
        return len(self.content)


def split_pages(text: str) -> list[tuple[int | None, str]]:
    """Split extracted text on ``--- Page N ---`` markers.

    The marker is removed from the content and returned as page metadata.  Text
    without markers is returned as a single unnamed page.
    """
    matches = list(_PAGE_MARKER_RE.finditer(text))
    if not matches:
        return [(None, text)]

    pages: list[tuple[int | None, str]] = []
    preamble = text[: matches[0].start()]
    if preamble.strip():
        pages.append((None, preamble))

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        pages.append((int(match.group(1)), text[match.end() : end]))

    return pages


def normalize_text(text: str, *, page: int | None = None) -> str:
    """Normalize PDF line wrapping and hyphenation without losing structure.

    PDF extractors emit a hard newline at the end of every visual line, which
    is not a sentence or paragraph boundary.  We join a line to the previous one
    when it looks like a wrap, while keeping headings, bullets, list items and
    blank lines separate.  When ``page`` is known, a standalone page number at
    the top or bottom of the page is dropped instead of being treated as a
    heading number.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x0b", "\n").replace("\x0c", "\n").replace("\u00a0", " ")
    text = _HYPHENATION_RE.sub(r"\1\2", text)

    lines = text.split("\n")
    normalized: list[str] = []
    for line in lines:
        line = line.rstrip()
        if not normalized:
            normalized.append(line)
            continue
        previous = normalized[-1]
        if not previous.strip() or not line.strip():
            normalized.append(line)
            continue
        if page is not None and _is_page_number(previous.strip(), page):
            candidate = line.strip()
            if _SECTION_HEADING_RE.match(candidate):
                normalized.append(line)
                continue
            title_like = (
                candidate
                and len(candidate) <= 60
                and candidate[0].isupper()
                and not candidate.endswith(_TERMINAL_PUNCTUATION)
            )
            if not title_like:
                normalized.append(line)
                continue
        if _should_join(previous, line):
            normalized[-1] = f"{previous.rstrip()} {line.lstrip()}"
        else:
            normalized.append(line)

    text = "\n".join(normalized)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return _strip_page_number_artifacts(text, page)


def _is_page_number(value: str, page: int) -> bool:
    return value in {str(page), f"{page}.", f"{page})"}


def _strip_page_number_artifacts(text: str, page: int | None) -> str:
    """Remove a standalone page number at the top/bottom of an extracted page."""
    lines = text.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    if page is not None:
        while lines and _is_page_number(lines[0].strip(), page):
            lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if page is not None:
        while lines and _is_page_number(lines[-1].strip(), page):
            lines.pop()
    return "\n".join(lines).strip()


def detect_heading(line: str) -> Heading | None:
    """Return a heading if the line looks structural, else ``None``.

    Supports Markdown headings, numbered headings (``4``, ``4.2``) and short
    ALL-CAPS lines.  Bullets and page markers are never headings.
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None
    if _PAGE_MARKER_RE.match(stripped) or _BULLET_RE.match(stripped):
        return None

    markdown = _MARKDOWN_HEADING_RE.match(stripped)
    if markdown:
        return Heading(level=len(markdown.group(1)), text=markdown.group(2).strip())

    numbered = _NUMBERED_HEADING_RE.match(stripped)
    if numbered:
        label = numbered.group(2).strip()
        reference_count = len(_NUMBERED_REF_RE.findall(stripped))
        if (
            label
            and label[0].isupper()
            and len(label) <= 90
            and len(label.split()) <= 10
            and not label.endswith((".", "!", "?", ";"))
            and "..." not in label
            and "?" not in label
            and "!" not in label
            and reference_count <= 1
        ):
            return Heading(level=min(numbered.group(1).count(".") + 1, 6), text=stripped)

    if (
        _SECTION_HEADING_RE.match(stripped)
        and len(stripped) <= 100
        and len(stripped.split()) <= 10
        and not stripped.endswith((".", "!", "?", ";"))
    ):
        return Heading(level=2, text=stripped)

    if (
        2 <= len(stripped) <= 80
        and stripped.isupper()
        and len(re.findall(r"[A-Z]", stripped)) >= 2
        and not stripped.endswith(_TERMINAL_PUNCTUATION)
    ):
        return Heading(level=1, text=stripped)

    return None


def is_navigation_text(text: str) -> bool:
    """Heuristically detect table-of-contents / navigation blocks.

    TOC chunks are almost useless as answers and they pollute embeddings, but
    they are still stored so ingest remains reversible.  Retrieval skips chunks
    whose metadata says ``is_navigation``.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return False

    dot_leaders = len(_DOT_LEADER_RE.findall(text))
    if dot_leaders >= 1:
        return True

    page_refs = sum(1 for line in lines if _PAGE_REF_RE.search(line))
    if page_refs >= 3 and page_refs >= 0.4 * len(lines):
        return True

    sentence_ends = len(_SENTENCE_END_RE.findall(text))
    numbered_refs = len(_NUMBERED_REF_RE.findall(text))
    if len(lines) <= 3 and numbered_refs >= 5 and sentence_ends <= 2:
        return True

    if (
        len(lines) == 1
        and len(text) <= 120
        and not text.endswith(".")
        and re.match(r"^\(?[a-zA-Z0-9]{1,3}[.)]\s+\S", text)
    ):
        return True

    average_length = sum(len(line) for line in lines) / len(lines)
    return (
        len(lines) >= 4
        and sentence_ends <= 0.15 * len(lines)
        and average_length < 45
        and numbered_refs >= 2
    )


def hard_split(text: str, chunk_size: int, overlap: int) -> list[tuple[str, int]]:
    """Last-resort split for a single token/line longer than the safety limit."""
    step = max(1, chunk_size - overlap)
    return [(text[index : index + chunk_size], index) for index in range(0, len(text), step)]


def _should_join(previous: str, current: str) -> bool:
    """Decide whether ``current`` is a wrapped continuation of ``previous``."""
    previous_stripped = previous.strip()
    current_stripped = current.strip()
    if not previous_stripped or not current_stripped:
        return False
    if detect_heading(current_stripped) is not None or _BULLET_RE.match(current_stripped):
        return False
    if _PAGE_MARKER_RE.match(current_stripped):
        return False
    if _NUMBER_ONLY_RE.match(previous_stripped) and current_stripped[0].isupper():
        return True
    if previous_stripped.endswith(_TERMINAL_PUNCTUATION):
        return False
    if detect_heading(previous_stripped) is not None:
        return len(previous_stripped) >= 25 and _looks_like_title_continuation(current_stripped)
    if current_stripped[0].islower() or current_stripped[0] in "(,":
        return True
    return previous_stripped.endswith((",", "-", "\u2013", "\u2014"))


def _looks_like_title_continuation(text: str) -> bool:
    """True for a short title-case tail such as ``Culture`` after a heading."""
    return (
        len(text) <= 30
        and text[0].isalpha()
        and not text.endswith(_TERMINAL_PUNCTUATION)
        and not _BULLET_RE.match(text)
    )


def _push_heading(stack: list[Heading], heading: Heading) -> None:
    while stack and stack[-1].level >= heading.level:
        stack.pop()
    stack.append(heading)


def _current_path(stack: list[Heading], document_title: str | None) -> tuple[str, ...]:
    parts = [heading.text for heading in stack]
    if document_title and (not parts or parts[0].casefold() != document_title.casefold()):
        parts = [document_title, *parts]
    return tuple(parts)


def _split_sections(
    page_text: str,
    stack: list[Heading],
    document_title: str | None,
) -> list[tuple[int, tuple[str, ...], str]]:
    """Split one page into ``(offset, heading_path, body)`` sections."""
    sections: list[tuple[int, tuple[str, ...], str]] = []
    buffer: list[str] = []
    buffer_start = 0
    offset = 0

    for raw_line in page_text.splitlines(keepends=True):
        line = raw_line.rstrip("\n")
        heading = detect_heading(line)
        if heading is not None:
            if buffer:
                sections.append(
                    (buffer_start, _current_path(stack, document_title), "".join(buffer))
                )
                buffer = []
            _push_heading(stack, heading)
            buffer_start = offset + len(raw_line)
        else:
            if not buffer:
                buffer_start = offset
            buffer.append(raw_line)
        offset += len(raw_line)

    if buffer:
        sections.append((buffer_start, _current_path(stack, document_title), "".join(buffer)))

    return sections


def _merge_runts(
    pieces: list[tuple[str, int]],
    min_chunk_chars: int,
) -> list[tuple[str, int]]:
    """Merge tiny pieces into a neighbour so they do not become weak embeddings."""
    if len(pieces) <= 1:
        return pieces

    merged: list[tuple[str, int]] = []
    for text, index in pieces:
        should_merge = merged and (
            len(text) < min_chunk_chars or len(merged[-1][0]) < min_chunk_chars
        )
        if should_merge:
            previous_text, previous_index = merged[-1]
            merged[-1] = (f"{previous_text}\n\n{text}", previous_index)
        else:
            merged.append((text, index))
    return merged


class Chunker:
    """Deterministic, structure-aware chunker with heading and page metadata."""

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
        min_chunk_chars: int = DEFAULT_MIN_CHUNK_CHARS,
        max_chunk_chars: int = MAX_CHUNK_CHARS,
    ) -> None:
        if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_chars = min_chunk_chars
        self.max_chunk_chars = max(max_chunk_chars, chunk_size)
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=SENTENCE_SEPARATORS,
            keep_separator="end",
            add_start_index=True,
        )

    def chunk(self, text: str, *, document_title: str | None = None) -> list[TextChunk]:
        """Chunk ``text`` into heading-aware, page-aware pieces."""
        chunks: list[TextChunk] = []
        heading_stack: list[Heading] = []
        document_offset = 0

        for page, page_text in split_pages(text):
            normalized = normalize_text(page_text, page=page)
            if not normalized:
                document_offset += len(normalized) + 2
                continue

            for section_offset, heading_path, body in _split_sections(
                normalized, heading_stack, document_title
            ):
                body = body.strip("\n")
                if not body.strip():
                    continue
                chunks.extend(
                    self._chunk_section(
                        body=body,
                        heading_path=heading_path,
                        page=page,
                        section_offset=document_offset + section_offset,
                    )
                )

            document_offset += len(normalized) + 2

        return chunks

    def _chunk_section(
        self,
        *,
        body: str,
        heading_path: tuple[str, ...],
        page: int | None,
        section_offset: int,
    ) -> list[TextChunk]:
        documents = self._splitter.create_documents([body])
        pieces = [
            (document.page_content, int(document.metadata.get("start_index", 0)))
            for document in documents
        ]
        pieces = _merge_runts(pieces, self.min_chunk_chars)

        prefix = " > ".join(heading_path)
        chunks: list[TextChunk] = []
        for piece, relative_index in pieces:
            hard_pieces = (
                hard_split(piece, self.chunk_size, self.chunk_overlap)
                if len(piece) > self.max_chunk_chars
                else [(piece, 0)]
            )
            for hard_piece, hard_index in hard_pieces:
                content = f"{prefix}\n\n{hard_piece}".strip() if prefix else hard_piece.strip()
                chunks.append(
                    TextChunk(
                        content=content,
                        heading_path=heading_path,
                        page=page,
                        start_offset=section_offset + relative_index + hard_index,
                        is_navigation=is_navigation_text(hard_piece),
                    )
                )
        return chunks
