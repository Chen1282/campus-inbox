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

浏览器打开 **http://127.0.0.1:8765**。Windows 也可双击 `start.cmd`。保持终端运行；按 `Ctrl+C` 停止。首次打开先创建账号并登录，进入独立的空资料库。点击“载入演示资料”可以体验；8 条通知均为原创合成案例，日期相对载入当天生成，明确标为演示。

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

## 后端统一配置 OpenAI（仅开发者操作）

普通使用者注册、登录后即可使用 AI，不填写 Key，也不选择模型。项目维护者统一提供 OpenAI 服务；真实密钥只保存在服务端，不写入 Python 源码或前端。

开发者在 Windows 双击 `configure-ai.cmd`，在终端的隐藏输入中填写 Key，模型默认 `gpt-4.1-mini`。配置写入已被 Git 忽略的 `data/server.env`，然后重启服务生效。也可复制 `server.env.example` 到 `data/server.env`，在本机填写；该文件是服务端私密配置，按普通 `.env` 文件妥善保管。

环境变量 `OPENAI_API_KEY`、`OPENAI_MODEL` 优先于该文件。默认数据目录之外的实例，应把配置放在其 `--data-dir` 指定目录。不要把真实密钥填进示例、聊天、视频或仓库。

仅调用 `https://api.openai.com/v1/chat/completions`，请求使用 JSON 输出、`store: false`，无自动重试。普通用户只能查看服务是否启用及本人当天使用次数；浏览器不存在修改密钥、模型或发起连接测试的接口。默认每个账号每天最多 30 次 AI 请求尝试，按北京时间计数，维护者可通过 `AI_DAILY_LIMIT` 调整。该限制也计入失败的尝试，不是计费账单。

服务商的可用性、计费和数据处理遵循 OpenAI 条款；`store: false` 不等于对所有留存行为的保证。未配置 Key 时，基础管理、规则提取、检索、待办和备份仍可使用。本轮已用真实 `gpt-6.1-sol` 验证文字、海报和问答，见 [验收记录](docs/REVIEW-2026-11-15.md)。公开源码不包含真实 Key，其他运行者需自行在后端配置。

## AI 的结果如何进入行动

AI 输出摘要、分类、标签、实体、行动建议与警告。程序保留原文证据，检查证据是否存在，核对完整日期与时刻，拒绝把明确的活动开始时间充作报名截止。没有完整年份、具体时刻或只有相对日期的通知，需要人工确认，不能悄悄补全时间。

摘要与任务建议是草稿。只有在阅读页核对并勾选确认，才创建正式待办。修改原文会清除旧 AI 分析，已确认的待办保留。重新整理后，程序尝试按同一通知下的标题或明确行动类型关联原待办，展示旧截止、新截止与原文依据；勾选确认后更新原待办，保留名称、完成状态与提醒提前量，不新增副本。匹配有歧义或原文缺少完整时间时，继续手动核对修改。已导入系统日历的事项需重新导出并在日历中核对，不会自动同步。

资料问答采用本地字符/关键词检索，不是向量语义检索；只把相关资料片段发送给模型，笔记和回收站不参与。系统检查引用 ID 和编号是否有效；引用有效不能证明回答完全正确，重要截止时间仍需核对原文。

## 数据、提醒与多设备

- 账号与会话保存在 `data/accounts.sqlite3`；每个用户的资料库位于 `data/users/<用户ID>/campus.sqlite3`。整个 `data/` 目录被 Git 忽略。密码使用带随机盐的 scrypt，数据库只保存会话令牌的哈希。退出登录会撤销该会话。
- “导出完整备份”包含资料、标签、笔记、任务与回收站，**不包含 API Key、账号密码或会话令牌**。恢复为追加导入，不覆盖原数据；重复恢复会产生副本。
- 所有任务时间按北京时间（UTC+08:00）存储和输入，日历导出转为 UTC。
- 浏览器通知需要安全上下文和用户许可；只在网页运行时检查。关闭网页后的提醒，应把 `.ics` 导入系统日历，由日历应用执行。
- PWA 只缓存应用外壳，不缓存私人 API 响应。离线时不提供数据库编辑或离线同步。

其他设备访问：

```bash
python server.py --host 0.0.0.0
```

