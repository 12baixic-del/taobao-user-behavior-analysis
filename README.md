# 淘宝用户行为分析

**Taobao User Behavior Analysis** · [English overview](docs/ENGLISH.md)

使用 Python、DuckDB 和 SQL 分析淘宝用户的活跃、购物行为路径、留存和购买频次。公开仓库提供分析代码、统计方法和使用合成事件的自动化测试。天池数据、实际分析结果、图表和展示网页均保存在本地。

## 分析流程

1. 审计五列事件的缺失、ID、行为类型和时间戳，按北京时间过滤观察窗口。
2. 按日写入 Parquet、逐日精确去重，再用 DuckDB 汇总行为和用户指标。
3. 分别计算用户级与同商品的严格顺序漏斗、Cohort 留存、购买频次和 RF 分层。
4. 用独立的 Pandas 分块实现复核逐日和全期计数。

[指标口径](sql/README.md) · [数据来源、许可及字段](data/README.md)

## 运行测试与本地复现

使用 Python 3.11 或更高版本。以下测试使用程序构造的合成事件，可在没有原始数据的环境运行。

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

在天池获取使用授权后，将无表头的 `UserBehavior.csv` 放在本地的 `data/raw/`，再运行：

```bash
python scripts/run_portfolio.py
python scripts/verify_full_pandas.py data/raw/UserBehavior.csv outputs/full .analysis-cache/verification
```

结果写入本地 `outputs/full/`。内存和线程可用 `--memory`、`--threads` 调整。独立验证只面向 [数据说明](data/README.md) 中列出的完整副本。


## License

MIT 许可证仅适用于本仓库中有权按 MIT 授权的项目代码，见 LICENSE 文件。数据集的原有授权、来源和使用限制保持不变，详见 data/README.md 的数据来源与数据许可说明：数据集为阿里云天池 649 数据集，原始数据仅供本地复现，不随本仓库上传。
