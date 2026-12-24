from pathlib import Path

from tessera.services.verdicts.validator_cited_files import CITED_FILES_MAX_CHARS, build_cited_files_section, format_cited_files_log
from tessera.services.verdicts.validator_cited_locks import extract_file_diff

_DIFF = (
    "diff --git a/frontend/package-lock.json b/frontend/package-lock.json\n"
    "--- a/frontend/package-lock.json\n"
    "+++ b/frontend/package-lock.json\n"
    '+      "version": "9.9.9"\n'
    "diff --git a/other.py b/other.py\n"
    "+print_other\n"
)


def _write_lock(tmp_path: Path) -> None:
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "package-lock.json").write_text(
        "LOCK_HEAD_CONTENT " * 5000, encoding="utf-8"
    )


def test_lockfile_is_joined_by_its_diff(tmp_path: Path) -> None:
    _write_lock(tmp_path)
    section, report = build_cited_files_section(
        ["frontend/package-lock.json"], tmp_path, _DIFF
    )
    assert '"version": "9.9.9"' in section
    assert "LOCK_HEAD_CONTENT" not in section
    assert "print_other" not in section
    assert report.diffs == ["frontend/package-lock.json"]


def test_unmodified_lockfile_says_so(tmp_path: Path) -> None:
    _write_lock(tmp_path)
    section, _ = build_cited_files_section(
        ["frontend/package-lock.json"], tmp_path, "diff --git a/x.py b/x.py\n+y\n"
    )
    assert "non modifié par le run" in section
    assert "LOCK_HEAD_CONTENT" not in section


def test_non_lockfile_is_joined_as_before(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"name": "demo"}', encoding="utf-8")
    section, report = build_cited_files_section(["package.json"], tmp_path, _DIFF)
    assert '"name": "demo"' in section
    assert report.diffs == []


def _big_lock_diff() -> str:
    """An npm lockfile diff longer than the whole budget, then a uv one."""
    npm_lines = "".join(
        f'+      "version": "1.0.{i}"\n'
        for i in range(CITED_FILES_MAX_CHARS // 20)
    )
    return (
        "diff --git a/frontend/package-lock.json b/frontend/package-lock.json\n"
        + npm_lines
        + "diff --git a/backend/uv.lock b/backend/uv.lock\n"
        + '-version = "2026.10.5"\n'
        + '+version = "2026.11.20"\n'
    )


def test_lockfile_after_an_oversized_lockfile_diff_is_joined(
    tmp_path: Path,
) -> None:
    diff = _big_lock_diff()
    assert len(extract_file_diff(diff, "frontend/package-lock.json")) > (
        CITED_FILES_MAX_CHARS
    )

    section, report = build_cited_files_section(
        ["frontend/package-lock.json", "backend/uv.lock"], tmp_path, diff
    )

    assert '+version = "2026.11.20"' in section
    assert "backend/uv.lock" not in report.omitted
    assert report.truncated == ["frontend/package-lock.json"]


def test_lockfile_cited_alone_keeps_the_whole_budget(tmp_path: Path) -> None:
    diff = _big_lock_diff()

    section, report = build_cited_files_section(
        ["frontend/package-lock.json"], tmp_path, diff
    )

    kept = section.split("```diff\n", 1)[1].split("\n[...", 1)[0]
    assert len(kept) == CITED_FILES_MAX_CHARS
    assert report.truncated == ["frontend/package-lock.json"]


def test_log_marks_lockfile_as_diff(tmp_path: Path) -> None:
    _write_lock(tmp_path)
    _, report = build_cited_files_section(
        ["frontend/package-lock.json"], tmp_path, _DIFF
    )
    assert "frontend/package-lock.json (diff)" in format_cited_files_log(report)
