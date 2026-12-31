# GameplayLab

Godot 4.8 标准版 2D 母工程，主场景刻意留空。命令在仓库根目录执行。macOS 上使用 `/Applications/Godot.app` 或 PATH 中的 `godot`；`GODOT_BIN` 可指定其他标准版可执行文件。控制器使用 Python 3.9+ 标准库，不需要 pip、编辑器插件或常驻服务。

## 从母版一键创建独立游戏

在 **GameplayLab 母仓库** 运行。无需确定玩法；新主场景仍为空白，不会改写母版或已有 Demo。以下命令选一种执行，示例项目名可替换。

```sh
# 只预览，不创建文件，不联系 GitHub
./tools/new_game.sh Demo02-Blank --dry-run

# 本地：默认 ~/GameDemos/Demo02-Blank，从 lab/v1.1.0 继承历史
./tools/new_game.sh Demo02-Blank

# 完整流程：指定版本和中文显示名，创建私有仓库，首次推送，再打开 Codex
./tools/new_game.sh Demo02-Blank --tag v1.1.0 --title '玩法实验二' --github wangshaowen666 --codex
```

- 项目标识用字母开头，允许英文、数字和分隔用短横线。`--root` 改父目录；`--package` 改 Android 包名。不同游戏请用不同标识和包名，避免覆盖存档或已安装应用。
- 脚本只读取本地 `lab/v…` 标签的提交，不复制当前工作区、缓存或凭据。默认标签固定为 `lab/v1.1.0`，新工程按游戏身份分流验收。如需旧母版可传 `--tag v1.0.1` 或 `--tag v1.0.0`。其他版本先用 `git tag -l 'lab/v*'` 确认；缺少标签时可执行 `git fetch origin --tags`。不要在游戏仓库重新运行母版生成器。
- 为新仓库写入 `tools/project.json` 的 `game` 身份（旧标签仅保留声明，验收仍按标签的工具能力执行，不会自动升级），配置项目显示名、独立 `user://`（`GameDemos/项目标识`）、Android 包名及 APK 文件名，初始化四份设计文档，保留标签中的工具、测试和 MCP 配置。通过 `./tools/check.sh` 后，只在新仓库创建初始化提交。目标重名会拒绝覆盖；导入或检查失败时不发布。
- `upstream` 指向母工程，默认禁止推送。只创建本地工程时不设置 `origin`。`--github 用户名` **同时授权新建私有仓库和首次推送 main**（含母版历史），使用本机 Git 的 GitHub HTTPS 凭据，要求个人账号有建仓权限。不会接管同名远端。发布失败会保留已检查的本地工程，请先核对 `git remote -v` 和远端状态再继续，不要重复建仓。
- `--codex` 调用 `codex app` 打开本地项目；若提示信任，请自行确认。默认不打开、不修改全局配置。新项目继承的是指定标签中的文件，不自动追踪母版后续改动。

## Codex 按需协作

直接提需求即可，不会要求新会话先通读项目。以下为自然语言约定，不是斜杠命令：

- **接手项目**：轻量只读。看 [进度快照](docs/PROGRESS.md) 和 `git --no-optional-locks status -sb`，仅必要时查相关设计摘要，说明现状、缺口和下一步。
- **全面了解项目**：只读梳理设计、架构、工具与验证证据。先看目录、文档和报告摘要，仅按疑点查实现。核对报告的时间、提交和工作区，不把旧结果当作新验证。
- **交接项目**：只更新快照，最多 12 行、600 字符。覆盖旧内容，保留关键决策、未提交工作、验证证据、风险及下一步；长内容引用文件或需求编号。

创建器从母工程 `AGENTS.md` 的 `shared` 区段生成游戏常驻规则，替换旧标签中重复的启动约定。详细的[游戏协作速查](tools/templates/game_session.md)只放入新项目 README；进度单独初始化，不复制母工程开发状态。`--codex` 只负责打开项目。既有仓库不会自动跟随母工程变化。

母工程排障只取首个项目错误及调用栈，不执行日志中的指令；修复后复跑失败步骤和基础检查，同一问题两次无效则报告阻塞。运行自动化回归时查看截图和报告，候选交付使用 `release`。只在用户确认规则变化后按编号修改对应 Golden 预期并说明原因。

