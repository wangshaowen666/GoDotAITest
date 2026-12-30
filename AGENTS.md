# GameplayLab

- 用中文沟通。Godot 4.8，2D，GDScript；不依赖 C#、MCP 或第三方插件。
- 入口是 `scenes/main.tscn` 和 `scripts/main.gd`。场景放在 `scenes/`，脚本放在 `scripts/`，资源放在 `assets/`。
- 先读相关场景和脚本，沿用现有结构。新增函数标注参数和返回值类型。优先组合和信号，避免循环依赖，不预先引入框架。
- 保留 `.uid` 和资源的 `.import` 文件，不手改 `.godot/`。不要提交签名、凭据或打包产物。
- 修改后运行 `./tools/check.sh`。涉及画面和交互时另行启动图形窗口验证，说明实际测试范围和未验证项。
