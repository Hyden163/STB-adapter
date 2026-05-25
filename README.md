# 分镜画稿自动适配模版 (STB Adapter)

**当前稳定版：v1.0.0** · **开发中：v1.6（`v1.6-dev` 分支）**

按**文件夹排序**将画稿填入分镜模版（每页 4×2），描述填入每格图片**下方**文字框。预览确认后再导出。

版本与分支说明见 [docs/VERSIONING.md](docs/VERSIONING.md)。在 GitHub 上查看历史版本：**Code → Tags**（如 `v1.0.0`）。

## 日常使用（推荐）

1. 构建 macOS 应用（首次）：

```bash
cd "/Users/Hyden/Working Space/Vibe coding/STB adapter"
chmod +x macos/build.sh
./macos/build.sh
```

若构建时 `pyobjc` / `rumps` 安装失败，先安装 Xcode 命令行工具：`xcode-select --install`，再重新 `./macos/build.sh`。

**Launch error**：若旧版 py2app 应用无法启动，请重新 `./macos/build.sh` 生成新版（shell 启动器，更稳定）。

2. 将 `dist/分镜适配.app` **替换**「应用程序」里的旧版（先退出并删除旧的「分镜适配」再拖入）。

应用图标源文件：`macos/AppIcon-1024.png`。若更换图标，替换该图后执行 `./macos/build_icon.sh`，再重新 `./macos/build.sh`。

**重要**：`.app` 会绑定构建时的项目路径（含 `.venv`）。项目文件夹须留在原位置，不能只拷贝 `.app` 到别的电脑。
3. **双击「分镜适配」** → 菜单栏出现图标，浏览器自动打开工作台。
4. 首次使用会进入 **使用说明**（`/welcome`），完成后进入主界面。

菜单栏：**打开工作台** · **使用说明** · **打开输出文件夹** · **打开自动化设置** · **退出**

任务输出与缓存位于：

`~/Library/Application Support/STB-Adapter/output`

## 开发者：本地启动

**双击启动（推荐）**：在项目文件夹中双击 **`启动分镜适配.command`**，会自动打开终端并启动服务，浏览器访问 http://127.0.0.1:8765。

若系统提示无法打开，请在终端执行一次：

```bash
chmod +x "启动分镜适配.command"
```

或在 **系统设置 → 隐私与安全性** 中允许该文件运行。

**终端启动**：

```bash
cd "/Users/Hyden/Working Space/Vibe coding/STB adapter"
source .venv/bin/activate
./run.sh
```

打开 http://127.0.0.1:8765（`run.sh` 会将 `output/` 写在项目目录内，便于调试）

仅调试菜单栏启动器（不打包）：

```bash
pip install -r requirements-macos.txt
python macos/launcher.py
```

## 必做设置（Keynote 模版）

1. **系统设置 → 隐私与安全性 → 自动化**：允许 **分镜适配**（开发时可能显示 **Python** 或 **终端**）控制 **Keynote**。
2. 模版每格图片：**格式 → 高级 → 定义为媒体占位符**。
3. 画稿张数 ≥ 描述中最大镜号（12 张画稿则描述不要超过镜 13，除非补第 13 张图）。

## 文件约定

### 分镜素材文件夹（v1.6+）

选择一个根文件夹，程序自动识别：

| 路径 | 内容 |
|------|------|
| `STB pics/` | 画稿图片（按文件名排序 → shot01、shot02…） |
| `Shootingboard layout.key` 或 `.pptx` | 分镜模版（优先 `.key`） |
| `Shootinglist…` 开头的 `.txt` | 分镜描述 |

### 画格规则

| 项目 | 规则 |
|------|------|
| 画稿 | 按文件名排序，第 1 张 = shot01，第 2 张 = shot02… |
| 模版 | 多页，每页 4×2 格，顺序：上排 01–04，下排 05–08 |
| 缺画稿 | 模版格数多于画稿时，多余格自动填**黑色图 + 文字 blank** |
| 描述 | 每条自动补 `Shot N` 行首（若没有）；`镜01` / `Shot 1` 等均可识别 |

## 流程

1. 选择**分镜素材文件夹**（内含 `STB pics`、模版、`Shootinglist` 描述）  
2. **分镜预览** — 须显示「已替换 N 张画稿」；若为红色错误，见下方提示  
3. **确认并导出** — 点「选择文件夹」用系统对话框选定输出位置，填写文件名后得到填充后的 `.key`（不会自动导出为 PPTX）  

> **重要**：请勿在 Keynote 里把模版「导出为 PowerPoint」再上传。该步骤会破坏画框比例与边框；程序只在 Keynote 内直接替换画稿与文字。

## 常见问题

**预览仍是模版默认图**  
- 未授权 Keynote 自动化 → 菜单栏「打开自动化设置」或系统设置中允许 **分镜适配** 控制 Keynote  
- 确认使用 **`.key` 模版**，且每格图片为「媒体占位符」  

**描述未替换**  
- 确认描述文件镜号与 shot 编号一致（镜01 → 第 1 张画稿所在格）  
- 模版每格应有图片**下方**独立文本框  

**端口 8765 被占用**  
- 退出其他「分镜适配」实例或占用该端口的程序后重试  

**卸载**  
- 退出应用 → 删除「分镜适配.app」→ 可选删除 `~/Library/Application Support/STB-Adapter/`

## 测试

```bash
export STB_USE_PROJECT_OUTPUT=1
.venv/bin/python samples/setup_samples.py
.venv/bin/python tests/test_fill_proof.py
.venv/bin/python tests/test_e2e_grid.py
```

`STB_USE_PROJECT_OUTPUT=1` 使测试写入项目内 `output/`，而非 Application Support。
