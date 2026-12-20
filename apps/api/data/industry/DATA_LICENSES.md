# 行业字典数据来源与许可（apps/api/data/industry/）

| 文件 | 数据来源 | 许可 | 说明 |
|---|---|---|---|
| gbt4754_2017.seed.json / gbt4754_2017_xg1.seed.json | 自建种子（门类/示例层级） | SignalLens Apache-2.0 | 标记 is_complete=false |
| gbt4754_2017.full.json | 国家标准 GB/T 4754—2017 全文（浙江省统计局发布页附件 docx：http://tjj.zj.gov.cn/art/2018/4/8/art_1599395_36492809.html，检索于 2026-12-20） | 国家标准文本公开；本文件为代码+名称的结构化提取，仅作内部参考字典；如需再分发请自行确认标准版权政策 | 20/97/473/1381 四级全量；不含 2019 年修改单差异 |
| isic_rev5.seed.json | 自建种子（section 级） | SignalLens Apache-2.0 | 标记 is_complete=false |
| isic_rev5.full.json | UNSD 官方 ISIC_Rev_5_english_structure.csv 的镜像（huggingface.co/datasets/ronnieaban/isic，cc-by-sa-4.0），原始版权归联合国（UN, attribution） | 本文件按 CC-BY-SA-4.0 处理，需保留 UN/镜像来源署名；name_zh 暂沿用英文 | 22/87/258/463 四级全量 |
| crosswalk.seed.json | 自建 section 级对照 | SignalLens Apache-2.0 | 部分映射已标注 |

导入脚本：apps/api/scripts/import_full_classifications.py（一次性生成；运行时只读这些 JSON）。
