"""按功能选择 pytest 用例 —— 供一键启动器调用(避免 .bat 里拼 `-m pytest` 的引号问题)。

用法::

    python tools/run_tests.py                # 日常流程用例(六个测试根)
    python tools/run_tests.py stock_market_HK/tests       # 只跑某个目录
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import uuid
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: 子进程(pytest)要用的导入根 —— 只在本进程里 insert 是不够的, 必须经环境变量传下去,
#: 否则直接双击本脚本(没经过 .bat)时会报 "No module named pytest"。
_PATHS = [ROOT / "pylibs", ROOT / "common", ROOT / "stock_market_A",
          ROOT / "stock_market_HK", ROOT / "stock_market_USA",
          ROOT / "stock_market_GLOBAL", ROOT]
for _p in _PATHS:
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from quant_common.futu._bootstrap import ensure_utf8_stdio  # noqa: E402

#: 六个测试根(与 AGENTS.md 的表格一致)
TEST_ROOTS = ("tools/tests", "common/tests", "stock_market_A/tests",
              "stock_market_HK/tests", "stock_market_USA/tests",
              "stock_market_GLOBAL/tests")


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feature", action="append", default=[])
    parser.add_argument("--reason", choices=("new", "changed", "bc-fix"))
    parser.add_argument("--features", action="store_true", help="list unit feature identifiers")
    args, targets = parser.parse_known_args()
    catalog = json.loads((ROOT / "tools/test-catalog.json").read_text(encoding="utf-8"))
    unit_features = {
        module.removesuffix(".py") + ("::" + case.split("::")[0] if "::" in case else "")
        for module, tiers in catalog.items() for case in tiers["A"]
    }
    if args.features:
        print("\n".join(sorted(unit_features)))
        return 0
    if bool(args.feature) != bool(args.reason) or (args.feature and targets):
        parser.error("use --feature ID --reason new|changed|bc-fix, without pytest filters")
    if set(args.feature) - unit_features:
        parser.error("unknown unit feature; see --features")
    env = dict(os.environ)
    env.pop("QUANT_SELECTED_UNITS", None)
    if args.feature:
        env.update(QUANT_SELECTED_UNITS=json.dumps(args.feature), PYTEST_ADDOPTS="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        targets = list(dict.fromkeys(f.split("::")[0] + ".py" for f in args.feature))
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = os.pathsep.join([str(p) for p in _PATHS if p.is_dir()] + ([existing] if existing else []))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    parent = ROOT / "work/test-tmp"
    if parent.resolve() != parent:
        raise ValueError("Temporary path crosses a link")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pytest-", dir=parent) as temporary:
        env.update(dict.fromkeys(["TEMP", "TMP", "TMPDIR"], temporary))
        cmd = [sys.executable, "-B", "-m", "pytest", *(targets or TEST_ROOTS), "-q",
               "--no-header", "-p", "no:cacheprovider", "--basetemp", str(Path(temporary) / "pytest")]
        if args.feature:
            output = Path(temporary) / "diagnostic.txt"
        else:
            evidence = ROOT / "work/test-evidence" / ("pytest-" + uuid.uuid4().hex[:12])
            evidence.mkdir(parents=True)
            output = evidence / "output.txt"
        with output.open("w+", encoding="utf-8") as log:
            env["PYTHONIOENCODING"] = "utf-8"
            result = subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            if not args.feature or (result.returncode and sys.stderr.isatty() and not os.environ.get("CI")):
                log.seek(0)
                print(log.read(), end="")
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
