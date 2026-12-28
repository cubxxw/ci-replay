# CI Replay

**删掉一项 CI 检查，之前哪些失败就看不见了？**

让 Agent 先拿过去的运行记录试一遍。CI Replay 会给出具体的失败记录、任务和时间，供你决定是否值得改。命令行可以独立运行。

[English](README.md) · [统计口径](METHOD.md) · [下载 Skill](https://github.com/cubxxw/ci-replay/releases/latest)

## 先试一个反例

需要 Python 3.9 或更新版本。离线演示不需要登录，也不用安装 Python 依赖。

```sh
git clone https://github.com/cubxxw/ci-replay.git
cd ci-replay
python3 skills/ci-replay/scripts/replay.py --demo --drop Windows --gate 'Merge gate'
```

样例里有三次失败。把 Windows 挪到夜里，PR 阶段只能发现其中两次。打开合成数据里的运行 1，Linux 通过了，Windows 失败，最后汇总也失败。

再去掉 `--gate 'Merge gate'` 试一次。现在看上去三次失败都能发现，因为汇总任务重复报告了上游的错误。**要先读工作流，确认哪个任务只负责汇总。** 如果它还做独立检查，不能直接排除。

## 装给 Agent

在目标项目目录运行，然后选择要用的客户端。

```sh
npx skills add cubxxw/ci-replay --skill ci-replay
```

也可以把仓库中的 `skills/ci-replay` 整个目录复制到客户端的技能目录。只有可选的安装器需要 Node。

可以直接这样问 Agent。

> 用 ci-replay 看看这个仓库能不能把 Windows 测试挪到夜里。先查哪些任务只是汇总，再用最近的 PR 验证。给我一条会漏掉的失败记录，或者说清楚为什么还判断不了。先别改工作流。

## 在自己的仓库复算

在线读取需要已登录的 GitHub CLI 和对应仓库的 Actions 读取权限。把示例中的 OWNER/REPO 和文件名换成实际值。省略 `--workflow` 可以先看整个仓库。

```sh
python3 skills/ci-replay/scripts/replay.py --repo OWNER/REPO --workflow ci.yml --sample 40 --save local.snapshot.json
python3 skills/ci-replay/scripts/replay.py --offline local.snapshot.json --json
```

从 JSON 的 `observed_pr_jobs` 找到完整任务显示名。用 `--drop` 模拟移走任务，用 `--keep` 模拟只保留指定任务，两种参数都可以重复。多工作流快照需要用 `--workflow` 指明哪一条。

```sh
python3 skills/ci-replay/scripts/replay.py --offline local.snapshot.json --drop Windows --gate 'Merge gate'
```

默认从 PR 和默认分支推送各取最近 20 次运行。重跑单独看，第一次取消、后来成功，不能证明测试不稳定。相同提交也可能对应不同的合并候选。没有失败样本时，保留原检查。

工具只读 GitHub.com 的运行元数据，不下载日志，不改动 CI，不上传快照。私有项目的输出也应保密。历史回放只能检验已有信号，不能预测改动后的测试覆盖率或账单。
