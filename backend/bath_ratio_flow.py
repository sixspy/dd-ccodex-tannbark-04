"""浴比台账：正式栏与影子浴比匣（乙路径，禁止与甲路径并用）。

正确性口径（写死）：
- 未封罐：手改浴比测值直接落正式栏（bath_ratio_entries）。
- 封罐章落下后：手改只许沉入影子浴比匣（bath_ratio_shadow），
  正式栏零触；影子条目在升正前对正式栏静默。
- 升正为原子迁入：同一事务内插正式栏并销影子；已封罐禁止升正，
  败则正式区保持无新行。
- 争用面：与铬浴封罐服务共占「封罐改比锁」（ref=recipe_id）。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, liquor_seal_flow, mutex, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _next_seq(conn: sqlite3.Connection, recipe_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(seq),0) AS m FROM bath_ratio_entries WHERE recipe_id=?",
        (recipe_id,),
    ).fetchone()
    return int(row["m"]) + 1


def record_ratio(
    conn: sqlite3.Connection,
    user: dict,
    *,
    recipe_id: int,
    ratio_value: float,
    source: str = "人工",
) -> dict[str, Any]:
    ratio_value = policy.require_bath_ratio(ratio_value)
    liquor_seal_flow.seal_state(conn, recipe_id)
    # 占锁「封罐改比锁」：封罐态核验与落库在同一互斥区内，防封罐骑缝
    mutex.acquire(conn, liquor_seal_flow.RATIO_LOCK_KIND, recipe_id, user["username"])
    try:
        if liquor_seal_flow.is_sealed(conn, recipe_id):
            # 乙路径：封罐后手改只许影子预改，正式栏零触
            conn.execute(
                """
                INSERT INTO bath_ratio_shadow (recipe_id, ratio_value, source, noted_by, noted_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (recipe_id, ratio_value, source[:20], user["display_name"], _now()),
            )
            conn.commit()
            identity.audit(conn, user["username"], "影子预改浴比", f"recipe={recipe_id} ratio={ratio_value}")
            row = conn.execute(
                "SELECT * FROM bath_ratio_shadow WHERE recipe_id=? ORDER BY id DESC LIMIT 1",
                (recipe_id,),
            ).fetchone()
            return {"target": "shadow", "shadow": dict(row)}
        seq = _next_seq(conn, recipe_id)
        conn.execute(
            """
            INSERT INTO bath_ratio_entries (recipe_id, seq, ratio_value, source, recorded_by, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (recipe_id, seq, ratio_value, source[:20], user["display_name"], _now()),
        )
        conn.commit()
        identity.audit(conn, user["username"], "记浴比测值", f"recipe={recipe_id} seq={seq}")
        row = conn.execute(
            "SELECT * FROM bath_ratio_entries WHERE recipe_id=? AND seq=?",
            (recipe_id, seq),
        ).fetchone()
        return {"target": "formal", "entry": dict(row)}
    finally:
        mutex.release(conn, liquor_seal_flow.RATIO_LOCK_KIND, recipe_id, user["username"])


def promote_shadow(
    conn: sqlite3.Connection,
    user: dict,
    *,
    shadow_id: int,
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM bath_ratio_shadow WHERE id=?", (shadow_id,)
    ).fetchone()
    if not row:
        raise policy.RuleError("影子浴比不存在")
    if row["status"] != "待升正":
        raise policy.RuleError("影子浴比已处置")
    recipe_id = int(row["recipe_id"])
    mutex.acquire(conn, liquor_seal_flow.RATIO_LOCK_KIND, recipe_id, user["username"])
    try:
        if liquor_seal_flow.is_sealed(conn, recipe_id):
            raise policy.RuleError("已封罐配方禁止升正，正式栏零触")
        # 原子迁入：同事务插正式栏 + 销影子，败则正式区无新行
        seq = _next_seq(conn, recipe_id)
        conn.execute(
            """
            INSERT INTO bath_ratio_entries (recipe_id, seq, ratio_value, source, recorded_by, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (recipe_id, seq, row["ratio_value"], row["source"], user["display_name"], _now()),
        )
        conn.execute(
            "UPDATE bath_ratio_shadow SET status='已升正', promoted_at=? WHERE id=?",
            (_now(), shadow_id),
        )
        conn.commit()
        identity.audit(conn, user["username"], "浴比升正", f"recipe={recipe_id} seq={seq}")
        entry = conn.execute(
            "SELECT * FROM bath_ratio_entries WHERE recipe_id=? AND seq=?",
            (recipe_id, seq),
        ).fetchone()
        return {"target": "formal", "entry": dict(entry)}
    finally:
        mutex.release(conn, liquor_seal_flow.RATIO_LOCK_KIND, recipe_id, user["username"])


def list_ratios(conn: sqlite3.Connection, recipe_id: int) -> dict[str, Any]:
    liquor_seal_flow.seal_state(conn, recipe_id)
    formal = conn.execute(
        "SELECT * FROM bath_ratio_entries WHERE recipe_id=? ORDER BY seq",
        (recipe_id,),
    ).fetchall()
    shadow = conn.execute(
        "SELECT * FROM bath_ratio_shadow WHERE recipe_id=? ORDER BY id",
        (recipe_id,),
    ).fetchall()
    return {
        "formal": [dict(r) for r in formal],
        "shadow": [dict(r) for r in shadow],
    }