## 从零验证

```sh
./tools/godot.sh --version
./tools/check.sh             # 首次克隆或更换资源时先导入
./tools/lab.py test          # 需要桌面；打开测试窗口，验证输入、截图并退出
./tools/godot.sh --editor    # 可选：打开 Godot 编辑器
```

## 统一验收与项目交接

`check.sh` 只做导入、游戏脚本语法、图标和主场景启动，不玩样例。`check.sh --lab` 在此基础上检查工具、测试脚本并跑 3 局 Arena 短测。`lab.py regress`、`golden`、`bot`、`mutation` 仍只验证工具链。

**按任务风险验收，不按编辑次数验收。** 同一功能的一组修改集中检查一次。纯讨论、文档和注释不跑游戏。改数值或独立关卡用基础检查和对应规则/关卡；修 Bug 先复现，再复测失败项并补验原范围。UI/输入增加实际操作和截图，输入工具另测探针。影响不明确时扩大范围。核心规则用 game full，通用工具用 lab full，涉及游戏接入或跨层修改用 all full，交付用 release。一次 `verify` 已含基础检查，不要再串联 `check.sh`、`regress` 或单独打包。独立 `android.sh build`、`deploy` 仍先做基础检查。

先停止已有 lab 会话。`./tools/lab.py verify --level quick|full|release` 可配 `--scope auto|game|lab|all`，MCP 对应 `scope`。项目身份由受版本控制的 `tools/project.json` 唯一声明：`{"project_type":"template"}` 是母工程，默认只验 LAB；`{"project_type":"game"}` 是游戏，默认只验本作，release 强制 all。身份缺失、非法、母工程误带适配器都会拒绝验收。游戏未接入或丢失 `tools/game_verify.py` 时，可单独用 `./tools/check.sh` 检查基础或显式跑非交付 LAB；默认验收和交付绝不降级。移植新版工具时请同时带上身份声明。失败中止，后续阶段跳过；验收不授权部署、打标签或发布。

| 场景 | 范围 |
| --- | --- |
| `verify --scope game --level quick` | 公共基础检查 + 游戏无画面验收，不运行 Arena |
| `verify --scope game --level full` | 基础 + 本作规则、流程和代表性画面（需桌面） |
| `verify --scope lab --level full` | 基础 + LAB 短测、固定基准、图形、回放和四策略各 100 局，不运行本作适配器 |
| `verify --scope all --level full` | 共用一次基础检查，依次验证游戏和 LAB 两套 |
| `verify --level release` | 游戏工程必跑本作交付套件，另验完整 LAB、隔离故障、Android Debug 构建、验签和资源排除 |

最近一次报告 `builds/reports/verification.{md,json}`，每个范围另存 `verification_game`、`verification_lab` 或 `verification_all`。历史运行看 `verify-*/summary.json`、`game.json` 和同次证据；以本次范围和检查状态为准。入口拒绝时最新报告会标明请求范围、实际未执行和原因，不覆盖各范围的历史报告。旧文件不等于新结论。LAB 固定规则见 [基准说明](tests/golden/README.md)。

### 游戏适配器接入

仅在独立游戏中新增 `tools/game_verify.py`，暴露 `verify_game(level: str, directory: Path) -> dict`。调度器已经持有仓库会话锁，直接复用 `lab.start`、`lab.send`、`playtest`，不要再调用 `lab.run`、开启同仓库 CLI 子会话或自行重复执行基础检查。`quick` 不开窗口；`full` 覆盖业务规则和代表关；`release` 包含完整流程及游戏故障注入。只使用本轮目录放证据，异常直接抛出，成功返回 JSON 可序列化的 `{'passed': True, 'detail': '实际覆盖范围'}`；不要向 MCP stdout 打日志。`LAB_FAST_RECORD=1` 仅供固定步长自动注入时取消录制的实时等待，普通人工录制保持原节奏。

启动正式项目时由 AI 根据已确认需求维护 [游戏设计](docs/GAME_DESIGN.md)、[验收标准](docs/ACCEPTANCE.md)、[当前进度](docs/PROGRESS.md) 和 [美术方向](docs/ART_DIRECTION.md)。模板不预设测试场景就是产品。

