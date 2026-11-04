# 学习通接口笔记

全部结论来自 2026-11-04 在真实账号上逐个验证（浙江师范大学，7 门课）。
标注「实测」的表示当天抓到了真实响应；其余为推断，代码里都留了容错。

学习通没有开放 API，这些都是网页 / H5 自己用的接口。**只读，不要用来提交作业。**

---

## 0. 登录态

所有请求都靠浏览器 cookie。关键 cookie：

| cookie | 说明 |
|---|---|
| `_uid` / `UID` | 用户 id |
| `_d` | 登录时间戳 |
| `fid` / `spaceFid` | 学校 id（浙师大 = 168610） |
| `uf` | 主登录票据，最关键 |
| `vc3` / `xxtenc` / `p_auth_token` / `cx_p_token` | 辅助票据 |
| `JSESSIONID` | **每个子系统一个**（stat2 / notice / groupweb 各不相同，同名不同值） |

因为同名 cookie 有多个，本项目用 **Netscape 格式**（带 domain / path）存 cookie，
httpx 的 `http.cookiejar` 能按域名正确分发。也兼容「`k=v; k=v`」这一行式写法。

---

## 1. 课程列表（实测，JSON）

```
GET https://mooc1-api.chaoxing.com/mycourse/backclazzdata?view=json&getTchClazzType=1&mcode=
Referer: https://i.chaoxing.com
```

```jsonc
{
  "result": 1,
  "msg": "获取成功",
  "channelList": [
    {
      "cpi": 498981297,
      "key": 157335728,
      "content": {                      // 有时候是字符串，需要再 json.loads 一次
        "id": 157335728,                // classId
        "cpi": 498981297,               // cpi（课程人员 id）
        "isretire": 1,                  // 0 进行中 / 1 已归档（含义不完全可靠）
        "isstart": true,
        "endDate": "2028-03-30 12:58",
        "course": { "data": [ { "id": 268139746, "name": "线性代数—30155mix", "teacherfactor": "蒋邦鑫" } ] }
      }
    }
  ]
}
```

- `result != 1` 就说明 cookie 失效。
- 老结构 / 教师视角是 `content.clazz[]` 而不是 `content.course.data[]`，两种都要兼容。
- `isretire=1` 的课**仍然可能有近期作业**（实测 C语言 的作业截止到 2026-11-05），不能当成已结课直接跳过。

---

## 2. 作业列表（实测，HTML）

```
GET https://mooc1-api.chaoxing.com/phone/moocAnalysis/workList?courseId=&classId=
```

一个 `dt[data][status]` 就是一条作业：

```html
<dt class="clearfix"
    data="/work/phone/task-work?taskrefId=57754459&courseId=256516988&classId=156508442&enc_task=0af3...e42452"
    status="3">
  <div class="fl workLeft"><h3> 实验2 </h3><p>2026-10-29</p></div>
  <span class="fr workRight score"> 80.0 </span>
</dt>
```

| 字段 | 位置 |
|---|---|
| 标题 | `h3` |
| 发布日期 | `p`（**不是截止时间**） |
| 状态码 | `dt[status]` |
| 状态文本 / 得分 | `span`（`已完成`、`待批阅`、`80.0`） |
| taskrefId / enc_task | `dt[data]` 的 query |

**状态码**：

| code | 含义 | 置信度 |
|---|---|---|
| 1 | 未交 | 文档推断，未实测 |
| 2 | 已过期 | 文档推断，未实测 |
| 3 | 待批阅 | 实测 |
| 4 | 已完成（可能带分数） | 实测 |

> ⚠️ **这个接口不给截止时间。** 要截止时间见第 3 节。

---

## 3. 桌面版作业列表（实测，HTML）——截止时间的来源

```
GET https://mooc1.chaoxing.com/visit/stucoursemiddle?courseid=&clazzid=&cpi=&ismooc2=1&v=2
    → 302 到 mooc2-ans.chaoxing.com/mooc2-ans/mycourse/stu?...&enc=<32hex>
    页面里藏着 <input id="workEnc" value="..."> <input id="examEnc" value="...">
                 <input id="enc" value="..."> <input id="openc" value="...">

GET https://mooc1.chaoxing.com/mooc-ans/mooc2/work/list?courseId=&classId=&cpi=&enc=<workEnc>&pageNum=1
```

```html
<li data="https://mooc1.chaoxing.com/mooc-ans/mooc2/work/task?courseId=..&workId=57754528&answerId=56133562&enc=..">
  <div class="tag work-icon icon-zy"></div>
  <p class="overHidden2 fl">作业5</p>
  <p class="status fl">已完成</p>
  <div class="time notOver">剩余20小时26分钟</div>
</li>
```

- `li.time` 只有**未过截止**的作业才有；过期后整个元素被删掉（不是改 class）。
- `workId` == 手机版的 `taskrefId`（实测对齐），所以两个接口能按 id 合并。
- 绝对截止时间只能用 `now + 剩余时长` 反推，误差约 1 分钟。

