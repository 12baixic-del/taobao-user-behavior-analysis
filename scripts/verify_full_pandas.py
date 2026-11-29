"""独立以 Pandas 与 NumPy 重算整份基准数据的清洗与日聚合。"""
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import argparse
from time import perf_counter

import numpy as np
import pandas as pd


def verify(source, results, evidence):
    evidence.mkdir(parents=True, exist_ok=True)
    first = 1511539200
    columns = ["user_id", "item_id", "category_id", "behavior", "epoch"]
    behaviors = ["pv", "fav", "cart", "buy"]
    expected_daily = pd.read_csv(results / "daily.csv").set_index("day")
    started = perf_counter()
    overall = Counter()
    users = set()
    viewers = set()
    buyers = set()
    daily_summaries = {}
    with TemporaryDirectory(dir=evidence) as temporary:
        partitions = Path(temporary)
        for frame in pd.read_csv(source, header=None, names=columns, chunksize=1_000_000,
                                 dtype={"user_id":"int32","item_id":"int32","category_id":"int32","epoch":"int64"}):
            clock = frame.epoch
            valid = frame[clock.between(first, first + 9 * 86400, inclusive="left")].copy()
            valid["behavior"] = pd.Categorical(valid.behavior, categories=behaviors).codes
            valid["epoch"] = valid.epoch.astype("int32")
            for offset, group in valid.groupby((valid.epoch - first) // 86400):
                with (partitions / f"{offset}.bin").open("ab") as target:
                    group.to_numpy(dtype="int32").tofile(target)
        for offset in range(9):
            day = str(date(2017, 11, 25) + timedelta(days=offset))
            matrix = np.fromfile(partitions / f"{offset}.bin", dtype="int32").reshape(-1, 5)
            frame = pd.DataFrame(matrix, columns=columns).drop_duplicates()
            counts = Counter(dict(zip(behaviors, np.bincount(frame.behavior, minlength=4).tolist())))
            actual = {"pv": counts["pv"], "buy_events": counts["buy"], "cart": counts["cart"], "fav": counts["fav"],
                      "dau": frame.user_id.nunique(),
                      "pv_users": frame.loc[frame.behavior == 0, "user_id"].nunique(),
                      "buy_users": frame.loc[frame.behavior == 3, "user_id"].nunique()}
            assert actual == expected_daily.loc[day].to_dict(), day
            daily_summaries[day] = actual
            overall.update(counts)
            users.update(frame.user_id.unique().tolist())
            viewers.update(frame.loc[frame.behavior == 0, "user_id"].unique().tolist())
            buyers.update(frame.loc[frame.behavior == 3, "user_id"].unique().tolist())
            print(day, len(frame), flush=True)
    summary = {"events": sum(overall.values()), "users": len(users), "pv_users": len(viewers),
               "buy_users": len(buyers), "pv": overall["pv"], "buy_events": overall["buy"]}
    reference = pd.read_csv(results / "overview.csv").iloc[0]
    assert summary == {name: int(reference[name]) for name in summary}
    expected = pd.read_csv(results / "behaviors.csv").set_index("behavior").events.to_dict()
    assert dict(overall) == expected
    (evidence / "pandas-clean.json").write_text(json.dumps(
        {"overview": summary, "behaviors": dict(overall), "daily": daily_summaries,
         "seconds": round(perf_counter()-started, 2)}, indent=2), encoding="utf-8")
    print(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    verify(args.source, args.results, args.evidence)


if __name__ == "__main__":
    main()
