"""Offline project verification script: Python syntax check + pure logic tests + credential scan."""

import compileall
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def check_syntax() -> bool:
    print("=== 1. Compiling all Python files for syntax validation ===")
    ok = compileall.compile_dir(str(ROOT), quiet=1, force=True)
    print("Syntax check:", "PASS" if ok else "FAIL")
    return ok


def check_secrets() -> bool:
    print("=== 2. Scanning project for accidental hardcoded credentials/secrets ===")
    forbidden_patterns = [
        re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
        re.compile(r"sk-[0-9A-Za-z]{20,}"),
        re.compile(r"ghp_[0-9A-Za-z]{20,}"),
        re.compile(r"DB_PASSWORD\s*=\s*['\"]?[^\s#'\"]+"),
    ]
    issues = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix in (".svg", ".pyc"):
            continue
        if path.name == "check_project.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pat in forbidden_patterns:
            match = pat.search(text)
            if match:
                snippet = match.group(0)
                if "your_root_password" in snippet or "<" in snippet or snippet.endswith("=`") or snippet.endswith("=``"):
                    continue
                issues.append(f"{path.relative_to(ROOT)}: {snippet[:40]}")
    if issues:
        for item in issues:
            print("  POTENTIAL SECRET:", item)
        return False
    print("Credential scan: PASS (zero hardcoded keys or DB passwords found)")
    return True


def run_pure_tests() -> bool:
    print("=== 3. Running standalone pure-logic unittest suite ===")
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_pure_logic")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return result.wasSuccessful()


if __name__ == "__main__":
    ok_syntax = check_syntax()
    ok_secrets = check_secrets()
    ok_tests = run_pure_tests()
    if not (ok_syntax and ok_secrets and ok_tests):
        sys.exit(1)
    print("\nALL OFFLINE CHECKS PASSED.")
    print("Reminder: Flask + MySQL integration pytest suites must be run locally against MySQL.")
