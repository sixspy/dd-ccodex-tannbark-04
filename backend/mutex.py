"""实体级互斥，防止并发结批与重复扣面积。

争用口径：一把 (kind, ref_id) 锁同一时刻只许一方占用，
同持有者亦不可重入（同班双会话不得双成）；
持锁方崩溃留下的过期锁（超 ttl_sec）可被接管。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _expired(acquired_at: str, ttl_sec: int) -> bool:
    try:
        at = datetime.fromisoformat(acquired_at)
    except ValueError:
        return True
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - at).total_seconds() > ttl_sec


def acquire(conn: sqlite3.Connection, kind: str, ref_id: int, holder: str, ttl_sec: int = 900) -> None:
    kind = kind.strip()
    for _ in range(2):
        try:
            conn.execute(
                """
                INSERT INTO mutex_locks (kind, ref_id, holder, acquired_at)
                VALUES (?, ?, ?, ?)
                """,
                (kind, ref_id, holder, _now()),
            )
            conn.commit()
            return
        except sqlite3.IntegrityError:
            row = conn.execute(
                "SELECT holder, acquired_at FROM mutex_locks WHERE kind=? AND ref_id=?",
                (kind, ref_id),
            ).fetchone()
            if row and _expired(row["acquired_at"], ttl_sec):
                # 过期锁接管：按原时间戳乐观删除，再回头重试占用
                conn.execute(
                    "DELETE FROM mutex_locks WHERE kind=? AND ref_id=? AND acquired_at=?",
                    (kind, ref_id, row["acquired_at"]),
                )
                conn.commit()
                continue
            blocker = row["holder"] if row else "他方"
            raise PermissionError(f"资源被 {blocker} 占用")
        except sqlite3.OperationalError as exc:
            # 库级写忙（他连接持写事务）视同争用失败，不得当成占成
            if "locked" in str(exc).lower():
                raise PermissionError("资源被占用（库写忙）") from exc
            raise
    raise PermissionError("锁竞争未决，请重试")


def release(conn: sqlite3.Connection, kind: str, ref_id: int, holder: str) -> None:
    conn.execute(
        "DELETE FROM mutex_locks WHERE kind=? AND ref_id=? AND holder=?",
        (kind, ref_id, holder),
    )
    conn.commit()


def list_locks(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT id, kind, ref_id, holder, acquired_at FROM mutex_locks ORDER BY acquired_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]
