# CI Replay

**先看看 CI 为什么慢、哪项检查值得保留。** 将下面的请求粘贴给编程 Agent。 · [English](README.md)

```text
从 https://github.com/cubxxw/ci-replay 给当前项目安装 ci-replay。
只读分析最近的 CI，给我中文交互报告，指出最值得先处理的问题、证据和下一步。先别改代码。
```

已安装时，直接说「用 ci-replay 看看这个项目的 CI 为什么慢」。默认只读，报告可以离线打开。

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

## 从诊断到验证

1. **看诊断。** 先看建议和样本。点击「模拟移除该任务」，再点「查看漏报」核对真实运行。汇总未核实时请先查工作流和脚本。样本少于 3 次时会提示扩大范围。
2. **决定是否改动。** 「复制排查指令」只请求检查。「复制本地修复指令」会生成包含证据、验证标准和回退条件的请求。粘贴给 Agent 后才会开始处理。网页不会改仓库或触发 CI。合成演示只提供排查指令。
3. **带结果回来。** 获得新 PR 运行后，告诉 Agent「用上次的快照和这次 PR 的运行链接复验，核对预期提交和每一个原失败项」。保留原始快照，另存复验报告。

需要本地修复时也可以直接说：

```text
按报告里有证据的建议在本地修复并验证，保留检查。告诉我改了什么、哪些问题还待验证，以及如何回退。不要推送、触发 CI 或部署。
```

## 直接体验交互报告

[下载旧版 v0.2.0 演示](https://github.com/cubxxw/ci-replay/releases/download/v0.2.0/ci-replay-demo.html)，用启用了 JavaScript 的浏览器打开，右上角可切换中文。要体验新版诊断与复验功能，请从最新源码生成中文版。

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

## 复验修复后的 PR

在目标仓库中可用 `--here` 代替 `--repo OWNER/REPO`。加 `--check-runners` 可额外读取有取消记录但没有失败任务的 PR 注解，只保留未获执行器的标记。保留检查历史时使用 `--save`，分析结果 JSON 与快照格式不同。

以下示例沿用上面的临时目录。替换运行编号、40 位 PR 头提交和核实过的汇总任务名。没有汇总任务时可以使用报告「如何核实汇总任务」里的模板，并用 `--review review.json` 替代 `--gate`。

```sh
python3 skills/ci-replay/scripts/replay.py --repo OWNER/REPO --run RUN_ID --save "$out/after.snapshot.json"
python3 skills/ci-replay/scripts/replay.py --offline "$out/history.snapshot.json" \
  --gate 'Merge gate' --verify "$out/after.snapshot.json" --expect-sha FULL_PR_HEAD_SHA \
  --html "$out/verified.html" --lang zh-CN
```

仅比较同仓库、同工作流的后续 PR 首轮完整运行。改名、跳过、缺失或重名需另行核对。复验报告只说明原失败项是否在指定提交上通过。仍需核对命令和测试覆盖范围。参见[统计方法与核对文件格式](METHOD.md#review-and-verification)。

## 隐私与开发

报告打开后不会自动联网。点击真实运行、任务或已核实的工作流链接才会访问 GitHub。HTML、JSON 和快照里可能有私有路径、任务名和步骤名，也会记录运行编号和提交标识。请勿提交或公开这些文件。命令行拒绝覆盖已有文件，不下载日志，也没有内置遥测。可选安装器有自己的[遥测设置](https://github.com/vercel-labs/skills#telemetry)。

```sh
python3 -B -m unittest discover -s tests
```

测试可离线运行。贡献改动时，请用合成数据补充回归案例，写明预期结果。

[MIT](LICENSE) · [Agent 指令](skills/ci-replay/SKILL.md) · [历史版本](https://github.com/cubxxw/ci-replay/releases)
