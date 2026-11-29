"""以合成事件验证清洗、时序边界与留存。"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.run_portfolio import run


def table(directory, name):
    with (directory / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class PortfolioPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name)
        source = root / "events.csv"
        first = 1511539200
        source.write_text("\n".join(f"{u},{item},{category},{kind},{time}" for u, item, category, kind, time in [
            (1, 1, 1, "pv", first),
            (1, 1, 1, "pv", first),
            (1, 1, 1, "cart", first),     # 同秒意向不能证明路径
            (1, 1, 1, "buy", first + 2),
            (1, 2, 1, "fav", first + 3),  # 跨商品用户级有效
            (1, 1, 1, "buy", first + 86400),
            (2, 1, 2, "buy", first),      # 首次意向前的购买
            (2, 1, 2, "pv", first + 4),
            (2, 1, 2, "cart", first + 5),
            (2, 1, 2, "buy", first + 5),  # 同秒购买也排除
            (2, 1, 2, "buy", first + 6),
            (3, 3, 3, "buy", first + 86400),
            (4, 3, 3, "pv", first + 2 * 86400),
            (5, 3, 3, "pv", first - 1),
            (5, 3, 3, "pv", first + 9 * 86400),
            ("", 3, 3, "pv", first),
            ("1.0", 3, 3, "pv", first),
            (0, 3, 3, "pv", first),
            (5, 3, 3, "unknown", first),
            (5, 3, 3, "pv", "bad"),
            (5, 3, 3, "pv", "99999999999999999999999"),
        ]) + "\n", encoding="utf-8")
        cls.output = root / "results"
        run(source, cls.output, root / "tmp", "512MB", 2)

    def test_quality_and_duplicate_balance(self):
        counts = {row["quality"]: int(row["events"]) for row in table(self.output, "quality")}
        self.assertEqual(counts, {"invalid_behavior":1, "invalid_id":2, "invalid_timestamp":2,
                                  "missing":1, "outside_window":2, "valid":13})
        overview = table(self.output, "overview")[0]
        self.assertEqual((overview["events"], overview["users"], overview["buy_users"]), ("12", "4", "3"))
        self.assertEqual((overview["first_day"], overview["last_day"]), ("2017-11-25", "2017-11-27"))

    def test_path_order_scope_and_event_coverage(self):
        self.assertEqual(table(self.output, "user_paths"), [{"browse":"3", "intent":"2", "buy":"2"}])
        self.assertEqual(table(self.output, "item_paths"),
                         [{"browse":"3", "intent":"1", "buy":"1", "buy_users":"1"}])
        self.assertEqual(table(self.output, "coverage")[0]["buy"], "2")

    def test_cohort_keeps_zero_and_omits_censored_day(self):
        first = [row for row in table(self.output, "cohort") if row["cohort_date"] == "2017-11-25"]
        self.assertEqual([(row["day_offset"], row["active_users"]) for row in first],
                         [("0", "2"), ("1", "1"), ("2", "0")])
        last = [row["day_offset"] for row in table(self.output, "cohort") if row["cohort_date"] == "2017-11-27"]
        self.assertEqual(last, ["0"])
