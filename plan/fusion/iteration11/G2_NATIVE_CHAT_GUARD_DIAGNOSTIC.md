# 原生真实模型验收的隔离守卫诊断

实际两次 DeepSeek HTTP 200 完整 ChatAgent.chat 记录见同目录 JSON。真实账户状态未读、外部行情未请求、交易未执行；唯一状态目录外写入阻断是系统设备 `/dev/null`。另起无模型、无密钥、无网络的诊断复现：直接调用两个真实 analyze_stock 控制工具流程，outside_write=0；独立用占位凭据完成 SDK 初始化和请求组装，在实际 transport 调用前强制拒绝，outside_write=1，明确检查路径等于 `/dev/null`。这不是用户账户文件，守卫仍拒绝。未再次请求 DeepSeek，也未增加实际调用次数。
