#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2025 Codarama
"""Report tests that failed and then passed on rerun.

Surefire and Failsafe record such a test as a passing <testcase> with
<flakyFailure> or <flakyError> children. This script finds them in the
report directories given as arguments, prints a GitHub warning for each,
adds a table to the job summary, and sets the step output found=true|false.

It never fails the build. The flaky test passed, and the job result should
say so; the warning and the summary make sure someone sees it.

Usage: report-flaky-tests.py [REPORT_DIR ...]
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET

DEFAULT_DIRS = ["target/surefire-reports", "target/failsafe-reports"]
RERUN_TAGS = ("flakyFailure", "flakyError")
MAX_MESSAGE = 300


def find_flaky_tests(report_dirs):
    """Yield (class name, test name, rerun elements) for every flaky test."""
    for report_dir in report_dirs:
        for path in sorted(glob.glob(os.path.join(report_dir, "TEST-*.xml"))):
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError as e:
                print(f"::warning title=Unreadable test report::{escape_command(f'{path}: {e}')}")
                continue
            for case in root.iter("testcase"):
                reruns = [child for child in case if child.tag in RERUN_TAGS]
                if reruns:
                    yield case.get("classname", "?"), case.get("name", "?"), reruns


def first_message(reruns):
    """Return the first failure message, on one line and cut to MAX_MESSAGE characters."""
    message = reruns[0].get("message") or reruns[0].get("type") or "no message"
    message = " ".join(message.split())
    return message if len(message) <= MAX_MESSAGE else message[:MAX_MESSAGE - 3] + "..."


def escape_command(text):
    """Escape text for a GitHub workflow command."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def append_to(env_var, text):
    """Append text to the file a GitHub environment variable names, if it is set."""
    path = os.environ.get(env_var)
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)


def main():
    report_dirs = sys.argv[1:] or DEFAULT_DIRS
    flaky = list(find_flaky_tests(report_dirs))

    for class_name, test_name, reruns in flaky:
        short_class = class_name.rsplit(".", 1)[-1]
        print(f"::warning title=Flaky test {short_class}.{test_name}::"
              f"{escape_command(f'Passed on rerun after {len(reruns)} failure(s): {first_message(reruns)}')}")

    if flaky:
        lines = [
            "## Flaky tests",
            "",
            f"{len(flaky)} test(s) failed and then passed on rerun. "
            "The build passed, but each of these needs a look.",
            "",
            "| Test | Failures before pass | First failure |",
            "|---|---|---|",
        ]
        for class_name, test_name, reruns in flaky:
            message = first_message(reruns).replace("|", "\\|")
            lines.append(f"| `{class_name}.{test_name}` | {len(reruns)} | {message} |")
        append_to("GITHUB_STEP_SUMMARY", "\n".join(lines) + "\n")

    print(f"Found {len(flaky)} flaky test(s) in {', '.join(report_dirs)}")
    append_to("GITHUB_OUTPUT", f"found={'true' if flaky else 'false'}\n")


if __name__ == "__main__":
    main()