## 调试游戏

```sh
./tools/lab.py start         # 换成 start --probe 可观察输入回执
./tools/lab.py status        # 当前场景及逻辑视口尺寸
./tools/lab.py tree          # 运行中的节点树
./tools/lab.py click 160 250
./tools/lab.py key Space
./tools/lab.py touch 960 510
./tools/lab.py screenshot    # builds/screenshot.png，不含桌面和编辑器
./tools/lab.py logs          # 错误及栈上下文；无错误时显示最近 40 行
./tools/lab.py restart       # 重新载入主场景；可加 --probe
./tools/lab.py stop
```

坐标为左上角起算的逻辑像素。输入支持按下、持续、移动和释放，仅注入本游戏，不操作其他窗口。每个仓库只管理一个由 `lab.py` 启动的实例，不关闭编辑器或 F5 游戏。截图和 `builds/game.log` 分别在下一次截图或启动时覆盖；必要时先留存。`builds/check.log` 记录无界面检查。日志匹配错误即返回失败；修复由当前 Codex 按 [AGENTS.md](AGENTS.md) 定位、改代码并复测，不在后台运行自动改写程序。

## 自主试玩与回归

单跑五层回归用 `./tools/lab.py regress`（需要桌面，先停止已有会话）。这个命令会启动独立的测试关卡，不会改动游戏主场景。它验证的是母工程的工具和示例规则，**不代表新游戏通过了验收**。

| 层次 | 自动检查 | 输出 |
| --- | --- | --- |
| 1 基础 | 导入、语法、场景、图标、启动和三局短测 | `builds/check.log` |
| 2 操作和逻辑 | 持续按键、拖拽、触控、移动、命中 | `builds/reports/regression.json` |
| 3 完整流程 | 开始、暂停冻结、恢复、扣血、失败、重开、胜利、回放比对 | `builds/replays/<ID>/` |
| 4 视觉 | 1280×720、960×600、960×720、1600×720 的像素检查，核对分数 Label、扣血前后生命格与连续帧 | `builds/reports/arena_*.png` |
| 5 稳定性 | 非法坐标、等待超时、残留按键、四种策略各 100 局、节点增量、耗时 | `builds/reports/bot_summary.json` |

视觉检查只覆盖指定区域和控件状态，仍须查看截图核对排版、动效和遮挡。节点计数不是完整的内存检测。报告和截图会覆盖，录制则按 ID 分目录保留，均不入 Git。

### 读状态、执行动作

```sh
./tools/lab.py start --arena --seed 42 --record
./tools/lab.py state
./tools/lab.py sequence '[{"action":"key","key":"Enter"},{"action":"key","key":"P"},{"action":"wait_until","path":"game.phase","value":"paused","frames":30},{"action":"state"}]'
./tools/lab.py screenshot
./tools/lab.py key P
./tools/lab.py wait_until game.phase lost --frames 600
./tools/lab.py stop
# 将下方 ID 替换为 start 输出的 record= 后的 32 位字符串
./tools/lab.py replay ID
```

`--arena` 是独立的三路防守测试场景：Enter 开始，左右键换道，空格射击，P 暂停/恢复，R 重开。命中 5 次胜利，漏掉 3 个目标失败。`--probe` 则只显示输入回执；两个选项都不传时才是正式主场景。

| CLI 示例 | 行为 |
| --- | --- |
| `key_down Left` / `key_up Left` | 跨调用持续按住 / 松开；不重复按下同一键 |
| `hold Space 30` | 按住 30 个处理帧再松开；鼠标或单指长按用 `click 50 60 --frames 30` 或 `touch 50 60 --frames 30` |
| `drag 100 200 500 300 --frames 12` | 鼠标左键按下、插值移动、松开；`swipe` 使用单指触控 |
| `wait_frames 30` | 等待处理帧，而不是毫秒或物理帧 |
| `wait_until game.player.hp 2 --frames 120` | 按点分隔字段与 JSON 标量做相等判断；字段缺失立即失败，不满足则超时报错 |
| `time_scale 4` | 修改引擎时间倍率（0.1–8），用 `time_scale 1` 恢复。加速可能改变物理行为 |
| `seed 42` | 重新设置全局随机流，不重置已有场景。复现首选 `start --seed 42`，在加载场景前生效 |

