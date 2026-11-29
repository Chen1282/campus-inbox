# 云存储配置与验证

版本 1.3.0 的[在线评审版](https://campus-inbox-sdiu.onrender.com)使用 Render Web Service 和 Neon PostgreSQL，两个服务均部署在 Ohio。本机默认使用 SQLite。

## 两种模式

| 配置 | 使用方式 | 数据保存位置 |
| --- | --- | --- |
| 没有 DATABASE_URL，也没有 database.env | `python server.py` | 数据目录中的账号库和每用户 SQLite 资料库。 |
| 设置 DATABASE_URL，或数据目录中存在有效 database.env | PostgreSQL 模式 | 独立数据库中的账号、会话、AI 使用次数及每用户空间。 |

环境变量优先于文件。`DATABASE_URL` 已设置但为空、文件格式错误或数据库无法连接时，程序报错；修正配置后再启动。这样可以避免云端故障时误将新资料写入临时本地库。

API 配置与数据库配置分开：OpenAI 使用 `OPENAI_API_KEY` / `OPENAI_MODEL` 或 `server.env`；数据库使用 `DATABASE_URL` 或 `database.env`。真实连接串和密钥只放在后端私密配置中。

## 本机验证一个 Neon 实例

1. 在 Neon 中创建一个专用于拾页的 Free 项目，选择平台提供的 PostgreSQL 版本与区域。使用单独项目，方便管理拾页的数据和用量。
2. 在 Connect 中取得 PostgreSQL 连接串，可使用 pooled 连接。它包含数据库密码，应像密钥一样保存。
3. 在项目目录安装云模式依赖：

```bash
python -m pip install -r requirements-cloud.txt
```

4. Windows 双击 `configure-cloud.cmd`，在隐藏输入中粘贴连接串。默认保存到已忽略的 `data/cloud-test/database.env`，原本机数据目录保持原样。其他系统可运行 `python scripts/configure_database.py`。
5. 检查连接与初始化结构：

```bash
python scripts/check_database.py
python server.py --data-dir data/cloud-test --port 8767
```

打开 `http://127.0.0.1:8767`，注册测试账号，保存一条通知和待办；停止服务后用相同命令重启，再登录检查。检查脚本只初始化基础结构并核对连接，不读取已有个人资料，不调用 OpenAI。

使用 Neon 连接池时，检查脚本查询的 `pg_stat_ssl` 反映数据库后端所见的连接。可通过 Psycopg 的 `conn.pgconn.ssl_in_use` 核对客户端到 Neon 入口的 TLS。

云数据库测试目录起初没有 AI 配置。本机可在这个目录另行配置 `server.env`，或使用后端环境变量。在线版的 AI 由维护者在 Render 后端配置。

## 存储与隔离

`campus_accounts` schema 保存账号、哈希会话与每天的 AI 请求次数。每位用户的资料和待办位于 `campus_u_<用户ID>` schema。用户 ID 来自后端验证的会话，客户端不能选择另一个空间。

PostgreSQL 复用既有的资料校验、待办状态、截止确认、备份和日历逻辑。通知与待办通过版本号检查并发修改；事务内使用用户空间锁，保持原文、建议和任务版本的一致性。所有连接在事务结束后关闭，schema 选择使用 `SET LOCAL`，适用于事务连接池。

检索使用自动维护的正文合并列和 `pg_trgm` GIN 索引，包含标题、正文、标签、笔记和整理结果。查询词采用参数绑定，多个词同时匹配；百分号、下划线和反斜线按字面字符处理。数据库账号需要在专用数据库中创建 schema、表、索引及 pg_trgm 扩展的权限。

## 从本机资料迁移

在本机账号中导出完整 JSON 备份，登录云端账号后从备份追加恢复。它迁移通知、标签、收藏、笔记、待办与回收站，账号密码和会话由云端新账号管理。追加恢复会重新生成资料及待办 ID；重复导入会产生副本。

本机与云端的两份数据库分别保存。登录同一云端服务的多个设备共享该服务的数据；两套独立服务之间不会自动同步。

## Render 部署时使用的配置

在线版使用 Python Web Service，从 GitHub 的 `master` 分支部署。相关后端配置如下。

| 变量 | 用途 |
| --- | --- |
| DATABASE_URL | 独立 PostgreSQL 数据库连接。 |
| OPENAI_API_KEY | 项目维护者提供的 OpenAI Key。 |
| OPENAI_MODEL | 在线验收使用 `gpt-6.1-sol`。 |
| APP_ORIGIN | 由启动命令从 Render 提供的 `RENDER_EXTERNAL_URL` 读取，用于请求来源检查与 Secure Cookie。 |
| AI_DAILY_LIMIT | 每账号每日请求尝试次数，默认 30。 |

构建命令为 `python -m pip install -r requirements-cloud.txt`，启动命令如下。

```bash
APP_ORIGIN="$RENDER_EXTERNAL_URL" python server.py --host 0.0.0.0 --port "$PORT"
```

Render 免费实例闲置后会休眠，首次访问可能需要等待。资料保存在独立的 Neon 数据库。参赛者在线验证了共享存储和 AI 流程，详见 [验证记录](VALIDATION.md)。

## 自动检查

常规检查运行 `python -m unittest discover -s tests -v`。要执行真实 PostgreSQL 回归，安装云依赖，将 `CAMPUS_TEST_DATABASE_URL` 设置为明确选定的测试数据库，再运行同一命令。未设置时，数据库集成检查显示为跳过。

测试仅创建随机命名的 `citest_*` schema，结束后清理这些测试 schema；它不会自动使用应用的 DATABASE_URL。请使用专用测试数据库。既有 SQLite 业务回归会在两种后端上复用，另外检查账号隔离、并发额度、空本地目录重启及跨存储备份。

参考：[Neon Free 额度](https://neon.com/pricing)、[Neon 连接池](https://neon.com/docs/connect/connection-pooling)、[Render 免费服务限制](https://render.com/docs/free)。
