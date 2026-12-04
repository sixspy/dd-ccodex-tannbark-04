"""tannbark-04 · 争用失败测：封罐改比锁双成须红。

占锁「封罐改比锁」：同班双会话并发争同一把锁，
锁争用服务放双成即红。本测只钉锁争用服务，不借浴比台账
或鞣液页的改动救绿（假绿分属不同服务，禁止单点救齐三红）。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "race_tb_f04_ratio.py"


def test_f04_seal_ratio_lock_double_acquire_must_be_red(tmp_path):
    db = tmp_path / "tb_f04_race.db"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--db", str(db)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.stdout.strip(), f"脚本无裁决输出：{proc.stderr}"
    verdict = json.loads(proc.stdout.strip().splitlines()[-1])
    assert verdict["lock"] == "封罐改比锁"
    assert len(verdict["requests"]) == 2
    assert proc.returncode == 0, f"封罐改比锁双成（争用面失守）：{verdict}"
    assert verdict["successes"] == 1
    assert verdict["double_acquire"] is False
