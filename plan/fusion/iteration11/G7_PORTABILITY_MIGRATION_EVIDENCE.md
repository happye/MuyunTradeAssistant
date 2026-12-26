# G7/T07 原件便携与旧登记来源身份核验（限定本地范围）

2026-12-26，同一云端Linux环境，不读写任何用户真实研究库、持仓、密钥。不请求供应商、付费AI或交易。T07原件合同与应用恢复包不同，不能以同机目录重建代替异机获取。

## 1. 真实原件6/6 SHA256匹配

以下原件均已有仓库登记URL，本次对现存真实公开财报重新计算字节哈希；未重发外网请求。

| 点位 | 仓库路径 | 字节 | 登记URL | SHA256 |
|---|---|---:|---|---|
| 000002_2024Q1 | tests/artifacts/k3_original_pilot/000002_2024Q1.pdf | 683180 | [原件](http://static.cninfo.com.cn/finalpage/2024-04-30/1219913619.PDF) | 9b6448abe7897ee462f905fb1273630d1c157fa4f5cd2d73c8ac8ef3cd551341 |
| 000002_2024Q2 | tests/artifacts/j1_original_pilot/000002_2024H1.pdf | 4997764 | [原件](http://static.cninfo.com.cn/finalpage/2024-08-31/1221084198.PDF) | 3c7e7373935d74d7bdea36a27c2c0782836a40e8c93cad81ca787376575e5462 |
| 000002_2024Q3 | tests/artifacts/k3_original_pilot/000002_2024Q3.pdf | 293511 | [原件](http://static.cninfo.com.cn/finalpage/2024-10-31/1221577051.PDF) | b6b0ba38fd55459ccc155f79f4df70b5f6075c6e3cd1b6f6297eb611ff825b8e |
| 600519_2024Q1 | tests/artifacts/k3_original_pilot/600519_2024Q1.pdf | 380443 | [原件](http://static.cninfo.com.cn/finalpage/2024-04-27/1219875828.PDF) | b706e237e25ff54a0bde7070a13b019a5e1eec7f412eb9d0baf33e750a7c32e2 |
| 600519_2024Q2 | tests/artifacts/k3_original_pilot/600519_2024H1.pdf | 3058620 | [原件](http://static.cninfo.com.cn/finalpage/2024-08-09/1220825189.PDF) | 898b37d6529d0042aa66461bae11b84a47f9337c2ff1d572155bfa71fca77c58 |
| 600519_2024Q3 | tests/artifacts/k3_original_pilot/600519_2024Q3.pdf | 511257 | [原件](http://static.cninfo.com.cn/finalpage/2024-10-26/1221523519.PDF) | ebeccbbe12b5b1a9dfa5ada16c956cba6fa30a6fb917f95856da16c1a719ce98 |

download_log五行均含hash；万科2024H1由J1批次提供，历史资料确认已独立下载，但不冒称本轮URL已重新连通。当前已跟踪证据清单hash=0478578ed2e1d2a993d26c8722463894c1662bba4d122916872caed528a30323，extract=bae63a2136b62fb756cddcd4c0d70a901bb10e38369332e09d92f242d07c967a，download=1b9101ed9f8134c13cb2cb93cf50ecb30a217e8893e953877645a4ba7704f9b9，旧摘要=f033f2549410a85ac55a382ae805d22be556ae62974c553815fac7e1e78f4e6a。六份原生重提取和算式复算6/6 PASS（同机）。

## 2. 五条既有登记身份

历史 verification_results.json 摘要（key、verification_id、level、issuer、baostock 映射值）按现有 ResearchStore 原算法 orig_+sha256(security_id:period_end:file_hash)[:16] 重算五次一致：

- 000002 Q1 orig_9809974a0509162a；Q3 orig_94df7180119a2f42。
- 600519 Q1 orig_293fc4d0073c3713；Q2 orig_8c3ed4e84f21ceea；Q3 orig_e2c7b74d9cc7386c。

000002 Q2无旧摘要，不能伪造第六旧ID。六点supplier.raw未记录，correction_search_status=not_performed，PIT=not_assessed。五摘要不等于使用者完整旧研究库；本轮不访问真实库。

## 3. 真实缺陷和隔离演练

- 旧构建器在下载日志的file_hash不匹配时仍优先采用旧URL。真实红例错采用old.PDF，修后须与本次原件hash一致，若仅旧清单合法则保留其来源；无可信身份明示缺失，不留假来源证词。
- 旧CLI不带输出参数或即使带--results也会覆盖交付清单。隔离副本实际重现两例旧字节变更；修后CLI必传--results，缺参退出2且原字节不动。
- 新CLI输出到新文件，隔离复制六份真实PDF，原工具核算6通过0失败，删除新输出即可回退；既有原始清单和六点身份保持，未写真实业务状态。

本轮3个新增真实反例→通过，L3相关13项全绿（三类IO尝试0，受保护文件哈希/知识集合不变）。真实旧库不在旧摘要；G7-PORTABILITY的实际异机获取/离线重建及上游供应商/更正，G7-LEGACY-MIGRATION完整旧登记集与异机迁移仍待，不加完整E/A分。不默认运行真实库登记脚本。
