# Poem RAG · 古诗词检索与问答

用半句诗查出处，或直接提问「《静夜思》里，哪两句把望月和思乡联系在一起？」系统从诗句、整首作品和注释中检索证据，流式返回回答和原文引用。重新打开会话时，仍可查看当时引用的文本。

[快速启动](#快速启动) · [架构与代码导览](docs/PROJECT_GUIDE.md) · [评测报告](#评测结果) · [接口契约](docs/FRONTEND_BACKEND_CONTRACT.md)

![Poem RAG 首页，展示诗词检索入口和近期收录的作品](docs/poem-rag-home.png)

## 系统如何工作

```mermaid
flowchart TD
    Web["Vue 3 · TypeScript"] -->|"提问"| API["FastAPI · 会话与权限"]
    API --> Graph["LangGraph · 查询扩展与问答"]
    Graph --> Search["词法检索 + 向量召回 + RRF"]
    Search -->|"原句匹配、可见性回查"| DB[("MySQL")]
    Search -->|"查询向量"| Embed["Qwen Embedding"]
    Search -->|"近邻检索"| Vec[("Qdrant")]
    Graph -->|"证据判断与生成"| LLM["DeepSeek Chat"]
    API -->|"SSE · 文本增量与引用"| Web
    API -->|"保存消息与引用快照"| DB
    Worker["索引任务 · CLI 或 Celery Worker"] -->|"切块向量"| Embed
    Worker -->|"写入向量"| Vec
    Worker -->|"发布生效索引"| DB
```

- **找到原文**　标题、作者和原句可走目录搜索。问答使用查询扩展和混合检索，按两路候选的排名融合结果（RRF），并为诗句补充整首上下文。向量服务或 Embedding 调用出现可降级的故障时，保留词法检索。[检索实现](apps/api/app/services/hybrid_retrieval.py)
- **判断能否作答**　无证据或判定证据不足时返回拒答。生成时解析引用编号，结束前检查空回答和缺失引用。可答性模型调用失败时，流程会继续尝试生成，引用校验负责检查引用能否定位。[问答图](apps/api/app/ai/graphs/rag.py) · [会话服务](apps/api/app/services/chat.py)
- **更新索引**　先写入 Qdrant，再在 MySQL 事务内标记切块并切换生效指针。迟到的旧版本任务无法覆盖新版。可选的 Celery + Redis 队列支持幂等提交、租约、心跳、重试与补偿扫描。[原子发布](docs/features/20260927-active-index-publication.md) · [任务管理](docs/features/20260927-index-run-task-control.md) · [向量对账](docs/features/20260927-index-vector-reconciliation.md)

## 评测结果

历史评测使用固定来源的 1,000 首分层语料。扩库验收时，含原有作品的数据库共 1,008 首已发布作品、12,415 个切块和同等数量的向量。[语料与索引验收](docs/features/20260923-chinese-gushiwen-1000-corpus.md)

| 实验 | 结果 | 如何解读 |
| --- | --- | --- |
| [v2 检索性能对照](docs/features/20260924-online-rag-performance.md) | P95 **2.77 s → 1.24 s**，下降约 55% | 复用客户端、批量向量化和合并回查。两次检索均通过 45/46，仅计检索阶段 |
| [v4 重排对照](docs/features/20260926-retrieval-2-rerank-v4.md) | 基线 45/46，Top-30 候选重排 38/46 | 重排使部分正确证据跌出前五，在线保留 RRF |
| [v5 检索评测](data/eval/reports/retrieval_holdout_1000_v5_expanded_hybrid_20260927.json) | 通过 **45/46**，Recall@5 为 1.0 | 有答案题的目标证据均进入前五，另有一道无答案题误召回 |
| [v5 生成评测](data/eval/reports/generation_holdout_1000_v5_20260927.json) | 通过 **24/26**，应拒答题 **10/10** 正确 | 两条失败均未命中预设的完整联句。详见 [逐题分析](docs/features/20260927-independent-1000-holdout-v5.md) |

各批题集用于不同实验，观察过的样本保留作回归。另有一条离线标签审核流程，候选绑定作品版本、正文哈希与证据行。8 首试点中，人工原样接受 11/16 条候选。该指标衡量审核结果，标签尚未参与在线排序。[标签试点与盲标对照](docs/features/20261211-domain-label-review-pilot.md)

## 快速启动

以下命令在 Windows PowerShell 中从仓库根目录执行。开发环境使用 Python 3.12、Node.js 22、pnpm 11.9.0 和 MySQL 8。先在 MySQL 创建空数据库 `poem_rag`，字符集使用 `utf8mb4`。

### 1. 安装依赖并设置环境

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps\api\requirements-dev.txt
pnpm --dir apps/web install --frozen-lockfile
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

在本机 `.env` 中填写 `MYSQL_USER`、`MYSQL_PASSWORD`，按需调整主机、端口和库名，并将 `JWT_SECRET` 设为独立随机值。配置项见 [环境模板](.env.example)。浏览和目录搜索只需数据库。

### 2. 初始化示例库并启动前后端

在新建的开发库执行迁移和种子脚本，载入 6 首作品和基础词表。

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m app.db.seed
Pop-Location
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir apps/api
```

另开终端，在仓库根目录执行 `pnpm --dir apps/web dev`。打开 [本地首页](http://127.0.0.1:5173)，搜索「明月」，可查看《静夜思》等作品。后端提供 [交互式 API 文档](http://127.0.0.1:8000/docs)。

### 3. 启用混合检索与问答

启动 Qdrant，在 `.env` 中配置 `QDRANT_URL`、`DASHSCOPE_API_KEY`、`DEEPSEEK_API_KEY` 和账号可用的 `DEEPSEEK_CHAT_MODEL`。Qdrant 启用鉴权时还需 `QDRANT_API_KEY`。在上述新建的示例库中执行一次切块和索引，索引与问答会调用外部模型服务。

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\rebuild_chunks.py
.\.venv\Scripts\python.exe apps\api\scripts\index_chunks.py --all-pending
```

重启后端，注册并登录后打开「问诗」。试着问「举头望明月的下一句是什么？」在回答下方查看引用卡片，点击标题回到作品页。Redis 向量缓存和异步任务队列默认关闭，以上命令可直接构建索引。

## 测试与复现

```powershell
.\scripts\verify.ps1
.\.venv\Scripts\python.exe apps\api\scripts\import_corpus.py --input data\import\example_corpus_v1.json --dry-run
```

第一条执行后端 Ruff、pytest 以及前端类型检查、Vitest 和生产构建。第二条离线检查语料样例格式。真实 Qdrant 集成测试按环境开关启用。[CI 工作流](.github/workflows/ci.yml)

仓库提供种子作品、导入样例、评测题集与实验报告。千首实验的第三方原始库和转换产物由本地单独准备，复现实验时需匹配语料、模型及检索参数。[来源与使用范围](docs/features/20260923-chinese-gushiwen-1000-corpus.md) · [评估命令](docs/PROJECT_GUIDE.md#10-本地验证入口)

## 从哪里读代码

| 想了解的部分 | 入口 |
| --- | --- |
| 从页面提问到显示引用 | [问答页](apps/web/src/views/ChatView.vue) → [SSE 客户端](apps/web/src/api/chat.ts) → [会话路由](apps/api/app/api/v1/conversations.py) |
| 从原文到可检索证据 | [导入](apps/api/app/services/corpus_import.py) → [切块](apps/api/app/services/chunking.py) → [索引](apps/api/app/services/indexing.py) |
| 从评测到方案取舍 | [评估实现](apps/api/app/evaluation/) · [题集与报告](data/eval/) · [重排决策记录](docs/adr/ADR-001-offline-rerank-before-online-switch.md) |
| 模块结构与开发记录 | [项目导览](docs/PROJECT_GUIDE.md) · [专题文档](docs/features/README.md) · [开发日志](docs/DEVELOPMENT_LOG.md) |
