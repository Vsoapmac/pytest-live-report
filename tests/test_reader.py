# -*- coding: utf-8 -*-
# @Time    : 2026-10-07
# @Author  : Vsoapmac
# @File    : test_reader.py
# @Software: VSCode
# @Description: read_report 的行为契约

"""read_report 的行为契约

夹具用渲染层自己的零件拼出来 (`json_script` / `run_manifest`), 验的是
"写得进就读得出"; 不跑 pytest 真实会话.
"""

# ------------ standard library ------------
import sys
from pathlib import Path


def setup_test_sys_path() -> None:
    """把 `src/` 放进模块搜索路径, 与其余测试同一套约定"""
    src_dir = str(Path(__file__).resolve().parent.parent / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


# 必须在导入本项目模块之前调用
setup_test_sys_path()

# ------------ third party ------------
import pytest

# ------------ this package ------------
from pytest_live_report import read_report
from pytest_live_report._render.page import json_script, run_manifest

# 夹具里那条用例记录; 字段与 `_case.CaseData.json_record()` 一致
_CASE = {
    "v": 1,
    "nodeid": "tests/test_a.py::test_login",
    "name": "test_login",
    "status": "passed",
    "duration": 0.5,
    "logs": [{"ts": "11:14:55", "text": "POST /login 200"}],
    "shots": [],
}
# 夹具里那份运行清单
_MANIFEST = {
    "exitstatus": 0,
    "counts": {"total": 1, "passed": 1, "failed": 0, "skipped": 0},
}


def write_report(tmp_path: Path, *, complete: bool = True) -> Path:
    """拼一份最小报告落盘: 页头 + 一张卡片 + 可选运行清单

    Args:
        tmp_path (Path): 测试给的临时目录
        complete (bool): False 表示模拟被中断的报告 (没有运行清单)

    Returns:
        Path: 写好的报告文件路径
    """
    parts = [
        "<!DOCTYPE html><html><head></head><body>",
        json_script(_CASE, css_class="rpt-case-json"),
    ]
    if complete:
        parts.append(run_manifest(_MANIFEST))
    parts.append("</body></html>")

    target = tmp_path / "report.html"
    target.write_text("".join(parts), encoding="utf-8")
    return target


# region ----------------------- 正常解析 -----------------------
def test_reads_manifest_and_cases(tmp_path):
    report = read_report(write_report(tmp_path))

    assert set(report) == {"manifest", "counts", "cases"}
    assert report["manifest"]["exitstatus"] == 0
    assert report["manifest"]["counts"]["total"] == 1
    assert report["manifest"]["complete"] is True
    assert report["cases"] == [_CASE]
    assert report["counts"] == {"total": 1, "passed": 1, "failed": 0, "skipped": 0}


def test_truncated_report_keeps_cases_without_manifest(tmp_path):
    report = read_report(write_report(tmp_path, complete=False))

    assert report["manifest"] is None
    assert report["cases"] == [_CASE]
    assert report["counts"] == {"total": 1, "passed": 1, "failed": 0, "skipped": 0}


def test_counts_are_tallied_from_mixed_statuses(tmp_path):
    cases = [
        dict(_CASE, nodeid="tests/test_a.py::test_pass", status="passed"),
        dict(_CASE, nodeid="tests/test_a.py::test_fail", status="failed"),
        dict(_CASE, nodeid="tests/test_a.py::test_skip", status="skipped"),
    ]
    target = tmp_path / "report.html"
    blocks = "".join(json_script(case, css_class="rpt-case-json") for case in cases)
    target.write_text(f"<html><body>{blocks}</body></html>", encoding="utf-8")

    report = read_report(target)

    assert report["counts"] == {"total": 3, "passed": 1, "failed": 1, "skipped": 1}


def test_escaped_html_in_records_round_trips(tmp_path):
    """记录里的 `<` 被写成转义形式, 读回来必须还是原文"""
    case = dict(_CASE, traceback="assert '<script>' == 'x'")
    target = tmp_path / "report.html"
    target.write_text(
        "<html><body>"
        + json_script(case, css_class="rpt-case-json")
        + run_manifest(_MANIFEST)
        + "</body></html>",
        encoding="utf-8",
    )

    assert read_report(target)["cases"][0]["traceback"] == "assert '<script>' == 'x'"
# endregion ----------------------- 正常解析 -----------------------


# region ----------------------- 异常输入 -----------------------
def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_report(tmp_path / "nope.html")


def test_non_report_html_raises_value_error(tmp_path):
    target = tmp_path / "page.html"
    target.write_text("<html><body>hello</body></html>", encoding="utf-8")

    with pytest.raises(ValueError, match="不是本插件生成的报告"):
        read_report(target)


def test_broken_json_block_raises_value_error(tmp_path):
    target = tmp_path / "broken.html"
    target.write_text(
        '<script type="application/json" id="rpt-run">{oops</script>',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="无法解析"):
        read_report(target)
# endregion ----------------------- 异常输入 -----------------------
