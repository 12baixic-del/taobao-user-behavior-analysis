# 淘宝用户行为分析

**Taobao User Behavior Analysis** · [English overview](docs/ENGLISH.md) · [GitHub 仓库](https://github.com/12baixic-del/taobao-user-behavior-analysis)

我用淘宝行为日志回答一个问题：用户浏览了商品 A、收藏了商品 B，后来又买了 A，这算不算一次转化？按用户统计，可以连成一条行为路径。按同一用户、同一商品统计，A 缺少收藏或加购这一步。两种漏斗回答的问题不同，所以我把它们分别计算。

## 怎么定义一次转化

- **用户级漏斗**允许跨商品。**同商品漏斗**要求三步的用户和商品都相同。两种漏斗都要求浏览、收藏或加购、购买的时间戳严格递增。
- **留存**从首次观察到用户活跃的那天算起。观察期结束后的日期不计算留存。同秒事件无法判断先后，购买事件也缺少订单 ID，频次按事件数统计。RF 分层使用最近活跃时间和购买事件频次。
- **复核**分两层。DuckDB 按北京时间过滤，按日写入 Parquet、逐日去重并用 SQL 聚合。另用 Pandas 分块复算逐日和全期计数。

[指标口径和 SQL](sql/README.md) · [数据来源、许可及字段](data/README.md)

## 没有原始数据也能试

下面的测试用**合成事件**检查跨商品、同秒和观察期结束这几个边界。上面 A、B 的例子也是示意。

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p test_portfolio.py -v
```

## 用授权数据在本地复现

使用 Python 3.11 或更高版本。在天池获取使用授权后，将无表头的 `UserBehavior.csv` 放在 `data/raw/`：

```bash
python scripts/run_portfolio.py
python scripts/verify_full_pandas.py data/raw/UserBehavior.csv outputs/full .analysis-cache/verification
```

查看本地 `outputs/full/` 下的结果。内存和线程可用 `--memory`、`--threads` 调整。独立复算脚本面向数据说明中列出的完整副本。真实数据、统计结果、图表和研究展示页保存在本地。 [数据说明](data/README.md)

## 许可

[MIT 许可证](LICENSE)适用于本仓库中有权按 MIT 授权的代码。天池 649 数据集遵循其自身使用条款。 [数据来源与许可](data/README.md)
