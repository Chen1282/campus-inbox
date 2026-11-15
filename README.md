# 拾页 Campus

**把散落在群消息、网页和海报里的校园通知，变成有来源、可核对、能跟进的行动。**

校园“信息碎片”聚合与稍后读工具，面向比赛、讲座与校园活动的报名和截止管理。原创开发的个人参赛项目。

![拾页收件箱](docs/screenshots/01-inbox-desktop.jpg)

## 先运行

需要 **Python 3.11 或更新版本**、支持 SQLite FTS5 trigram 的 Python 发行版，以及近期版本的 Edge / Chrome / Firefox。使用 Python 标准库运行，**不需要 npm、pip、数据库服务或前端编译**。

```bash
python scripts/doctor.py
python server.py
```

浏览器打开 **http://127.0.0.1:8765**。Windows 也可双击 `start.cmd`。保持终端运行；按 `Ctrl+C` 停止。第一次打开是空库，点击“载入演示资料”可以体验；8 条通知均为原创合成案例，日期相对载入当天生成，明确标为演示。

若 `python` 命令不存在，安装 [Python 官方发行版](https://www.python.org/downloads/)，Windows 安装时勾选 Add Python to PATH。若端口已占用，可执行 `python server.py --port 8766`，然后打开对应端口。不要直接双击 `web/index.html`，它需要后端服务。

## 功能与使用

| 场景 | 操作与结果 |
| --- | --- |
| 收集群通知 | “收集信息 → 粘贴文本”，填写来源，保存到 SQLite |
| 保存网页 | 输入公开网页链接，“读取正文”，去除脚本和导航后核对保存 |
| 识别活动海报 | 选择 PNG/JPEG/WebP 图片，“AI 整理”，核对转录、时间与摘要 |
| 导入文件与订阅 | 支持 UTF-8 TXT、Markdown、HTML；RSS/Atom 选择性收集 |
| 快捷剪藏 | 设置中将“收进拾页”拖到书签栏，选中文字后点击书签 |
| 整理资料 | 分类、标签、收藏；待处理 / 已处理 / 归档；批量更新状态 |
| 纯净阅读 | 原文保留换行、显示来源，支持个人笔记 |
| 全文检索 | 检索标题、正文、标签、笔记与整理结果；多个词以空格分隔，要求同时命中 |
| 安排行动 | AI 建议先核对，再勾选确认创建待办；也可手动添加和编辑时间 |
| 截止提醒 | 网页运行时通知；导出 `.ics` 到系统日历获得独立提醒 |
| 资料问答 | 根据问题检索最多 8 条资料，GPT 回答附可打开的来源；检索不足时说明范围 |
| 查重与找回 | 相同链接 / 正文、相似内容提示；回收站恢复；JSON 备份追加恢复 |
| 多设备 | 可信局域网内访问同一服务，30 秒空闲刷新，编辑时使用版本号避免静默覆盖 |
| 数据概览 | 分类分布、最近 7 天收集、处理状态、AI 整理覆盖和本次调用量 |

快捷键：`/` 聚焦搜索，`N` 收集信息，`Esc` 关闭窗口；输入文字时不会触发全局快捷键。手机宽度提供折叠菜单，阅读与收集窗口可滚动。

## 配置 OpenAI

1. 在运行服务的电脑上打开“设置与工具”。
2. 输入自己的 OpenAI API Key，模型默认 `gpt-4.1-mini`，也可填账号有权限的 GPT 模型名。
3. 点击“测试连接”。这是一次真实请求，会产生 API 用量。
4. 回到收集窗口或阅读页使用“AI 整理”；海报识别需要模型支持图片输入。

Key 不用发给其他人。默认只保留于后端会话；Windows 可勾选使用当前 Windows 账户的 DPAPI 加密保存。Linux/macOS 可使用环境变量。环境变量需要在运行 Python 的同一终端中设置，服务不会自动读取 `.env` 文件：

```powershell
# Windows PowerShell：请自行在本机输入真实密钥，不要录进视频或提交仓库。
$env:OPENAI_API_KEY = "你的密钥"
$env:OPENAI_MODEL = "gpt-4.1-mini"
python server.py
```

```bash
# Linux / macOS
export OPENAI_API_KEY="你的密钥"
export OPENAI_MODEL="gpt-4.1-mini"
python3 server.py
```

仅调用 `https://api.openai.com/v1/chat/completions`。请求使用 JSON 输出、`store: false`，无自动重试。服务端限制同一时间一个 AI 请求；额度不足、模型无权限、拒绝、超时或异常 JSON 均明确报错。API 的可用性、计费和数据处理仍遵循 OpenAI 服务条款；`store: false` 不等于对服务商所有留存行为的保证。

**未配置 Key 时，基础管理、检索、规则提取、待办和备份仍可用。规则提取明确标为本地规则，不计入 AI 整理统计。** 当前代码包含真实接口；离线契约测试使用模拟响应，不能代替真实模型验收。

## AI 的结果如何进入行动

AI 输出摘要、分类、标签、实体、行动建议与警告。程序保留原文证据，检查证据是否存在，核对完整日期与时刻，拒绝把明确的活动开始时间充作报名截止。没有完整年份、具体时刻或只有相对日期的通知，需要人工确认，不能悄悄补全时间。

摘要与任务建议是草稿。只有在阅读页核对并勾选确认，才创建正式待办。修改原文会清除旧 AI 分析，已确认的待办保留，需自行检查是否需要随通知变更更新。

资料问答采用本地字符/关键词检索，不是向量语义检索；只把相关资料片段发送给模型，笔记和回收站不参与。系统检查引用 ID 和编号是否有效；引用有效不能证明回答完全正确，重要截止时间仍需核对原文。

## 数据、提醒与多设备

- 数据保存在 `data/campus.sqlite3`；访问口令和 AI 配置也在 `data/`，整个目录被 Git 忽略。
- “导出完整备份”包含资料、标签、笔记、任务与回收站，**不包含 API Key、访问口令或设备加密配置**。恢复为追加导入，不覆盖原数据；重复恢复会产生副本。
- 所有任务时间按北京时间（UTC+08:00）存储和输入，日历导出转为 UTC。
- 浏览器通知需要安全上下文和用户许可；只在网页运行时检查。关闭网页后的提醒，应把 `.ics` 导入系统日历，由日历应用执行。
- PWA 只缓存应用外壳，不缓存私人 API 响应。离线时不提供数据库编辑或离线同步。

其他设备访问：

```bash
python server.py --host 0.0.0.0
```

在电脑端“设置与工具 → 查看设备连接”查看地址和口令；同一可信网络的手机浏览器打开该地址并输入口令。电脑必须保持开机并运行服务。防火墙提示请自行判断是否允许可信网络访问。局域网 HTTP 是明文传输，不能用于公共网络或直接暴露公网；需要互联网部署时须另行配置 HTTPS 和适当的访问控制。API Key 的网页配置仅允许在服务电脑本机操作。

## 工程结构

```text
server.py                 HTTP 路由、访问控制、应用入口
app/core.py               SQLite、FTS5、状态、任务、规则提取、备份、日历
app/ai.py                 OpenAI 请求、结果核对、问答、DPAPI 密钥存储
app/network.py            公网网页 / RSS 捕获、DNS 地址固定、重定向检查
app/demo.py               原创合成演示数据
web/                      原生 JavaScript、CSS、PWA 应用外壳
tests/test_app.py         离线回归与 HTTP 集成测试
scripts/doctor.py         环境检查
scripts/package.py        从已提交的 Git 状态打包源码与历史
docs/                     产品、开发、验证与 AI 协作说明
submission/               个人参赛提交说明与生成的交付包
```

## 验证与打包

```bash
python -m unittest discover -s tests -v
node --check web/app.js   # 可选；仅此语法检查需要 Node，运行应用不需要
node --check web/sw.js
```

自动检查覆盖持久化、中文检索、版本冲突、相同待办防重复、删除恢复、原子备份恢复、日历格式、相对日期、活动/报名时间区分、AI 引用与异常响应、Windows 加密和 HTTP/抓取边界。详见 [验证记录](docs/VALIDATION.md)。

真实 AI 验收可使用 [合成通知](examples/演示通知.txt) 与 [合成海报](web/sample-poster.jpg)。配置环境变量或 Windows 加密保存 Key 后，执行 `python scripts/live_ai_check.py --run`，会对合成资料进行文字、海报和问答共 3 次真实计费请求，并把结果写入 `artifacts/live-ai-check.json`。不带 `--run` 不发送请求。仅本次网页会话保存的 Key 不与独立脚本进程共享。

完成 Git 提交后运行 `python scripts/package.py`，在 `submission/generated/` 生成源码 ZIP、保留真实提交历史的 Git bundle 及 SHA256。打包只读取已提交源码，排除运行数据和密钥。

## AI 工具使用声明

开发使用 **OpenAI Codex**，参与需求整理、实现、测试、修复与文档起草。参赛者已选择题目、主场景、个人参赛方式和 OpenAI 接入方向。AI 自动生成的提交使用 `Codex AI` 作者身份，未伪装成人工提交。

活动要求核心设计决策与实质性修改由参赛者完成。参赛者应在理解实现的基础上完成真实审阅和实质修改，用本人身份保留 Git 提交，并在最终提交时补充具体的人机协作记录。当前 AI 辅助实现不等于已经满足全部人工参与要求。详见 [协作记录](docs/AI-COLLABORATION.md)。

## 第三方来源与许可证

项目源码按 [MIT License](LICENSE) 开源。前端图标、页面插画与演示通知均在本项目中编写，无外部图片、字体、图标包、第三方 JavaScript 或 Python 运行依赖。Python 与其内置 SQLite 由运行环境提供；未把解释器复制进发布包。

OpenAI API 是外部在线服务，非随项目分发的开源模型。服务规范见 [OpenAI API 文档](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)；默认模型能力参考 [GPT-4.1 mini 官方说明](https://developers.openai.com/api/docs/models/gpt-4.1-mini)。检索使用 [SQLite FTS5 trigram](https://www.sqlite.org/fts5.html)。浏览器提醒约束参考 [MDN Notifications API](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API/Using_the_Notifications_API)。这些链接为实现参考，不构成对官方代码的复制。

用户导入的校园通知、海报和网页内容仍归各自权利人所有；演示视频和公开仓库应使用自有、获得授权或明确可公开的资料。

## 当前边界

不直接接入微信群消息或绕过登录、反爬限制；动态或受限网页可改用粘贴正文。不支持 PDF/Word 文件直接解析，文字文件需 UTF-8。此版本面向个人工作空间，不提供多账户隔离、离线数据同步或云推送。多设备通过同一服务协作，部署到公网须另行建设生产环境。
