# -*- coding: utf-8 -*-
# @Time    : 2026-09-13
# @Author  : Vsoapmac
# @File    : test_report.py
# @Software: VSCode
# @Description: live_report API 的行为契约

"""live_report API 的行为契约

这里只碰公开 API (`live_report.*`) 与它写进 `CaseData` 的内容, 外加卡片渲染的结果;
不需要跑 pytest, 因为当前用例是夹具手工摆出来的.
"""

# ------------ standard library ------------
import base64
import json
import re
import sys
from pathlib import Path


def setup_test_sys_path() -> None:
    """把 `src/` 放进模块搜索路径

    这样在项目根目录直接 `pytest tests` 就能跑, 不依赖 `PYTHONPATH` 或先把包装上.
    """
    src_dir = str(Path(__file__).resolve().parent.parent / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


# 必须在导入本项目模块之前调用
setup_test_sys_path()

# ------------ third party ------------
import pytest

# ------------ this package ------------
from pytest_live_report import _store, live_report
from pytest_live_report._case import CaseData
from pytest_live_report._render.case import render_case

# 一张 1x1 的 PNG, 用来验图片内联
_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
# 一个纯文本附件的内容
_TXT_BYTES = b"first line\nsecond line\n"


@pytest.fixture
def case():
    """造一个"当前用例", 让 live_report.* 有地方写内容"""
    current = CaseData(nodeid="tests/test_a.py::test_x")
    _store.set_current(current)
    yield current
    _store.set_current(None)


@pytest.fixture
def png(tmp_path):
    """写一张真实的 PNG 到临时目录, 返回它的路径"""
    target = tmp_path / "shot.png"
    target.write_bytes(_PNG_BYTES)
    return target


@pytest.fixture
def txt(tmp_path):
    """写一个纯文本附件到临时目录, 返回它的路径"""
    target = tmp_path / "server.txt"
    target.write_bytes(_TXT_BYTES)
    return target


# region ----------------------- log -----------------------
def test_log_joins_parts_with_space(case):
    live_report.log("status", 500)

    assert case.logs[0][1] == "status 500"


def test_log_splits_newlines_into_lines(case):
    live_report.log("one\ntwo\nthree")

    assert [line[1] for line in case.logs] == ["one", "two", "three"]


def test_log_shares_one_timestamp_per_call(case):
    live_report.log("one\ntwo")

    assert len({stamp for stamp, *_rest in case.logs}) == 1


def test_log_escapes_html(case):
    live_report.log("<script>alert(1)</script>")

    # 两份都存: [1] 是原文, [2] 才是转义后给卡片用的 HTML
    assert case.logs[0][1] == "<script>alert(1)</script>"
    assert case.logs[0][2] == "&lt;script&gt;alert(1)&lt;/script&gt;"


def test_log_outside_case_only_warns():
    _store.set_current(None)

    with pytest.warns(UserWarning, match="outside a test case"):
        live_report.log("dropped")
# endregion ----------------------- log -----------------------


# region ----------------------- span_html -----------------------
def test_span_renders_classes_in_order(case):
    live_report.log("status is", live_report.span_html("200 OK", bold=True, code=True))

    assert case.logs[0][1] == "status is 200 OK"
    assert case.logs[0][2] == 'status is <span class="rpt-b rpt-code">200 OK</span>'


def test_span_without_style_has_no_class_attribute(case):
    live_report.log(live_report.span_html("plain"))

    assert case.logs[0][1] == "plain"
    assert case.logs[0][2] == "<span>plain</span>"


def test_span_escapes_its_text(case):
    live_report.log(live_report.span_html("<b>"))

    assert case.logs[0][1] == "<b>"
    assert case.logs[0][2] == "<span>&lt;b&gt;</span>"


def test_span_works_outside_case():
    """纯渲染, 不看用例也不写报告, 所以在用例之外也能调"""
    _store.set_current(None)

    assert live_report.span_html("x", bold=True).html == '<span class="rpt-b">x</span>'


def test_log_keeps_span_html_but_escapes_plain_text(case):
    live_report.log("raw:", live_report.span_html("<i>"))

    assert case.logs[0][1] == "raw: <i>"
    assert case.logs[0][2] == "raw: <span>&lt;i&gt;</span>"
    assert case.logs[0][3] is True, "混了 span_html 就该记成带样式"
# endregion ----------------------- span_html -----------------------


# region ----------------------- case_name / case_desc -----------------------
def test_case_name_replaces_the_title(case):
    live_report.case_name("登录流程")

    assert case.name == "登录流程"


def test_case_name_keeps_parametrized_suffix():
    _store.set_current(CaseData(nodeid="tests/test_a.py::test_login[admin]"))

    live_report.case_name("登录流程")

    assert _store.get_current().name == "登录流程[admin]"
    _store.set_current(None)


def test_case_name_is_stored_as_plain_text(case):
    """数据层存原文, 转义留给渲染层"""
    live_report.case_name("a & b")

    assert case.name == "a & b"
    assert "a &amp; b" in render_case(case)


def test_case_desc_replaces_the_description(case):
    live_report.case_desc("验证登录流程")

    assert case.desc == "验证登录流程"


def test_desc_falls_back_to_docstring_when_untouched(case):
    assert case.desc == ""
# endregion ----------------------- case_name / case_desc -----------------------


# region ----------------------- save_image -----------------------
def test_save_image_inlines_png_as_data_uri(case, png):
    live_report.save_image(png, caption="下单页")

    uri, caption, size, mime = case.shots[0]
    assert uri.startswith("data:image/png;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == _PNG_BYTES
    assert caption == "下单页"
    assert size == len(_PNG_BYTES)
    assert mime == "image/png"


def test_save_image_without_caption_renders_no_figcaption(case, png):
    live_report.save_image(png)

    assert case.shots[0][1] == ""
    assert "<figcaption>" not in render_case(case)


def test_save_image_detects_jpeg_by_magic_bytes(case, tmp_path):
    jpeg = tmp_path / "shot.jpg"
    jpeg.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 16)

    live_report.save_image(jpeg)

    assert case.shots[0][0].startswith("data:image/jpeg;base64,")


def test_save_image_falls_back_to_png_for_unknown_bytes(case, tmp_path):
    blob = tmp_path / "blob.bin"
    blob.write_bytes(b"not an image at all")

    live_report.save_image(blob)

    assert case.shots[0][0].startswith("data:image/png;base64,")


def test_save_image_raises_for_missing_file(case, tmp_path):
    with pytest.raises(FileNotFoundError, match="cannot find the image"):
        live_report.save_image(tmp_path / "nope.png")

    assert case.shots == []


def test_save_image_outside_case_only_warns(tmp_path):
    _store.set_current(None)
    target = tmp_path / "shot.png"
    target.write_bytes(_PNG_BYTES)

    with pytest.warns(UserWarning, match="outside a test case"):
        live_report.save_image(target)


def test_card_wires_image_to_the_page_script(case, png):
    """页面脚本靠 `.rpt-shot img` 点击弹大图, 这个结构不能改"""
    live_report.save_image(png, caption="下单页")

    card = render_case(case)
    assert '<figure class="rpt-shot"><img src="data:image/png;base64,' in card
    assert "<figcaption>下单页</figcaption>" in card
# endregion ----------------------- save_image -----------------------


# region ----------------------- attach -----------------------
def test_attach_inlines_any_file_as_data_uri(case, txt):
    live_report.attach(txt, caption="接口响应")

    uri, name, caption, size, mime = case.attachments[0]
    assert uri.startswith("data:text/plain;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == _TXT_BYTES
    assert name == "server.txt"
    assert caption == "接口响应"
    assert size == len(_TXT_BYTES)
    assert mime == "text/plain"


def test_attach_without_caption_renders_no_note(case, txt):
    live_report.attach(txt)

    assert case.attachments[0][2] == ""
    assert "rpt-attach-note" not in render_case(case)


def test_attach_detects_image_by_magic_bytes(case, png):
    live_report.attach(png)

    assert case.attachments[0][0].startswith("data:image/png;base64,")
    assert case.attachments[0][4] == "image/png"


def test_attach_detects_jpeg_by_magic_bytes(case, tmp_path):
    jpeg = tmp_path / "shot.jpg"
    jpeg.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 16)

    live_report.attach(jpeg)

    assert case.attachments[0][0].startswith("data:image/jpeg;base64,")


def test_attach_falls_back_to_octet_stream_for_unknown_type(case, tmp_path):
    blob = tmp_path / "blob.unknownext"
    blob.write_bytes(b"\x00\x01not a known type")

    live_report.attach(blob)

    assert case.attachments[0][4] == "application/octet-stream"
    assert case.attachments[0][0].startswith("data:application/octet-stream;base64,")


def test_attach_raises_for_missing_file(case, tmp_path):
    with pytest.raises(FileNotFoundError, match="cannot find the attachment"):
        live_report.attach(tmp_path / "nope.txt")

    assert case.attachments == []


def test_attach_outside_case_only_warns(tmp_path):
    _store.set_current(None)
    target = tmp_path / "server.txt"
    target.write_bytes(_TXT_BYTES)

    with pytest.warns(UserWarning, match="outside a test case"):
        live_report.attach(target)


def test_card_wires_attachment_to_a_download_link(case, txt):
    """报告单文件不依赖原文件: 卡片上是一个带 download 的 data URI 链接"""
    live_report.attach(txt, caption="接口响应")

    card = render_case(case)
    assert '<div class="rpt-attach">' in card
    assert '<a class="rpt-attach-link" href="data:text/plain;base64,' in card
    assert 'download="server.txt"' in card
    assert '<span class="rpt-attach-note">接口响应</span>' in card
    assert '<span class="rpt-attach-meta">' in card
    assert "· text/plain" in card
# endregion ----------------------- attach -----------------------


# region ----------------------- 机器可读记录 -----------------------
def test_card_carries_a_parseable_json_record(case):
    case.status = "failed"
    case.error = "AssertionError: 500 != 200"
    case.duration = 1.25

    card = render_case(case)
    block = re.search(
        r'<script type="application/json" class="rpt-case-json">(.*?)</script>', card, re.S
    )

    assert block is not None, "卡片末尾必须有机器可读记录"
    record = json.loads(block.group(1))
    assert record["v"] == 1
    assert record["nodeid"] == "tests/test_a.py::test_x"
    assert record["status"] == "failed"
    assert record["duration"] == 1.25
    assert record["error"] == "AssertionError: 500 != 200"


def test_json_record_is_returned_as_data(case):
    """数据层只产出 dict, 拼标签归渲染层"""
    record = case.json_record()

    assert isinstance(record, dict)
    assert set(record) == {
        "v", "nodeid", "name", "desc", "status", "duration",
        "started", "finished", "error", "traceback", "skip_reason",
        "logs", "shots", "attachments",
    }


def test_json_record_carries_logs_and_image_metadata(case, png):
    """记录里要有日志原文与截图摘要, 但不能再内联一份 base64 图片数据"""
    live_report.log("POST /login", 200)
    live_report.save_image(png, caption="下单页")

    record = case.json_record()

    assert record["logs"] == [
        {"ts": record["logs"][0]["ts"], "text": "POST /login 200"}
    ]
    assert len(record["shots"]) == 1
    assert record["shots"][0] == {
        "caption": "下单页",
        "bytes": len(_PNG_BYTES),
        "mime": "image/png",
    }
    # 图片数据只留在卡片 HTML 里; 记录里再存一份会让报告体积翻倍
    assert "data:image/png;base64," not in json.dumps(record)


def test_json_record_carries_attachment_metadata_but_not_the_base64(case, txt):
    """附件只给摘要: 文件名与大小够脚本核对, base64 留在 HTML 的下载链接里"""
    live_report.attach(txt, caption="接口响应")

    record = case.json_record()

    assert record["attachments"] == [
        {
            "name": "server.txt",
            "caption": "接口响应",
            "bytes": len(_TXT_BYTES),
            "mime": "text/plain",
        }
    ]
    assert "data:text/plain;base64," not in json.dumps(record)


def test_styled_log_keeps_text_and_html_apart(case):
    """带样式的行: text 是干净的原文, HTML 另给一份"""
    live_report.log("status", live_report.span_html("<b>", bold=True))

    entry = case.json_record()["logs"][0]

    assert entry["text"] == "status <b>"
    assert entry["html"] == 'status <span class="rpt-b">&lt;b&gt;</span>'
# endregion ----------------------- 机器可读记录 -----------------------
