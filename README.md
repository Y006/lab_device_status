# 🧪 实验室设备状态监控模板

## 简介
本仓库用于快速搭建一个实验室设备状态检测系统，依托 GitHub Actions 与自托管 Runner 实现。支持一键刷新所有电脑状态（CPU / GPU / 内存）并生成统一报告。

## 使用步骤

1️⃣ **在每台实验室电脑安装自托管 Runner**

Linux (x64)：

```bash
mkdir actions-runner && cd actions-runner
curl -o actions-runner.tar.gz -L https://github.com/actions/runner/releases/latest/download/actions-runner-linux-x64-2.320.0.tar.gz
tar xzf ./actions-runner.tar.gz
./config.sh --url https://github.com/<your-org>/<repo> --token <your-token> --labels <your-label>
sudo ./svc.sh install
sudo ./svc.sh start
```

Windows (PowerShell)：

```powershell
mkdir actions-runner; cd actions-runner
Invoke-WebRequest -Uri https://github.com/actions/runner/releases/latest/download/actions-runner-win-x64-2.320.0.zip -OutFile actions-runner.zip
Add-Type -AssemblyName System.IO.Compression.FileSystem; [System.IO.Compression.ZipFile]::ExtractToDirectory("$PWD\actions-runner.zip", "$PWD")
./config.cmd --url https://github.com/<your-org>/<repo> --token <your-token> --labels <your-label>
./svc install
./svc start
```

提示：`--labels` 请与仓库根目录 `devices.json` 中的 `label` 一一对应（例如 `gpu-01`），工作流会基于该标签把任务分发到对应机器。

2️⃣ **上传本项目到 GitHub 仓库**

2.5️⃣ **配置设备清单与 Runner 标签（一次性）**

- 在仓库根目录编辑 `devices.json`，每台机器一条记录：

```json
{
  "devices": [
    { "name": "GPU-Workstation-01", "label": "gpu-01" },
    { "name": "GPU-Workstation-02", "label": "gpu-02" }
  ]
}
```

- 给对应自托管 Runner 添加相同的自定义标签（如 `gpu-01`、`gpu-02`），工作流会基于这些标签并行分发任务。

3️⃣ **在 Actions 页面手动触发工作流（同时同步 Project）**

- 打开仓库 → Actions → 选择 **Manual Device Status Check** → 点击 **Run workflow**
- 输入参数：`project_number`（你的 GitHub Project 的编号，例如 1）
- 系统会自动：
  - 所有电脑并行执行 `scripts/monitor.py`
  - 上传状态文件（Artifact）
  - 汇总生成 `devices.yaml`
  - 生成并回写 README 状态表
  - 同步更新 GitHub Project（必做）
  - 推送更新

4️⃣ **查看结果**

- `devices.yaml` 会包含最新状态汇总
- README 下方会展示最新“设备状态一览”表格（可直接浏览）
- 如需 Project 看板，请见下文“可选：同步到 GitHub Project（Beta）”

---

🟢 **更新耗时**：约 10 秒  
🟢 **优点**：无服务器、低资源占用、全自动汇总  
🟢 **推荐**：实验室 GPU/工作站 状态监控、实验资源管理

## 设备状态一览

<!-- DEVICE_STATUS:START -->

| 设备 | CPU(%) | 内存(已/总 MB) | GPU利用率(%) | 更新时间 |
| --- | ---: | --- | ---: | --- |
| QIUJINYU | 10 | 23410.3/65349.4 MB | 1 | 2025-11-07T20:47:10 |

<!-- DEVICE_STATUS:END -->

## Project 同步（必做）

本模板已将 Project 同步整合进同一个手动工作流：

- 触发时需填写 `project_number`（Project 编号，进入 Project URL 可看到，如 `.../projects/1`）。
- 默认使用当前仓库所有者作为 `PROJECT_OWNER`（仓库的组织或用户）。如你的 Project 不属于该所有者，可在仓库的 “Settings → Secrets and variables → Actions → Variables” 增加 `PROJECT_OWNER` 覆盖。
- 若遇到权限不足，请创建一个具有 Projects 读写权限的 Fine-grained PAT，保存为仓库 Secret：`PROJECT_TOKEN`。工作流会优先使用它；否则回退到默认的 `GITHUB_TOKEN`。

同步规则：

- 每台设备会在 Project 中对应一个 Draft Item（以设备名为标题）。
- 已存在则更新内容；不存在则创建。
- 若 Project 中存在名为 `CPU`、`GPU`、`Memory`、`Updated` 的字段，会尝试写入对应字段（支持 Number/Text/Date）；否则把内容写入 Draft 的正文。
