# xxt

学习通（超星）**只读**查询 CLI。不做签到、不刷课、不交作业——只把「我还有什么没做完」和
「我的学习数据长什么样」查出来。

## 安装

```bash
cd xxt-todo
uv sync
uv run xxt doctor        # 体检，确认 cookie 有效
```

## 拿 cookie

登录态不在本项目里做。用 Playwright / 浏览器登录 `i.chaoxing.com`，导出 Netscape 格式的
cookie 到 `~/.config/xxt/cookies.txt`（或用 `--cookie` / `XXT_COOKIE_FILE` 指定）。

也支持浏览器 DevTools 里直接复制的 `k=v; k=v` 单行格式，但那种写法丢了 domain，
多个同名 `JSESSIONID` 会互相覆盖，`收件箱` 可能读不到。

> cookie 里是完整登录票据，别提交进 git。项目已把 `cookies.txt` 加进 `.gitignore`。

## 命令

```bash
xxt courses                 # 课程清单（--active 只看未归档，--stats 附带任务点/待办数）
xxt todo                    # 跨课程待办：作业 + 考试 + 未完成任务点，按截止时间排序
xxt todo --window 7d        # 只看 7 天内到期的
xxt todo --links            # 每条带上直达链接
xxt todo --open             # 用浏览器直接打开前 10 条
xxt todo --expired          # 连已过期的一起列出来

xxt chapters 7              # 章节树 + 任务点完成情况（--unfinished 只看没做的）
xxt works                   # 全部作业（--status todo|graded|... 过滤，--links 看链接）
xxt exams                   # 全部考试
xxt stats                   # 每门课的学习记录：任务点/排名/作业/测验/签到
xxt files 7                 # 课程资料 + 下载直链（只打印，不下载）
xxt inbox --limit 20        # 收件箱（--box sent 看我发出的）
xxt search 实验             # 跨课程按标题搜作业/考试/章节
xxt doctor                  # cookie 对各接口是否有效
```

课程参数可以写序号（`xxt chapters 3`，来自 `xxt courses` 的编号）或名字片段
（`xxt chapters 形势`）。

所有命令都支持 `--json`，方便接脚本。

## 输出示例

```
$ xxt courses --stats
 #  课程                                      教师    状态    任务点  待交作业  待考
 1  线性代数—30155mix                         蒋邦鑫  已结课  -              0     0
 7  人工智能+教育创新                         周跃良  进行中  59/59          0     0

$ xxt works 2 --links
类型  课程               标题        状态    剩余        截止
作业  C语言程序设计2025  实验2       待批阅  19小时43分  2026-11-05 12:32
```

## 能读到什么

| 数据 | 来源 |
|---|---|
| 课程 | `mooc1-api.chaoxing.com/mycourse/backclazzdata` |
| 作业 + 状态 + 得分 | `mooc1-api.chaoxing.com/phone/moocAnalysis/workList` |
| 作业截止时间 | `mooc1.chaoxing.com/mooc-ans/mooc2/work/list` |
| 考试 + 状态 + 得分 | `mooc1-api.chaoxing.com/phone/moocAnalysis/examList` |
| 章节 + 任务点 | `mooc2-ans.chaoxing.com/mooc2-ans/mycourse/studentcourse` |
| 学习统计（任务点/排名/签到/测验） | `stat2-ans.chaoxing.com/stat2/study-data/*` |
| 课程资料 + 下载直链 | `mooc2-ans.chaoxing.com/mooc2-ans/coursedata/stu-datalist` |
| 收件箱 | `notice.chaoxing.com/mobile/notice/getNoticeList` |

接口细节、实测响应、坑，都在 [`API.md`](API.md)。

## 明确不做

- 签到 / 抢答 / 交作业 / 刷任务点
- 自动登录（cookie 由外部提供）
- 定时任务与推送

## 给 AI agent 用

仓库里带了一份 agent 说明：[`skills/xxt/SKILL.md`](skills/xxt/SKILL.md)，写清了命令、状态枚举，
以及「哪些结论不能过度承诺」（截止时间是推算的、章节 `null` 不等于未完成等）。

它只是这个仓库里的一份文件，不往 `~/.agents/skills/` 之类的地方做 symlink。需要用时直接把这份
SKILL.md 的内容喂给 agent，或者自己拷到 agent 的 skill 目录里。

## 项目结构

```
src/xxt/
├── client.py     # cookie 载入、限速、重试
├── courses.py    # 课程列表
├── works.py      # 作业 + 截止时间补齐
├── exams.py      # 考试
├── chapters.py   # 章节树 + 任务点
├── stats.py      # stat2 统计族
├── files.py      # 资料
├── inbox.py      # 收件箱
├── context.py    # workEnc / examEnc / stuenc / openc（带磁盘缓存）
├── links.py      # 所有直达链接的唯一构造处
├── cache.py  models.py  parse.py  render.py  cli.py
```

```
skills/xxt/SKILL.md    # agent 用的 skill 说明
tests/                 # 真实响应 fixture + 解析回归测试
API.md                 # 接口笔记
```
