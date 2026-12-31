# GameplayLab · 当前快照

- 定位：Godot 4.8 空白母工程。创建器默认 `lab/v1.1.0`，不自动升级既有 Demo。
- 已完成：验收分流与风险分级、项目身份、MCP 独立进程、前置失败报告、交付复用基础检查。见[调度说明](../README.md#统一验收与项目交接)。
- 决策：母工程身份为 template，生成器写入 game。旧标签的工具不识别分流，仍需分别执行专属和适用的 LAB 验收。
- 验证：调度 7 项、创建器 5 项、[母版 Release](../builds/reports/verification_lab.md) 通过，含 400 局、故障 8/8、Debug APK 验签；未部署。
- 下一步：新游戏先接入 `tools/game_verify.py`，未接入时仅做基础检查，不用 LAB 示例代替本作验收。
