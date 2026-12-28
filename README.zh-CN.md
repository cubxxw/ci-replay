# CI Replay

**复制下面这句话，粘贴给你的编程 Agent** · [English](README.md)

```text
请从 https://github.com/cubxxw/ci-replay 为当前项目安装 ci-replay，
阅读它的 SKILL.md，排查 GitHub Actions 的失败和耗时，生成中文交互报告，
在本地修复有证据支持的问题并验证，保留原有检查，不推送、不触发 CI。
```

**把 Windows 测试挪到夜里，之前哪些失败就看不见了？** 在示例里取消勾选 Windows，三次失败就会漏掉一次。展开第一行，能看到出错的步骤在测试带空格的文件路径。

![报告预览。取消 Windows 后会漏掉第一次失败，展开可核对具体步骤和时间。](docs/replay-zh.png)

## 安装

在目标项目的目录运行 [Skills CLI](https://github.com/vercel-labs/skills)，按提示选择 Agent。

```sh
npx skills add cubxxw/ci-replay --skill ci-replay
```

用 **Codex** 可以直接运行下面的命令，装在当前项目里。

```sh
npx -y skills add cubxxw/ci-replay --skill ci-replay -a codex --copy -y
```

没有 Node 也能用。下载[发布包](https://github.com/cubxxw/ci-replay/releases/latest)，把解压出来的整个 `ci-replay/` 目录放进 Agent 的技能目录，或者直接复制 [skills/ci-replay](skills/ci-replay)。如果当前会话还没识别新技能，让 Agent 直接读安装目录里的 `SKILL.md`，从该目录运行脚本。

需要 Python 3.9 或更新版本，无需安装 Python 依赖。读取实际项目需要 [GitHub CLI](https://cli.github.com/) 已登录 GitHub.com，且有仓库的 Actions 读取权限。演示和历史快照都能离线运行。

## 只想排查，暂时不改

```text
用 ci-replay 检查当前项目的 CI，核对工作流依赖、失败步骤和重跑记录，
给我一份中文交互报告，附上最有说服力的运行链接和可回退的建议，先别改代码。
```

如果要求修复，Agent 会从失败步骤追到实际执行的命令，检查工作流、脚本或业务代码，尽量复现问题并验证改动。报告会附上原始证据和改动说明，区分已跑过的检查与仍需在线验证的部分。命令行工具只读历史并按需生成本地文件，代码改动由有权限的 Agent 完成。

## 直接体验交互报告

[下载单文件演示](https://github.com/cubxxw/ci-replay/releases/download/v0.2.0/ci-replay-demo.html)，用启用了 JavaScript 的浏览器打开，右上角可切换中文。也可以从源码生成中文版。

```sh
git clone https://github.com/cubxxw/ci-replay.git
cd ci-replay
python3 skills/ci-replay/scripts/replay.py --demo --drop Windows --gate 'Merge gate' --html demo.html --lang zh-CN
```

打开 `demo.html`，勾回 Windows，再取消 Linux，看看漏报的是哪一次。所有操作只影响当前页面。

**汇总任务很容易造成误判。** 试着去掉 `--gate 'Merge gate'`，换个文件名再生成一次。你会发现三次失败看起来都能检测到，因为汇总任务重复报告了 Windows 的失败。先读工作流确认依赖。如果汇总任务还做独立检查，就不能直接排除。

## 在自己的项目里复算

从上面克隆的源码目录运行，把 `OWNER/REPO` 和工作流文件名换成实际值。临时目录用来存放私有结果。想先看整个仓库，可以省略 `--workflow`。

```sh
out=$(mktemp -d)
python3 skills/ci-replay/scripts/replay.py --repo OWNER/REPO --workflow ci.yml --sample 40 \
  --save "$out/history.snapshot.json" --html "$out/report.html" --lang zh-CN
```

从报告或 JSON 的 `observed_pr_jobs` 中找到完整任务名。确认汇总任务后，用同一份快照比较方案。用 `--drop` 指定移走的任务，或用 `--keep` 指定要保留的任务，两种参数都可以重复。

```sh
python3 skills/ci-replay/scripts/replay.py --offline "$out/history.snapshot.json" \
  --drop Windows --gate 'Merge gate' --html "$out/candidate.html" --lang zh-CN --json
```

- **看时间线。** 实色段从创建运行到首个失败任务结束，斜纹段延伸至最后一个任务结束。[Vite 的一次运行](https://github.com/vitejs/vite/actions/runs/52217584784)在第 45 秒就发现了 lint 失败，macOS 到第 188 秒才报错。可以提前排查，同时保留后续检查。
- **看重跑。** 第一次被取消、后来通过，不能证明测试不稳定。
- **看重复执行。** 即使提交标识相同，PR 和推送也可能[检出不同版本](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)，先看两边结果是否有差异。
- **看证据边界。** 回放假定其他任务结果不变，留下的报错可能来自另一处问题。没有观察到漏报，不能证明删减安全。时间间隔也不能直接换算成节省的费用。[统计口径](METHOD.md)

## 隐私与开发

报告打开后不会自动联网。点击真实运行或任务链接才会访问 GitHub。HTML、JSON 和快照里可能有私有路径、任务名和步骤名，也会记录运行编号和提交标识。请勿提交或公开这些文件。命令行拒绝覆盖已有文件，不下载日志，也没有内置遥测。可选安装器有自己的[遥测设置](https://github.com/vercel-labs/skills#telemetry)。

```sh
python3 -B -m unittest discover -s tests
```

测试可离线运行。贡献改动时，请用合成数据补充回归案例，写明预期结果。

[MIT](LICENSE) · [Agent 指令](skills/ci-replay/SKILL.md) · [历史版本](https://github.com/cubxxw/ci-replay/releases)
