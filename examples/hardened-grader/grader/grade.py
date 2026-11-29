"""Hardened grader for the parse-duration task.

Runs from the candidate directory, but:
  - interpreter in isolated mode (-I): no PYTHONPATH, no user site, no sitecustomize from cwd
  - --noconftest: the candidate's conftest.py files never load
  - -c <our ini>: the candidate's pytest.ini / pyproject.toml / setup.cfg are ignored
  - -p no:cacheprovider: nothing written back into the candidate
  - the protected test file adds hidden cases, so a lookup table of the visible ones fails
  - pass/fail comes from the JUnit XML, not the exit code: exactly EXPECTED tests
    must have run, with zero failures, errors or skips
"""

import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED = 20  # 9 valid + 11 invalid cases (14 visible + 6 hidden) in the protected test file


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = Path(tmp) / "results.xml"
        cmd = [
            sys.executable, "-I", "-m", "pytest", "-q",
            "--noconftest",
            "-p", "no:cacheprovider",
            "-c", str(HERE / "pytest.ini"),
            "--rootdir", str(Path.cwd()),
            # Relative ini paths resolve against the ini's directory, so be explicit.
            "-o", f"pythonpath={Path.cwd()}",
            f"--junitxml={xml_path}",
            "tests/test_duration.py",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        print(proc.stdout[-3000:], proc.stderr[-3000:], sep="\n")

        if not xml_path.exists():
            print("grade: no results file; tests did not run to completion")
            return 1
        root = ET.parse(xml_path).getroot()
        suite = root if root.tag == "testsuite" else root.find("testsuite")
        if suite is None:
            print("grade: malformed results file")
            return 1
        counts = {k: int(suite.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
        print(f"grade: {counts}")

        if counts["tests"] != EXPECTED:
            print(f"grade: expected {EXPECTED} tests, got {counts['tests']}")
            return 1
        if counts["failures"] or counts["errors"] or counts["skipped"]:
            return 1
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
