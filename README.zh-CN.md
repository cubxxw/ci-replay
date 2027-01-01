# CI Replay

[打开中文演示](https://cubxxw.github.io/ci-replay/zh.html) · [在项目里使用](#在自己的项目里试试) · [English](README.md) · [统计方法](METHOD.md)

**把 Windows 测试挪到夜里，哪个 PR 的问题会漏掉？**

CI Replay 可以交给编程助手用，也能直接在终端运行。它会回看 GitHub Actions 的历史记录，找出失败原因的线索、等待最久的环节，以及修复后还没验证的检查。分析时不会改动工作流。

[![模拟结果。只保留 Linux，三次失败会漏掉一次。点图打开中文演示。](docs/replay-zh.png)](https://cubxxw.github.io/ci-replay/zh.html)

**不用安装或登录。** [打开演示](https://cubxxw.github.io/ci-replay/zh.html)，勾回 **Windows**，三次失败都能发现。再取消 **Linux**，这次漏掉的是 **第 2 次**。演示使用模拟数据。

## 在自己的项目里试试

把下面这段发给编程助手。已经安装过就从第二行开始。

```text
从 https://github.com/cubxxw/ci-replay 给当前项目安装 ci-replay。
用 ci-replay 只读分析最近的 CI，看看哪里慢、为什么失败。
给我一份本地中文交互报告，附上运行链接和最值得先修的一项。先别改代码。
```

喜欢用终端的话，在项目目录运行这条命令，按提示选择编程助手。

```sh
npx skills add cubxxw/ci-replay --skill ci-replay
```

读取真实记录需要 Python 3.9+，以及已登录 GitHub.com、能读取 Actions 的 [GitHub CLI](https://cli.github.com/)。无需安装 Python 依赖。保存快照后可以离线分析。

<details>
<summary>给 Codex 安装、免 Node 安装，或离线体验</summary>

在当前项目给 Codex 安装，可以直接运行下面的命令。

```sh
npx -y skills add cubxxw/ci-replay --skill ci-replay -a codex --copy -y
```

没有 Node 时，把完整的 [ci-replay 目录](skills/ci-replay)复制到编程助手的技能目录。如果当前会话还没识别新技能，让它直接读取安装目录里的 `SKILL.md`。

想离线体验，克隆仓库后用自带的模拟数据生成报告，用浏览器打开 `demo.html` 即可。

```sh
git clone https://github.com/cubxxw/ci-replay.git
cd ci-replay
python3 skills/ci-replay/scripts/replay.py --demo --drop Windows --gate 'Merge gate' --html demo.html --lang zh-CN
```

</details>

## 为什么会漏掉第 1 次失败？

重新打开演示，点 **查看漏报**。第 1 次运行里，Windows 在测试「带空格的文件路径」时失败了，Linux 通过。还有一个标红的 `Merge gate`，它只汇总了 Windows 的结果。把它当成独立测试，就会误以为三次失败都能发现。

![第 1 次运行在 2 分 40 秒时出错。第 2 次运行中，Linux 报错后还有 5 分钟，其他任务才全部结束。](docs/evidence-zh.png)

**可以怎么改？** 保留 Windows 检查。想让开发者早点知道结果，可以先看第 2 次运行。Linux 报错后，其他任务又跑了 5 分钟。这段时间可以用来提前排查，但不能直接算成节省的时间。

分析自己的项目时，先读工作流依赖和脚本，确认哪些任务只做汇总。还执行独立检查的任务要保留。回放假定其他任务结果不变，即使没观察到漏报，也不能证明删掉检查是安全的。

<details>
<summary>两项测试都过了，为什么汇总任务还会失败？</summary>

在这组模拟数据里，Linux 和 Windows 都通过了。任务仍叫 `Merge gate`，报错的步骤却变成了 `Verify package contents`（检查安装包内容）。只有未重跑的失败 PR 中报错的任务都已被排除，报告才会显示 **查看失败步骤**。默认演示里没有这种情况。

![第 1 次运行只有已排除的 Merge gate 报错，需要复查检查安装包内容这一步。](docs/gate-zh.png)

打开任务，看看这一步实际执行了什么命令。如果它自己检查安装包，就要保留这项检查。去掉 `--gate` 或 `--review`，用同一份快照再回放一次。只看任务名或步骤名无法判断它做了什么。

任务改名、依赖或触发条件改变、调用的脚本更新时，都要重新核对 PR 和推送两侧。任务职责有变化时，分开分析变更前后的记录。

</details>

## 从发现问题到验证修复

1. **定位。** 核对样本和排除项，打开失败步骤，保存修复前的快照。能回放的失败少于 3 次时，报告会提醒样本不足。
2. **修复。** 在真实报告中复制排查或修复请求，交给编程助手执行。报告本身不会改代码。也可以用下面这段话。
3. **复验。** PR 跑完后，用新提交的首轮记录对照旧快照。逐项查看哪些已通过，哪些改了名或根本没跑。

```text
根据报告里的证据做最小的本地修复并测试，保留所有检查。
说明改了哪些文件、还有什么没验证、如何回退。不要推送、触发 CI 或部署。
```

<details>
<summary>展开命令行示例，保存快照、模拟少跑一项、复验新 PR</summary>

克隆本仓库，在源码目录运行以下命令，把 `OWNER/REPO` 和工作流文件名换成实际值。临时目录用来存放私有结果。想先看整个仓库，可以省略 `--workflow`。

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
- **CI 还没跑完？** 点 **核对样本**，查看采集时还在排队、执行或等待的 PR 和推送，以及各自是第几次尝试。点运行编号核对任务现状。仅凭“等待中”无法判断是否需要增加执行器。
- **看重跑。** 第一次被取消、后来通过，不能证明测试不稳定。
- **看重复执行。** 假设 PR 的 Windows 测试失败，推送时只跑了 Linux。两边 Linux 都通过，同名任务的差异就是 0。展开「PR 与推送」，先看「仅 PR 有记录」和「仅推送有记录」。即使提交标识相同，实际也可能[检出不同版本](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)。
- **看证据边界。** 回放假定其他任务结果不变，留下的报错可能来自另一处问题。没有观察到漏报，不能证明删减安全。时间间隔也不能直接换算成节省的费用。[统计口径](METHOD.md)

<details>
<summary>已经点了重跑，为什么报告还显示已结束的重跑为零？</summary>

这组模拟数据里，**#1** 的第二次尝试还在排队，**#2** 正在执行，**#4** 还在等待。三次运行都没有最终结果。先到 GitHub 核对任务现状，等重跑结束后再采集一次。

![采集时，PR 运行 1 的第二次尝试正在排队，PR 运行 2 正在执行，推送运行 4 正在等待。](docs/waiting-zh.png)

</details>

<details>
<summary>为什么差异是 0，Windows 的失败却还在？</summary>

这张图来自演示数据的一个变体。我们只移除了第 4 次推送运行中的 Windows 任务。Linux 在两边都通过，Windows 只在 PR 上运行并失败。停掉 PR 触发就会漏报。

![第 1 次 PR 运行和第 4 次推送运行只有 Linux 可以比较。Windows 仅在 PR 上失败，Merge gate 是已排除的汇总任务。](docs/pair-zh.png)

排除汇总任务前，先看依赖、执行条件和步骤。排除规则按完整名称同时作用于 PR 和推送。推送侧的同名任务如果执行了测试，就要保留。只有汇总任务失败的运行仍会列在 `gate_only` 中。

</details>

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

</details>

## 隐私与开发

报告打开后不会自动联网。点击真实运行、任务或已核实的工作流链接才会访问 GitHub。HTML、JSON 和快照里可能有私有路径、任务名和步骤名，也会记录运行编号和提交标识。请勿提交或公开这些文件。命令行拒绝覆盖已有文件，不下载日志，也没有内置遥测。可选安装器有自己的[遥测设置](https://github.com/vercel-labs/skills#telemetry)。

```sh
python3 -B -m unittest discover -s tests
```

测试可离线运行。贡献改动时，请用合成数据补充回归案例，写明预期结果。

[更新演示和截图](tools/README.md) · [MIT](LICENSE) · [Agent 指令](skills/ci-replay/SKILL.md) · [历史版本](https://github.com/cubxxw/ci-replay/releases)
