# G4 现金连续报告期的原件核对：补回 2022Q1 实际漏行

关联既有 V1-G4-CASH-PERSISTENCE；不新增任务编号或计分，不激活长期结论。

## 生产可感知的真实修复

已从用户长期资料库重新取回 `贵州茅台_2022-2024连续12个报告期官方原件.zip`（SHA256 8766c43baf000c88cbaf16be4c7927d3c605201393242389513a0cbbf22a916e），逐一核 12 份原件 SHA、封面证券、报告期及合并表位置。不是用虚构行情填表。

真实 2022Q1（[原件](https://static.cninfo.com.cn/finalpage/2022-04-27/1213142918.PDF)）的合并现金流总行在物理第10页、pypdf 零基40–42行，PDF文本分三行：完整标签的末字「额」单独占一行，后面两列金额独占一行。修前固定原生PDF worker输出的这份报告只通过部分解析识别2条合并净利润观察，漏2条现金流；本地数值核对只有PENDING。修后原生 `research --cash-verify` 对应应用服务能够核对完整的4条定位，现金两列分别为 2022Q1 当前 -6,876,059,093.79 元、2021Q1 比较 -1,484,892,858.66 元（不能把比较栏当2021首发）。不从其他行补值，不读取母公司单体表。该原件缺2021/2022供应商留样，最终仍PENDING_REVIEW，显示本地算术已核、待证据。

仅为该精确三行布局新增解析标识 cash_q1_table.v2 / cash_q1_table_partial.v3，旧一/两行布局继续使用既有 v1/partial.v2；兼容回读。无意义的第三行、三列数字、夹空行均不作为合格现金总行。2023/2024两份真实Q1各仍4/4。2024原有4条真实供应商留样的旧v1 proof 在修前真实建立、修后再跑，proof_id **afeb97534ddc025df4d9cd469d0783add7008516df07eff023b7381b9f832eb3**、引用 b59b5a4525f335914d4a805d0c6ddc186a5948d751eb019aebc0931495ae9d2b 与全部存储文件 SHA、集合完全不变；不重复写旧证明。2023有2条已有供应商留样，另2条缺失所以仍PENDING；2024为LOCAL_NUMERIC_CONSISTENT。三期真实原生回执都可从隔离ResearchStore回读且现金持续性仍UNKNOWN。

验证：原行为反例1红（其余4绿）；修后5组守卫测试259通过、1跳过、0失败，外部网络尝试0，子进程拦截10，真实状态访问0，保护6个文件哈希/集合保持。另独立执行真实固定worker，无网络、无真实持仓、无AI费用。守卫拦截的子进程不当作实际worker通过，实际worker证据来自上述3份真实PDF。

## 12期材料现在具体有什么

[机器清单](G4_CASH_ORIGINALS_OBSERVATIONS.json) 含12个原始报告期、24个当期值、24个上年同期比较值，保留每个字段的合并表/页/行/原件SHA和公告日；用同一报告期公开的累计合并净利润（非归母）与经营活动现金流量净额（CNY元）。2022Q1、H1累计CFO为负（不误报正）；以各首发原版累计值计算12个单季差分候选，显式非历史可得性/非同一修订口径证明。其中2022Q1单季CFO为负。八个后续报告×两个原字段的跨年比较，16点中15相等、1差异为已知2022FY原净利与2023FY的追溯比较值，差903,191.13元；较晚比较值不覆盖较早原件。

本轮并未扩展生产H1、Q3、FY通用解析器：机器清单对冻结原件固定位置独立复核，不写生产因子、历史档案或values_by_period。严格历史PIT仍缺精确公开时点/真实行业映射/更正链；仍缺独立现金持续性经济判据及供应商完整原始返回。历史行业官方PDF尝试有限两次（2023H2与2024H2各一次；中国上市公司协会文件服务 capcofile.oss-cn-beijing.aliyuncs.com），两者HTTP403/XML AccessDenied，服务原文明确bucket ACL无访问权；停止请求，不使用新闻摘录或今天的行业分类替代历史。相关行业、ROE、现金、估值整卡状态保持。

## 复验方式

从用户已保存的12期原件ZIP解压到独立目录后：

```sh
python -B plan/fusion/iteration11/g4_cash_originals_verify.py <原件目录>
python -B plan/fusion/iteration9/review_test_runner.py tests/core/test_cash_numeric_verification.py tests/core/test_cash_source_qualification.py tests/core/test_cash_material_intake.py tests/core/test_g4_cash_observation_prototype.py tests/core/test_cash_industry_qualification.py
```

原件复验脚本按原件SHA与固定报表行重新核对，并只在临时ResearchStore中实际执行三个Q1原生材料导入/核验；不使用合成留样，不联网，不写用户状态。
