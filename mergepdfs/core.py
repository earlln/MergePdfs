"""PDF 검색/병합 핵심 로직 (GUI 없이 단독으로 사용·테스트 가능)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Callable, Iterable, Sequence

GLOB_CHARS = "*?["
PDF_SUFFIX = ".pdf"


def normalize_pattern(pattern: str) -> str:
    """사용자가 입력한 파일명 패턴을 fnmatch 패턴으로 정규화한다.

    - 빈 값        -> ``*``          (폴더 안의 모든 PDF)
    - ``*_table``  -> ``*_table``    (그대로 사용, 확장자는 생략 가능)
    - ``*_table.pdf`` -> ``*_table`` (확장자를 붙여도 동일하게 동작)
    - ``table``    -> ``*table*``    (와일드카드가 없으면 '포함' 검색)
    """
    pattern = pattern.strip().strip('"')
    if not pattern:
        return "*"
    if pattern.lower().endswith(PDF_SUFFIX):
        pattern = pattern[: -len(PDF_SUFFIX)]
    if not pattern:
        return "*"
    if not any(ch in pattern for ch in GLOB_CHARS):
        pattern = f"*{pattern}*"
    return pattern


def natural_key(path: Path) -> tuple:
    """`part2` 가 `part10` 보다 앞에 오도록 하는 자연 정렬 키."""
    name = path.name.lower()
    chunks = [int(c) if c.isdigit() else c for c in re.split(r"(\d+)", name)]
    # 숫자/문자가 섞여도 비교가 가능하도록 (종류, 값) 튜플로 감싼다.
    keyed = tuple((0, c, "") if isinstance(c, int) else (1, 0, c) for c in chunks)
    return (str(path.parent).lower(), keyed)


def find_pdfs(
    folder: str | os.PathLike,
    pattern: str,
    recursive: bool = False,
    exclude: Iterable[str | os.PathLike] = (),
) -> list[Path]:
    """`folder` 안에서 패턴에 맞는 PDF 파일 목록을 정렬해서 돌려준다."""
    root = Path(folder).expanduser()
    if not root.is_dir():
        raise NotADirectoryError(f"폴더를 찾을 수 없습니다: {root}")

    glob_pattern = normalize_pattern(pattern).lower()
    excluded = {Path(p).expanduser().resolve() for p in exclude}

    candidates = root.rglob("*") if recursive else root.glob("*")
    found: list[Path] = []
    for path in candidates:
        if not path.is_file() or path.suffix.lower() != PDF_SUFFIX:
            continue
        if not fnmatch(path.stem.lower(), glob_pattern):
            continue
        try:
            if path.resolve() in excluded:
                continue
        except OSError:
            pass
        found.append(path)

    found.sort(key=natural_key)
    return found


@dataclass
class MergeResult:
    """병합 결과 요약."""

    output: Path
    merged: list[Path] = field(default_factory=list)
    pages: int = 0
    failed: list[tuple[Path, str]] = field(default_factory=list)

    @property
    def merged_count(self) -> int:
        return len(self.merged)


def merge_pdfs(
    files: Sequence[str | os.PathLike],
    output: str | os.PathLike,
    progress: Callable[[int, int, Path], None] | None = None,
) -> MergeResult:
    """`files` 의 PDF들을 순서대로 이어붙여 `output` 으로 저장한다.

    열 수 없는 파일은 건너뛰고 `MergeResult.failed` 에 사유와 함께 담는다.
    """
    from pypdf import PdfReader, PdfWriter
    from pypdf.errors import PdfReadError

    paths = [Path(f) for f in files]
    if not paths:
        raise ValueError("합칠 PDF 파일이 없습니다.")

    out_path = Path(output).expanduser()
    if out_path.parent and not out_path.parent.exists():
        out_path.parent.mkdir(parents=True, exist_ok=True)

    result = MergeResult(output=out_path)
    writer = PdfWriter()
    total = len(paths)
    try:
        for index, path in enumerate(paths, start=1):
            if progress:
                progress(index, total, path)
            try:
                reader = PdfReader(str(path))
                if reader.is_encrypted:
                    # 빈 암호로 열리는 파일(보기 제한만 걸린 경우)은 그대로 처리한다.
                    if reader.decrypt("") == 0:
                        raise PdfReadError("암호가 걸려 있어 열 수 없습니다.")
                page_count = len(reader.pages)
                writer.append(reader)
            except Exception as exc:  # 손상/암호 파일 하나 때문에 전체가 멈추지 않도록
                result.failed.append((path, str(exc)))
                continue
            result.merged.append(path)
            result.pages += page_count

        if not result.merged:
            raise RuntimeError("읽을 수 있는 PDF가 하나도 없어 병합하지 못했습니다.")

        with open(out_path, "wb") as fp:
            writer.write(fp)
    finally:
        writer.close()

    return result


def default_output_name(pattern: str) -> str:
    """패턴을 바탕으로 기본 저장 파일명을 만든다."""
    base = normalize_pattern(pattern).strip("*")
    base = re.sub(r'[\\/:*?"<>|]', "_", base).strip("_ ")
    return f"{base}_merged.pdf" if base else "merged.pdf"
