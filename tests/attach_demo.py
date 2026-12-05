# -*- coding: utf-8 -*-
# @Time    : 2026-10-07
# @Author  : Vsoapmac
# @File    : attach_demo.py
# @Software: VSCode
# @Description: 手工试附件功能的演示用例

"""手工试附件功能的演示用例

只跑这个文件:
    pytest tests/attach_demo.py -q --live-report-path report.html

跑完打开根目录的 report.html, 看卡片上的附件下载链接与截图. 文件名刻意不带
`test_` 前缀: 默认收集不会碰到它, 只有显式指定才跑.
"""

# ------------ standard library ------------
import base64
import json

# ------------ third party ------------
import pytest

# ------------ this package ------------
from pytest_live_report import live_report

# 一张 1x1 的 PNG, 用来演示截图内联
_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_api_flow(tmp_path):
    """下单接口: 日志, 截图与各种附件都进卡片"""
    live_report.case_name("下单接口")
    live_report.case_desc("演示 log / save_image / attach 三个入口")
    live_report.log("POST /orders", live_report.span_html("201 Created", bold=True, code=True))
    live_report.log("response", json.dumps({"id": 1001, "status": "paid"}))

    shot = tmp_path / "order-page.png"
    shot.write_bytes(_PNG_BYTES)
    live_report.save_image(shot, caption="下单后的页面")

    response = tmp_path / "response.json"
    response.write_text(
        json.dumps({"id": 1001, "status": "paid"}, ensure_ascii=False),
        encoding="utf-8",
    )
    live_report.attach(response, caption="接口原始响应")

    server = tmp_path / "server.log"
    server.write_text("12:00:01 request received\n12:00:02 order created\n", encoding="utf-8")
    live_report.attach(server, caption="服务端日志")

    report = tmp_path / "report.csv"
    report.write_text("id,status\n1001,paid\n", encoding="utf-8")
    live_report.attach(report)

    assert True


def test_binary_attachment(tmp_path):
    """认不出类型的附件走 octet-stream, 下载后交给系统打开"""
    blob = tmp_path / "result.bin"
    blob.write_bytes(bytes(range(64)))
    live_report.attach(blob, caption="二进制产物")
    assert True


def test_failed_with_attachment(tmp_path):
    """失败卡片也能带附件: 错误摘要旁边就是现场文件"""
    dump = tmp_path / "state.txt"
    dump.write_text("expected=200 actual=500\n", encoding="utf-8")
    live_report.attach(dump, caption="失败现场")
    live_report.log("断言失败, 现场已附上")
    assert 500 == 200, "intentional failure: check the attachment next to the traceback"


@pytest.mark.skip(reason="演示跳过状态")
def test_skipped():
    pass
