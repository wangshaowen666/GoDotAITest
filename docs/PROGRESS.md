# GameplayLab · 当前快照

- 定位：Godot 4.8 空白母工程；默认母版 `lab/v1.0.1`，保留 `lab/v1.0.0`，三路防守仅用于工具链测试。
- 当前：独立项目创建器支持轻量会话规则和显式选择旧标签，详见 [创建说明](../README.md#从母版一键创建独立游戏)。
- 边界：现有 Demo 不自动升级。工作区状态以 `git status -sb` 为准。
- 验证：创建器跑 `python3 tests/test_new_game.py`；综合结果核对 [本地报告](../builds/reports/verification.md) 的版本和时间。模拟发布不代表真实建仓。
- 下一步：新游戏从指定标签独立创建，在各自仓库维护设计和进度。