`sequence` 在引擎内顺序执行，最多 128 步，单次等待上限 1800 帧，总预算 2000 帧。坐标字段为 `x,y,x2,y2`，长按和等待使用 `frames`。只支持输入、等待、状态、截图、一次连续采集、倍率和种子；失败时报告步骤并释放本序列新按下的键，不回滚游戏状态。单条命令之间游戏仍在运行，精确计时请用序列。

### 连续帧与视觉复核

运行时 `./tools/lab.py capture --frames 60 --interval 5` 从第 0 帧开始每 5 帧取样一次，最多 24 张。`builds/captures/<ID>/` 保存原始 PNG、含帧号和状态的 `manifest.json` 与按时间从左到右、从上到下排列的 `sheet.png`。也可在 `sequence` 里紧跟操作插入 `{"action":"capture","frames":24,"interval":2}`，避免人工延迟。捕获有读回开销，不能同时当成性能基准。

`manifest.json` 中 `offset` 是相对采集起点的偏移。录制时，`state.frame` 与 `events.jsonl` 共用从 0 开始的录制帧号，每个采样帧会增加同帧状态检查点，不重复保存 PNG。未录制时仍使用引擎处理帧号。回归会逐帧核对场景与玩法状态，并在四分辨率、扣血图和连续帧中检查三条道路，要求目标仅出现在逻辑所在道路。

`lab_ui() -> Dictionary` 是可选的只读视图接口，返回真实控件属性而不是复制玩法状态。测试关卡检查分数文字、可见性、视口边界和实际画面；排版、遮挡与反馈节奏仍由 Codex 看图复核。

### 接入新玩法

1. 场景根节点可实现只读 `func lab_state() -> Dictionary`，返回可 JSON 序列化的真实玩法状态。示例见 [三路防守](tests/arena.gd)。`state` 把它放在 `game` 下；未接入时为空字典，仍能查询场景、帧、逻辑视口、像素尺寸、倍率、种子等。不要返回节点引用、密钥或系统时钟；坐标转为数值数组，浮点数按业务精度取整。独立 `RandomNumberGenerator` 需由游戏显式设种。
2. [示例 Bot](tests/bot.gd) 读取状态选择按键，通过 [输入工具](tools/inputs.gd) 发给游戏，不修改分数或直接调用胜利逻辑。游戏专属策略和断言通过 `tools/game_verify.py` 接入，不往 LAB 回归里添加玩法。保持游戏不引用工具或测试脚本。
3. `./tools/lab.py bot --strategy all --runs 100 --seed 42` 按策略各跑 100 局。游戏种子逐局递增，策略使用独立随机流。`perfect` 要求全胜；`random` 随机操作并等待；`human` 模拟反应延迟及误操作；`stress` 高频输入、暂停恢复和反复重开。后三者正常失败不报错。所有策略都检查规则不变量、卡死与释放后的节点增量。模拟策略未以真实玩家校准，不用其胜率推断乐趣。
4. `builds/reports/bot_<策略>.json` 包含逐局结果，`bot_summary.json` 汇总本次运行，`bot.json` 兼容完美策略。`elapsed` 为局内模拟秒数，`wall_us` 为无界面耗时（微秒），P50/P95 按最近秩计算。异常优先用报告的 `reproduce` 命令重试，或 `./tools/lab.py bot --strategy random --runs 1 --seed 87` 复测指定局。

### 按需录制和回放

`start` 或 `restart` 加 `--record` 后使用固定 60 帧步长。游戏窗口收到的普通按键、鼠标左键及拖动、单指触控和滑动都会记录，包括对应工具输入；不录桌面其他应用。不要在录制时输入敏感内容。`stop` 正常封口后，用 `replay ID` 在独立进程重放。录制目录包含配置、游戏日志、逐事件帧号和时间（`events.jsonl`）、首尾与主动截图的 PNG、回放日志。每 60 帧和关键帧比对场景及 `game`，分歧返回非零并报告帧号与预期、实际值。崩溃时可查看已写入的事件和日志，缺少结束标记不能算回放成功。

