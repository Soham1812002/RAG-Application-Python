"""Unit tests for the structure-aware chunker."""

import pytest
from app.services.chunking import (
    CHUNKER_VERSION,
    Chunker,
    detect_heading,
    hard_split,
    is_navigation_text,
    normalize_text,
    split_pages,
)


def test_split_pages_turns_markers_into_metadata() -> None:
    text = "--- Page 1 ---\nFirst page body.\n\n--- Page 2 ---\nSecond page body."

    chunks = Chunker(chunk_size=500, chunk_overlap=50).chunk(text, document_title="Doc")

    assert [page for page, _ in split_pages(text)] == [1, 2]

    assert [chunk.page for chunk in chunks] == [1, 2]
    assert all("--- Page" not in chunk.content for chunk in chunks)
    assert all(
        "First page body." in chunk.content or "Second page body." in chunk.content
        for chunk in chunks
    )


def test_headings_are_tracked_and_prefixed_into_content() -> None:
    text = (
        "# Guide\n\n"
        "## Setup\n\n"
        "Install the package with pip before starting.\n\n"
        "## Usage\n\n"
        "Call the endpoint and read the response."
    )

    chunks = Chunker(chunk_size=500, chunk_overlap=50).chunk(text, document_title="Doc")

    paths = [chunk.heading_path for chunk in chunks]
    assert ("Doc", "Guide", "Setup") in paths
    assert ("Doc", "Guide", "Usage") in paths
    setup_chunk = next(chunk for chunk in chunks if "Install the package" in chunk.content)
    assert setup_chunk.content.startswith("Doc > Guide > Setup\n\n")
    assert setup_chunk.char_count == len(setup_chunk.content)


def test_normalize_text_repairs_hyphenation_and_wrapped_lines() -> None:
    text = (
        "This is a long sen-\n"
        "tence that wraps\n"
        "across lines without punctuation\n"
        "and continues here."
    )

    normalized = normalize_text(text)

    assert "sen-tence" not in normalized
    assert "sentence" in normalized
    assert "\n" not in normalized


def test_runt_chunks_are_merged_into_a_neighbour() -> None:
    text = "A" * 140 + "\n\n" + "B" * 140 + "\n\ntiny."

    chunks = Chunker(
        chunk_size=200,
        chunk_overlap=20,
        min_chunk_chars=60,
    ).chunk(text)

    assert len(chunks) == 2
    assert "tiny." in chunks[-1].content


def test_hard_split_is_bounded_for_pathological_input() -> None:
    pieces = hard_split("X" * 450, chunk_size=200, overlap=50)

    assert len(pieces) > 1
    assert all(len(piece) <= 200 for piece, _ in pieces)
    assert pieces[0][1] == 0


def test_navigation_text_is_flagged_and_prose_is_not() -> None:
    toc = "Introduction .... 1\nChapter One .... 5\nChapter Two .... 9"
    prose = "The policy requires annual approval. Managers review it every year."

    assert is_navigation_text(toc) is True
    assert is_navigation_text(prose) is False


def test_numbered_table_of_contents_line_is_not_a_heading() -> None:
    line = "2. Who is involved? 3. Aligning .... 4 .... 10"

    assert detect_heading(line) is None


def test_page_number_at_page_start_is_dropped_from_content_and_heading_path() -> None:
    text = "--- Page 2 ---\n2.\n\nSection 3: Records\n\nRetention is seven years."

    chunks = Chunker(chunk_size=500, chunk_overlap=50).chunk(text, document_title="Policy")

    assert all(chunk.page == 2 for chunk in chunks)
    assert all(not chunk.content.startswith("Policy > 2.") for chunk in chunks)
    assert any(chunk.heading_path == ("Policy", "Section 3: Records") for chunk in chunks)


def test_page_number_and_section_number_can_share_a_value() -> None:
    text = "--- Page 1 ---\n1.\nPolicies & Procedures\n\nThis is the policy body."

    chunks = Chunker(chunk_size=500, chunk_overlap=50).chunk(text, document_title="Policy")

    assert any(chunk.heading_path == ("Policy", "1. Policies & Procedures") for chunk in chunks)


def test_blank_content_produces_no_chunks() -> None:
    assert Chunker().chunk("   \n\n \t ") == []


def test_chunker_configuration_is_validated() -> None:
    with pytest.raises(ValueError):
        Chunker(chunk_size=100, chunk_overlap=100)


def test_chunker_version_is_recorded() -> None:
    assert CHUNKER_VERSION == 2