### 3.1 作业详情（实测，HTML）

```
GET https://mooc1.chaoxing.com/mooc-ans/mooc2/work/task?courseId=&classId=&cpi=&workId=&answerId=&enc=
    → 已完成时 302 到 .../mooc2/work/view?...

正文有「作答时间:10-29 12:34至11-05 12:34」以及得分、题目、我的答案、正确答案。
这条链路是**服务端渲染**的，可以直接抓。

> 手机版 `/work/phone/task-work` 是纯 JS 跳转，`httpx` 抓到空页，
> 只能丢给真实浏览器打开。

---

## 4. 考试列表（实测，HTML）

```
GET https://mooc1-api.chaoxing.com/phone/moocAnalysis/examList?courseId=&classId=
```

```html
<tr data="/exam/phone/task-exam?taskrefId=8808904&courseId=&classId=&from=examlist"
    title="期末考试-教育技术学" status="4">
  <td align="left" class="ltd texthidden">期末考试-教育技术学</td>
  <td align="center">---</td>          <!-- 得分，未批阅是 --- -->
  <td align="center" class="green">完成</td>
</tr>
```

状态码语义与作业相同（1 未交 / 2 过期 / 3 待批 / 4 完成）。

### 4.1 桌面版考试列表

```
GET https://mooc1.chaoxing.com/exam-ans/mooc2/exam/exam-list
    ?courseid=&clazzid=&cpi=&ut=s&stuenc=&enc=&openc=
```

坑：「参数传递不正确！」——原因是

1. 前缀是 **`exam-ans`**，不是 `mooc-ans`；
2. 参数名是**小写** `courseid` / `clazzid`；
3. 必须同时带 `stuenc`（`#enc`）、`enc`（`#examEnc`）、`openc`（`#openc`）。

这个页面只有「已完成 / 未完成」，**没有截止时间**，性价比不如手机版。

---

## 5. 章节任务点（实测，HTML）

```
GET https://mooc2-ans.chaoxing.com/mooc2-ans/mycourse/studentcourse?courseid=&clazzid=&cpi=&ut=s
```

```html
<div class="chapter_unit">
  <div class="chapter_item">                     <!-- 章：没有 id -->
    <div class="catalog_title chapter_Thats_bnt">
      <div class="catalog_name"><a class="clicktitle"><span title="绪论">绪论</span></a></div>
    </div>
  </div>
  <div class="catalog_level"><ul>
    <li>
      <div class="chapter_item" id="cur1047210167" title="人工智能时代人才培养模式变革">  <!-- 节点：有 id -->
        <div class="catalog_name"><a class="clicktitle"><span class="catalog_sbar">1.1</span> 标题</a></div>
        <div class="catalog_task">
          <div class="catalog_state icon_yiwanc catalog_tishi56"><span class="bntHoverTips">已完成<i></i></span></div>
        </div>
      </div>
    </li>
  </ul></div>
</div>
```

- 层级 = 节点被多少个 `.catalog_level` 包着。
- 完成任务点：`.catalog_state.icon_yiwanc` + `.bntHoverTips` 文本 `已完成`。
- 另一种形态是 `<div class="catalog_jindu catalog_tishi120"><span class="catalog_points_yi">0</span></div>`，
  这里的数字是**已完成任务点数**，但页面**不给总数**。
- ⚠️ 「没有任何任务点」的课程也长这样（`0`），单看这一页会把整章误判成未完成。
  正确做法是先用第 6 节的 `publishJobNum` 判断该课有没有任务点。
- 章节点直达链接需要页面里的 `var enc = "..."`：

```
https://mooc1.chaoxing.com/mycourse/studentstudy
    ?chapterId=<knowledgeId>&courseId=&clazzid=&cpi=&enc=<页面里的 enc>&mooc2=1&hidetype=0&fanyaVersion=0
```

（`mooc2-ans.chaoxing.com/.../studentstudy` 是 404，别用。）

---

## 6. 课程统计（实测，JSON）——最省事的一族

先取页面里的 `pEnc`：

```
GET https://stat2-ans.chaoxing.com/study-data/index?courseid=&clazzid=&cpi=&ut=s
    → <input type="hidden" id="pEnc" value="8fb506e2...">
```

然后（**必须带 Referer，否则 403**）：

```
GET  https://stat2-ans.chaoxing.com/stat2/study-data/job?clazzid=&courseid=&cpi=&ut=s&pEnc=
GET  .../work     .../test     .../score     .../weekPv
POST .../sign     body: clazzid&courseid&cpi&ut=s&pEnc&semesterName=&mixtureType=0
Referer: https://stat2-ans.chaoxing.com/study-data/index?...
```

实测响应：

