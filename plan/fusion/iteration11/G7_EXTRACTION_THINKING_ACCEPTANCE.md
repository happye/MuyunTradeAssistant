# V1-G7-EXTRACTION：修复真实公告提取未按规定关闭模型思考

## 问题与改动

上一轮1次已授权 DeepSeek Flash 真实财报摘录成功返回，但请求体将共享助手 thinking_disabled_body 的完整 SDK 参数又套了一层 extra_body。参数实际错误：思考关闭标记没到服务端规定的JSON顶层，响应带349字符的思考内容。

项目本意是做简单事实提取。此路径只修 src/core/claim_llm_extractor.py 一行，将现有助手返回的 kwargs 正确展开为 **self._extra_body()。复用原定义，普通非思考模型不附加 thinking 字段；不新增模型选型、异常回退、评分、缓存或重试逻辑。

## 测试与真实效果

新增3例在实际OpenAI兼容SDK序列化层断言：Flash思考关闭在顶层，不出现错误嵌套；deepseek-chat、kimi-k2.6 无新增思考字段。仅序列化测试用内存传输，无网络请求，不以该测试替代真实推理。修复前1失败、11通过，修复后提取器、claim和摘录核验相关 **57通过、0失败**。审计拦截了标准库CPU平台信息查询尝试（uname）1次，实际未执行；DNS/网络尝试0。

另获一次真实验证授权，使用相同已冻结官方2024Q1茅台49字正文、相同原生提示词与输入消息SHA、同一DeepSeek Flash配置、≤500输出上限、SDK无重试、单次POST。未使用开发者编辑的模型答复。真实记录如下：

| 真实观测 | 修前 | 修后 |
|---|---:|---:|
| HTTP状态 / finish_reason | 200 / stop | 200 / stop |
| 顶层 thinking=disabled | 否 | 是 |
| 错误嵌套字段 | 有 | 无 |
| 返回思考字符数（仅计长度，不收集思考正文） | 349 | 0 |
| input tokens | 463 | 438 |
| input cache hit | 0 | 0 |
| completion/output tokens | 309 | 128 |
| total tokens | 772 | 566 |
| 提取正确数值事实 | 1 | 1 |
| cv6来源、原文、数值检查 | 通过 | 通过 |
| FACT_CHECKED | 0 | 0 |
| HTTP请求 / SDK重试 / 失败 / 截断 | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 |
| 同实例重复同输入 | 缓存命中，仍1请求 | 缓存命中，仍1请求 |

本次输出tokens减少181（58.6%），总tokens减少206（26.7%），两次服务端缓存命中均0。仅为一个实际同源案例，不能外推到所有公告或保证等比例节省费用，账单/单价未核实。

修复后模型依然从官方原文提取 **2024Q1 i茅台平台酒类不含税收入534,256.04万元**，原文逐字存在且同一URI/hash。两次真实回答并非所有字段完全等同：第二次event_type由digital_platform_revenue变为digital_channel_revenue；occurred_at由3月31日变为空（原文给的是报告期累计值，不是单次交易发生时点）；摘录从句首“注：”后开始，仍为连续完整事实。未手改结果。自由业务文本最高达到EXCERPT_GROUNDED；0.95自报置信度与SUPPORTS关系仍不当作自动投资事实或决策。只修请求参数错误，未改正式独立质量卡状态。

先前冻结原文、基线与修前实际结果由 G7_EXTRACTION_SINGLE_REAL_* 保存。修后原生模型结果、实际usage及cv6完整结果在 G7_EXTRACTION_THINKING_REAL_RESULTS.json。隔离的源码实测入口 G7_EXTRACTION_THINKING_NATIVE_REPLAY.py 按源码哈希加载本次实际修复文件，使用安全配置原位读取，绝不复制/打印密钥。它复用原已冻结探针，默认需要显式新的单次模型调用授权。两轮请求已完成，不再追加。

主控独立在集成树守卫运行 claim_extraction、claim_llm_extractor、claim_verification_corpus、g7_claim_extraction_excerpt 四文件共61通过、0失败；网络、子进程、真实状态拦截均0，受保护文件哈希及知识库集合不变。没有增加付费调用。
