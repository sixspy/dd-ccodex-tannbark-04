"""tannbark-04 · 失败测乙：鞣液页把已封罐刷成可改假绿（须红）。

口径：鞣液页（frontend/js/views/seal.js）的浴比区——
- 正式测值按钮必须带封态闸（未封罐才出现主绿钮）；
- 已封罐只许幽灵钮「影子预改」，不得刷成可改假绿；
- 页面须真接浴比台账接口并分列正式栏与影子浴比匣。
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEAL_VIEW = ROOT / "frontend" / "js" / "views" / "seal.js"
API_JS = ROOT / "frontend" / "js" / "api.js"


def test_f04_sealed_recipe_not_painted_editable_green():
    src = SEAL_VIEW.read_text(encoding="utf-8")
    # 已封罐不得出现无主闸的绿色「记正式测值」：主绿钮必须挂在封态闸上
    assert re.search(r'<button\s+v-if="!curSealed"\s+class="btn"', src), (
        "鞣液页缺少封态闸：正式测值主绿钮未按 !curSealed 门控"
    )
    # 已封罐一侧只许幽灵钮（非绿），且明示影子预改
    assert re.search(r'<button\s+v-else\s+class="btn btn-ghost"', src), (
        "已封罐仍刷主绿钮（假绿）：须降为 btn-ghost 幽灵钮"
    )
    assert "影子预改" in src, "已封罐手改未标注影子预改"
    assert "已封·正式栏零触" in src, "已封罐缺少禁改正式栏的明示徽标"


def test_f04_ratio_panel_lists_formal_and_shadow():
    src = SEAL_VIEW.read_text(encoding="utf-8")
    assert "影子浴比匣" in src, "鞣液页未列出影子浴比匣"
    assert "BarkApi.ratioList" in src, "鞣液页未接浴比台账接口"
    # 每一个 saveRatio 按钮都必须挂在封态闸上，不得有裸奔入口
    assert src.count('@click="saveRatio"') == 2


def test_f04_api_client_wires_ratio_endpoints():
    src = API_JS.read_text(encoding="utf-8")
    assert "ratioList" in src
    assert "ratioRecord" in src
    assert "ratioPromote" in src
