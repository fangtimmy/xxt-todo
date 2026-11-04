---
name: xxt
description: "学习通（超星/ChaoXing）只读查询：查我的作业、考试、章节任务点完成情况、课程学习统计（任务点进度/班级排名/签到出勤/测验成绩）、课程资料下载直链、收件箱通知，并给出每条待办的浏览器直达链接。当用户问「我还有什么作业/考试没做」「学习通上还有什么没完成」「某门课进度多少」「学习通收件箱有什么」时使用。只读，不做签到、不交作业、不刷任务点、不登录（cookie 由外部提供）。"
metadata:
  requires:
    bins: ["uv"]
  cliHelp: "uv run xxt --help"
---

# xxt

学习通只读查询 CLI。项目根目录：`/home/timmy/Projects/xxt-todo`。

## 使用前

```bash
cd /home/timmy/Projects/xxt-todo
uv run xxt doctor          # 体检：cookie 对 7 个接口是否有效
```

- 退出码 `0` 正常，`2` = cookie 缺失/失效，`1` = 接口出错。
- cookie 默认读 `~/.config/xxt/cookies.txt`（Netscape 格式，带 domain/path）。
  可用 `--cookie <路径>` 或环境变量 `XXT_COOKIE_FILE` 覆盖（**参数要放在子命令后面**：
  `xxt courses --cookie /path`）。
- **cookie 失效时不要去试密码登录**，直接告诉用户重新导出 cookie。导出方式：用
  Playwright 登录 `i.chaoxing.com`，把 `context.cookies()` 里 `*.chaoxing.com` 的
  cookie 按 Netscape 格式（域 / 是否含子域 / path / secure / 过期 / 名 / 值，Tab 分隔）
  写到该文件。必须按 domain+path 存：学习通有 4 个同名 `JSESSIONID`。

## 命令

```bash
uv run xxt courses [--active] [--stats]      # 课程清单；--stats 附带任务点/待办数（慢）
uv run xxt todo [--window 7d] [--expired] [--course 形势] [--links] [--open]
uv run xxt chapters <课> [--unfinished] [--links]
uv run xxt works <课> [--status todo graded ...] [--links]
uv run xxt exams <课> [--status ...] [--links]
uv run xxt stats [<课>]                       # 任务点/排名/作业/测验/签到出勤
uv run xxt files <课>                         # 资料 + 下载直链（只打印，不下载）
uv run xxt inbox [--box received|sent] [--limit 20]
uv run xxt search <关键词>
```

- `<课>` 可以是 **`courses` 列表里的序号**（`xxt chapters 7`），也可以是名字片段
  （`xxt chapters 形势`）。不确定序号时先跑 `xxt courses`。省略则作用于全部课程。
- **所有命令都支持 `--json`**，接程序时一律用 `--json` 而不是解析表格。
- `--links` 打出每条待办的直达链接；`--open` 直接用浏览器打开前 10 条（会弹窗，慎用）。

## 常见问答映射

| 用户问 | 命令 |
|---|---|
| 我还有什么没做 | `todo` |
| 这周要交什么 | `todo --window 7d` |
| 某门课还有什么没完成 | `chapters <课> --unfinished --links` |
| 我作业交没交 / 多少分 | `works <课> --links` |
| 我成绩怎么样 / 进度多少 | `stats` |
| 收件箱有什么 / 有没有新通知 | `inbox` |
| 课件在哪 / 给我下载链接 | `files <课>` |
| 某个作业/章节在哪 | `search <关键词> --links` |

## 状态与返回值

`--json` 里 `status` 取值：

| 值 | 含义 |
|---|---|
| `todo` | 未交 / 未完成（**这是待办**） |
| `submitted` | 待批阅 |
| `peer` | 待互评 |
| `graded` | 已批阅（`score` 可能有值） |
| `expired` | 已过截止仍未交 |
| `done` | 已完成（章节/考试） |
| `unknown` | 判不出来 |

## 必须知道的限制（回答用户时不要过度承诺）

1. **截止时间是推算的**：学习通只给「剩余19小时38分」，`deadline` = 现在 + 剩余，误差约 1
   分钟。已过期的作业没有截止时间（接口里直接删掉了这个字段），`deadline` 为 `null`。
2. **`todo` 只统计真正待办的**：`works/exams` 里 `submitted`/`graded` 不算待办；`expired`
   默认不列（加 `--expired`）。
3. **章节 `done` 为 `null` 表示「判不出来」**，不是未完成。学习通对「没有任务点」和
   「任务点没做」都只显示 `0`，本工具用课程级的 `publishJobNum` 裁决，判不了就给 `null`。
   只有 `done: false` 才是「确实有任务点且没做完」。
4. **`isretire=1` 不代表已结课**：实测已归档课程仍可能有近期作业，默认都会查
   （`--active` 才过滤）。
5. 全量扫 7 门课约 10~15 秒（内置限速，并发 ≤3，别调快，会触发风控）。
6. `--open` 会真的弹浏览器，只有用户明确要求时才用。

## 禁止

签到、交作业、改分数、刷任务点、自动登录——本项目**只读**，没有也不该有这些能力。

## 更多

接口细节、状态码语义、实测响应与坑：`../../API.md`（即项目根的 `API.md`）。