同一可信局域网的其他设备可打开运行服务电脑的 IP 和端口，注册或登录自己的账号，资料按账号隔离。无需在用户设备安装 Python。同一个账号在多个设备共享资料；服务电脑需要保持运行。防火墙许可由使用者自行判断。

比赛要求代码、演示视频、开发文档和可复现的运行流程，没有要求购买云服务器、域名或公开部署。当前本地启动用于开发与比赛演示。本项目尚未公开上线；若后续对公网提供服务，需要 HTTPS、反向代理和部署环境。后端可通过 `APP_ORIGIN=https://你的域名` 校验来源，并在 HTTPS 模式设置 Secure Cookie。当前没有邮箱验证、找回密码和面向互联网的反滥用能力，不把开发演示版本表述为已完成公网运营。

旧版原型的 `data/campus.sqlite3` 保留，不会自动分配给新注册用户，避免把旧资料错误公开。原型阶段的演示资料可在自己的账号中重新载入。

## 工程结构

```text
server.py                 HTTP 路由、访问控制、应用入口
app/core.py               SQLite、FTS5、状态、任务、规则提取、备份、日历
app/ai.py                 后端统一 OpenAI 配置、请求、结果核对与问答
app/auth.py               注册、密码哈希、会话撤销与每账号 AI 使用次数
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
node --check web/app.js   # 以下前端检查可选，需要 Node；运行应用不需要
node --check web/sw.js
node tests/test_frontend.cjs
```

自动检查覆盖持久化、中文检索、版本冲突、相同待办防重复、截止时间确认更新、删除恢复、原子备份恢复、日历格式、相对日期、活动/报名时间区分、AI 引用与异常响应、账号隔离、后端配置和 HTTP/抓取边界。当前 48 项 Python 回归与 8 个前端建议匹配案例通过；详见 [验证记录](docs/VALIDATION.md)。

真实 AI 验收可使用 [合成通知](examples/演示通知.txt) 与 [合成海报](web/sample-poster.jpg)。配置后端环境变量或 `data/server.env` 后，执行 `python scripts/live_ai_check.py --run`，会对合成资料进行文字、海报和问答共 3 次真实计费请求，并把结果写入 `artifacts/live-ai-check.json`。不带 `--run` 不发送请求。

完成 Git 提交后运行 `python scripts/package.py`，在 `submission/generated/` 生成源码 ZIP、保留真实提交历史的 Git bundle 及 SHA256。打包只读取已提交源码，排除运行数据和密钥。

## AI 工具使用声明

开发使用 **OpenAI Codex**，参与需求整理、实现、测试、修复与文档起草。参赛者已选择题目、主场景、个人参赛方式和 OpenAI 接入方向。AI 自动生成的提交使用 `Codex AI` 作者身份，未伪装成人工提交。

活动要求核心设计决策与实质性修改由参赛者完成。参赛者应在理解实现的基础上完成真实审阅和实质修改，用本人身份保留 Git 提交，并在最终提交时补充具体的人机协作记录。当前 AI 辅助实现不等于已经满足全部人工参与要求。详见 [协作记录](docs/AI-COLLABORATION.md)。

## 第三方来源与许可证

项目源码按 [MIT License](LICENSE) 开源。前端图标、页面插画与演示通知均在本项目中编写，无外部图片、字体、图标包、第三方 JavaScript 或 Python 运行依赖。Python 与其内置 SQLite 由运行环境提供；未把解释器复制进发布包。

OpenAI API 是外部在线服务，非随项目分发的开源模型。服务规范见 [OpenAI API 文档](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)；默认模型能力参考 [GPT-4.1 mini 官方说明](https://developers.openai.com/api/docs/models/gpt-4.1-mini)。检索使用 [SQLite FTS5 trigram](https://www.sqlite.org/fts5.html)。浏览器提醒约束参考 [MDN Notifications API](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API/Using_the_Notifications_API)。这些链接为实现参考，不构成对官方代码的复制。

用户导入的校园通知、海报和网页内容仍归各自权利人所有；演示视频和公开仓库应使用自有、获得授权或明确可公开的资料。

## 当前边界

不直接接入微信群消息或绕过登录、反爬限制；动态或受限网页可改用粘贴正文。不支持 PDF/Word 文件直接解析，文字文件需 UTF-8。此版本支持独立用户账号，不提供离线数据同步或云推送。多设备通过同一服务协作，部署到公网须另行建设生产环境。
