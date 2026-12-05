---
layout: swiss
title: pytest-live-report
lang: en
permalink: /en/
lead: Write a report card as each pytest test finishes. See results without waiting for the whole suite.
---

## Introduction {#intro}

`pytest-live-report` is a pytest plugin that writes results into a self-contained HTML file. It adds a card when each test finishes. Refresh the browser during a run to see the tests that have finished. Filter by status, search by name, or expand a failed test to view its traceback.

[Open the sample report]({{ '/demo-report.html' | relative_url }}) to see how passing, failing, and skipped tests appear. The report's interface labels are in English regardless of the documentation language.

## Installation {#install}

You need Python 3.10 or later. The package depends on pytest 7.4 or later; pip handles that dependency for you:

```console
python --version
python -m pip install pytest-live-report
```

If your system uses `python3`, use it in the rest of the commands too. pytest loads the installed plugin automatically, with no changes to `conftest.py`. **Pass `--live-report-path` when you want to generate a report.**

## Quick start {#quick-start}

### 1. Create a test file {#create-demo}

You do not need to clone the repository. Create `test_demo.py` in an empty directory and paste the following code. It defines one passing test, one intentionally failing test, and one skipped test.

```python
{% include test_demo.py %}
```

### 2. Run the tests and open the report {#run-demo}

From the directory containing `test_demo.py`, run:

```console
python -m pytest test_demo.py --live-report-path report.html
```

Open `report.html` in your browser. The `[live-report]` message in the terminal gives you the full path. Expect `1 passed`, `1 failed`, and `1 skipped`. pytest exits with status `1` because of the deliberate failure, but the report is still written. During a longer test run, you can open the report early and refresh it to see finished tests; tests still running do not have a card yet.

### 3. Add a report to an existing project {#existing-tests}

Run your usual pytest command from your project root and add `--live-report-path`. For example, if your tests live in `tests/`:

```console
python -m pytest tests/ --live-report-path reports/report.html
```

A relative report path is resolved from pytest's `rootdir`, not necessarily the directory where you ran the command. Look for `rootdir` in the session header. The plugin creates missing output directories and overwrites a report if you reuse its path. If you see `unrecognized arguments: --live-report-path`, check that you installed the plugin with the same Python interpreter and haven't disabled pytest's plugin autoloading.

## How to use each API {#api-reference}

Build on `test_demo.py` to [change the report output](#report-options), [run tests in parallel](#parallel), [add content to test cards](#case-content), or [read results back into Python](#read-report).

### Choose the output path and title {#report-options}

To save the report as `reports/arithmetic.html` and display `Arithmetic checks` as the page title, run:

```console
python -m pytest test_demo.py --live-report-path reports/arithmetic.html --live-report-title "Arithmetic checks"
```

When run from the demo's empty directory, this command writes to `reports/arithmetic.html` under that directory. `--live-report-path` is the full output filename, so include `.html` yourself. The default title is `pytest report`. Passing `--live-report-title` without a path does not enable reporting.

### Run tests in parallel with `pytest-xdist` {#parallel}

Install the optional `xdist` extra, then start two workers with `-n 2`:

```console
python -m pip install "pytest-live-report[xdist]"
python -m pytest test_demo.py -n 2 --live-report-path report.html
```

Open `report.html` to see all three results. Only the pytest controller writes the HTML; workers do not create separate files. Cards appear in the order results reach the controller, which can differ from the order in your test file. Sort by `nodeid` if your script needs a stable order.

### Add content to a test card {#case-content}

`test_demo.py` already imports `live_report` from `pytest_live_report`. Add the following snippets to `test_addition()`, before its assertion. After each change, repeat the quick-start command and expand the corresponding card. Except for `span_html()`, which can build a fragment in advance, call these methods while a test is running. The content is not written to HTML if reporting is disabled.

#### Use `log()` to record intermediate values {#log}

Replace the original log call with:

```python
live_report.log("Input:", 2, 2, "Result:", 2 + 2)
```

Look for `Input: 2 2 Result: 4` under **Log**. Arguments are joined with spaces, and embedded newlines create separate entries. `print()` output does not automatically appear in the card's **Log**.

#### Use `span_html()` to highlight part of a log line {#span-html}

Replace the log call with these two lines to display the result `4` in bold monospace:

```python
value = live_report.span_html(2 + 2, bold=True, code=True)
live_report.log("Result:", value)
```

`span_html()` returns a `Span`; it does not write a log entry by itself. Pass the fragment to `log()` to display it. Omit `code=True` if you only want bold text.

#### Use `case_name()` to rename a card {#case-name}

```python
live_report.case_name("Adding two numbers")
```

On the next run, the card title becomes `Adding two numbers`; the Python function name and its `nodeid` stay the same. For a parametrized test, the original `[parameter ID]` suffix is kept in the title.

#### Use `case_desc()` to explain what the test checks {#case-desc}

```python
live_report.case_desc("Verify that 2 + 2 equals 4.")
```

This sentence replaces the card description, which normally comes from the test function's docstring. It does not change the title.

#### Use `save_image()` to show an image in a card {#save-image}

Place a PNG named `example.png` next to `test_demo.py`, then add this to the test:

```python
live_report.save_image("example.png", caption="Example image")
```

Rerun the test from that directory and expand the card to see the image and caption. The image is embedded in the HTML, so you do not need to share it separately. Omit `caption` if you do not need one.

#### Use `attach()` to make a file downloadable {#attach}

Create `calculation.txt` next to `test_demo.py`, put `2 + 2 = 4` inside it, and add:

```python
live_report.attach("calculation.txt", caption="Calculation details")
```

Expand the card to download the file. Unlike the report path, relative image and attachment paths are resolved from the **current working directory**. A missing file raises `FileNotFoundError`. The HTML contains the files themselves, so check for sensitive data before sharing it.

### Use `read_report()` to find counts and failed tests {#read-report}

After generating `report.html` with the quick-start command, create `inspect_report.py` in the same directory, paste the code below, then run `python inspect_report.py`. If you wrote the report to a different path, use that path here too.

```python
from pytest_live_report import read_report

data = read_report("report.html")
print("Counts:", data["counts"])
for case in data["cases"]:
    if case["status"] == "failed":
        print(case["nodeid"], case["error"])
```

You should see one passed, one failed, and one skipped test, followed by `test_demo.py::test_intentional_failure`. `read_report()` accepts a string or `pathlib.Path`. `counts` is calculated from the cases on disk, and `cases` are returned in report order.

- `manifest` contains run metadata. Its `exitstatus` comes from pytest. The report's three status counts are separate from the pytest exit code: fixture or teardown errors count as `failed`, and expected failures (`xfail`) count as `skipped`.
- If the process is forcibly killed, cases already written are still readable. If the run manifest was not written, `manifest` is `None`. There may be no readable report data if the process stops before writing the first case.
- A missing path raises `FileNotFoundError`. A file with no report data blocks or invalid JSON in a block raises `ValueError`.
