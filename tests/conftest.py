"""tannbark-04 本班夹具。

夹具「封罐后手改浴比」：丁班铬浴已封罐仍手改浴比测值的事故复现。
本班独核收束：铬浴封罐后禁手改浴比不得借邻题夹具代过，
故夹具独立自建，不复用 test_smoke 的 client 夹具。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend import identity, liquor_seal_flow, store


@pytest.fixture
def f04_sealed_bath_manual_ratio(tmp_path):
    """夹具「封罐后手改浴比」。

    时序：建铬浴配方 → 封罐前记正式浴比 1.20 → 封罐（SEAL-F04-01）
    → 封罐章落下后手改浴比为 1.85（事故动作）。
    """
    from backend import bath_ratio_flow  # 浴比台账服务（联改另一侧）

    conn = store.connect(tmp_path / "tb_f04.db")
    store.bootstrap(conn)
    # 鉴权令牌沿用既有配置：种子账号走真实登录链路
    token = identity.login(conn, "tanner", "bark-demo")["token"]
    user = identity.require(conn, token, write=True)

    recipe = liquor_seal_flow.create_recipe(
        conn,
        user,
        recipe_code="LIQ-CH-F04",
        tannin_pct=15.0,
        salt_pct=9.0,
        fatliquor_pct=2.0,
        target_ph=3.8,
        note="丁班铬浴",
    )
    pre = bath_ratio_flow.record_ratio(
        conn, user, recipe_id=recipe["id"], ratio_value=1.20, source="人工"
    )
    seal = liquor_seal_flow.seal_recipe(
        conn, user, recipe_id=recipe["id"], event_code="SEAL-F04-01", memo="丁班封罐"
    )
    # 事故动作：封罐后手改浴比测值
    post = bath_ratio_flow.record_ratio(
        conn, user, recipe_id=recipe["id"], ratio_value=1.85, source="人工"
    )
    yield SimpleNamespace(
        conn=conn,
        user=user,
        recipe_id=recipe["id"],
        pre=pre,
        seal=seal,
        post=post,
    )
    conn.close()
