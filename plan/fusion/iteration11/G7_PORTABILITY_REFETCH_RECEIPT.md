# G7 跨目录原件复验：真实网络重新获取与空清单假绿修复
2026-12-27。原 V1-G7-PORTABILITY、V1-G7-LEGACY-MIGRATION。重连新运行环境已从长期归档恢复固定97依赖、BGE索引；以下六份官方PDF由独立子智能体分别重新请求一次，curl exit0、PDF头合法、实际字节SHA与冻结正式清单及恢复树已有原件完全一致。下载副本未再保存（已有相同字节），复验实际使用同字节恢复树的原件，不声称另一台Windows。总9,924,775 bytes。

| 点位 | 官方原件 | 字节 | SHA256 |
|---|---|---:|---|
| 000002 2024Q1 | https://static.cninfo.com.cn/finalpage/2024-04-30/1219913619.PDF | 683180 | 9b6448abe7897ee462f905fb1273630d1c157fa4f5cd2d73c8ac8ef3cd551341 |
| 000002 2024Q2 | https://static.cninfo.com.cn/finalpage/2024-08-31/1221084198.PDF | 4997764 | 3c7e7373935d74d7bdea36a27c2c0782836a40e8c93cad81ca787376575e5462 |
| 000002 2024Q3 | https://static.cninfo.com.cn/finalpage/2024-10-31/1221577051.PDF | 293511 | b6b0ba38fd55459ccc155f79f4df70b5f6075c6e3cd1b6f6297eb611ff825b8e |
| 600519 2024Q1 | https://static.cninfo.com.cn/finalpage/2024-04-27/1219875828.PDF | 380443 | b706e237e25ff54a0bde7070a13b019a5e1eec7f412eb9d0baf33e750a7c32e2 |
| 600519 2024Q2 | https://static.cninfo.com.cn/finalpage/2024-08-09/1220825189.PDF | 3058620 | 898b37d6529d0042aa66461bae11b84a47f9337c2ff1d572155bfa71fca77c58 |
| 600519 2024Q3 | https://static.cninfo.com.cn/finalpage/2024-10-26/1221523519.PDF | 511257 | ebeccbbe12b5b1a9dfa5ada16c956cba6fa30a6fb917f95856da16c1a719ce98 |

从原工作树以外的目录，用新环境Python调用 `tests/evidence/k3_original_pilot/verify_manifest_offline.py --pdf-root <恢复树>`，六点 PASS、0 FAIL、exit0，无原文件写入。
真实负对照：把同目录的 `extract_results.json` 错传给 `--manifest`，旧工具输出“0/0 PASS，0 FAIL”、退出0；修后拒绝非法类型、版本和空点位，exit2且不输出假成功。正规六点仍6/6，exit0。新增两条单元测试由红转绿，相关15项通过；未改公式、容差、供应商取数和策略。
旧完整登记缺失：仓库的 verification_results.json 只有5条摘要，无 orig_*.json 实体。不同机器本地旧登记迁移、供应商原始字段资格、原定逐期更正覆盖仍待。真实新云环境取证不等同于独立Windows完成验收。本次不改计分。
