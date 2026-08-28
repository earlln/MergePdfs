from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from mergepdfs.core import (
    default_output_name,
    find_pdfs,
    merge_pdfs,
    normalize_pattern,
)


def make_pdf(path: Path, pages: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    with open(path, "wb") as fp:
        writer.write(fp)
    writer.close()
    return path


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("*_table", "*_table"),
        ("*_table.pdf", "*_table"),
        ("*_TABLE.PDF", "*_TABLE"),
        ("  *_table  ", "*_table"),
        ("table", "*table*"),
        ("", "*"),
        (".pdf", "*"),
        ("report_?", "report_?"),
    ],
)
def test_normalize_pattern(raw, expected):
    assert normalize_pattern(raw) == expected


def test_default_output_name():
    assert default_output_name("*_table") == "table_merged.pdf"
    assert default_output_name("") == "merged.pdf"


def test_find_pdfs_non_recursive(tmp_path):
    make_pdf(tmp_path / "a_table.pdf")
    make_pdf(tmp_path / "b_table.pdf")
    make_pdf(tmp_path / "c_chart.pdf")
    make_pdf(tmp_path / "notes.txt".replace(".txt", ".pdf"))
    make_pdf(tmp_path / "sub" / "d_table.pdf")

    found = find_pdfs(tmp_path, "*_table", recursive=False)
    assert [p.name for p in found] == ["a_table.pdf", "b_table.pdf"]


def test_find_pdfs_recursive_includes_subfolders(tmp_path):
    make_pdf(tmp_path / "a_table.pdf")
    make_pdf(tmp_path / "sub" / "deep" / "z_table.pdf")

    found = find_pdfs(tmp_path, "*_table", recursive=True)
    assert {p.name for p in found} == {"a_table.pdf", "z_table.pdf"}


def test_find_pdfs_is_case_insensitive_and_ignores_non_pdf(tmp_path):
    make_pdf(tmp_path / "A_TABLE.pdf")
    (tmp_path / "b_table.txt").write_text("not a pdf")

    found = find_pdfs(tmp_path, "*_table", recursive=False)
    assert [p.name for p in found] == ["A_TABLE.pdf"]


def test_find_pdfs_natural_sort(tmp_path):
    for name in ["p2_table.pdf", "p10_table.pdf", "p1_table.pdf"]:
        make_pdf(tmp_path / name)

    found = find_pdfs(tmp_path, "*_table", recursive=False)
    assert [p.name for p in found] == ["p1_table.pdf", "p2_table.pdf", "p10_table.pdf"]


def test_find_pdfs_excludes_output_file(tmp_path):
    make_pdf(tmp_path / "a_table.pdf")
    output = make_pdf(tmp_path / "all_table.pdf")

    found = find_pdfs(tmp_path, "*_table", recursive=False, exclude=[output])
    assert [p.name for p in found] == ["a_table.pdf"]


def test_find_pdfs_missing_folder(tmp_path):
    with pytest.raises(NotADirectoryError):
        find_pdfs(tmp_path / "nope", "*", recursive=False)


def test_merge_pdfs_keeps_order_and_pages(tmp_path):
    first = make_pdf(tmp_path / "a_table.pdf", pages=2)
    second = make_pdf(tmp_path / "b_table.pdf", pages=3)
    output = tmp_path / "out" / "merged.pdf"

    seen = []
    result = merge_pdfs(
        [first, second], output, progress=lambda i, total, path: seen.append(path.name)
    )

    assert output.exists()
    assert result.pages == 5
    assert result.merged_count == 2
    assert result.failed == []
    assert seen == ["a_table.pdf", "b_table.pdf"]
    assert len(PdfReader(str(output)).pages) == 5


def test_merge_pdfs_skips_broken_file(tmp_path):
    good = make_pdf(tmp_path / "good_table.pdf", pages=1)
    broken = tmp_path / "broken_table.pdf"
    broken.write_bytes(b"this is not a pdf")
    output = tmp_path / "merged.pdf"

    result = merge_pdfs([good, broken], output)

    assert result.merged == [good]
    assert result.pages == 1
    assert [p.name for p, _ in result.failed] == ["broken_table.pdf"]
    assert output.exists()


def test_merge_pdfs_all_broken_raises(tmp_path):
    broken = tmp_path / "broken_table.pdf"
    broken.write_bytes(b"nope")
    with pytest.raises(RuntimeError):
        merge_pdfs([broken], tmp_path / "merged.pdf")


def test_merge_pdfs_empty_list_raises(tmp_path):
    with pytest.raises(ValueError):
        merge_pdfs([], tmp_path / "merged.pdf")
