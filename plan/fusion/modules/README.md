# plan/fusion/modules · 模块剖析目录

本机全量审计（HEAD **dbbca69**）落地文档。用来回答三件事：

1. 项目能拆成哪几块  
2. 块和块之间哪儿粘着、哪儿能切开  
3. 以后怎么把活交给不同 Agent 还不互相踩脚  

**先读：** [00-总览与怎么用.md](./00-总览与怎么用.md)  
**派活前必读：** [04-耦合禁区与Agent分工合同.md](./04-耦合禁区与Agent分工合同.md)

---

## 正文

| 文件 | 内容 |
|---|---|
| [00-总览与怎么用.md](./00-总览与怎么用.md) | 模块地图、谁调谁、阅读顺序、145 文件覆盖声明 |
| [01-入口与交互壳.md](./01-入口与交互壳.md) | start / cli / chat / tui / web / config |
| [02-核心决策与持仓.md](./02-核心决策与持仓.md) | 全部 src/core（七层、契约、研究、笨总、计划、回测…） |
| [03-数据扫描与知识.md](./03-数据扫描与知识.md) | data / scanner / rag |
| [04-耦合禁区与Agent分工合同.md](./04-耦合禁区与Agent分工合同.md) | 真实耦合、可并行/会踩脚、各车道白名单 |
| [_INVENTORY.md](./_INVENTORY.md) | 145 个生产 py 路径与行数清单 |

## 证据台账

| 文件 | 内容 |
|---|---|
| [_audit/README.md](./_audit/README.md) | 台账怎么用、哪些是痕迹 |
| [_audit/LEDGER-shell.md](./_audit/LEDGER-shell.md) | 壳 24 文件全读证据 |
| [_audit/LEDGER-core-root.md](./_audit/LEDGER-core-root.md) | core 顶层 38 |
| [_audit/LEDGER-core-pkg.md](./_audit/LEDGER-core-pkg.md) | core 子包 46 |
| [_audit/LEDGER-data.md](./_audit/LEDGER-data.md) | data+scanner+rag 37 |
| [_audit/DRAFT-02-*.md](./_audit/) | 合并进 02 之前的分路草稿（保留备查） |

审计只认本机 `G:\Tools\暮云思辨投资助手`。过期 box 克隆作废，不要拿来对行数。
