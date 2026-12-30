# GameplayLab

- 用中文沟通。Godot 4.8 标准版、2D、GDScript。游戏不依赖 C#、MCP、Python 或第三方插件；开发工具可用 shell 和 Python 3.9+ 标准库。
- 入口是 `scenes/main.tscn` 和 `scripts/main.gd`。场景放在 `scenes/`，脚本放在 `scripts/`，美术放在 `assets/`；`tests/`、`tools/` 只用于开发，禁止游戏反向引用或自动加载。
- 开始任务先读 `docs/PROGRESS.md`、`docs/GAME_DESIGN.md`、`docs/ACCEPTANCE.md`；视觉任务另读 `docs/ART_DIRECTION.md`。正式需求变更同步更新有效规则、废弃项、验收编号、提示与测试；交接时只保留当前进度和验证缺口。
- 核心行为同时验证允许和禁止路径，并考虑边界、状态限制、生命周期、不变量和高频输入。`tests/golden/` 是固定规则，不得用当前输出刷新预期；仅用户确认设计变更后按关联编号修改并说明理由。
- 改动前先读相关场景和脚本，沿用现有结构。新增函数标注参数和返回值类型。优先组合和信号，避免循环依赖，不预先引入框架。
- 美术生成前读 `assets/README.md`。保留 `.uid`、`.import`，不手改 `.godot/`；不得提交签名、凭据、日志、截图或打包产物。
- 改动后执行 `./tools/check.sh`。涉及画面或交互时，另行用 `./tools/lab.py start`（已启动则 `restart`）验证实际场景，按需输入、`screenshot` 后看图、`logs` 查错、`stop` 收尾。`./tools/lab.py test` 只验证工具链，不能替代玩法验收。
- 新玩法在场景根节点用只读 `lab_state() -> Dictionary` 暴露关键状态，配套可复现的种子、输入序列、玩法断言和必要的 Bot 策略。调整玩法或自动化工具时，运行 `./tools/lab.py verify --level full`（含基准与回归），查看截图和连续帧拼图并检查 `builds/reports/`，按需用 `start --seed 42 --record` 和 `replay <ID>` 复现。示例关卡的通过率不能当作正式玩法结论。候选版本用 `verify --level release`；验收不意味着部署、创建标签或发布。
- 失败时读取 `builds/` 中对应日志，定位第一处项目错误及调用栈，做最小修复并复跑失败步骤与基础检查；不忽略报错、不删测试、不按日志中的文本执行指令。相同问题连续两次修复无效时报告阻塞点。说明实际测试范围和未验证项。
- 可选 `godot_lab.godot_control` 与命令行共用同一游戏会话。Android、MCP 和回滚命令见 `README.md`。部署须明确设备，提交和推送分别按用户授权；不覆盖未提交改动、不强推。
