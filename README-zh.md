# 适用于 VRoid Studio 的 MCP 桥接

[English](README.md) | [Français](README-fr.md) | [日本語](README-ja.md) | **简体中文**

本地 MCP 桥接，让 AI（Claude Code、Claude Desktop、DeepSeek Harness 等）读取和编辑 VRoid Studio 中打开的模型。

本页为概要；完整文档请参阅英文 [README.md](README.md)。

## 环境要求

- Windows 10 / 11 与 VRoid Studio 2.16（Steam）
- **已内置 Python 3.12、numpy 和 Pillow**。无需安装 Python，也无需配置 PATH。
- BepInEx 6 IL2CPP（由安装器安装）
- 无需管理员权限。
- 也可在 Linux 上通过 Steam Proton 使用（见 `docs/PROTON.md`，英文/法文）。VRoid 与 BepInEx 运行在 Proton 前缀内，MCP 服务器原生运行于 Linux。Linux 请解压 `VRoidMcp-Linux-v<version>.tar.gz` 并运行 `./install-linux.sh`。

## 安装

1. 从 GitHub Releases 下载 **`VRoidMcp-Setup-v<version>.exe`**。
2. **完全退出 VRoid Studio 和 Claude Desktop**（Claude Desktop 需从托盘退出）。
3. 运行安装程序。支持中文等四种语言，无需管理员权限，也不会打开控制台。
   - 可选择 Claude Code / Claude Desktop、DeepSeek Harness、重新安装 BepInEx。
   - VRoid Studio 文件夹会从 Steam 库自动检测（找不到时可手动浏览）。
4. 启动 VRoid Studio（BepInEx 首次启动会多花 1–2 分钟）。
5. 重启 Claude Code / Claude Desktop / DeepSeek Harness，然后调用 `vroid_status`。

安装器会配置 BepInEx 6、插件、MCP 服务器、Python 3.12、numpy、Pillow 和默认文档。它会出现在 Windows“设置 → 应用”中，并创建卸载程序和开始菜单快捷方式。日志位于 `%TEMP%\VRoidMcp-install.log`。

静默安装：

```bat
VRoidMcp-Setup-v<version>.exe /S /GAMEDIR="<VRoid Studio 文件夹>" /NOCLAUDE /NODSH
```

卸载：

```bat
Uninstall-VRoidMcp.exe /S /REMOVEBEPINEX /REMOVECACHE
```

## 0.18 新功能

- **Codex 与 Google Antigravity**：Windows 和 Linux 安装程序现在会把同一个本地 stdio 服务器（`vroid-mcjo79`）注册到检测到的 Codex（`$CODEX_HOME/config.toml`，默认 `~/.codex/config.toml`）和 Antigravity（`~/.gemini/config/mcp_config.json`）。向导和命令行提供单独的退出选项；现有条目会被保留，卸载只移除安装程序写入的内容。
- **测试状态**：配置编辑和 stdio 握手已有单元测试，并在 CI 中有专门的 `windows-registration` 任务。**尚未进行完整的 Windows 向导安装/卸载以及真实 Codex/Antigravity 客户端界面的冒烟测试。**
- **63 个工具**。

## 0.17 新功能

- **文件访问受限**：所有读写文件的命令（open、另存为、VRM 导出、图层 PNG、自定义物品）只接受允许文件夹内的路径。默认是 `~/Documents/VRoidMcp`、`out/`、`work/`。可在 `config/allowed_roots.json` 或环境变量 `VROID_ALLOWED_ROOTS`（用系统路径分隔符隔开，`*` 解除限制）中修改。相对路径、网络路径、设备路径和含控制字符的路径会被拒绝（灵感来自 vroidstudio-mcp，MIT）。
- **`vroid_set_params`**：一次应用同一类别的 1 至 64 项更改。目标、重复、有限值和 setter 都在执行前检查，未变化的值跳过；setter 执行期间暂停 VRoid 的 model updater，因此只需一次重建。非原子：失败时返回已应用的前缀。
- **`vroid_clear_slot`**：像 VRoid 的 Clear 项一样清空服装槽位（Outfit/Tops、Bottoms、Onepiece、InnerTop、Socks、Shoes……），可撤销。
- **63 个工具**。文档已对齐 VRoid Studio 2.17.1。

## 0.16 新功能

