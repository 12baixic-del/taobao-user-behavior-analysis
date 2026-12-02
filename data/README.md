# 数据来源与数据字典

数据来自阿里云天池公开研究数据集 649，淘宝用户购物行为数据。文件名为 `UserBehavior.csv`，无表头。将 CSV 放到 `data/raw/`，或在命令行传入 `--input`。本项目的原始文件和行级数据仅供本地复现。 [天池数据集](https://tianchi.aliyun.com/dataset/649)

既有项目记录本地原始文件来自 [Kaggle 镜像](https://www.kaggle.com/datasets/marwa80/userbehavior)，以原始规模、行为分布和文件指纹识别该副本。完整副本的 SHA-256 为 `46fdd7d389c1ddc7922eb7d9014af5573a4a3045da28c6c46197636873d8f1a9`。下方记录数据条款与发布边界。

## 数据许可与项目代码

天池 649 的数据集正文（第 4 节“遵循协议”）标注 **CC BY-NC-SA 4.0** 并链接至该许可（2026-12-02 在数据集页面核实）。页首许可标签文字为 CC-BY-SA-NC 4.0，但其链接指向 **CC BY-SA 4.0**，属页面显示不一致；执行时按两者中更严格的 CC BY-NC-SA 4.0 处理。天池平台服务协议第 6.3.13 条规定下载数据用于科研和学习，限制数据、研究成果和产出物的出售、转让及商业活动，并要求公开引用标明出处。公开仓库提供源代码和方法说明。原始数据、聚合统计、衍生图表和网页仅保存在本地。 [天池数据集](https://tianchi.aliyun.com/dataset/649) · [天池平台服务协议](https://terms.aliyun.com/legal-agreement/terms/suit_bu1_ali_cloud/suit_bu1_ali_cloud201811161413_63039.html)

数据来源署名为阿里巴巴提供的 User Behavior Data from Taobao for Recommendation（阿里云天池 649）。本项目对数据执行了筛选、去重和聚合。数据集适用 CC BY-NC-SA 4.0，公开分享受该许可覆盖的材料时须保留署名及许可链接、注明修改，并对适用的改编材料按相同或兼容许可共享。项目代码适用 MIT 许可证，与数据集授权相互独立；MIT 许可证不扩大任何数据使用权限。 [CC BY-NC-SA 4.0 正文](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.en)

| 列顺序 | 原始字段 | 清洗后类型 | 含义与校验 |
| --- | --- | --- | --- |
| 1 | `user_id` | BIGINT | 匿名用户 ID，正整数 |
| 2 | `item_id` | BIGINT | 匿名商品 ID，正整数 |
| 3 | `category_id` | BIGINT | 匿名商品类目 ID，正整数。源数据无类目名称 |
| 4 | `behavior_type` | VARCHAR | `pv` 浏览、`fav` 收藏、`cart` 加购、`buy` 购买。SQL 命名为 `behavior` |
| 5 | `timestamp` | BIGINT | Unix 秒，SQL 命名为 `epoch`。依 UTC+8 派生观测日期和小时 |

窗内规则为北京时间 2017-11-25（含）至 2017-12-04（不含）。行级字段全同视为完全重复。购买是日志事件，字段不含订单、价格、数量或金额。 [指标口径](../sql/README.md) · [清洗 SQL](../sql/clean_events.sql)
