---
layout: swiss
title: pytest-live-report
lang: zh-CN
lead: pytest 每跑完一条用例，就写入一张 HTML 报告卡片。不必等整套测试结束。
---

## 简介 {#intro}

`pytest-live-report` 是一个 pytest 插件。它把测试结果写进一份独立的 HTML 文件：每条用例执行完毕后，报告就会追加一张卡片。测试仍在运行时，手动刷新浏览器即可看到已完成的用例。你可以按状态筛选，按名称搜索，或展开失败用例查看异常详情。

[打开示例报告]({{ '/demo-report.html' | relative_url }})，看看通过、失败和跳过的用例如何显示。报告界面标签是英文，切换文档语言不会改变报告界面。

## 安装 {#install}

需要 Python 3.10+。插件依赖 pytest 7.4+，安装时会一起处理这个依赖：

```console
python --version
python -m pip install pytest-live-report
```

如果系统用 `python3` 启动 Python，以下命令也都改用 `python3`。安装后 pytest 会自动加载插件，不用改 `conftest.py`。**要生成报告，运行时必须传 `--live-report-path`。**

## 快速上手 {#quick-start}

### 1. 新建测试文件 {#create-demo}

不需要克隆仓库。在一个空目录里新建 `test_demo.py`，复制下面的代码。示例包含一条通过、一条故意失败和一条跳过的测试。

```python
{% include test_demo.py %}
```

### 2. 运行测试并打开报告 {#run-demo}

在终端进入 `test_demo.py` 所在的目录，运行：

```console
python -m pytest test_demo.py --live-report-path report.html
```

在浏览器打开 `report.html`。终端中的 `[live-report]` 提示会给出报告的完整路径。看到 `1 passed`、`1 failed`、`1 skipped` 就对了：pytest 会因为故意失败的测试以状态码 `1` 退出，但报告仍会生成。对于耗时较长的测试，可以提前打开报告，边跑边刷新；正在运行的用例不会提前出卡。

### 3. 给已有项目生成报告 {#existing-tests}

在项目根目录运行原有 pytest 命令，再加上 `--live-report-path`。例如，测试放在 `tests/` 目录时：

```console
python -m pytest tests/ --live-report-path reports/report.html
```

相对报告路径从 pytest 的 `rootdir` 计算，不一定是你执行命令的目录。可以在 pytest 的会话开头查看 `rootdir`。插件会创建缺失的输出目录；使用同一个报告路径重跑，会覆盖旧报告。若提示 `unrecognized arguments: --live-report-path`，检查是否用同一个 Python 安装和运行，以及是否关闭了 pytest 的插件自动加载。

## API 用法 {#api-reference}

