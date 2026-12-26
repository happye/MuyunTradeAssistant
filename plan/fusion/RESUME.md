# 融合项目恢复入口

## 当前：2026-12-26 Dot 云端主控，第十一轮 G2-READ-1 已验收

- 最近交付：行情/RAG工程切片、G5-SOLVER、G1-TXN、G2-READ，见[计划](iteration11/PLAN.md)及[G2验收](iteration11/G2_READ_ACCEPTANCE.json)。工程52/98、验收47/111，21/47闭合。
- 下一：G5-CASHNAV-1 按原合同核净现金/NAV/行情日期与规则，之后 G5-SNAPSHOT-1、G2-PACKET-1。
- 阻断：外部真实原件、DeepSeek密钥、独立标签/真人、真实交易时间及异机验证如实分开。
- 恢复：核main/工作树→AGENTS→PLAN→check_progress.py --render后--check；HTML 本地更新，不重复派工不改真实持仓。
