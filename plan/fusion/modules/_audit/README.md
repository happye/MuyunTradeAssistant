# _audit · 全量审计证据目录

## 这是什么

四路本机全量审计的**证据**和中间产物。正式给人看的模块说明在上一级：

- ../00-总览与怎么用.md
- ../01-入口与交互壳.md
- ../02-核心决策与持仓.md
- ../03-数据扫描与知识.md
- ../04-耦合禁区与Agent分工合同.md

## 必留（证据）

| 文件 | 用途 |
|---|---|
| LEDGER-shell.md | 壳 24 文件：已读标记、行数、依赖摘要 |
| LEDGER-core-root.md | core 顶层 38 |
| LEDGER-core-pkg.md | core 子包 46 |
| LEDGER-data.md | data/scanner/rag 37 + yaml |
| DRAFT-02-core-root.md | 合并进正式 02 前的顶层草稿 |
| DRAFT-02-core-pkg.md | 合并进正式 02 前的子包草稿 |
| _DEPS-core-pkg.tsv | 子包 import 依赖表 |
| STRUCT-data.json | data 路结构扫描（辅助） |

## 痕迹（保留的深读摘要）

- _shell_deep.md / _shell_deep2.md / _shell_digest.md / _shell_misc.md / _shell_syms_only.md / _shell_cards.json

这些是壳路通读时的结构化笔记，方便复查「当时读没读全」。  
已删除：一次性跑数脚本 _*.py、源码全文拷贝目录 _full/ / _shell_dumps/、超大切片原文（避免仓库塞进源码镜像）。

## 规矩

- HEAD 以审计时本机 git rev-parse 为准（这批是 dbbca69）
- 禁止用 /workspace/MuyunTradeAssistant 过期克隆对账
- 不改 portfolio.yaml、knowledge/index/**
