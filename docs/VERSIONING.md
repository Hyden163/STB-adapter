# 版本说明（v1.0 与 v1.5）

## 在 GitHub 上如何理解两个版本

| 名称 | 含义 | 在哪里看 |
|------|------|----------|
| **v1.0.0**（标签 tag） | 冻结的 1.0 正式版，代码不会再变 | GitHub → Code → Tags → `v1.0.0` |
| **main** 分支 | 当前稳定线（打 1.0 标签时的代码） | 默认分支 |
| **v1.5-dev** 分支 | 正在开发的 1.5 版，新功能写在这里 | 分支下拉选 `v1.5-dev` |

以后发布 **v1.5.0** 时：在 `v1.5-dev` 开发完成 → 合并到 `main` → 打标签 `v1.5.0`。

## 你日常只要记住

- **继续改功能、做 1.5**：在 **`v1.5-dev`** 分支上改代码，改完 `git push`。
- **想回到 1.0 看一眼**：`git checkout v1.0.0`（只读旧版，不要在这里大改）。
- **改完回到 1.5 开发**：`git checkout v1.5-dev`。

## 常用命令（在项目文件夹里执行）

```bash
cd "/Users/Hyden/Working Space/Vibe coding/STB adapter"

# 确认当前在哪个分支
git branch

# 切换到 1.5 开发分支（日常用这个）
git checkout v1.5-dev

# 查看 1.0 标签对应的代码（浏览用）
git checkout v1.0.0
git checkout v1.5-dev   # 看完记得切回开发分支
```

## 提交并推送到 GitHub（1.5 开发时）

```bash
git add .
git commit -m "简短说明你改了什么"
git push origin v1.5-dev
```

## 版本号写在哪儿

- 根目录 `VERSION` 文件：`1.0.0` 或 `1.5.0-dev`
- 应用内版本见 `backend/main.py` 的 `version=`（发版时可一起改）
