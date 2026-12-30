# GameplayLab

Godot 4.8 标准版 2D 母工程，主场景刻意留空。命令在仓库根目录执行。macOS 上使用 `/Applications/Godot.app` 或 PATH 中的 `godot`；`GODOT_BIN` 可指定其他标准版可执行文件。控制器使用 Python 3.9+ 标准库，不需要 pip、编辑器插件或常驻服务。

## 从零验证

```sh
./tools/godot.sh --version
./tools/check.sh             # 首次克隆或更换资源时先导入
./tools/lab.py test          # 需要桌面；打开测试窗口，验证输入、截图并退出
./tools/godot.sh --editor    # 可选：打开 Godot 编辑器
```

`check.sh` 执行无界面导入、脚本语法检查、`tests/smoke.gd` 和主场景前 5 帧。新玩法应增加针对行为的断言和复现场景；用 `push_error` 和 `quit(1)` 表达失败。美术流程见 [生成与导入规范](assets/README.md)。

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

坐标为左上角起算的逻辑像素。点击、按键、单指点按分别模拟按下与释放，仅注入本游戏，不操作其他窗口。每个仓库只管理一个由 `lab.py` 启动的实例，不关闭编辑器或 F5 游戏。截图和 `builds/game.log` 分别在下一次截图或启动时覆盖；必要时先留存。`builds/check.log` 记录无界面检查。日志匹配错误即返回失败；修复由当前 Codex 按 [AGENTS.md](AGENTS.md) 定位、改代码并复测，不在后台运行自动改写程序。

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
