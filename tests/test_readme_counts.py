"""README 寫的測試數量要和實際一樣：數字不用手動記，加了測試忘記改，這裡會失敗並告訴你要改成多少。

只在跑整套測試時檢查。只跑幾個檔、或用 -k／-m／--lf 篩掉一部分時數不出總數，就跳過。
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def test_readme_test_count_matches_the_suite(request):
    items = request.session.items
    ran = {Path(str(item.fspath)).name for item in items}
    every = {p.name for p in (ROOT / "tests").glob("test_*.py")}
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if ran != every or (reporter and reporter.stats.get("deselected")):
        pytest.skip("只跑了一部分測試，數不出總數")
    en = re.search(r"\| `tests/` \| (\d+) Python tests", (ROOT / "README.md").read_text(encoding="utf-8"))
    zh = re.search(r"\| `tests/` \| (\d+) 個測試", (ROOT / "README.zh-TW.md").read_text(encoding="utf-8"))
    assert en and zh, "README.md 或 README.zh-TW.md 裡找不到寫測試數量的那一行"
    written = {"README.md": int(en.group(1)), "README.zh-TW.md": int(zh.group(1))}
    assert written == {"README.md": len(items), "README.zh-TW.md": len(items)}, (
        f"實際有 {len(items)} 個測試，README 寫的是 {written}：請把兩份 README 的數字都改成 {len(items)}")
