"""审计原始事件、按日去重并导出可公开使用的聚合指标。"""
import argparse
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import perf_counter

import duckdb
import psutil

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = "{'user_id':'VARCHAR','item_id':'VARCHAR','category_id':'VARCHAR','behavior':'VARCHAR','epoch':'VARCHAR'}"
REFERENCE_SHA256 = "46fdd7d389c1ddc7922eb7d9014af5573a4a3045da28c6c46197636873d8f1a9"


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def read_source(connection, source):
    connection.execute(
        f"CREATE TEMP VIEW source_events AS SELECT * FROM read_csv({literal(source)}, "
        f"header=false, auto_detect=false, delim=',', columns={COLUMNS})"
    )
    connection.execute((ROOT / "sql/clean_events.sql").read_text(encoding="utf-8"))


def export(connection, query, file):
    connection.execute(f"COPY ({query}) TO {literal(file)} (FORMAT CSV, HEADER)")


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def clean(connection, staging, clean_dir, output):
    started = perf_counter()
    export(connection, """
        SELECT quality, count(*) events, min(epoch) min_epoch, max(epoch) max_epoch,
               count_if(behavior='pv') pv, count_if(behavior='cart') cart,
               count_if(behavior='fav') fav, count_if(behavior='buy') buy_events
        FROM classified GROUP BY quality ORDER BY quality
    """, output / "quality.csv")
    print(f"质量扫描 {perf_counter() - started:.2f} 秒", flush=True)
    connection.execute(f"""
        COPY (SELECT user_id, item_id, category_id, behavior, epoch,
                     CAST(epoch_ms((epoch + 28800) * 1000) AS DATE) AS day
              FROM classified WHERE quality = 'valid')
        TO {literal(staging)} (FORMAT PARQUET, PARTITION_BY (day), COMPRESSION zstd)
    """)
    partitions = sorted(staging.glob("day=*/*.parquet"))
    if not partitions:
        raise ValueError("分析窗口内没有有效记录")
    print(f"写入按日分区 {perf_counter() - started:.2f} 秒", flush=True)
    for offset in range(9):
        day = date(2017, 11, 25) + timedelta(days=offset)
        glob = staging / f"day={day}/*.parquet"
        if not list(glob.parent.glob("*.parquet")):
            continue
        connection.execute(f"""
            COPY (
                SELECT user_id, item_id, category_id, behavior, epoch, day
                FROM read_parquet({literal(glob)}, hive_partitioning=true)
                GROUP BY ALL
            ) TO {literal(clean_dir / f'{day}.parquet')} (FORMAT PARQUET, COMPRESSION zstd)
        """)
        print(f"{day} 精确去重完成", flush=True)
    connection.execute(f"CREATE TEMP VIEW events AS SELECT * FROM read_parquet({literal(clean_dir / '*.parquet')})")


def queries(connection, output):
    sql = (ROOT / "sql/portfolio.sql").read_text(encoding="utf-8")
    stages = re.split(r"^-- query: (\w+)\s*$", sql, flags=re.MULTILINE)
    timings = {}
    for name, query in zip(stages[1::2], stages[2::2]):
        started = perf_counter()
        query = query.strip().removesuffix(";")
        if name == "user_features":
            connection.execute(query)
        else:
            export(connection, query, output / f"{name}.csv")
        timings[name] = round(perf_counter() - started, 2)
        print(f"{name} {timings[name]:.2f} 秒", flush=True)
    return timings


def run(source, output, workspace, memory, threads):
    started = perf_counter()
    source_hash = digest(source)
    if source_hash != REFERENCE_SHA256 and output == ROOT / 'outputs/full':
        raise ValueError('自定义输入需用 --output 指定单独结果目录。')
    workspace.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="run-", dir=workspace, ignore_cleanup_errors=True) as temporary:
        run_dir = Path(temporary)
        clean_dir = run_dir / "clean"
        clean_dir.mkdir()
        results = run_dir / "results"
        results.mkdir()
        with duckdb.connect() as connection:
            connection.execute(f"SET memory_limit = {literal(memory)}")
            connection.execute(f"SET threads = {threads}")
            connection.execute(f"SET temp_directory = {literal(run_dir / 'spill')}")
            connection.execute("SET preserve_insertion_order = false")
            read_source(connection, source)
            clean(connection, run_dir / "partitions", clean_dir, results)
            clean_seconds = round(perf_counter() - started, 2)
            timings = queries(connection, results)
        metrics = psutil.Process().memory_info()
        metadata = {
            "scope": "完整基准文件" if source_hash == REFERENCE_SHA256 else "自定义输入，范围待确认",
            "sha256": source_hash, "source_bytes": source.stat().st_size,
            "duckdb_version": duckdb.__version__, "threads": threads, "memory_limit": memory,
            "seconds_through_cleaning_including_hash": clean_seconds,
            "sql_seconds": timings, "total_seconds": round(perf_counter() - started, 2),
            "peak_process_rss_mib": round(metrics.peak_wset / 2**20, 1) if hasattr(metrics, "peak_wset") else None,
            "staged_parquet_mib": round(sum(p.stat().st_size for p in (run_dir / "partitions").rglob("*.parquet")) / 2**20, 1),
            "deduplicated_parquet_mib": round(sum(p.stat().st_size for p in clean_dir.glob("*.parquet")) / 2**20, 1),
        }
        (results / "run.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        output.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".results-", dir=output) as staging:
            staging = Path(staging)
            files = [*sorted(results.glob("*.csv")), results / "run.json"]
            for file in files:
                copyfile(file, staging / file.name)
            for file in files:
                (staging / file.name).replace(output / file.name)
        return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/raw/UserBehavior.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/full")
    parser.add_argument("--workspace", type=Path, default=ROOT / ".analysis-cache")
    parser.add_argument("--memory", default="4GB")
    parser.add_argument("--threads", type=int, default=6, choices=range(1, 33), metavar="1–32")
    options = parser.parse_args()
    print(json.dumps(run(options.input.resolve(), options.output.resolve(), options.workspace.resolve(),
                         options.memory, options.threads), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