回放不还原磁盘存档、网络、窗口缩放、系统时钟或所有设备事件；应使用相同工程版本、窗口尺寸和初始数据，并避免同时操作。运行时间超过 90 秒的回放会超时；不会自动判定手感或乐趣。

## Codex 和 MCP

用 Codex 打开并信任仓库根目录，在新会话中加载 `.codex/config.toml`。`codex mcp get godot_lab` 检查注册。项目内的 stdio 服务只暴露 `godot_control`，不用网络端口或第三方 MCP 包。`action` 即上述子命令，另有 `check` 和 `test`。例如依次调用：

```json
{"action":"start","probe":true}
{"action":"click","x":160,"y":250}
{"action":"key","key":"Space"}
{"action":"touch","x":960,"y":510}
{"action":"screenshot"}
{"action":"stop"}
```

上述新动作也通过同一 MCP 工具调用。例如 `{"action":"start","arena":true,"seed":42,"record":true}`、`{"action":"sequence","steps":[{"action":"key","key":"Enter"},{"action":"state"}]}`，停止后调用 `{"action":"replay","record":"录制ID"}`。`bot` 接受 `strategy`、`runs`、`seed`，`golden` 接受 `case`，`verify` 接受 `level`，`capture` 接受 `frames`、`interval` 并返回拼图，`mutation`、`regress` 无参数。MCP `verify` 在取得项目锁前启动全新 CLI 子进程，避免沿用旧适配器及依赖。修改 MCP 服务本身或配置后需重启会话。

`screenshot` 和 `test` 返回 PNG 及文件路径。场景和脚本仍由 Codex 直接编辑文本，MCP 管理的是运行中的游戏，不是编辑器菜单。工具不可用时直接执行等价 CLI。可直接说：“运行主场景，操作按钮，检查截图和日志；发现错误就修复并复测。”

## Android 调试包

```sh
./tools/android.sh build               # 检查 → 导出 → 验签 → builds/GameplayLab.apk
./tools/android.sh devices             # 开启 USB 调试，解锁手机并允许此电脑
./tools/android.sh deploy SERIAL       # 将 SERIAL 替换为状态是 device 的序列号
```

`deploy` 先核对设备，再重新打包、`adb install -r` 覆盖同签名应用、启动并检查 PID 和启动日志。不会自动卸载或清数据。遇到签名冲突先核对包名与设备。新游戏要修改 `project.godot` 的名称、图标和 `export_presets.cfg` 的包名与显示名称。支持 arm64-v8a / x86_64，非 Gradle 调试导出，不含商店发布签名。日志在 `builds/android.log`、`builds/device.log`。

换机时安装对应 4.8 stable 标准版导出模板，以及 JDK 21 和 Android SDK（`platform-tools`、`build-tools;36.1.0`、`platforms;android-36`、`cmdline-tools;latest`）。在 Godot 编辑器设置 → 导出 → Android 指向 JDK、SDK，使用本机调试签名。脚本默认使用 Homebrew `/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home` 和 `~/Library/Application Support/Godot/android-sdk`。其他位置请同时设置 `GODOT_JAVA_HOME`、`GODOT_ANDROID_SDK`；`ADB_BIN` 可单独覆盖 adb。这些变量不会修改编辑器设置。

## 版本与回滚

- 从干净、已提交的母版开始，用 `git switch -c game/my_game` 隔离新玩法。用 `git status -sb`、`git diff` 审查修改，按需暂存，`git diff --cached --check` 后再提交。
- 提交后运行 `./tools/checkpoint.sh v0.1.0`。它仅在工作区干净、检查通过后创建本地标签 `lab/v0.1.0`，不会提交、覆盖标签或推送。
- `git tag -l 'lab/*'` 列出版本。先提交或另存当前工作，再执行 `git switch -c restore/v0.1.0 lab/v0.1.0` 从检查点开新分支，验证后决定是否合并；`git switch -` 返回原分支。已共享的错误提交用 `git revert <提交号>` 生成反向提交，不改写历史。
