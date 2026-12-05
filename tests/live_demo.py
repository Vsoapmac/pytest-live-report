# -*- coding: utf-8 -*-
# @Time    : 2026-10-07
# @Author  : Vsoapmac
# @File    : live_demo.py
# @Software: VSCode
# @Description: 手工试报告与中断的演示用例

"""手工试报告与中断的演示用例

在 VSCode 里用 .vscode/launch.json 的 "Pytest: 演示报告" 配置跑这个文件, 跑到
一半按停止按钮, 再打开 report.html:
- 按停止 (强杀进程): 已经跑完的卡片都在, 页面可以展开/筛选, 页脚提示报告未写完
- 在终端里 Ctrl+C: pytest 正常收尾, 页脚给出完整统计

文件名刻意不带 `test_` 前缀: 直接 `pytest` 或 `pytest tests` 不会收集它 (这里有
故意失败的用例和 90 秒的慢用例), 只有显式指定 `pytest tests/live_demo.py` 才会跑.
"""

# ------------ standard library ------------
import base64
import time

# ------------ third party ------------
import pytest

# ------------ this package ------------
from pytest_live_report import live_report

# 一张 1x1 的 PNG, 用来演示截图内联
_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_fast_pass():
    """最快的一条, 跑完立刻出现在报告里"""
    live_report.log("这条没有 sleep, 卡片写完就会出现在报告里")
    assert 1 + 1 == 2


def test_fast_fail():
    """故意失败: 卡片的错误摘要与 traceback 直接进报告"""
    live_report.log("马上故意断言失败")
    assert 2 + 2 == 5, "intentional failure: check the traceback in the card"


def test_fast_skip():
    """故意跳过: 跳过原因会显示在卡片里"""
    pytest.skip("intentional skip: check the skip reason in the card")


def test_with_logs_and_image(tmp_path):
    """日志与截图都内联进卡片"""
    live_report.log("step 1: prepare payload")
    live_report.log("step 2: status", 200, live_report.span_html("OK", bold=True, code=True))
    shot = tmp_path / "demo.png"
    shot.write_bytes(_PNG_BYTES)
    live_report.save_image(shot, caption="demo image")
    assert True


def test_slow():
    """慢用例: 留出按停止按钮的时间, 让它跑完也可以, 约 90 秒"""
    for tick in range(90):
        live_report.log(f"tick {tick + 1}/90")
        time.sleep(1)
    assert True
