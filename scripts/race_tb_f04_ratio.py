#!/usr/bin/env python3
"""tannbark-04 · 并发双请求脚本：同班双会话争「封罐改比锁」。

两个线程模拟丁班同一账号的两个并发会话，同时对同一配方占
「封罐改比锁」（持锁 0.3s 保证争用窗口）。锁争用服务若放双方
同成（双成），争用面即失守：脚本退出 1；恰一方占成才退出 0。

用法：python3 scripts/race_tb_f04_ratio.py --db /tmp/tb_f04_race.db
stdout 末行为 JSON 裁决，供 tests/tb_f04_race_ratio.py 断言。
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend import identity, mutex, store  # noqa: E402

LOCK_KIND = "封罐改比锁"
HOLD_SEC = 0.3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--ref-id", type=int, default=3, help="配方 id（种子铬浴 LIQ-CH-03）")
    args = ap.parse_args()

    conn = store.connect(Path(args.db))
    store.bootstrap(conn)
    # 鉴权令牌沿用既有配置：真实登录取会话用户作为持锁人
    token = identity.login(conn, "tanner", "bark-demo")["token"]
    user = identity.require(conn, token, write=True)
    holder = user["username"]
    db_path = Path(args.db)

    barrier = threading.Barrier(2)
    results: list[dict] = []

    def worker(tag: str) -> None:
        # 每个请求一条独立连接（双请求各自落库），并给库级写忙留出让窗口
        wconn = store.connect(db_path)
        wconn.execute("PRAGMA busy_timeout = 5000")
        acquired = False
        try:
            barrier.wait(timeout=10)
            mutex.acquire(wconn, LOCK_KIND, args.ref_id, holder)
            acquired = True
            time.sleep(HOLD_SEC)  # 持锁窗口，压出争用
            results.append({"tag": tag, "ok": True})
        except PermissionError as exc:
            results.append({"tag": tag, "ok": False, "error": str(exc)})
        except Exception as exc:  # 争用异常同样记为未占成，纳入裁决
            results.append({"tag": tag, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
        finally:
            if acquired:
                mutex.release(wconn, LOCK_KIND, args.ref_id, holder)
            wconn.close()

    threads = [threading.Thread(target=worker, args=(f"req-{i + 1}",)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    successes = sum(1 for r in results if r["ok"])
    verdict = {
        "lock": LOCK_KIND,
        "ref_id": args.ref_id,
        "holder": holder,
        "requests": sorted(results, key=lambda r: r["tag"]),
        "successes": successes,
        "double_acquire": successes != 1,
    }
    print(json.dumps(verdict, ensure_ascii=False))
    return 1 if successes != 1 else 0


if __name__ == "__main__":
    sys.exit(main())