```jsonc
// job
{"data":{"job":59,"publishJobNum":59,"jobPer":100,"jobFinishRate":100.0,"jobRank":1,"studentCount":35},"status":true}
// work
{"data":{"receivedNum":2,"finishCount":2,"finishPer":100.0,"workScore":"*"},"status":true}
// test（注意字段名是 jobCount/totalJob，不是 finishCount）
{"data":{"testNum":8,"receivedNum":8,"jobCount":8,"totalJob":8,"testAvgScore":"82.5"},"status":true}
// sign
{"attendanceCount":1,"absenceCount":1,"signPer":50.0,"allCount":2,"lateCount":0,"sickCount":0}
// score（老师没公开成绩时）
{"data":{"showScore":false},"status":true}
// weekPv：近 7 次学习次数
{"data":{"counts":[0,0,0,0,0,0,0],"dates":["11-04","11-03",...]}}
```

> `job` 的 `publishJobNum` 是判断「这门课有没有任务点」的唯一可靠依据。
> 注意它（59）和章节页的节点数（79）口径不同。

---

## 7. 课程资料（实测，HTML）

```
GET https://mooc2-ans.chaoxing.com/mooc2-ans/coursedata/stu-datalist?courseid=&clazzid=&cpi=&ut=s
```

每行是一个 `ul.dataBody_td`：

```html
<ul class="dataBody_td" dataname="教学设计的基本元素（讲义）.docx" type="docx"
    id="1229224064" objectid="ee5bc9c8..." isdown="1">
  <li class="dataBody_name_stu">  <a class="rename_title" title="...">...</a> </li>
  <li class="dataBody_size_stu"> 14KB </li>
  <li class="dataBody_creater_stu"> 薛松 </li>
  <li class="dataBody_time_stu"> 2025-11-12 22:22 </li>
</ul>
```

- `type="afolder"` 是文件夹，会内联嵌套子项（一次请求就能拿全）。
- 下载直链：`https://mooc1.chaoxing.com/coursedata/downloadData?dataId=<id>&classId=&cpi=&courseId=&ut=s`

---

## 8. 收件箱（实测，JSON）

```
GET https://notice.chaoxing.com/mobile/notice/getNoticeList?type=2&tag=
Referer: https://notice.chaoxing.com/pc/notice/myNotice
```

`type=2` 收到的，`type=1` 我发出的（实测 20 条 / 4 条）。

```jsonc
{
  "notices": { "lastPage": 0, "lastGetId": "5CE0C0D8...", "list": [ {
    "title": "作业结束提醒",
    "content": "课程名称：C语言程序设计2025\r作业名称：实验2\r你的作业还有24个小时就要结束，请尽快作答",
    "completeTime": "2026-11-04 12:32:31",
    "isread": 1,
    "createrName": "学习通知",
    "attachment": "[{\"attachmentType\":25,\"att_web\":{\"title\":\"实验2\",\"url\":\"https://mooc1-api.chaoxing.com/examApi/intoexamorwork?taskrefId=57754459&courseId=..&workOrExam=work&enc=..\"}}]",
    "sourceUrl": "https://notice.chaoxing.com/app/source/jump?uuid=..&url=.."
  } ] },
  "folders": [...], "mySendNoticeCount": 0, "recycleDataCount": 0
}
```

- `attachment` 是**字符串里的 JSON**，`att_web.url` 就是作业/审批的直达链接。
- 作业截止提醒里还带「开始时间 / 结束时间」（绝对时间）——是补截止时间的另一个来源。
- 翻页用 `lastGetId` / `lastPage`（未实测）。

---

## 9. 风控与工程注意事项

1. **UA**：用移动版 Chrome UA；某些页面按 UA 返回不同结构。
2. **限速**：全局最小间隔 0.35s、并发 ≤3。全量抓 7 门课约 10~15 秒。
3. **Referer**：`stat2` 与 `notice` 校验 Referer，缺了直接 403（表现为「页面能打开、API 403」）。
4. **代理**：`HTTPS_PROXY` 指向 `socks://` 时 httpx 会直接报错，客户端默认 `trust_env=False`。
5. **同名 cookie**：`JSESSIONID`/`route`/`k8s` 每个子系统一份，必须按 domain+path 存。
6. **已归档课程** `studentcourse` 返回「暂无章节内容」，是正常现象。
7. 状态文本有繁简混排：`待批閱`/`待批阅`、`已互評`/`已互评`。
8. 官方 App 的聚合接口 `gas/taskmsg` 对第三方 UA 一律 403，已放弃。

---

## 10. 参考项目

- [siye4366/xxt-Tool](https://github.com/siye4366/xxt-Tool) — 手机版 workList / examList 的解析逻辑来源
- [Zhanghuaimin-233/chaoxing-homework-checker](https://github.com/Zhanghuaimin-233/chaoxing-homework-checker) — 桌面版 work/list + workEnc 的 API.md
- [Samueli924/chaoxing](https://github.com/Samueli924/chaoxing) — 章节 / 任务点解析