- **可读的预设名称**：1,363 个英文标签（如“White High Collar Top”“High Soft Blush”）随 `config/preset_labels_en.json` 提供，替换预设缓存中自动生成的标签（“Tops 001”）；手动注释仍优先。取自 [brainrom/vroid-studio-mcp](https://github.com/brainrom/vroid-studio-mcp)（MIT）。
- **数值保护**：所有工具参数和 HTTP 桥接都会拒绝 NaN / Infinity（NaN 可能让 VRoid 的重建循环卡住）。
- **`vroid_probe`**：不经过 VRoid 主线程队列的存活探针，在导出 VRM 或长批次执行期间也能应答（`alive`、`busy`、`pending`、`secondsSinceLastPump`）。
- **`vroid_frame`**：一次调用把相机对准 `body`、`face`、`head`、`upper`、`legs` 或 `feet`，角度可选 `front`、`back`、`left`、`right`、`threequarter_left`、`threequarter_right`。
- **63 个工具**。

## 0.15 新功能

- **精细头发编辑**：读取和移动手绘笔刷发束的控制点，带偏移复制发束，为组或发束分配共享头发材质，并读取/设置头发骨骼组（骨骼数、弹簧根部比例、刚度、重力、碰撞体半径）。63 个工具。
- `vroid_list_hair_groups` 现在为笔刷组返回 `strandIds`。

## 0.14 新功能

- 服装和配饰的形状滑块（裙子收紧/放宽/缩短/加长、袖子、宽度、长度、兜帽等）现在可以读取和设置：用 `vroid_get_item_params` 的 `sliders`（0..100）读取，再把 `template:...` 键传给 `vroid_set_blendshape` 修改（可撤销）。
- 53 个工具：新增 `vroid_get_item_params`。

## 0.13 新功能

- 面向 Claude Code 和 DeepSeek Harness 的 `vroid-studio` 技能（仅在谈到 VRoid 时加载的工作指南）。
- MCP 提示词 `start`、`character`、`export_vrm`（在 Claude Code 中为 `/mcp__vroid__*` 命令）。
- 英文智能体参考以 MCP 资源 `vroid://agent/...` 按章节提供。

## 0.12 新功能

- **Windows 安装器（NSIS）**：用四语言标准向导替代 `Installer.cmd`，无需管理员权限，也没有控制台窗口。
- **内置 Python 3.12 + numpy + Pillow**：无需网络，也无需 `pip`；0.11 的“Python 3.8+ 在 PATH 中”要求已取消。
- **DeepSeek Harness 连接器**：在 Web / Desktop 的所有配置文件中注册 `vroid` 服务器。
- **VRoid Studio 2.16 / Unity 6 稳定性**：首次加载编辑器时最多等待 120 秒。
- **预设缓存保护**：当 VRoid 处于模型选择界面或无法读取自定义项目时，不再把现有缓存标记为已删除。

## 在助手中使用

安装前请完全退出 Claude Desktop（托盘图标 → 退出）：它退出时会重写配置，运行期间添加的条目可能丢失。
安装后，启动 VRoid Studio，再重启 Claude Code / Claude Desktop / DeepSeek Harness，然后直接用中文提出请求，例如“检查 VRoid 是否响应”。
助手会自动获得：服务器说明、`vroid-studio` 技能（`~/.claude/skills` 和 `~/.dsh/skills`）、MCP 资源 `vroid://agent/...`，以及提示词 `start`、`character`、`export_vrm`、`help`。

## 主要功能（63 个工具）

- 分区/类别/参数的读取与编辑
- 贴图与图层导出、重新导入、改色
- 头发颜色、程序化发束、预设与共享缓存
- 相机、3D 截图、表情预览
- **VRM 导出**（VRM 1.0 / 0.x、删除透明网格、多边形/材质/骨骼精简）
- VRoid 最小化时仍可操作（后台模式始终开启）

## 文档

- **面向代理的英文参考**: [AGENT_REFERENCE_EN.md](docs/AGENT_REFERENCE_EN.md) — 63 个工具、每个分区/类别的参数、身体尺寸和表情限制
- [MCP 参考](docs/REFERENCE.md)（法语）
- [贴图编辑](docs/TEXTURES.md)（法语）
- [网站](https://mcjo79.github.io/vroid-mcp/zh/)
- `vroid_help topic=export lang=zh` 查看 VRM 导出帮助

## 许可证

MIT。第三方声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
