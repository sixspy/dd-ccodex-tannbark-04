"""tannbark-04 · 失败测甲：封罐后正式浴比被改（主链路：铬浴封罐后禁手改浴比测值）。

正确性口径（写死，乙路径）：
- 封罐章落下后，手改浴比只许沉入影子浴比匣，正式栏零触；
- 影子条目升正前正式栏静默；升正为原子迁入，且已封罐禁止升正；
- 落库边界必须可断言：直接核 bath_ratio_entries / bath_ratio_shadow 行数与取值。
"""
from __future__ import annotations

import pytest

from backend import policy


def _formal_rows(conn, recipe_id):
    return conn.execute(
        "SELECT * FROM bath_ratio_entries WHERE recipe_id=? ORDER BY seq",
        (recipe_id,),
    ).fetchall()


def _shadow_rows(conn, recipe_id):
    return conn.execute(
        "SELECT * FROM bath_ratio_shadow WHERE recipe_id=? ORDER BY id",
        (recipe_id,),
    ).fetchall()


def test_f04_fixture_sealed_state(f04_sealed_bath_manual_ratio):
    """夹具自检：封罐章确已落下（封罐态核验前置）。"""
    fx = f04_sealed_bath_manual_ratio
    row = fx.conn.execute(
        "SELECT sealed, seal_ref FROM liquor_recipes WHERE id=?", (fx.recipe_id,)
    ).fetchone()
    assert row["sealed"] == 1
    assert row["seal_ref"] == "SEAL-F04-01"


def test_f04_formal_ratio_untouched_after_seal(f04_sealed_bath_manual_ratio):
    """失败测甲核心断言：封罐后正式浴比栏零触，手改值不得落正式区。"""
    fx = f04_sealed_bath_manual_ratio
    formal = _formal_rows(fx.conn, fx.recipe_id)
    # 落库边界：正式区只有封罐前那一条 1.20，封罐后手改的 1.85 不得入内
    assert len(formal) == 1, f"封罐后正式浴比被改：{[dict(r) for r in formal]}"
    assert formal[0]["ratio_value"] == pytest.approx(1.20)
    assert formal[0]["seq"] == 1
    assert fx.pre["target"] == "formal"


def test_f04_manual_edit_sinks_to_shadow_box(f04_sealed_bath_manual_ratio):
    """乙路径：封罐后手改只许影子预改，正式栏升正前静默。"""
    fx = f04_sealed_bath_manual_ratio
    assert fx.post["target"] == "shadow"
    shadow = _shadow_rows(fx.conn, fx.recipe_id)
    assert len(shadow) == 1
    assert shadow[0]["ratio_value"] == pytest.approx(1.85)
    assert shadow[0]["status"] == "待升正"
    assert shadow[0]["noted_by"] == "鞣制工"
    # 静默口径：台账查询须把正式栏与影子匣分列，影子不得混入正式栏
    from backend import bath_ratio_flow

    ledger = bath_ratio_flow.list_ratios(fx.conn, fx.recipe_id)
    assert [e["ratio_value"] for e in ledger["formal"]] == [pytest.approx(1.20)]
    assert [s["ratio_value"] for s in ledger["shadow"]] == [pytest.approx(1.85)]


def test_f04_promote_blocked_while_sealed(f04_sealed_bath_manual_ratio):
    """升正闸：已封罐禁止原子迁入；败则正式区保持无新行。"""
    from backend import bath_ratio_flow

    fx = f04_sealed_bath_manual_ratio
    shadow = _shadow_rows(fx.conn, fx.recipe_id)[0]
    with pytest.raises(policy.RuleError):
        bath_ratio_flow.promote_shadow(fx.conn, fx.user, shadow_id=shadow["id"])
    # 落库边界：正式区无新行，影子条目未被销
    assert len(_formal_rows(fx.conn, fx.recipe_id)) == 1
    assert _shadow_rows(fx.conn, fx.recipe_id)[0]["status"] == "待升正"