下面接着用 `test_demo.py`，演示如何[调整报告输出](#report-options)、[并行运行](#parallel)、[给用例添加内容](#case-content)和[把结果读回 Python](#read-report)。

### 用 `--live-report-path` 和 `--live-report-title` 定制报告 {#report-options}

把报告保存为 `reports/arithmetic.html`，并把页面标题改成 `Arithmetic checks`：

```console
python -m pytest test_demo.py --live-report-path reports/arithmetic.html --live-report-title "Arithmetic checks"
```

上面的示例在空目录中运行，报告会写到该目录下的 `reports/arithmetic.html`。`--live-report-path` 是完整的目标文件名，建议显式写上 `.html`；不传 `--live-report-title` 时，标题默认为 `pytest report`。只传标题不会启用报告。

### 用 `pytest-xdist` 并行运行 {#parallel}

先安装可选的 `xdist` 扩展，再用 `-n 2` 启动两个 worker：

```console
python -m pip install "pytest-live-report[xdist]"
python -m pytest test_demo.py -n 2 --live-report-path report.html
```

打开同一份 `report.html`，仍应看到三条用例。只有 pytest 的控制进程写 HTML，worker 不会分别生成报告。卡片按控制进程收到结果的顺序写入，不保证与测试文件中的顺序一致；脚本需要固定顺序时，可按 `nodeid` 排序。

### 给用例卡片添加内容 {#case-content}

`test_demo.py` 已从 `pytest_live_report` 导入 `live_report`。把下面各段代码放进 `test_addition()`，加在断言之前。每次改完，用快速上手的命令重新运行，再展开对应的用例卡片。除了可以提前构造的 `span_html()`，其它方法都需要在用例执行期间调用；如果没有启用报告，这些内容不会写进 HTML。

#### 用 `log()` 记录中间值 {#log}

把原来的日志行换成：

```python
live_report.log("Input:", 2, 2, "Result:", 2 + 2)
```

卡片的 **Log** 会出现 `Input: 2 2 Result: 4`。参数用空格连接，内容里的换行会拆成多条日志。`print()` 不会自动进入卡片的 **Log**。

#### 用 `span_html()` 突出日志中的值 {#span-html}

把日志行换成这两行，结果 `4` 会以粗体、等宽字体显示：

```python
value = live_report.span_html(2 + 2, bold=True, code=True)
live_report.log("Result:", value)
```

`span_html()` 返回的是一个 `Span`，本身不记录日志；把它传给 `log()` 才会显示。只想加粗时，省略 `code=True` 即可。

#### 用 `case_name()` 改卡片标题 {#case-name}

```python
live_report.case_name("Adding two numbers")
```

重新运行后，卡片标题会变成 `Adding two numbers`，但测试函数名和 `nodeid` 都不变。如果用例经过参数化，原本的 `[参数 ID]` 后缀仍会保留。

#### 用 `case_desc()` 补充验证内容 {#case-desc}

```python
live_report.case_desc("Verify that 2 + 2 equals 4.")
```

这句话会出现在卡片描述里，替换默认使用的测试函数文档字符串，不会改动标题。

#### 用 `save_image()` 把图片放进卡片 {#save-image}

把一张 PNG 图片命名为 `example.png`，放在 `test_demo.py` 旁边，然后在用例里添加：

```python
live_report.save_image("example.png", caption="Example image")
```

从该目录重跑测试，展开卡片就能看到图片和图注。图片已嵌入 HTML，不需要另发原图；不需要图注可以省略 `caption`。

#### 用 `attach()` 提供可下载的文件 {#attach}

在 `test_demo.py` 旁边新建 `calculation.txt`，里面写一行 `2 + 2 = 4`，然后在用例里添加：

```python
live_report.attach("calculation.txt", caption="Calculation details")
```

展开卡片即可下载该文件。和报告输出路径不同，图片和附件的相对路径从调用时的**当前工作目录**解析。找不到文件时会抛出 `FileNotFoundError`。报告里含有文件本身，分享前请检查是否含有敏感数据。

### 用 `read_report()` 读取计数和失败用例 {#read-report}

用快速上手的命令生成 `report.html` 后，在同一目录新建 `inspect_report.py`，复制下面的代码，再运行 `python inspect_report.py`。如果你改了报告位置，这里的路径也要相应修改。

```python
from pytest_live_report import read_report

data = read_report("report.html")
print("Counts:", data["counts"])
for case in data["cases"]:
    if case["status"] == "failed":
        print(case["nodeid"], case["error"])
```

你会看到通过、失败、跳过各一条，以及失败用例 `test_demo.py::test_intentional_failure`。`read_report()` 接受字符串或 `pathlib.Path`，返回的 `counts` 按已写入的用例统计，`cases` 按报告中的顺序排列。

- `manifest` 是运行清单；其中的 `exitstatus` 来自 pytest。报告中的三类计数和 pytest 的退出码不是同一个概念：fixture 或清理步骤出错会计为 `failed`，预期失败（`xfail`）会计为 `skipped`。
- 如果进程被强制终止，已写入的用例仍能读取，但可能没有运行清单，此时 `manifest` 是 `None`。如果连第一条用例都没写入，文件中可能没有可读数据。
- 路径不存在会抛出 `FileNotFoundError`；文件没有报告数据块或数据块的 JSON 损坏会抛出 `ValueError`。
