# -*- coding: utf-8 -*-
# @Time    : 2026-09-13
# @Author  : Vsoapmac
# @File    : test_end_to_end.py
# @Software: VSCode
# @Description: 真跑一次 pytest, 断言生成的报告内容

"""真跑一次 pytest, 断言生成的报告内容

`test_report.py` 验的是单个 API 的行为, 这里验的是整条链路: 起一场真实会话 →
用例里调 `live_report.*` → 报告文件里出现对应内容.

用子进程而不是嵌套 `pytest.main()`: 嵌套会话会把本进程的全局状态搅在一起, 而且
子进程更接近用户真实的使用场景.
"""

# ------------ standard library ------------
import base64
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path


def setup_test_sys_path() -> None:
    """把 `src/` 放进模块搜索路径, 与 `test_report.py` 同一套约定"""
    src_dir = str(Path(__file__).resolve().parent.parent / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


# 必须在导入本项目模块之前调用
setup_test_sys_path()

# ------------ third party ------------
import pytest

# 1x1 的 PNG
_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

# 一个纯文本附件的内容
_TXT_BYTES = b"first line\nsecond line\n"

# 子进程里要跑的那个测试文件: 把五个入口都用一遍
_CASE_SOURCE = '''
from pytest_live_report import live_report


def test_login():
    """Docstring description."""
    live_report.case_name("Login flow")
    live_report.log("POST /login")
    live_report.log("status", 200)
    live_report.log("multi\\nline")
    live_report.log("styled:", live_report.span_html("200 OK", bold=True, code=True))
    live_report.save_image("shot.png", caption="after submit")
    live_report.attach("server.txt", caption="server log")
    assert True


def test_plain():
    pass
'''


@pytest.fixture(scope="module", params=["solo", "n2", "n4"])
def report_html(request, tmp_path_factory):
    """起一场真实 pytest 会话, 返回生成出来的报告全文

    `request.param` 决定并行度: `solo` 是单进程, 其余是 `-n <N>`. 两种模式产出的
    报告内容必须一致, 差别只在卡片顺序 (按 worker 完成先后落盘).
    """
    root = tmp_path_factory.mktemp("e2e")
    (root / "shot.png").write_bytes(_PNG_BYTES)
    (root / "server.txt").write_bytes(_TXT_BYTES)
    (root / "test_case.py").write_text(_CASE_SOURCE, encoding="utf-8")
    report_path = root / "report.html"

    # 子进程要能 import 到本项目: 路径自己算, 不指望外面设好 PYTHONPATH
    src_dir = str(Path(__file__).resolve().parent.parent / "src")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (src_dir, env.get("PYTHONPATH", "")) if part
    )

    command = [
        sys.executable,
        "-m",
        "pytest",
        "test_case.py",
        "-p",
        "no:cacheprovider",
        "-q",
        f"--rootdir={root}",
        "--live-report-path",
        str(report_path),
    ]
    if request.param != "solo":
        command += ["-n", request.param[1:]]

    completed = subprocess.run(
        command,
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert report_path.is_file(), "报告文件没有被创建"
    return report_path.read_text(encoding="utf-8")


def _case_record(html: str, nodeid_part: str) -> dict:
    """从报告里取出某条用例的 JSON 记录

    Args:
        html (str): 报告全文
        nodeid_part (str): 用来认用例的 nodeid 片段, 例如 "test_login"

    Returns:
        dict: 那条用例的机器可读记录
    """
    blocks = re.findall(
        r'<script type="application/json" class="rpt-case-json">(.*?)</script>',
        html,
        re.S,
    )
    records = [json.loads(block) for block in blocks]
    return next(record for record in records if nodeid_part in record["nodeid"])


# region ----------------------- 整份报告 -----------------------
def test_report_is_a_complete_document(report_html):
    assert report_html.startswith("<!DOCTYPE html>")
    assert report_html.rstrip().endswith("</html>")
    assert "{{" not in report_html, "还有没替换掉的占位符"


def test_report_inlines_stylesheet_and_script(report_html):
    assert ".rpt-case[data-rpt-status=" in report_html
    assert "function applyFilter" in report_html


def test_report_has_one_card_per_case(report_html):
    """只在 `<main id="rpt-cases">` 里数卡片: 页内脚本的注释里也会出现同样的标签字面量"""
    start = report_html.find('<main id="rpt-cases">')
    end = report_html.find("</main>")

    assert report_html[start:end].count('<section class="rpt-case"') == 2


def test_manifest_counts_match(report_html):
    assert '"total":2' in report_html
    assert '"passed":2' in report_html
    assert '"failed":0' in report_html


def test_every_case_has_a_machine_readable_record(report_html):
    """需求: 报告要结构化, 让脚本能直接取执行信息, 不用解析 HTML"""
    blocks = re.findall(
        r'<script type="application/json" class="rpt-case-json">(.*?)</script>',
        report_html,
        re.S,
    )

    assert len(blocks) == 2, "每条用例一条记录"
    records = [json.loads(block) for block in blocks]
    assert {record["status"] for record in records} == {"passed"}
    assert all(record["v"] == 1 for record in records)
    # 并行时卡片顺序按 worker 完成先后, 所以只断言记录集合, 不假设顺序
    assert {record["nodeid"] for record in records} == {
        "test_case.py::test_login",
        "test_case.py::test_plain",
    }
    login = next(r for r in records if r["nodeid"].endswith("test_login"))
    assert login["name"] == "Login flow", "记录里应是 live_report.case_name() 覆盖后的标题"


def test_json_record_carries_log_text_without_parsing_html(report_html):
    """需求: 日志要能直接从 JSON 读到, 不必去正则匹配 <span class="rpt-msg">"""
    login = _case_record(report_html, "test_login")

    # 内容里的换行会拆成多行, 所以 4 次 log() 调用在记录里是 5 条
    assert [entry["text"] for entry in login["logs"]] == [
        "POST /login",
        "status 200",
        "multi",
        "line",
        "styled: 200 OK",
    ]


def test_json_record_carries_image_metadata_but_not_the_base64(report_html):
    """截图只给摘要: 图注与大小够脚本核对, base64 留在 HTML 里不重复"""
    login = _case_record(report_html, "test_login")

    assert len(login["shots"]) == 1
    assert login["shots"][0] == {
        "caption": "after submit",
        "bytes": len(_PNG_BYTES),
        "mime": "image/png",
    }
    assert "data:image/png;base64," not in json.dumps(login)


def test_attachment_is_inlined_with_a_download_link(report_html):
    """附件要自带数据: 报告单独发出去, 点链接也能下载到原文件"""
    login = _case_record(report_html, "test_login")

    assert len(login["attachments"]) == 1
    assert login["attachments"][0] == {
        "name": "server.txt",
        "caption": "server log",
        "bytes": len(_TXT_BYTES),
        "mime": "text/plain",
    }
    assert 'download="server.txt"' in report_html
    assert 'href="data:text/plain;base64,' in report_html
    # 附件数据只留在卡片的下载链接里, 记录里不重复
    assert "data:text/plain;base64," not in json.dumps(login)


def test_styled_log_is_still_reachable_inside_the_card(report_html):
    """带样式的行在记录里给原文, 卡片上仍然是渲染好的 HTML"""
    styled = _case_record(report_html, "test_login")["logs"][-1]

    assert styled["text"] == "styled: 200 OK"
    assert "<span" not in styled["text"], "原文里不该混进标签"
    assert styled["html"] == 'styled: <span class="rpt-b rpt-code">200 OK</span>'
# endregion ----------------------- 整份报告 -----------------------


# region ----------------------- 文档结构 -----------------------
def test_every_case_sits_inside_the_cases_container(report_html):
    """卡片必须落在 `<main id="rpt-cases">` 里

    页面脚本用事件委托挂在 `<main>` 上, 卡片一旦掉到外面, 点击折叠/展开就整片失灵.
    模板注释里写过字面标签, 浏览器会把 `<main>` 提前判成结束, 这条断言就是防它复活.
    """
    start = report_html.find('<main id="rpt-cases">')
    end = report_html.find("</main>")

    assert start != -1 and end != -1
    cards = report_html[start:end].count('<section class="rpt-case"')
    assert cards == 2


def test_closing_tags_appear_once(report_html):
    """模板与 `page_tail()` 各写一套收尾时, 这里会出现两次"""
    assert report_html.count("</main>") == 1
    assert report_html.count("</body>") == 1
    assert report_html.count("</html>") == 1


def test_script_is_inlined_once_in_the_head(report_html):
    """脚本必须在页头: IDE 强杀不会写页尾, 脚本不能跟着页尾一起丢"""
    assert report_html.count("function applyFilter") == 1
    assert report_html.index("function applyFilter") < report_html.index('<main id="rpt-cases">')


def test_init_runs_on_load(report_html):
    """脚本在页头执行时 DOM 还没解析完, 必须挂 DOMContentLoaded 才能装配页面"""
    assert 'document.addEventListener("DOMContentLoaded", init)' in report_html
# endregion ----------------------- 文档结构 -----------------------


# region ----------------------- 用例内容 -----------------------
def test_log_lines_and_timestamps_land_in_the_card(report_html):
    assert ">POST /login<" in report_html
    assert ">status 200<" in report_html
    assert 'class="rpt-ts">' in report_html


def test_multiline_log_becomes_several_lines(report_html):
    assert "Log (5)" in report_html, "五个 live_report.log 调用应产出五行"


def test_span_html_reaches_the_page_unscaped(report_html):
    assert '<span class="rpt-b rpt-code">200 OK</span>' in report_html


def test_custom_name_is_used_as_the_title(report_html):
    assert '<span class="rpt-name">Login flow</span>' in report_html


def test_untouched_case_keeps_its_docstring(report_html):
    assert "Docstring description." in report_html


def test_nodeid_is_always_shown(report_html):
    assert '<span class="rpt-id">test_case.py::test_login</span>' in report_html


def test_image_is_inlined_with_its_caption(report_html):
    assert 'src="data:image/png;base64,' in report_html
    assert "<figcaption>after submit</figcaption>" in report_html


def test_card_carries_grouping_attributes(report_html):
    """页面脚本靠这两个属性把平铺的卡片归进状态组与文件组"""
    login = _case_record(report_html, "test_login")

    assert 'data-rpt-file="test_case.py"' in report_html
    assert f'data-rpt-duration="{login["duration"]:.2f}"' in report_html


def test_only_renamed_case_is_marked_for_the_path_line(report_html):
    """标题被 case_name() 覆盖过的卡片才留一行真实函数名, 其余卡片收起它"""
    start = report_html.find('<main id="rpt-cases">')
    end = report_html.find("</main>")

    assert report_html[start:end].count('data-rpt-renamed="1"') == 1, "两条用例里只有 test_login 改过标题"


def test_duration_is_not_repeated_in_the_details(report_html):
    """耗时只在卡片头部出现一次, 详情区的起止行不再重复"""
    assert ">Start " in report_html and ">End " in report_html
    assert ">Duration " not in report_html
# endregion ----------------------- 用例内容 -----------------------


# region ----------------------- 中断后的截断报告 -----------------------
def test_a_hard_killed_report_still_carries_the_page_script(tmp_path):
    """IDE 停止按钮是强杀进程, 页尾写不出来; 脚本必须在页头, 否则卡片点不开

    VSCode 实测用 `taskkill /T /F` 停 pytest, pytest 的收尾钩子一个都不跑. 这里
    用 `Popen.kill()` 复现同一条路径: 先等第一条用例的卡片落盘, 再强杀, 最后断言
    截断的报告仍然带页面脚本.
    """
    root = tmp_path / "killed"
    root.mkdir()
    (root / "test_kill.py").write_text(
        "import time\n"
        "\n"
        "\n"
        "def test_first():\n"
        "    assert True\n"
        "\n"
        "\n"
        "def test_slow():\n"
        "    time.sleep(60)\n",
        encoding="utf-8",
    )
    report_path = root / "report.html"

    src_dir = str(Path(__file__).resolve().parent.parent / "src")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (src_dir, env.get("PYTHONPATH", "")) if part
    )
    command = [
        sys.executable,
        "-m",
        "pytest",
        "test_kill.py",
        "-p",
        "no:cacheprovider",
        "-q",
        f"--rootdir={root}",
        "--live-report-path",
        str(report_path),
    ]

    process = subprocess.Popen(
        command,
        cwd=str(root),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # 用 bytes 轮询: 写盘与读盘并发时, 按文本读可能撞上半截的多字节字符
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if report_path.is_file() and b"rpt-case-json" in report_path.read_bytes():
                break
            time.sleep(0.05)
        else:
            raise AssertionError("等不到第一条用例的卡片, 无法复现强杀场景")
    finally:
        process.kill()
        process.wait(timeout=10)

    html = report_path.read_text(encoding="utf-8")
    assert "</html>" not in html, "强杀后不该有页尾"
    assert "function applyFilter" in html, "页面脚本必须已经在文件里, 否则卡片点不开"
# endregion ----------------------- 中断后的截断报告 -----------------------
