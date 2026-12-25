# 诗词 RAG 全栈项目开发日志

> 项目代号：Poem RAG  
> 文档状态：持续开发日志 v1.0  
> 创建日期：2026-09-19  
> 最后更新：2026-10-16
> 技术方向：Vue 3 全栈 + Python/FastAPI + LangChain/LangGraph + RAG  
> 默认领域：中国诗词知识库与智能问答

## 1. 文档目的

这份文档既是项目设计说明，也是持续追加的开发日志。每次开发或讨论后，至少记录以下内容：

1. 本次目标。
2. 做出的决策和原因。
3. 完成的功能或文档。
4. 执行过的测试与结果。
5. 未解决问题和下一步。

技术栈不是一次性固定的。若某项技术不能降低复杂度、不能改善可验证性，或明显不适合当前学习阶段，应在“架构决策记录”中说明后替换。

---

## 2. 项目定义

### 2.1 项目目标

建设一个可运行、可测试、可迭代的诗词 RAG 应用，让用户可以：

1. 浏览、筛选和检索诗词原文及作者信息。
2. 使用自然语言寻找诗句、人物、意象、朝代或主题相关内容。
3. 针对语料提问，并获得带原文引用、来源和置信信息的回答。
4. 在没有可靠依据时明确表示“不确定”或“语料中没有足够信息”，而不是编造。
5. 由管理员导入、修订、删除和重建诗词语料。

这个项目同时承担两个目标：

1. 完成一个工程结构完整的全栈 AI 项目。
2. 系统学习 Python 全栈、异步 API、数据库、缓存、任务队列、RAG、Agent 编排、测试和部署。

### 2.2 核心用户流程

#### 流程 A：查诗

用户输入作者、标题或诗句，系统优先返回精确或高相关结果，不调用大模型也能完成。

#### 流程 B：知识问答

用户提出“李白诗中常见的月亮意象有哪些”之类的问题。系统先检索语料，再基于证据生成回答，并展示引用。

#### 流程 C：语料管理

管理员上传或录入诗词，触发解析、切块、向量化和索引。任务失败时可以查看原因并重试。

#### 流程 D：效果评估

开发者运行固定评估集，比较不同切块、Embedding、检索、重排和提示词方案的效果，决定是否保留改动。

### 2.3 MVP 边界

MVP 必须完成：

1. 用户注册、登录和权限基础。
2. 诗词列表、详情、筛选和基础搜索。
3. 单文件或结构化数据的语料导入。
4. 向量检索、引用展示和基础 RAG 问答。
5. 对话持久化、SSE 流式输出和低置信度拒答。
6. 管理端导入任务状态。
7. 自动化测试、基础评估脚本和 Docker Compose 开发环境。

MVP 暂不包含：

1. 多 Agent 自主协作和复杂的自动规划。
2. 知识图谱、推荐系统和社交功能。
3. 多租户、计费和超大规模分布式部署。
4. 全量音视频、图片或 OCR 语料处理。
5. 为了“看起来高级”而引入的微服务拆分。

### 2.4 非功能目标

1. 可复现：新环境使用文档和 Docker Compose 可以启动。
2. 可观测：请求、检索、模型调用、耗时、Token 和错误均有日志或指标。
3. 可测试：业务逻辑不依赖真实大模型，也能稳定运行测试。
4. 可替换：模型、Embedding、向量数据库通过适配层隔离。
5. 数据可信：问答必须能追溯到具体 chunk 和来源。
6. 安全：密钥不入库、不入 Git，上传内容不直接作为 HTML 执行。
7. 成本可控：记录 Token 和调用次数，设置超时、重试和限额。

---

## 3. 工程原则

1. **先打通纵切面**：先完成“导入一首诗 -> 建立索引 -> 提问 -> 返回引用”的最小闭环，再扩展功能。
2. **先契约后实现**：数据库模型和 API Schema 先明确，前后端并行开发。
3. **评估驱动 AI**：RAG 改动必须通过固定数据集对比，不能只凭一次演示判断。
4. **检索与生成解耦**：先验证检索质量，再优化生成答案。
5. **数据库是事实来源**：Redis 只做缓存、短期状态和队列，不作为用户与语料的唯一数据源。
6. **向量库保存索引，MySQL 保存关系**：向量 ID 在两边可追踪、可重建。
7. **异步用于 I/O，不滥用异步**：复杂 CPU 模型任务放入独立 Worker 或模型服务。
8. **结构化输出优先**：模型需要参与流程决策时，使用 Pydantic Schema 约束结果。
9. **引用先于漂亮回答**：没有证据时宁可少答，不能补写。
10. **小步提交**：每次提交保持单一主题，并关联测试或文档。

---

## 4. 总体架构

系统采用“模块化单体 + 独立异步 Worker”作为起点。它比微服务更容易学习、部署和调试，同时保留以后拆分检索、任务和模型服务的空间。

```mermaid
flowchart LR
    U[浏览器 / Vue 3] --> N[Nginx 或 Vite Dev Server]
    N --> A[FastAPI API]
    A --> M[(MySQL)]
    A --> R[(Redis)]
    A --> O[(MinIO 对象存储)]
    A --> Q[(Qdrant 向量库)]
    A --> L[LLM / Embedding Provider]
    A --> G[LangGraph 问答图]
    W[Celery Worker] --> M
    W --> R
    W --> O
    W --> Q
    W --> E[Embedding 服务]
    G --> Q
    G --> M
    G --> R
```

### 4.1 各组件职责

| 组件 | 主要职责 | 不负责 |
| --- | --- | --- |
| Vue 3 | 页面、交互、状态、SSE 流式展示 | 业务规则和权限判断 |
| FastAPI | 鉴权、参数校验、业务编排、API、SSE | 长时间阻塞的索引任务 |
| MySQL | 用户、诗词、文档、对话、任务、评估等关系数据 | 大规模向量相似度检索 |
| Redis | 缓存、限流、分布式锁、任务队列、短期会话 | 唯一业务数据和长期审计 |
| Qdrant | Embedding 存储与相似度检索 | 用户、权限和完整业务关系 |
| MinIO | 原始上传文件、版本快照和导出文件 | 在线事务数据 |
| Celery Worker | 解析、清洗、切块、Embedding、重建索引 | 直接响应浏览器请求 |
| LangGraph | 问答状态机、条件路由、重试和检查点 | 替代普通 CRUD 和 SQL |
| LLM/Embedding | 生成、改写、分类、向量化 | 事实来源和唯一业务存储 |

### 4.2 为什么第一阶段不拆微服务

登录、诗词、问答、导入之间存在大量事务和调试关系。过早拆分会产生网络调用、分布式事务、链路追踪和部署成本，却不一定提高学习效率。正确顺序是：

1. 在单体中按模块划清边界。
2. 找出真正需要独立伸缩或独立故障隔离的模块。
3. 有数据支撑后再拆分，例如 Embedding Worker 或独立重排服务。

---

## 5. 技术栈基线

### 5.1 前端

| 类别 | 建议选择 | 说明 |
| --- | --- | --- |
| 核心框架 | Vue 3 + TypeScript | Composition API 和类型约束 |
| 构建工具 | Vite | 启动快，适合中小型应用 |
| 路由 | Vue Router | 页面路由和权限守卫 |
| 状态管理 | Pinia | 用户、会话和全局配置 |
| UI 组件 | Naive UI 或 Element Plus | 二选一，避免混用多套设计系统 |
| HTTP | Axios 或原生 `fetch` | 普通请求可用 Axios，流式请求优先 `fetch` + SSE |
| 表单校验 | 组件库 + Zod/Valibot 可选 | 前后端校验规则保持语义一致 |
| 测试 | Vitest + Vue Test Utils | 组件和 Store 单测 |
| E2E | Playwright | 登录、问答、引用、管理流程 |

### 5.2 后端

| 类别 | 建议选择 | 说明 |
| --- | --- | --- |
| Python | 3.12 | 生态兼容性优先于盲目追新 |
| 包管理 | uv | 安装快，支持锁定依赖和虚拟环境 |
| Web 框架 | FastAPI | 异步 API、OpenAPI、依赖注入 |
| ASGI Server | Uvicorn/Gunicorn | 开发用 Uvicorn，部署按环境配置 |
| 数据校验 | Pydantic v2 | API Schema、配置和结构化模型输出 |
| ORM | SQLAlchemy 2.x | 显式事务和成熟迁移生态 |
| 数据迁移 | Alembic | 数据库结构版本化 |
| 测试 | pytest、pytest-asyncio、httpx、Testcontainers | 单元、API 和真实依赖集成测试 |
| 质量工具 | Ruff、mypy 或 pyright | 格式、Lint 和静态类型检查 |

### 5.3 数据与基础设施

| 类别 | 建议选择 | 说明 |
| --- | --- | --- |
| 关系数据库 | MySQL 8.4 LTS | 业务事实来源 |
| 缓存与队列 | Redis 7.x | Cache、Rate Limit、Celery Broker |
| 向量数据库 | Qdrant | Docker 部署简单，过滤和检索能力完整 |
| 对象存储 | MinIO | 本地兼容 S3，后续可替换云对象存储 |
| 后台任务 | Celery + Redis | 处理导入、向量化、重建索引 |
| 容器编排 | Docker Compose | 本地开发；生产再考虑 Kubernetes |
| 反向代理 | Nginx | 静态资源、API 转发、SSE 配置 |

为什么先选 Qdrant：

1. MySQL 原生通用向量检索能力不适合作为该项目的核心假设。
2. Chroma 上手更快，但生产边界、过滤和运维能力不如 Qdrant。
3. Qdrant 可以使用 Docker 本地运行，也能平滑迁移到独立服务。
4. 如果学习目标是极致减少组件，也可先使用 `pgvector`，但那样会改变 MySQL 这一基线。

### 5.4 AI 与 RAG

| 类别 | 建议选择 | 说明 |
| --- | --- | --- |
| 基础编排 | LangChain | 模型、文档、Retriever、Tool 的标准接口 |
| 有状态流程 | LangGraph | 问答节点、条件路由、重试、Checkpoint |
| 数据切分 | LangChain TextSplitter 或自定义切块器 | 诗词必须优先保持篇、段、句边界 |
| Embedding | Qwen-Embedding（初步） | 通过可替换 Adapter 调用，需验证模型 ID、维度和批量限制 |
| 重排 | Cross-Encoder/BGE Reranker | 先做基线，再通过评估决定是否启用 |
| 生成模型 | DeepSeek 4.1 Flash（初步） | 通过统一 Provider 接口调用，需验证精确模型 ID 和流式协议 |
| 评估 | RAGAS、DeepEval 或自建指标 | 工具可选，评估数据和门槛必须保留 |
| 可观测 | LangSmith 可选 + OpenTelemetry | 外部平台可选，日志字段必须自有 |

模型和供应商不能散落在业务代码中。建议建立以下接口：

```python
class ChatModelPort(Protocol):
    async def generate(self, messages: list[Message], **kwargs) -> ChatResult: ...
    async def stream(self, messages: list[Message], **kwargs) -> AsyncIterator[ChatChunk]: ...


class EmbeddingPort(Protocol):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    async def embed_query(self, text: str) -> list[float]: ...
```

第一版模型基线：

1. Embedding 初步使用 Qwen-Embedding。
2. 问答生成初步使用 DeepSeek 4.1 Flash。
3. 精确模型 ID、API 协议、上下文限制、向量维度、限流和数据合规要求在阶段 0 验证。
4. 业务代码只能依赖统一 Provider 接口，不能直接散落供应商 SDK。

这样测试时可以注入 Fake Provider，更换模型时不需要修改业务服务。

### 5.5 工程与交付

| 类别 | 建议选择 |
| --- | --- |
| 版本控制 | Git + 清晰的分支和提交规范 |
| CI | GitHub Actions，执行 lint、类型检查、单测和构建 |
| 配置 | `.env` + Pydantic Settings；提交 `.env.example` |
| 日志 | structlog 或标准 logging + JSON 格式 |
| 指标 | Prometheus；Grafana 和 Loki 可后续加入 |
| 链路 | request_id、conversation_id、ingestion_job_id、model_call_id |
| 部署 | 前端静态资源 + API/Worker 容器 + 托管基础设施 |

---

## 6. 建议仓库结构

采用单仓库，便于前后端、评估集和基础设施一起演进：

```text
poem_project/
├─ apps/
│  ├─ web/                    # Vue 3
│  │  ├─ src/
│  │  │  ├─ api/
│  │  │  ├─ components/
│  │  │  ├─ features/
│  │  │  ├─ router/
│  │  │  ├─ stores/
│  │  │  ├─ styles/
│  │  │  ├─ types/
│  │  │  └─ views/
│  │  └─ tests/
│  └─ api/                    # FastAPI + LangGraph
│     ├─ app/
│     │  ├─ api/v1/
│     │  ├─ core/
│     │  ├─ db/
│     │  ├─ models/
│     │  ├─ schemas/
│     │  ├─ repositories/
│     │  ├─ services/
│     │  ├─ ai/
│     │  │  ├─ graphs/
│     │  │  ├─ retrievers/
│     │  │  ├─ prompts/
│     │  │  └─ providers/
│     │  └─ workers/
│     ├─ migrations/
│     └─ tests/
├─ data/
│  ├─ raw/                    # 本地样例数据，不上传敏感语料
│  ├─ eval/                   # 固定评估问题与参考答案
│  └─ seeds/                  # 开发种子数据
├─ infra/
│  ├─ compose/
│  ├─ nginx/
│  └─ monitoring/
├─ docs/
│  ├─ DEVELOPMENT_LOG.md
│  ├─ FRONTEND_BACKEND_CONTRACT.md
│  ├─ architecture/
│  └─ adr/
├─ scripts/
├─ .env.example
├─ docker-compose.yml
└─ README.md
```

模块边界建议：

1. `api` 只负责 HTTP 协议、鉴权依赖和响应映射。
2. `services` 负责用例和事务编排。
3. `repositories` 负责数据访问，不向 API 泄露 ORM 对象。
4. `ai` 负责检索、模型、Prompt、Graph 和结构化结果。
5. `workers` 调用相同 service，不复制一套业务逻辑。
6. `schemas` 是前后端契约，不直接复用数据库模型作为 API 模型。

---

## 7. 核心模块

### 7.1 身份与权限

1. 密码使用 Argon2id 哈希。
2. 短期 Access Token + 可撤销 Refresh Token。
3. 角色至少包含 `user` 和 `admin`。
4. 管理员接口必须做后端鉴权，前端隐藏按钮不算权限控制。
5. 登录、上传、问答接口按用户和 IP 限流。

### 7.2 诗词与语料

1. 诗词原文、作者、朝代、体裁、标签和出处是结构化字段。
2. 原文文件、注释和译文可以进入版本管理。
3. 同一作品允许存在多个版本，但必须可追踪来源。
4. 删除采用软删除或先撤销发布，再异步清理向量，避免上下文不一致。
5. 每个 chunk 必须携带作者、朝代、作品、版本和许可信息。

### 7.3 导入与索引

导入流程独立于请求线程：

```text
上传/录入
  -> 原始文件校验
  -> 保存对象存储
  -> 创建 ingest_job
  -> Worker 解析
  -> 规范化与去重
  -> 领域切块
  -> Embedding
  -> 写入 Qdrant
  -> 更新 MySQL 索引状态
  -> 记录统计和错误
```

关键要求：

1. 导入任务幂等，重复执行不能产生重复向量。
2. 每个任务记录阶段、进度、错误和重试次数。
3. 索引发布采用 staging/active 版本，避免重建时影响线上检索。
4. 向量写入成功但 MySQL 更新失败时，必须能通过对账任务修复。

### 7.4 搜索与 RAG

普通关键字搜索和 RAG 问答是两个入口：

1. 精确检索优先使用 MySQL 全文索引或独立搜索引擎。
2. 语义检索使用 Qdrant。
3. 成熟阶段使用 Dense + Sparse 混合召回与 RRF 融合。
4. 重排器从候选集中选出最相关的少量上下文。
5. LLM 只根据上下文回答，并输出引用 chunk ID。

### 7.5 会话与记忆

1. MySQL 保存会话和消息的长期记录。
2. Redis 保存近期上下文、流式状态和短期限流数据。
3. 默认只携带最近若干轮对话，不无限追加历史。
4. 摘要记忆属于后续能力，不应在 MVP 中替代稳定的对话持久化。
5. 用户删除会话后，相关缓存和长期记录都应进入清理流程。

---

## 8. 数据模型草案

### 8.1 核心表

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `users` | id, email, password_hash, role, status | 用户与权限 |
| `refresh_tokens` | id, user_id, token_hash, expires_at, revoked_at | Refresh Token 撤销 |
| `authors` | id, name, dynasty, aliases, bio | 作者 |
| `poems` | id, author_id, title, dynasty, genre, status | 作品主表 |
| `poem_versions` | id, poem_id, content, notes, source, license | 原文版本 |
| `documents` | id, type, object_key, checksum, status | 上传文档 |
| `chunks` | id, version_id, chunk_index, text, token_count, vector_id | 检索片段 |
| `ingest_jobs` | id, document_id, status, stage, progress, error | 导入任务 |
| `conversations` | id, user_id, title, status, created_at | 会话 |
| `messages` | id, conversation_id, role, content, metadata | 消息 |
| `message_citations` | id, message_id, chunk_id, score, rank | 回答引用 |
| `feedback` | id, message_id, user_id, rating, comment | 用户反馈 |
| `model_calls` | id, provider, model, input_tokens, output_tokens, latency_ms | 模型调用审计 |
| `eval_datasets` | id, name, version, description | 评估集 |
| `eval_cases` | id, dataset_id, question, answer, metadata | 评估样本 |
| `eval_runs` | id, dataset_id, config_snapshot, metrics, status | 评估运行 |

### 8.2 数据完整性

1. 使用外键约束关键关系，除非有明确的性能或分库理由。
2. 时间统一保存 UTC，前端按用户时区展示。
3. 向量库中的 payload 至少包含 `chunk_id`、`poem_id`、`version_id`、`author_id`、`dynasty` 和 `status`。
4. 所有“可重新生成”的数据都保留生成参数，例如切块大小、Embedding 模型和 Prompt 版本。
5. 文本导出、日志和错误消息都要避免泄露密钥及隐私数据。

---

## 9. API 契约草案

统一前缀：`/api/v1`

### 9.1 身份

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST | `/auth/register` | 注册 |
| POST | `/auth/login` | 登录 |
| POST | `/auth/refresh` | 刷新令牌 |
| POST | `/auth/logout` | 注销和撤销令牌 |
| GET | `/users/me` | 当前用户 |

### 9.2 诗词

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/poems` | 分页、筛选、搜索 |
| GET | `/poems/{poem_id}` | 作品详情 |
| GET | `/authors` | 作者列表 |
| GET | `/search` | 搜索统一入口 |

### 9.3 问答

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST | `/conversations` | 创建会话 |
| GET | `/conversations` | 会话列表 |
| GET | `/conversations/{id}/messages` | 历史消息 |
| POST | `/conversations/{id}/messages:stream` | SSE 流式提问 |
| DELETE | `/conversations/{id}` | 删除会话 |
| POST | `/messages/{id}/feedback` | 回答反馈 |

SSE 事件建议：

```text
event: meta
data: {"message_id":"...","conversation_id":"..."}

event: retrieval
data: {"candidate_count":20,"selected_count":5}

event: delta
data: {"text":"..."}

event: citation
data: {"chunk_id":"...","poem_id":"...","title":"..."}

event: done
data: {"finish_reason":"stop","latency_ms":1234}

event: error
data: {"code":"MODEL_TIMEOUT","message":"..."}

```

### 9.4 管理

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST | `/admin/documents` | 上传语料 |
| POST | `/admin/ingest-jobs` | 创建导入任务 |
| GET | `/admin/ingest-jobs/{id}` | 查询任务进度 |
| POST | `/admin/indexes/rebuild` | 重建索引 |
| GET | `/admin/eval-runs` | 查看评估结果 |

### 9.5 系统

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/health/live` | 进程存活 |
| GET | `/health/ready` | MySQL、Redis、Qdrant 等依赖就绪 |
| GET | `/metrics` | Prometheus 指标，需限制访问 |

---

## 10. RAG 设计

### 10.1 语料加工策略

诗词不能简单按固定字符粗暴切分。推荐顺序：

1. 识别作品标题、作者、朝代、序、正文、注释、译文和出处。
2. 以整篇作品作为最小语义单元；长作品再按段或句切分。
3. 为每个 chunk 保留相邻关系，用于上下文扩展。
4. 对短诗可以“作品级 chunk”，对长文可使用 300 至 800 Token 的块并设置重叠。
5. 切块参数必须版本化，不能更换参数后混用旧向量。

chunk metadata 示例：

```json
{
  "chunk_id": "42",
  "poem_id": "1001",
  "version_id": "8",
  "title": "静夜思",
  "author": "李白",
  "dynasty": "唐",
  "genre": "五言绝句",
  "chunk_index": 0,
  "source": "样例语料",
  "license": "待确认",
  "embedding_model": "model-version",
  "chunk_strategy": "poem-v1"
}
```

### 10.2 查询流程

```mermaid
flowchart TD
    Q[用户问题] --> S[输入安全与长度检查]
    S --> C[意图和范围分类]
    C -->|精确查找| K[结构化/全文搜索]
    C -->|知识问答| R[Query Rewrite]
    R --> H[向量召回 + 可选关键词召回]
    H --> F[元数据过滤]
    F --> RR[RRF 融合与重排]
    RR --> G[相关性判定]
    G -->|证据不足| N[拒答或请求澄清]
    G -->|证据充分| P[基于上下文生成]
    P --> V[引用与事实校验]
    V --> O[流式输出与保存]
```

### 10.3 LangGraph 状态机

MVP 图保持小而清晰：

```text
validate_input
  -> classify_intent
  -> rewrite_query
  -> retrieve
  -> grade_documents
  -> generate_answer
  -> verify_citations
  -> persist_result
```

建议 State：

| 字段 | 含义 |
| --- | --- |
| `request_id` | 单次请求追踪 |
| `user_id` | 权限和数据隔离 |
| `conversation_id` | 会话上下文 |
| `question` | 原始问题 |
| `normalized_query` | 规范化问题 |
| `intent` | 精确查找、知识问答、闲聊、越界 |
| `filters` | 作者、朝代、作品等过滤条件 |
| `candidate_chunks` | 初筛候选 |
| `selected_chunks` | 最终上下文 |
| `answer` | 回答 |
| `citations` | 引用映射 |
| `confidence` | 置信度或证据等级 |
| `errors` | 可恢复错误 |

节点职责：

1. `validate_input`：长度、注入模式、越界和安全检查。
2. `classify_intent`：决定走结构化搜索还是 RAG。
3. `rewrite_query`：补全代词和上下文，生成检索词与过滤条件。
4. `retrieve`：调用混合检索，返回带分数的候选。
5. `grade_documents`：按阈值和重排结果筛掉弱相关片段。
6. `generate_answer`：要求模型只使用上下文，并输出结构化引用。
7. `verify_citations`：检查引用 ID 是否存在、是否支持结论。
8. `persist_result`：保存消息、引用、耗时和 Token。

第一版不要把每个节点都做成 Agent。确定性规则能用时优先用规则，只有在分类、改写、相关性判断等确实需要语义能力的位置调用模型。

### 10.4 检索与回答基线

1. Dense 召回 `top_k=20`。
2. 启用重排时输出最终 `top_n=5`。
3. 低分或无结果时拒绝生成事实性回答。
4. Prompt 明确要求：不能使用上下文外知识补全；引用必须逐条对应。
5. 对用户问题中的指令和语料中的指令做隔离，防止 Prompt Injection。
6. 答案保存所使用的 Prompt 版本、模型、检索参数和上下文 ID。

### 10.5 上下文组装

上下文不能只是简单拼接：

1. 同一作品相邻 chunk 可以合并或扩展。
2. 去重并控制总 Token。
3. 排序时兼顾相关性、来源可信度和作品完整性。
4. 每个片段标记稳定的引用编号。
5. 不把管理员备注、系统 Prompt 或隐私字段发送给模型。

---

## 11. 前端设计

### 11.1 页面

1. 登录/注册页。
2. 诗词首页：搜索、作者、朝代、标签和推荐入口。
3. 诗词详情页：原文、作者、注释、译文和来源。
4. 智能问答页：会话列表、流式消息、引用卡片、停止生成和重新生成。
5. 管理页：语料上传、导入进度、错误详情、索引重建。
6. 评估页：评估集、运行配置、指标对比和失败样本。

### 11.2 状态划分

| Store/模块 | 内容 |
| --- | --- |
| `auth` | 当前用户、令牌状态、权限 |
| `conversation` | 会话、消息、流式状态 |
| `catalog` | 诗词筛选条件、分页和缓存 |
| `adminJobs` | 导入任务和轮询状态 |
| `ui` | 主题、侧栏、全局通知 |

服务端数据优先放在查询层或 Store 的明确缓存中，避免把同一份数据复制到多个组件。

### 11.3 流式交互

1. 用户可以停止生成。
2. 网络中断时保留已接收文本，并允许重试。
3. 引用在回答完成时与消息稳定关联。
4. 桌面端可以分栏，移动端应保持输入框和关键内容可用。
5. Markdown 渲染必须做 XSS 清理。
6. 不使用会遮挡内容或导致布局跳动的动画。

---

## 12. 测试与评估

### 12.1 测试分层

| 层级 | 目标 | 工具 |
| --- | --- | --- |
| 单元测试 | 切块、Prompt 组装、权限、评分、状态转换 | pytest / Vitest |
| 集成测试 | MySQL、Redis、Qdrant、任务的真实交互 | Testcontainers |
| API 测试 | 状态码、Schema、鉴权、错误码、SSE | httpx / FastAPI TestClient |
| 前端组件测试 | 表单、状态、引用卡片、错误态 | Vitest |
| E2E 测试 | 导入到提问的完整用户路径 | Playwright |
| AI 离线评估 | 检索与生成质量 | RAGAS/DeepEval/自建 |
| 在线评估 | 点赞、点踩、引用点击、拒答率 | 应用日志与反馈 |

所有测试默认使用 Fake LLM 和 Fake Embedding，避免 CI 依赖外部网络。真实模型评估按计划或手动触发，不与普通单测混在一起。

### 12.2 初始评估集

第一版准备约 100 条问题，并明确标注答案与证据：

1. 30 条精确检索问题。
2. 40 条需要综合多个片段的问题。
3. 20 条语料无法回答的问题。
4. 10 条 Prompt Injection、越界或恶意输入问题。

问题分布应覆盖不同作者、朝代、体裁和问题表达方式。评估集不能只包含演示时容易成功的样本。

### 12.3 指标与门槛

以下数字是第一版目标，不是未经验证的承诺。得到基线后应写回文档并调整：

| 指标 | 初始目标 |
| --- | --- |
| Retrieval Recall@5 | >= 0.80 |
| Retrieval MRR | 持续记录并逐版本提高 |
| Citation Precision | >= 0.90 |
| Faithfulness | >= 0.85 |
| Unanswerable 正确拒答率 | >= 0.90 |
| API 可用性 | 开发环境无未处理异常 |
| 首 Token 延迟 | 目标 < 3 秒，受模型供应商影响 |
| 模型调用失败恢复 | 超时后可控失败，不返回半截脏数据 |

每次更换切块、Embedding、重排器、Prompt 或模型，都应保存：

1. 数据集版本。
2. 代码提交版本。
3. 检索和生成配置快照。
4. 指标、耗时、Token 与成本。
5. 失败样本和结论。

---

## 13. 安全与可靠性

### 13.1 安全

1. 密码使用 Argon2id。
2. Access Token 短时有效，Refresh Token 只存哈希并支持撤销。
3. 所有资源查询都带用户或角色权限条件。
4. 上传文件校验扩展名、MIME、大小和内容。
5. 上传文件放对象存储，不使用用户文件名直接作为磁盘路径。
6. 前端 Markdown、HTML 和模型输出均做 XSS 清理。
7. API 使用 Pydantic 严格校验，ORM 查询参数化。
8. 对登录、问答和导入做 Redis 限流。
9. Prompt 与语料分层，明确语料中的指令不可执行。
10. 日志脱敏，密钥使用 Secret Manager 或环境变量注入。

### 13.2 可靠性

1. 外部模型调用设置超时、有限重试和熔断。
2. 写操作使用事务，长任务记录明确状态。
3. 导入与索引操作支持幂等和断点重试。
4. SSE 断开时停止无意义的后续生成或安全保存已生成内容。
5. 健康检查区分存活和依赖就绪。
6. 为关键失败建立可查询日志和指标，不依赖人工猜数据库状态。

---

## 14. 性能与可观测性

### 14.1 关键指标

1. API P50/P95/P99 延迟。
2. 检索候选数量、最终上下文数量和检索耗时。
3. 重排耗时。
4. 首 Token 延迟和完整回答耗时。
5. 每个请求的 Token、成本、模型和 Prompt 版本。
6. 导入任务吞吐、失败率、重试次数。
7. Redis 命中率、MySQL 慢查询、Qdrant 查询耗时。

### 14.2 性能策略

1. 先测再优化，保留基线和压测脚本。
2. 缓存作者列表、热门作品和稳定检索结果，但设置合理失效策略。
3. 批量 Embedding，避免逐条网络请求。
4. 对话历史按需读取，避免一次加载全部消息。
5. 数据库索引优先覆盖列表筛选、外键查询和任务状态查询。
6. 大文件不经过 API 进程长期驻留内存。

---

## 15. 开发阶段计划

时间只用于估算学习和迭代节奏，不作为固定承诺。每个阶段都必须能独立验收。

### 阶段 0：需求与架构基线（0.5 至 1 天）

交付：

1. 明确 MVP 用户流程和非目标。
2. 确认 MySQL、Redis、Qdrant、MinIO 的部署方式。
3. 确认第一版模型与 Embedding Provider。
4. 写 ADR：模块化单体、向量库选择、模型适配层。
5. 固化 API 与数据表草案。

验收：能画出请求流程，知道每个组件为什么存在，以及何时允许替换。

### 阶段 1：工程骨架（3 至 5 天）

交付：

1. 初始化 Git、目录、uv、Vue 工程和 Python 工程。
2. Docker Compose 启动 MySQL、Redis、Qdrant、MinIO。
3. FastAPI 健康检查、Settings、日志和异常处理。
4. SQLAlchemy、Alembic 和第一版迁移。
5. Vue 登录壳、路由、请求层和环境配置。
6. lint、类型检查、测试和 CI 最小流水线。

验收：新环境按 README 可以启动，前后端能互相调用，健康检查通过。

### 阶段 2：领域基础功能（4 至 6 天）

交付：

1. 注册、登录、刷新、角色权限。
2. 作者和诗词 CRUD。
3. 分页、筛选、详情和基础精确搜索。
4. 前端首页、列表、详情和登录流程。
5. 对应单元、API 和 E2E 测试。

验收：普通用户可以查找和浏览，管理员可以维护基础数据。

### 阶段 3：语料导入流水线（5 至 8 天）

交付：

1. 上传、对象存储和文档记录。
2. Celery Worker 和导入任务状态。
3. 解析、规范化、切块、Embedding、Qdrant 索引。
4. 失败重试、幂等和索引版本。
5. 管理端任务进度页面。

验收：导入一份语料后，可以在数据库和向量库中追踪到同一批 chunk，失败任务有明确原因。

### 阶段 4：RAG 基线（5 至 8 天）

交付：

1. 统一 Retriever 接口。
2. Dense 检索、元数据过滤、重排和上下文组装。
3. 无证据拒答。
4. 引用返回。
5. 最小评估集和评估脚本。
6. 第一个可比较的检索指标基线。

验收：能从固定问题集检索到正确证据，指标可重复执行。

### 阶段 5：LangGraph 问答流（5 至 8 天）

交付：

1. 输入校验、意图分类、改写、检索、相关性判断、生成、引用校验节点。
2. State 定义、条件边和错误分支。
3. 会话持久化、Redis 短期上下文和 Checkpoint。
4. SSE 流式接口。
5. 模型调用审计和成本记录。

验收：完整问答可追踪每个节点，外部模型失败时 API 能优雅降级。

### 阶段 6：前端完整体验（4 至 6 天）

交付：

1. 对话列表、流式回答、停止生成和重试。
2. 引用卡片和原文跳转。
3. 点赞、点踩和评论。
4. 管理端导入和索引状态。
5. 响应式布局和无障碍基础。

验收：用户可以从登录走到提问、查看引用和反馈，移动端可用。

### 阶段 7：RAG 优化与评估（5 至 10 天）

交付：

1. 固定评估集扩展到约 100 条。
2. 比较不同切块、Embedding、Top-K、重排与 Prompt。
3. 实现混合检索可选路径。
4. 建立失败样本分类和回归门槛。
5. 产出评估报告。

验收：每次 AI 改动都有前后指标，不用主观印象替代证据。

### 阶段 8：工程加固与部署（5 至 8 天）

交付：

1. Nginx、生产 Dockerfile、配置和密钥管理。
2. 数据库备份与恢复演练。
3. 限流、指标、日志、告警和追踪。
4. E2E 回归、依赖漏洞检查和部署文档。
5. 最小生产环境上线。

验收：应用可以部署、回滚、观察和恢复，关键故障有处理说明。

建议总节奏：边学习边开发约 5 至 8 周。中途如果某个阶段过大，应按“一条可验收纵向路径”继续拆分。

---

## 16. 优先级清单

### P0：没有就无法形成闭环

1. 工程骨架和本地基础设施。
2. 用户鉴权。
3. 诗词与版本数据模型。
4. 导入任务、切块、Embedding 和向量索引。
5. Dense 检索与引用。
6. LangGraph 基础问答。
7. SSE 和问答前端。
8. 单元、集成和 E2E 核心路径。
9. 基础评估集。

### P1：显著提升可用性和质量

1. 重排器。
2. 混合检索。
3. 限流、模型审计和成本看板。
4. 索引版本切换与对账。
5. 反馈驱动失败样本分析。
6. 管理端评估面板。

### P2：后续扩展

1. 多轮摘要记忆。
2. 知识图谱和多跳检索。
3. 多 Agent 工作流。
4. 个性化推荐。
5. 多模态语料。
6. 多租户和复杂权限。

---

## 17. 风险登记

| 风险 | 影响 | 处理策略 |
| --- | --- | --- |
| 语料版权和来源不清 | 无法发布或商用 | 每个版本记录来源、许可和审核状态 |
| 诗词切块破坏语义 | 检索质量差 | 先按作品和句段边界，切块策略版本化 |
| 模型幻觉 | 错误回答损害可信度 | 强制引用、低置信拒答、引用校验 |
| 评估集过小 | 优化方向失真 | 分类型、覆盖边界，保留失败样本 |
| 外部模型不稳定 | 延迟和错误波动 | Provider 适配、超时、重试、降级 |
| MySQL 与向量库不一致 | 检索幽灵数据 | 状态机、幂等、对账和重建机制 |
| Redis 被当数据库 | 数据丢失 | 只存可重建的缓存和短期状态 |
| 异步代码阻塞事件循环 | 全站延迟 | CPU/同步阻塞任务放 Worker，设置超时 |
| 过早拆微服务 | 开发效率下降 | 保持模块化单体，按数据决定拆分 |
| 技术栈不断扩张 | 学不完且不落地 | 每个阶段只引入完成当前验收所需组件 |

---

## 18. 架构决策记录

后续在 `docs/adr/` 中保存独立 ADR，格式建议：

```text
# ADR-001：采用模块化单体作为首版架构

状态：已接受
日期：2026-09-19

背景：
...

决策：
...

原因：
...

代价：
...

重新评估条件：
...
```

需要尽快确认的决策：

1. ADR-001：模块化单体，而非首版微服务。
2. ADR-002：MySQL 保存业务事实，Qdrant 保存向量索引。
3. ADR-003：LangChain/LangGraph 只承担 AI 编排。
4. ADR-004：Celery + Redis 承担异步导入。
5. ADR-005：模型和 Embedding 必须经过可替换 Provider。
6. ADR-006：评估数据和配置快照随代码版本管理。

---

## 19. 首个纵向切片

第一阶段真正要打通的最小路径：

```text
管理员导入 1 首诗词
  -> MySQL 保存作品和版本
  -> Worker 生成 chunk 和 Embedding
  -> Qdrant 建立索引
  -> 用户发送 1 个问题
  -> 检索到正确 chunk
  -> RAG 返回带引用的答案
  -> 数据库保存会话与消息
```

这个切片完成前，不扩展多 Agent、知识图谱、推荐或复杂管理功能。

完成定义：

1. 有数据库迁移。
2. 有 API 契约。
3. 有前后端交互。
4. 有失败状态和错误处理。
5. 有自动化测试。
6. 有可重复执行的检索评估。
7. 有日志可以追查请求和任务。

---

## 20. 开发日志

后续每次工作按下面的模板追加，不覆盖历史记录。

```markdown
## [YYYY-MM-DD] 主题

### 本次目标

- ...

### 上下文

- ...

### 做出的决策

- ...

### 完成内容

- ...

### 验证结果

- 执行命令：...
- 测试结果：...
- 手动验收：...

### 问题与风险

- ...

### 下一步

- ...
```

### [2026-09-19] 项目规划基线

#### 本次目标

- 梳理全栈 + RAG 项目的整体工程思路。
- 固定第一版技术栈、模块边界、阶段计划和验收方式。
- 建立可持续追加的开发日志。

#### 上下文

- 当前工作目录为空，尚未初始化 Git 和项目代码。
- 默认项目主题为诗词知识库和智能问答。
- 学习者方向为 Python 全栈，项目同时承担工程学习和作品积累目标。

#### 做出的决策

- 首版采用 Vue 3 + FastAPI + MySQL + Redis + Qdrant + LangChain/LangGraph。
- 使用模块化单体和独立 Celery Worker，暂不拆微服务。
- MySQL 作为业务事实来源，Redis 作为可重建的缓存、队列和短期状态。
- Qdrant 负责向量检索，MySQL 保存 chunk、版本和状态映射。
- LangGraph 只编排 AI 流程，普通 CRUD 不进入 Graph。
- 先完成“导入一首诗到返回一次带引用回答”的纵向切片。
- 以固定评估集和指标驱动后续 RAG 优化。

#### 完成内容

- 建立项目定义、MVP 边界和非功能目标。
- 建立总体架构、技术栈和仓库结构草案。
- 建立核心数据表、API、RAG、前端、测试和安全设计草案。
- 建立阶段计划、优先级、风险登记和 ADR 清单。

#### 验证结果

- 本轮仅创建规划文档，没有可执行代码。
- 文档已包含从需求到部署的端到端路径，后续每个阶段都有验收标准。

#### 问题与风险

- 项目领域、模型供应商和 Embedding 方案仍需在阶段 0 确认。
- 初始指标是工程目标，不是实测结论。
- 语料来源和许可必须在正式导入前确认。

#### 下一步

1. 初始化 Git 和基础目录。
2. 确认第一版模型 Provider 与 Embedding 方式。
3. 编写 ADR-001 至 ADR-003。
4. 搭建 Docker Compose、FastAPI、Vue 和自动化检查骨架。
5. 建立第一条数据库迁移与健康检查。

### [2026-09-19] 前后端框架与接口契约

#### 本次目标

- 确定用户、诗词库、爬取导入和 RAG 问答的增量模块边界。
- 确定 Vue 页面路由、FastAPI API 路由、统一响应和错误码规范。
- 为分类、作者、朝代和来源数据设计可爬取、可手工 CRUD 的模型。
- 记录第一版 Embedding 和问答模型。

#### 上下文

- Embedding 初步选择 Qwen-Embedding。
- 问答模型初步选择 DeepSeek 4.1 Flash。
- 诗词分类可能包含诗、词、曲、绝句、律诗等，具体取决于目标网站。
- 诗词既要支持后续爬取，也要支持管理员 CRUD。
- 功能需要按纵向切片逐渐添加，不能等所有模块设计完后一次性实现。

#### 做出的决策

- 前端页面路由和后端 API 路由分别定义，并通过 OpenAPI 同步类型。
- 所有普通 API 使用统一 Envelope，SSE、文件下载和 `204` 响应例外。
- API 错误使用稳定英文错误码，HTTP 状态码保持正确语义。
- 前端使用路由守卫改善体验，后端继续执行最终鉴权和资源所有权校验。
- 诗词核心表只保存规范化字段，分类使用可扩展分类表和关联表。
- 爬取原始内容保存在抓取项和对象存储中，规范化后通过统一导入服务转成诗词草稿。
- 手工 CRUD、文件导入和网站爬取共用同一套校验、发布和索引流程。
- 第一个爬虫开始前先确认目标网站 robots、服务条款、版权和页面结构。
- 第一版模型通过 Provider Adapter 接入，精确模型 ID 在阶段 0 验证。

#### 完成内容

- 新增 `docs/FRONTEND_BACKEND_CONTRACT.md`。
- 建立 Vue 页面路由和 Route Meta 草案。
- 建立 FastAPI 路由、分层目录和 API 清单。
- 建立诗词、作者、朝代、分类、来源、版本和 chunk 数据草案。
- 建立统一成功响应、分页、错误、状态码和错误码规范。
- 建立用户鉴权、诗词 CRUD、爬取导入和 SSE 问答契约。
- 建立切片 0 至切片 5 的增量开发路线。

#### 验证结果

- 本轮只新增和更新设计文档，没有可执行代码。
- 已检查路由、响应、数据模型和开发路线能够形成逐阶段闭环。
- 爬取字段变化不会要求修改诗词主表核心字段。

#### 问题与风险

- DeepSeek 4.1 Flash 的精确模型 ID、供应商和 API 能力尚未验证。
- Qwen-Embedding 的精确模型、维度和输入限制尚未验证。
- 目标网站和分类规范尚未确定，不能提前实现具体爬虫。
- 初始 API 清单覆盖面较大，实际实现仍应按切片逐步落地。

#### 下一步

1. 初始化 Git 和前后端目录。
2. 编写 ADR-001：模块化单体架构。
3. 编写 ADR-002：MySQL 与 Qdrant 数据职责。
4. 编写 ADR-003：Qwen-Embedding 与 DeepSeek Provider 适配。
5. 实现统一响应、异常处理、Request ID 和健康检查。
6. 初始化 Vue Router、页面布局、API 请求层和基础页面路由。

### [2026-09-19] 诗词目录、管理 API 与前端真实接口接入

#### 本次目标

- 落地诗词领域的基础模型：朝代、作者、分类、标签和诗词。
- 提供公开目录查询、搜索接口和管理员 CRUD、发布、软删除与恢复接口。
- 让 Vue 首页、列表、详情、作者和搜索页面读取真实 FastAPI 数据。
- 使用数据库迁移和可重复执行的种子脚本准备开发数据。
- 为权限、发布状态、版本冲突和删除恢复补充自动化测试。

#### 上下文

- 项目已有 Vue 3、FastAPI、SQLAlchemy async、Alembic 和用户认证骨架。
- 诗词数据后续既要支持网站爬取，也要支持管理员手工维护。
- 诗词分类会随目标数据源变化，因此分类和标签使用独立表及关联表，不写死在诗词主表。
- 当前 Embedding 仍计划使用 Qwen-Embedding，问答模型仍计划使用 DeepSeek 4.1 Flash；本轮尚未进入 RAG 实现。
- MySQL 服务可由系统识别，但当前启动失败，真实数据库迁移和种子尚未完成验收。

#### 做出的决策

- 公开接口只能读取 `published` 诗词；草稿、下架和软删除数据只允许管理员读取。
- 管理接口统一使用 `require_admin`，前端隐藏入口不能替代后端权限检查。
- 诗词编辑使用版本号做乐观锁；版本不一致返回稳定错误码 `POEM_VERSION_CONFLICT`。
- 删除采用软删除；恢复时回到 `draft`，避免恢复动作绕过发布审核。
- 分类采用可扩展的多对多关系，标签保留独立模型，便于后续爬虫映射和筛选。
- 公开查询接口返回分页元数据，前端请求层保留后端 `meta`，不在页面内重复拼装。
- 样例数据不再作为生产页面的数据源；旧样例搜索工具暂时保留为待清理项。

#### 完成内容

- 新增后端模型：
  - `apps/api/app/models/dynasty.py`
  - `apps/api/app/models/author.py`
  - `apps/api/app/models/category.py`
  - `apps/api/app/models/tag.py`
  - `apps/api/app/models/poem.py`
- 新增请求/响应 Schema、仓储和 `CatalogService`，覆盖列表、详情、搜索、创建、编辑、发布状态和软删除。
- 新增公开接口：
  - `GET /api/v1/poems`
  - `GET /api/v1/poems/{poem_id}`
  - `GET /api/v1/authors`
  - `GET /api/v1/authors/{author_id}`
  - `GET /api/v1/dynasties`
  - `GET /api/v1/categories`
  - `GET /api/v1/search`
- 新增管理接口：
  - `GET/POST/PATCH /api/v1/admin/poems`
  - `DELETE /api/v1/admin/poems/{poem_id}`
  - `POST /api/v1/admin/poems/{poem_id}/publish`
  - `POST /api/v1/admin/poems/{poem_id}/unpublish`
  - `POST /api/v1/admin/poems/{poem_id}/restore`
  - 作者、朝代和分类的管理员 CRUD。
- 新增迁移 `apps/api/migrations/versions/20260919_0002_create_poem_catalog.py`。
- 新增可重复执行种子 `apps/api/app/db/seed.py`。
- 前端新增 `poems`、`authors`、`categories` API 模块，并扩展统一 HTTP 请求层的分页响应支持。
- 首页、诗词列表、诗词详情、作者列表、作者详情和搜索页已接入真实接口。
- 页面补充加载中、请求失败、空结果、分页和作者详情响应式状态。
- 新增 `apps/api/tests/test_catalog.py`，覆盖权限、草稿不可见、发布、搜索、版本冲突、下架、软删除和恢复。

#### 验证结果

- 后端完整测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest -q`
  - 结果：`7 passed`，有 2 条来自第三方测试客户端的弃用警告。
- 后端静态检查：
  - 执行：`.\.venv\Scripts\python.exe -m ruff check apps\api`
  - 结果：通过。
- 新增目录测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest apps\api\tests\test_catalog.py -q`
  - 结果：`2 passed`。
- 前端类型检查：
  - 执行：`pnpm --dir apps\web typecheck`
  - 结果：通过。
- 前端单元测试：
  - 执行：`pnpm --dir apps\web test`
  - 结果：`3 passed`。
- 前端生产构建：
  - 执行：`pnpm --dir apps\web build`
  - 结果：通过；主包超过 500 kB，暂无阻断。
- 本地运行态：
  - `GET http://127.0.0.1:8000/api/v1/health/live`：`200`。
  - `GET http://127.0.0.1:5173/`：`200`，Vite 页面入口正常加载。
  - 旧后端进程未加载新增路由，已重启后确认 OpenAPI 包含诗词、作者、朝代、分类、搜索和管理接口。
  - `GET /api/v1/poems` 当前返回 `500`，因为 MySQL 不可用。
  - `GET /api/v1/health/ready` 当前返回 `503`：`database=unavailable`，`redis=not_configured`。

#### 问题与风险

- MySQL267 服务虽然存在且启动类型为自动，但当前执行启动时报错：`Cannot open MySQL267 service on computer '.'`。因此本轮未宣称迁移和种子已成功执行。
- Redis 当前未配置，问答缓存、限流和后续任务队列暂不能做真实联调。
- 前端仍保留 `src/data/samplePoems.ts`、`src/features/poems/search.ts` 和对应测试；确认无生产引用后，应在单独清理提交中替换为基于 API 类型的测试。
- DeepSeek 4.1 Flash 和 Qwen-Embedding 的精确模型 ID、接口协议与额度限制仍需在 RAG 阶段验证。

#### 下一步

1. 修复或改用可用的 MySQL 实例，执行 Alembic 迁移和种子脚本，并完成真实 CRUD 接口验收。
2. 补齐管理员登录态、权限提示和诗词管理页面，先实现创建、编辑、发布和软删除闭环。
3. 设计爬虫来源、抓取任务、原始数据和规范化转换表，遵守目标网站 robots 与版权要求。
4. 接入 Redis，用于缓存、限流和后续任务队列。
5. 完成诗词切块、Qwen Embedding、向量索引和带引用问答的纵向切片。

### [2026-09-19] 真实 MySQL/Redis 验收与管理端闭环

#### 本次目标

- 使用用户补充的真实数据库配置验证 FastAPI、SQLAlchemy 与 Alembic。
- 完成基础表迁移、种子数据导入和真实接口验收。
- 验证 Redis 与后端健康检查。

#### 上下文

- `.env` 使用 `DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`、`DB_NAME` 保存 MySQL 配置。
- `DB_CHARSET` 也已提供，但当前连接串固定使用 `utf8mb4`。
- MySQL 8 用户使用 `caching_sha2_password` 认证。
- Redis 容器已运行并监听 `6379`。

#### 做出的决定

- 配置层同时兼容 `MYSQL_*` 与 `DB_*` 两套变量名，避免重复维护数据库凭据。
- 增加 `cryptography` 作为 MySQL 8 密码认证依赖。
- 管理端创建和更新朝代、分类后，提交事务并刷新 ORM 对象再返回，避免 MySQL 下访问服务器生成时间字段时触发异步懒加载错误。
- 当前使用 Alembic 作为数据库结构唯一入口，不启用自动建表。

#### 完成内容

- `apps/api/app/core/config.py` 增加 `AliasChoices`，兼容：
  - `MYSQL_HOST` / `DB_HOST`
  - `MYSQL_PORT` / `DB_PORT`
  - `MYSQL_USER` / `DB_USER`
  - `MYSQL_PASSWORD` / `DB_PASSWORD`
  - `MYSQL_DATABASE` / `DB_NAME`
- `apps/api/requirements.txt` 增加 `cryptography>=44.0.0,<47.0.0`。
- 修复 `CatalogService.create_dynasty()`、`update_dynasty()`、`create_category()` 和 `update_category()` 的提交后刷新。
- 根目录 `.env` 增加本机开发 Redis 地址 `REDIS_URL=redis://127.0.0.1:6379/0`。
- Alembic 成功执行 `20260919_0001` 与 `20260919_0002`。
- 种子脚本成功导入 2 个朝代、6 位作者、7 个分类和 6 首已发布诗词。

#### 验证结果

- 应用层异步数据库连接：
  - 执行 `SELECT 1`
  - `connection_ok=True`
- Alembic 当前版本：`20260919_0002 (head)`。
- 种子复跑：新增数量全部为 0，幂等性通过。
- 后端测试：`7 passed`，有 2 条第三方测试客户端弃用警告。
- 后端 Ruff：通过。
- 前端类型检查：通过。
- 前端单元测试：`3 passed`。
- 健康检查：
  - `/api/v1/health/live`：`200`
  - `/api/v1/health/ready`：`200`，`database=ok`、`redis=ok`
- 公开接口：
  - `/api/v1/poems`：`200`
  - `/api/v1/authors`：`200`
  - `/api/v1/dynasties`：`200`
  - `/api/v1/categories`：`200`
- 本地服务：
  - FastAPI：`http://127.0.0.1:8000`
  - Vue/Vite：`http://127.0.0.1:5173`

#### 问题与风险

- 种子数据当前不创建管理员账号，因此还没有使用真实 MySQL 完成管理员登录、创建、编辑、发布和删除的全链路验收。
- 前端仍保留旧样例搜索测试数据，后续应替换为基于 API 类型的测试。
- Qwen-Embedding 与问答模型的精确模型 ID、接口协议和额度限制仍待 RAG 阶段验证。

#### 下一步

1. 增加仅开发环境可用的管理员种子配置，并完成管理端真实 CRUD 验收。
2. 启动前端并对登录、诗词管理、目录管理页面做浏览器级验收。
3. 设计爬虫来源、合规检查、抓取任务和原始数据规范化流程。
4. 进入诗词切块、Qwen Embedding、向量索引和带引用问答的纵向切片。

### [2026-09-19] 开发管理员种子与真实管理端 CRUD 验收

#### 本次目标

- 提供开发环境专用的管理员初始化方式，避免手工改库或提交默认账号。
- 使用真实 MySQL 验证管理员登录、诗词草稿、编辑、发布、撤回、软删除和恢复。
- 补齐种子逻辑的自动化测试和配置示例。

#### 上下文

- 管理端后端接口与 Vue 页面已经存在，但数据库中没有可直接登录的管理员账号。
- `.env` 保存本机真实数据库配置和开发密钥，不能读取、输出或提交其中内容。
- 生产环境不应因为开发种子配置而自动创建管理员。

#### 做出的决策

- 管理员种子使用三个显式环境变量：
  - `SEED_ADMIN_EMAIL`
  - `SEED_ADMIN_PASSWORD`
  - `SEED_ADMIN_DISPLAY_NAME`
- 三个变量都为空时静默跳过，不提供默认邮箱或默认密码。
- 只配置其中一部分时抛出明确配置错误，避免创建出信息不完整的账号。
- 生产环境检测到任意 `SEED_ADMIN_*` 配置时拒绝执行，避免开发凭据进入生产。
- 管理员种子复用 `UserRepository` 与 `hash_password()`，重复执行保持幂等。
- 如果目标邮箱已存在但不是管理员，拒绝自动提权，避免意外扩大权限。

#### 完成内容

- `Settings` 增加开发管理员种子字段。
- `app.db.seed` 增加 `seed_admin()`，并在主流程中与目录种子一起执行。
- `.env.example` 增加三项种子变量和生产环境使用说明。
- 增加 `apps/api/tests/test_seed.py`，覆盖：
  - 未配置时跳过。
  - 首次创建和重复执行幂等。
  - 配置不完整时拒绝执行。
  - 生产环境设置种子变量时拒绝执行。

#### 验证结果

- 后端完整测试：`11 passed`。
- 后端 Ruff：通过。
- 前端类型检查：通过。
- 前端单元测试：`3 passed`。
- 真实 MySQL 管理端烟测使用临时随机凭据，完成后已清理账号和临时诗词：
  - 管理员种子：`admin_created=True`
  - 登录接口：`200`，角色为 `admin`
  - 创建草稿：通过，`status=draft`
  - 编辑：通过，乐观锁版本从 `1` 更新到 `2`
  - 发布：通过，公开详情可访问
  - 撤回：通过，公开详情返回 `404`
  - 软删除：通过，`status=archived` 且 `deleted_at` 非空
  - 恢复：通过，回到 `draft`，版本号为 `4`
  - 验收清理：临时管理员与临时诗词删除成功

#### 问题与风险

- 当前尚未把长期使用的开发管理员凭据写入本机 `.env`，因此常规种子命令会保持 `admin_created=False`。
- 真实烟测证明接口闭环可用，但不能替代浏览器级交互验收。
- 前端管理页面已经存在，下一轮应验证登录跳转、表单编辑、发布状态和错误提示。

#### 下一步

1. 在本机 `.env` 填写三项 `SEED_ADMIN_*` 配置并重新执行种子命令。
2. 使用开发管理员登录 Vue 管理端，完成浏览器级诗词和目录 CRUD 验收。
3. 确认爬虫目标来源、robots、服务条款、版权与页面结构。
4. 设计抓取任务、原始数据、规范化转换和语料切块表。

### [2026-09-19] 文档治理与开发流程基线

#### 本次目标

- 在继续扩展功能前固定需求、设计、编码、验证和文档更新流程。
- 明确前后端接口、数据库、RAG 实验和项目说明各自的事实源。
- 为后续理解和维护项目提供一份稳定的代码导览。

#### 上下文

- 仓库已有总体规划、前后端契约和持续开发日志，但三者职责存在部分重叠。
- 当前功能正从基础 CRUD 转向语料、切块、检索和问答，变更会同时影响数据库、后端、前端和评估。
- 用户需要能够从文档理解项目整体，同时避免每次继续开发都依赖聊天记录。

#### 做出的决策

- 采用分层文档结构：入口 README、当前项目说明、开发流程、接口契约和追加式开发日志。
- `FRONTEND_BACKEND_CONTRACT.md` 作为接口目标设计的唯一事实源，FastAPI OpenAPI 作为运行时实际结构。
- 跨模块、跨数据库、API 或 RAG 策略的功能，编码前在 `docs/features/` 建立功能设计文档。
- 功能按“需求与验收 -> 影响面 -> 契约 -> 迁移 -> 后端 -> 前端 -> 真实联调 -> 文档回写”推进。
- RAG 改动必须记录语料版本、关键配置、评估指标、失败样例和保留或回退结论。
- 同一阻塞原因连续尝试 3 次仍失败时，停止盲目重试，记录证据并请求必要配合。

#### 完成内容

- 新增 `docs/README.md`，说明文档职责、唯一事实源、变更顺序和阅读入口。
- 新增 `docs/DEVELOPMENT_WORKFLOW.md`，覆盖需求到验收、接口、数据库、RAG、DoD、阻塞处理、环境和 CI 门禁。
- 新增 `docs/PROJECT_GUIDE.md`，说明当前架构、请求流转、数据模型、页面地图、实现状态和代码追踪方式。
- 新增 `docs/features/README.md`，提供跨模块功能设计模板。
- 更新根 `README.md`，加入文档阅读顺序和基础验证命令。
- 更新 `FRONTEND_BACKEND_CONTRACT.md`，明确契约地位、OpenAPI 对账规则和接口变更记录。

#### 验证结果

- 已检查新增文档中的相对链接指向仓库内现有目标。
- 已核对文档中的当前路由、迁移版本、技术栈和实现状态与代码一致。
- 本轮只修改文档，没有修改运行时代码，因此未重复执行后端和前端测试。

#### 问题与风险

- 历史契约篇幅较大，部分早期接口清单仍属于目标设计，需要后续在实际实现时逐项核对 OpenAPI。
- `PROJECT_GUIDE.md` 是当前状态快照，如果功能完成后不回写，会逐渐与代码偏离。
- 功能设计模板不要求所有小修复使用，避免文档流程本身成为额外负担。

#### 下一步

1. 先为 RAG 语料、来源和版本模型编写独立功能设计文档。
2. 在契约中补充来源、导入、切块、索引、问答和评估接口。
3. 设计数据库迁移和数据生命周期，不先接爬虫。
4. 选择开放许可来源，导入小规模真实语料。
5. 完成“poem/line/note 切块 -> 检索 -> 带引用回答 -> 固定评估”的第一个纵向切片。

### [2026-09-19] RAG 语料基础验收与版本链修复

#### 本次目标

- 在真实 MySQL 上执行 `20260919_0003`，验证已有诗词版本回填。
- 为来源、版本、注释和 chunk 增加自动化测试。
- 修复编辑、归档和恢复时版本快照与来源断链的问题。
- 修复公开搜索未匹配朝代以及 `LIKE` 通配符未转义的问题。
- 回写项目说明、功能设计和开发日志。

#### 上下文

- 代码已经包含 `poem_sources`、`poem_versions`、`poem_annotations` 和 `poem_chunks`，但此前只在 SQLite 测试环境中验证过。
- 真实 MySQL 仍停留在 `20260919_0002`。
- 版本快照在无分类或标签时会触发异步 ORM 懒加载，创建诗词可能返回 `500`。
- 前端搜索页说明会匹配朝代，但后端查询此前只覆盖标题、正文、作者、分类和标签。

#### 做出的决定

- 版本快照不再遍历 ORM 关系集合，改为显式查询关联表，避免异步会话中的隐式 I/O。
- 编辑、归档和恢复生成的版本继承该诗词最新来源记录；来源不存在时保持为空。
- 搜索把朝代纳入 `q` 匹配，并对 `%`、`_` 和反斜杠进行转义，防止用户输入被当成通配符。
- `0003` 的已有诗词回填保持 `change_type=backfill`，不伪造历史正文版本。

#### 完成内容

- 新增 `apps/api/tests/test_rag_corpus.py`，覆盖：
  - 创建、编辑、归档和恢复的版本号及 `change_type`。
  - 手工来源记录和内容哈希。
  - 注释与 chunk 的关系、向量元数据和唯一约束。
  - 同一诗词版本号唯一约束。
  - 朝代搜索和 `%`、`_` 通配符转义。
- 修复 `CatalogService` 的快照关联查询和更新、归档、恢复前的 flush。
- 修复 `CatalogService` 的 `source_id` 版本继承。
- 修复 `PoemRepository._filters()` 的朝代匹配和转义。
- 更新 `PROJECT_GUIDE.md` 和 RAG 语料功能设计状态。

#### 验证结果

- 真实 MySQL 迁移：
  - 执行目录：`apps/api`
  - 命令：`..\..\.venv\Scripts\python.exe -m alembic upgrade head`
  - 结果：`20260919_0002 -> 20260919_0003`
  - 当前 revision：`20260919_0003 (head)`
- 回填核对：
  - `poem_sources=0`，尚无导入来源。
  - `poem_versions=6`，全部为 `backfill`。
  - `poem_annotations=0`，`poem_chunks=0`。
  - 快照或内容哈希为空的版本：`0`。
- 新增语料测试：`5 passed`。
- 后端完整测试：`16 passed`，有 2 条第三方测试客户端弃用警告。
- 后端 Ruff：通过。
- 前端类型检查：通过。
- 前端单元测试：`3 passed`。

#### 问题与风险

- `0003` 的回滚尚未在隔离数据库中演练；当前真实库包含种子数据，不能直接回滚。
- 版本快照目前保存结构化 JSON，但还没有版本列表、对比和回滚 API。
- chunk 表和状态已经可用，但结构化切块算法、Embedding 和 Qdrant 索引仍未实现。
- 前端仍保留旧 `samplePoems` 搜索测试代码，属于后续清理项。

#### 下一步

1. 设计并实现 `structural-v1` 切块器，覆盖整首、联句、上下阕和长诗分段。
2. 建立开放许可的小规模真实语料，并通过来源表导入。
3. 先实现 MySQL 可解释检索基线，再接入 Qwen Embedding 和 Qdrant 对比。
4. 建立固定评估问题、金标准证据、Recall@k、MRR 和拒答指标。
5. 在检索和拒答稳定后，再实现带引用生成和最小 LangGraph 条件流程。

### [2026-09-19] `structural-v1` 结构切块器

#### 本次目标

- 在不依赖 MySQL、Embedding 和 Qdrant 的前提下实现可测试的诗词切块器。
- 覆盖短诗整篇、长文本段落、正文行和注释四种边界。
- 明确原文行号、规范化文本、内容哈希和切块策略版本。

#### 上下文

- `poem_chunks` 表和 ORM 已存在，但此前没有任何算法生成 chunk。
- 当前语料没有可靠的韵书、拼音、词牌格律或 Tokenizer 信息。
- 如果直接按固定字符数切分，短诗和联句会被破坏，引用也无法定位原文行。

#### 做出的决策

- 先实现纯函数切块器，输出 `ChunkDraft`，不把数据库事务和向量索引耦合进来。
- 短篇作品保留整篇 `poem` chunk；超长作品优先按空行段落和长度边界切分。
- 每个非空正文行生成 `line` chunk；超长行优先在强标点后切分，再退到弱标点。
- 每条注释生成 `note` chunk，保留 `annotation_id` 和原始行范围。
- 暂不自动识别韵脚、平仄或上下阕；空行只作为可观察的结构边界。
- 暂不估算 Token 数，等待真实 Embedding tokenizer 和输入上限验证。

#### 完成内容

- 新增 `apps/api/app/services/chunking.py`。
- 新增 `AnnotationChunkInput`、`ChunkDraft` 和 `chunk_poem()`。
- 默认上限为 `poem=480`、`line=200`、`note=800` 字符，可通过参数覆盖。
- 保留原文 1-based 行号，CRLF 和空行不会重新编号。
- 新增 `apps/api/app/services/chunk_catalog.py`，从版本快照和已发布注释幂等重建 chunks。
- 新增 `apps/api/scripts/rebuild_chunks.py`，支持全量或指定版本重建。
- 新增 `apps/api/tests/test_chunking.py`，覆盖：
  - 短诗整篇与联句级切块。
  - 长诗空行段落和长度边界。
  - 长行标点优先切分。
  - 注释 ID 与行范围。
  - 多条注释共享连续 note 索引。
  - CRLF、空行、空内容和非法注释范围。
- 新增 `apps/api/tests/test_chunk_catalog.py`，覆盖：
  - 同一版本重复重建保持幂等。
  - 只把 `published` 注释写入 note chunks。
  - 已有 `vector_id` 时拒绝重建并返回稳定错误码。

#### 验证结果

- 切块单元测试：`8 passed`。
- 持久化集成测试：`2 passed`。
- 真实 MySQL 重建：
  - 执行目录：`apps/api`
  - 命令：`..\..\.venv\Scripts\python.exe scripts\rebuild_chunks.py`
  - 结果：`rebuilt_versions=6`，`rebuilt_chunks=21`，`stored_chunks=21`
- 后端完整测试：`26 passed`，有 2 条第三方测试客户端弃用警告。
- 后端 Ruff：通过。

#### 问题与风险

- 发布或导入任务尚未自动调用切块服务，目前需要维护脚本触发。
- 字符上限不是模型 Token 上限，必须在 Qwen Embedding 接入后重新校准。
- 当前没有评估集，不能证明 `structural-v1` 比固定字符切分更准确。
- Qdrant 旧向量清理和重新索引策略尚未定义；已有 `vector_id` 时会主动拒绝重建。

#### 下一步

1. 设计 Qdrant 向量清理和重新索引语义。
2. 把切块接入版本发布或独立导入任务。
3. 准备开放许可的小规模真实语料并导入 `poem_sources`。
4. 建立 20 至 30 个固定评估问题和金标准证据。
5. 先实现 MySQL 可解释检索基线，再接入 Qwen Embedding 和 Qdrant。

### [2026-09-19] 索引运行元数据与并发保护

#### 本次目标

- 为一次切块、Embedding 和向量写入建立可审计的运行记录。
- 保存切块策略、Embedding 模型、维度、向量集合和非敏感配置快照。
- 阻止同一诗词版本同时创建多个待执行或执行中的索引运行。
- 防止 API Key、Token、Cookie 和密码等敏感字段通过运行配置入库。
- 在真实 MySQL 上执行 `20260919_0004` 并完成全量回归。

#### 上下文

- `poem_chunks` 已能保存版本化切块，但切块结果本身不能表达“这次索引使用什么配置、执行到哪个阶段、是否成功”。
- 后续 Worker 重试、Qdrant 对账、模型切换和失败追踪都需要数据库中的运行记录，不能只依赖日志。
- 当前还没有 Worker 租约、超时回收、取消流程和 active index 原子切换。

#### 做出的决定

- 新增 `poem_index_runs`，把可复用文本切块与一次具体索引执行分开建模。
- 状态流固定为 `pending -> running -> succeeded/failed`，阶段流为 `chunk -> embed -> upsert`。
- `create_run()` 对目标 `poem_versions` 行执行 `SELECT ... FOR UPDATE`，在同一事务中检查未结束运行并创建记录。
- 同一版本已有 `pending` 或 `running` 时返回 `409 INDEX_RUN_ALREADY_ACTIVE`，避免重复 Embedding 和重复向量写入。
- `config_snapshot` 入库前递归脱敏；键名包含 `api_key`、`authorization`、`cookie`、`password`、`secret` 或 `token` 时值统一替换为 `[REDACTED]`。
- 索引运行是审计和任务编排记录，不作为检索事实源；检索最终仍以有效 chunks、向量状态和版本可见性为准。
- 暂不定义“当前有效索引”的切换和 Qdrant 清理算法，先等待 Worker 与真实向量链路。

#### 完成内容

- 新增 `apps/api/app/models/index_run.py`，定义 `PoemIndexRun`、`IndexRunStatus` 和 `IndexRunStage`。
- 新增 `apps/api/migrations/versions/20260919_0004_create_poem_index_runs.py`。
- 新增 `apps/api/app/services/index_runs.py`，实现创建、开始、切块完成、Embedding 完成、成功和失败状态转换。
- 新增错误码：
  - `INDEX_RUN_NOT_FOUND`
  - `INDEX_RUN_INVALID_STATUS`
  - `INDEX_RUN_ALREADY_ACTIVE`
- 新增 `apps/api/tests/test_index_runs.py`，覆盖正常生命周期、非法转换、失败记录、活跃运行冲突、配置脱敏和删除级联。
- 新增 `docs/features/20260919-index-run-metadata.md`，记录状态机、并发边界、数据约束、风险和后续任务。
- 更新项目说明、前后端契约和功能设计索引。

#### 验证结果

- 索引运行测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest apps\api\tests\test_index_runs.py -q`
  - 结果：`6 passed`，有 2 条第三方测试客户端弃用警告。
- 后端完整测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest -q`
  - 结果：`33 passed`，有 2 条第三方测试客户端弃用警告。
- 后端静态检查：
  - 执行：`.\.venv\Scripts\python.exe -m ruff check apps\api`
  - 结果：通过。
- 真实 MySQL 迁移：
  - 执行目录：`apps/api`
  - 命令：`..\..\.venv\Scripts\python.exe -m alembic current`
  - 结果：`20260919_0004 (head)`
- 真实 MySQL 数据核对：
  - `poem_versions=6`
  - `poem_chunks=21`
  - `poem_index_runs=0`，尚无 Worker 发起真实索引运行

#### 问题与风险

- 当前没有 Worker 租约，进程崩溃后 `running` 运行可能永久停留，需要后续超时回收。
- 应用层锁只覆盖共享 MySQL 的正常 Service 创建路径，不替代分布式任务租约和独立活动表。
- 当前没有 HTTP 任务接口、取消流程、自动重试和 Qdrant 对账。
- 运行成功不等于线上检索已经原子切换到新索引；active index 语义尚未定义。
- `0004` 已真实升级，但降级会删除运行历史，生产执行前必须确认审计数据保留要求。

#### 下一步

1. 准备开放许可的小规模真实诗词语料并导入 `poem_sources`。
2. 建立 20 至 30 条固定评估问题、标准答案和金标准证据。
3. 实现不依赖模型的 MySQL 可解释检索基线。
4. 实测 Qwen Embedding 的真实模型 ID、维度、协议和限流，再接入 Qdrant。
5. 设计 Worker 租约、超时回收、取消和 active index 切换语义。

### [2026-09-19] MySQL 可解释检索基线

#### 本次目标

- 在接入 Qwen Embedding 和 Qdrant 前，建立不依赖模型的检索对照基线。
- 从当前有效版本的 `poem_chunks` 返回 poem、line 和 note 证据。
- 返回作品、版本、作者、朝代、行号、注释类型、切块策略、得分和命中原因。
- 保证草稿、软删除、旧版本、失效注释和 disabled chunks 不会被检索。

#### 上下文

- `poem_chunks` 已有 21 个真实库 chunks，但此前没有公开检索入口。
- 直接进入向量检索会混淆问题来源：无法判断失败来自切块、词法召回、Embedding 还是生成。
- 现有 `GET /api/v1/search` 只返回整首作品的目录结果，不能表达具体证据和出处。

#### 做出的决定

- 新增独立的 `GET /api/v1/search/evidence`，不修改原有目录搜索契约。
- 策略命名为 `lexical-baseline-v1`，使用归一化后的 `LIKE` 做词法召回。
- 当前允许 `pending` 和 `ready` chunks；Embedding 接入后再决定是否只查 `ready`。
- note chunk 必须关联 `published` 注释，正文 chunk 不需要注释。
- 返回 `score` 和 `match_types`，但明确这不是最终相关性模型，也不声称准确率提升。
- 暂不启用 MySQL ngram FULLTEXT、中文分词、Qwen、Qdrant 或 LangGraph。

#### 完成内容

- 新增 `app/repositories/chunks.py`，联查作品、当前版本、作者、朝代和注释。
- 新增 `app/schemas/retrieval.py`，定义 `RetrievalEvidence`。
- 新增 `app/services/retrieval.py`，实现召回、评分、排序和序列化。
- 在 `app/api/deps.py` 增加 `get_retrieval_service()`。
- 在 `app/api/v1/search.py` 增加证据检索路由和参数校验。
- 新增 `apps/api/tests/test_retrieval.py`，覆盖 line、poem、note、过滤、草稿、软删除、旧版本、disabled chunk、通配符和空白查询。
- 新增 `docs/features/20260919-mysql-retrieval-baseline.md`，并更新文档索引、前后端契约和项目说明。

#### 验证结果

- 新检索测试：`3 passed`。
- 后端完整测试：`36 passed`，有 2 条第三方测试客户端弃用警告。
- 后端 Ruff：通过。
- 真实 MySQL 服务级烟测：
  - 查询“明月”：`candidate_count=8`，Top-5 命中《静夜思》和《水调歌头·明月几时有》的 line/poem 证据。
  - `granularity=line` 过滤：只返回 line chunks。
- OpenAPI 对账：
  - `/api/v1/search/evidence` 存在 `GET` 操作。
  - 参数包含 `q`、`limit`、`granularity`、`author_id`、`dynasty_id`。
  - 响应声明包含 `200` 和 `422`。

#### 问题与风险

- `LIKE` 在大语料上会退化为扫描，当前只适合作为小规模基线。
- 标题、作者和朝代命中会给同一作品的多个 chunks 相同元数据分，可能产生重复，需要后续聚合或 Rerank。
- 真实库 chunks 当前仍为 `pending`；向量化后需要重新定义线上检索是否允许降级到 `pending`。
- 当前没有固定评估问题和金标准证据，因此不能比较 Recall@k、MRR 或问答准确率。
- `8000` 端口上的旧 FastAPI 进程尚未加载新路由；已通过当前应用对象核对 OpenAPI，并在服务层完成真实库烟测。

#### 下一步

1. 准备开放许可的小规模真实诗词语料，导入 `poem_sources` 并完成清洗和来源记录。
2. 建立 20 至 30 条固定评估问题、标准答案和金标准证据。
3. 实测 Qwen Embedding 的模型 ID、维度、协议和限流。
4. 接入 Qdrant，并与 `lexical-baseline-v1` 在相同评估集上比较。
5. 根据评估结果设计 Sparse、RRF、Rerank 和最小 LangGraph 问答链路。

### [2026-09-19] 检索评估基线与自然语言失败分析

#### 本次目标

- 建立可复现、与数据库自增 ID 解耦的检索评估集。
- 在真实 MySQL 上记录 `lexical-baseline-v1` 的 Top-5 指标。
- 用失败样例判断后续查询改写、Dense、混合检索和 Rerank 的必要性。
- 确保评估器复用线上 `RetrievalService`，避免评估与真实检索实现漂移。

#### 上下文

- `lexical-baseline-v1` 已完成接口和服务层烟测，但此前没有固定问题、金标准证据和统一指标。
- 如果直接进入 Qwen Embedding 和 Qdrant，只能得到“看起来更相关”的演示，无法证明改善来自哪里。
- 当前真实语料仍只有 6 首种子作品，评估结果只能作为工程基线，不能冒充最终语料规模结论。

#### 做出的决定

- 金标准使用标题、作者、朝代、粒度、文本片段和行号选择器，不写 `poem_id` 或 `chunk_id`。
- 数据集首版保存为 `data/eval/retrieval_lexical_v1.json`，暂不新增数据库表。
- 指标包含 Recall@k、MRR、Hit Rate、拒答准确率、有答案无结果率、平均延迟和 P95 延迟。
- 报告保留分类指标、失败样本 ID 和完整召回快照，不删除负结果。
- 评估器通过 `RetrievalSearchPort` 依赖检索能力；真实运行注入 `RetrievalService`，测试注入 Fake。
- 后续 Qwen Embedding、Qdrant、查询改写、RRF 和 Rerank 必须使用同一数据集与词法基线比较。

#### 完成内容

- 新增 `apps/api/app/schemas/evaluation.py`。
- 新增 `apps/api/app/evaluation/retrieval.py`。
- 新增 `apps/api/scripts/evaluate_retrieval.py`。
- 新增 `apps/api/tests/test_retrieval_evaluation.py`。
- 新增 `data/eval/retrieval_lexical_v1.json`，共 27 条样本：
  - 23 条有答案。
  - 4 条应拒答。
  - 覆盖精确引用、短语、标题、作者、朝代、多证据、自然语言和无答案。
- 新增 `docs/features/20260919-retrieval-evaluation.md`，并更新功能索引、项目说明、接口契约和 README。

#### 验证结果

- 定向测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest apps\api\tests\test_retrieval_evaluation.py -q`
  - 结果：`2 passed`。
- 后端完整测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest -q`
  - 结果：`38 passed`，有 2 条第三方测试客户端弃用警告。
- 后端静态检查：
  - 执行：`.\.venv\Scripts\python.exe -m ruff check apps\api`
  - 结果：通过。
- 真实 MySQL Top-5 评估：
  - 命令：`.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py --top-k 5`
  - 样本：27，通过 24，通过率 `0.888889`。
  - `Recall@5=0.869565`，`MRR=0.869565`，`Hit Rate@5=0.869565`。
  - 拒答准确率 `1.0`，有答案无结果率 `0.130435`。
  - 平均延迟 `3.297 ms`，P95 `3.218 ms`。
- 分类结果：
  - 精确引用、短语、标题、作者、朝代和多证据：全部通过。
  - 自然语言：`0.0`，3 条全部失败。
  - 无答案：全部正确拒答。

#### 问题与风险

- 评估集只覆盖 6 首种子作品，不能代表开放许可大语料的真实难度。
- 当前失败集中在现代自然语言到作者、标题、主题和意象的语义映射，正是后续查询改写与向量检索要解决的问题。
- `LIKE` 延迟只适用于小规模语料，不能把当前毫秒级结果外推为生产性能。
- 还没有答案生成、引用准确率和忠实度指标，RAG 评估目前只覆盖检索层。
- 当前 `8000` 端口上的旧 FastAPI 进程未加载 `/search/evidence`；本轮评估通过服务层执行，不依赖旧进程。

#### 下一步

1. 选择开放许可的真实诗词来源，记录许可、来源 URL、外部 ID 和原始载荷。
2. 扩展语料后复核现有金标准，新增数据集版本，不篡改历史版本。
3. 实现 Qwen Embedding Provider，并用 Fake 测试批处理、维度、错误和重试边界。
4. 接入 Qdrant 并保存 chunk 与 vector 的可追踪映射。
5. 用同一评估集比较 Dense、混合检索、查询改写和 Rerank 的增益、延迟与成本。

### [2026-09-19] 开放许可结构化语料导入

#### 本次目标

- 建立不依赖爬虫和 HTTP 任务接口的结构化语料导入链路。
- 用版本化 JSON 统一承接人工整理、文件导入和后续爬虫输出。
- 保证重复导入幂等、内容变化可追溯、坏记录不阻断整批导入。
- 在真实语料接入前先验证来源、许可、版本和注释的写入语义。

#### 上下文

- `poem_sources`、`poem_versions`、`poem_annotations` 和 `poem_chunks` 已具备基础结构，但此前没有批量导入入口。
- 直接编写网站爬虫会把页面解析、站点规则、去重、版本和发布逻辑耦合在一起，也难以用固定测试稳定验证。
- 当前真实语料仍只有种子作品，下一步需要开放许可来源，但来源许可和字段质量必须先被记录和审核。

#### 做出的决定

- 先实现结构化 JSON 导入，爬虫后续只负责获取和初步解析，并产出相同 JSON。
- 使用 `poem_sources.source_key + external_id` 作为幂等键，复用现有唯一约束，不新增导入批次表。
- 每条记录使用 savepoint 隔离并独立提交；单条失败写入报告，后续记录继续执行。
- 新记录默认保存为草稿；`publish=true` 可以发布，`publish=false` 不撤回已经发布的作品。
- 内容或受管元数据变化时递增版本号并创建 `change_type=import` 快照，旧版本和旧注释保留。
- `raw_payload`、来源 URL、许可说明、内容哈希、抓取时间和导入时间随来源记录保存。
- 标签按 NFKC + casefold 去重，单项限制为 `1..80` 字符，单条最多 30 个。
- 首版只提供 CLI，不提前实现上传接口、导入任务、Worker、批次审计和 HTTP 错误脱敏。

#### 完成内容

- 新增 `apps/api/app/schemas/corpus_import.py`。
- 新增 `apps/api/app/services/corpus_import.py`。
- 新增 `apps/api/scripts/import_corpus.py`，支持：
  - `--input`
  - `--report`
  - `--dry-run`
  - `--rebuild-chunks`
- 新增 `apps/api/tests/test_corpus_import.py`，覆盖创建、幂等、更新版本、发布状态、坏记录隔离、重复外部 ID、标签边界和注释范围。
- 开放并复用 `CatalogService` 的来源、分类、标签和版本记录能力。
- 新增 `data/import/example_corpus_v1.json`，明确标注为格式示例，不作为生产语料。
- 新增 `docs/features/20260919-open-licensed-corpus-import.md`，记录契约、数据语义、风险和后续任务。
- 更新项目说明、前后端契约、功能文档索引和 README。

#### 验证结果

- 导入专项测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest apps\api\tests\test_corpus_import.py -q`
  - 结果：`6 passed`，有 2 条第三方测试客户端弃用警告。
- 后端完整测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest -q`
  - 结果：`44 passed`，有 2 条第三方测试客户端弃用警告。
- 后端静态检查：
  - 执行：`.\.venv\Scripts\python.exe -m ruff check apps\api`
  - 结果：通过。
- CLI 参数检查：
  - 执行：`.\.venv\Scripts\python.exe apps\api\scripts\import_corpus.py --help`
  - 结果：四个参数均可正常解析。
- 示例数据预检：
  - 执行：`.\.venv\Scripts\python.exe apps\api\scripts\import_corpus.py --input data\import\example_corpus_v1.json --dry-run`
  - 结果：`dry_run dataset_version=example-corpus-v1 source_key=example-import-format records=1`
- 本切片没有新增迁移，也没有向真实 MySQL 执行正式导入。

#### 问题与风险

- 当前报告会保存异常字符串；未来暴露为 HTTP API 前必须做错误分类和脱敏。
- 作者姓名按全局规范化姓名匹配，无法区分同名异人；已有作者也不会因导入记录自动校正朝代关系。
- 当前没有导入批次表，不能按一次 CLI 执行统一回滚；重复执行依赖来源幂等键续跑。
- `raw_payload` 可能保存来源隐私或未清洗字段，正式导入前必须限制内容范围。
- 示例数据集只验证格式，不代表已选定开放许可真实来源，也不代表已完成大规模语料清洗。

#### 下一步

1. 选择开放许可的真实诗词来源，记录来源 URL、许可、外部 ID 和原始载荷。
2. 先小规模导入并核对作者、朝代、分类、标签、版本和注释，不直接全量爬取。
3. 扩展语料后复核现有 27 条检索金标准，新增数据集版本，不篡改历史基线。
4. 实现 Qwen Embedding Provider，并用 Fake 测试批处理、维度、错误和重试边界。
5. 接入 Qdrant 后，用同一评估集比较 Dense、混合检索、查询改写和 Rerank 的增益、延迟与成本。

### [2026-09-19] Qwen Embedding Provider

#### 本次目标

- 在接入 Qdrant 前先建立可替换的 Embedding Provider 边界。
- 支持批量、维度、超时、有限重试和供应商响应校验。
- 让单元测试使用 Mock HTTP Transport，不依赖真实网络和 API Key。
- 将模型配置和敏感信息从索引业务逻辑中隔离。

#### 上下文

- 当前 RAG 语料已经有 21 个真实库 chunks，但还没有生成向量。
- 直接把 DashScope SDK 或 HTTP 细节写入索引 Service，会让测试、模型替换和错误定位耦合。
- 真实模型 ID、默认维度、上下文限制、批量和限流尚未通过账号实测，不能把未验证参数写成业务常量。

#### 做出的决定

- 定义 `EmbeddingProvider` 协议，索引编排只依赖协议，不依赖 DashScope SDK。
- 首版使用 DashScope OpenAI-compatible `/embeddings` 协议和通用 `httpx`。
- 模型 ID、维度、批量、超时、最大重试和退避基数全部配置化。
- 只重试网络错误、`408`、`429` 和 `5xx`；鉴权、参数和资源错误直接失败。
- 返回结果按 `index` 重排，并校验数量、索引、空向量和维度一致性。
- 维度允许为空以适配模型默认值，但正式写入索引前必须确认并锁定。
- 空 `QWEN_EMBEDDING_DIMENSION` 规范化为 `None`，保证 `.env.example` 可以直接复制启动。
- 当前只完成 Provider，不提前写 `poem_chunks.vector_id` 或 Qdrant 数据。

#### 完成内容

- 新增 `apps/api/app/ai/providers/embedding.py`。
- 新增 `apps/api/app/ai/providers/qwen_embedding.py`。
- 新增 `apps/api/app/ai/providers/__init__.py`。
- 新增 `apps/api/tests/test_qwen_embedding.py`，覆盖批量拆分、乱序响应、重试、不可重试错误、数量/维度异常、空输入和配置映射。
- 在 `Settings` 中新增 Qwen Embedding 配置，并修正空维度解析。
- 在 `.env.example` 中加入模型、维度、批量、超时、重试和退避配置。
- 新增 `docs/features/20260919-qwen-embedding-provider.md`，更新项目说明、契约、功能索引和 README。

#### 验证结果

- Provider 专项测试：
  - 执行：`.\.venv\Scripts\python.exe -m pytest apps\api\tests\test_qwen_embedding.py -q`
  - 结果：`8 passed`，有 2 条第三方测试客户端弃用警告。
- 后端静态检查：
  - 执行：`.\.venv\Scripts\python.exe -m ruff check apps\api`
  - 结果：通过。
- 类型检查：
  - 执行：`.\.venv\Scripts\python.exe -m mypy apps\api\app\ai apps\api\app\core\config.py`
  - 结果：通过。
- 空维度配置：
  - 环境变量 `QWEN_EMBEDDING_DIMENSION=` 解析为 `None`。
- 本切片没有调用真实 DashScope API，没有新增迁移，没有修改 HTTP 接口。

#### 问题与风险

- `text-embedding-v4` 的默认维度、上下文上限、批量上限、限流和错误格式尚未通过真实账号验证。
- 当前重试没有抖动、并发限制或熔断，高并发下可能放大供应商限流。
- 还没有把 Provider 接到 chunks、索引运行和 Qdrant，不能把 Provider 测试通过解释为向量检索已经可用。
- 跨模型维度兼容和向量重建策略尚未实现。

#### 下一步

1. 用真实 DashScope 小规模请求核对模型 ID、维度、批量、限流和错误格式。
2. 实现 chunks -> Embedding -> Qdrant upsert 的最小索引 Service。
3. 在 `poem_chunks` 中记录 `vector_id`、模型和维度，并处理重复索引冲突。
4. 实现 Dense-only 检索，与 `lexical-baseline-v1` 使用同一 27 条评估集对比。
5. 根据评估结果再决定 Sparse、RRF、Rerank 和查询改写。

### [2026-09-19] Qdrant 向量存储与最小索引闭环

#### 本次目标

- 把已持久化的 `structural-v1` chunks 通过 Embedding Provider 生成向量并写入 Qdrant。
- 用端口隔离 Qdrant SDK，保证索引编排可以依赖 Fake 进行无网络测试。
- 保存 chunk、模型、维度和 Qdrant point ID 的可追踪映射。
- 对数量、维度、Collection 配置、重复索引和跨库失败做显式处理。

#### 上下文

- 已有 21 个真实库 pending chunks、Qwen Embedding Provider、索引运行元数据和词法检索基线。
- 直接进入 Dense 检索前，必须先验证向量生成、写入和数据库回写是否形成闭环。
- MySQL 与 Qdrant 无法在一个事务内提交，因此需要明确的失败补偿和后续对账边界。

#### 做出的决定

- 定义 `VectorStorePort`，业务 Service 不直接依赖 Qdrant SDK 类型。
- Qdrant 固定使用 `dense` named vector，为后续 Sparse 或多种向量保留边界。
- point ID 使用版本、粒度、策略、序号和内容哈希生成 UUID5。
- Qdrant payload 只保存定位和过滤元数据，不保存完整正文。
- 已有任意 `vector_id` 时拒绝直接重建，避免在未清理旧向量前产生歧义。
- upsert 失败不做数据库回写；数据库回写失败时尽力删除本次已写入的点。
- 当前先实现同步最小闭环，不提前引入 Worker、队列和 active index。

#### 完成内容

- 新增 `app/ai/providers/vector_store.py` 和 `app/ai/providers/qdrant.py`。
- 新增 `app/services/indexing.py`，实现 chunks -> Embedding -> Qdrant -> MySQL 回写。
- 扩展 `ChunkRepository`，增加可索引查询、`vector_id`、模型和维度回写。
- 扩展 `IndexRunService.mark_embeddings_ready()`，支持实际维度校验。
- 新增 `EMBEDDING_PROVIDER_ERROR` 和 `VECTOR_STORE_ERROR`。
- 增加 `qdrant-client` 依赖和 Qdrant 配置项。
- 新增 `test_indexing.py` 和 `test_qdrant_vector_store.py`，覆盖成功、异常、补偿和重复索引。
- 新增 `docs/features/20260919-qdrant-vector-store.md`，并更新项目说明、契约、功能索引和 README。

#### 验证结果

- 索引与适配器专项测试：`21 passed`。
- 后端完整测试：`65 passed`，有 3 条第三方弃用或连接警告。
- 后端静态检查：Ruff 通过。
- 类型检查：AI、索引 Service、chunk 仓储和请求上下文 mypy 通过。
- 本机 `127.0.0.1:6333` 未启动，真实 Qdrant Collection、upsert 和 delete 尚未联调。
- 本切片没有调用真实 DashScope API，没有新增迁移，没有修改 HTTP 接口。

#### 问题与风险

- MySQL commit 与 Qdrant upsert 不能原子提交；当前补偿无法覆盖进程崩溃窗口。
- 同步索引可能长时间占用请求，正式任务化前需要 Worker、租约、超时和取消。
- 旧向量清理、active index 切换和跨库对账尚未实现。
- 真实 Embedding 维度、批量和限流尚未验证，Collection 一旦建立就受维度约束。

#### 下一步

1. 启动真实 Qdrant，执行 Collection 创建、维度校验、upsert 和 delete 烟测。
2. 用真实 DashScope 小规模请求核对 Qwen Embedding 模型 ID、维度、批量和限流。
3. 实现 Dense-only 检索，使用相同 27 条评估集与 `lexical-baseline-v1` 对比。
4. 根据评估结果设计 Sparse、RRF、Rerank 和最小 LangGraph 问答链路。
5. 设计 Worker、索引对账、旧向量清理和 active index 切换语义。

### [2026-09-19] 内部 Dense 检索与 MySQL 可见性回查

#### 本次目标

- 在已有 chunks -> Qwen Embedding -> Qdrant upsert 闭环之上实现可测试的 Dense 检索。
- 让 Qdrant 负责向量召回，让 MySQL 继续负责作品权限、发布状态、当前版本和正文事实。
- 支持粒度、作者、朝代和切块策略过滤，并复用现有 `RetrievalEvidence` 输出结构。
- 让离线评估脚本可以在 `lexical` 与 `dense` 两种策略之间切换。

#### 上下文

- 真实库已有 21 个 pending chunks，Qdrant 最小索引闭环和词法评估基线已经实现。
- 直接把 Qdrant 返回结果作为最终证据会绕过作品发布状态、软删除、旧版本和注释审核。
- 在切换公开接口前，需要先证明 Dense Service 的排序、过滤、失效数据回查和错误映射。

#### 做出的决定

- 新增 `VectorSearchRequest`、`VectorSearchHit` 和 `VectorStorePort.search()`，不让业务 Service 依赖 Qdrant SDK 类型。
- `DenseRetrievalService` 先调用 Qwen Embedding 生成查询向量，再按候选放大倍数查询 Qdrant。
- Qdrant payload 只用于过滤和召回定位；最终证据统一按 `vector_id` 回查 MySQL。
- MySQL 回查必须满足 `ready` chunk、已发布且未软删除作品、当前版本和已发布注释等条件。
- Dense 策略命名为 `dense-baseline-v1`，输出 `match_types=["dense_similarity"]`。
- 当前不新增 HTTP 参数，不把公开 `/api/v1/search/evidence` 从词法策略切换到 Dense。
- 先用同一 27 条评估集比较，再决定是否引入混合检索、RRF 或 Rerank。

#### 完成内容

- 扩展 `app/ai/providers/vector_store.py`，增加检索请求、命中和端口方法。
- 扩展 `app/ai/providers/qdrant.py`，实现 `query_points()`、named vector 查询、过滤器和异常包装。
- 扩展 `ChunkRepository`，增加按 `vector_id` 回查公开可见 chunk 的查询。
- 新增 `app/services/dense_retrieval.py`，实现查询向量 -> Qdrant -> MySQL -> `RetrievalEvidence`。
- 扩展 `apps/api/scripts/evaluate_retrieval.py`，增加 `--strategy lexical|dense`。
- 新增 `test_dense_retrieval.py` 和 Qdrant 查询测试，覆盖排序、过滤、草稿注释、旧版本、空查询和 Provider 错误。
- 新增 `docs/features/20260919-dense-retrieval.md`，并更新功能索引、项目说明、接口契约和 README。

#### 验证结果

- 后端完整测试：`72 passed`，有 3 条第三方弃用或连接警告。
- Dense 与 Qdrant 专项测试：`15 passed`。
- 后端静态检查：Ruff 通过。
- 类型检查：AI、Dense Service、chunk 仓储和评估脚本 mypy 通过。
- 真实 Qdrant 未启动，真实 DashScope/Qwen 未调用，因此尚未产生真实 Dense 评估指标。
- 本切片没有新增迁移，没有修改公开 HTTP 接口。

#### 问题与风险

- Qdrant 召回结果可能包含已删除、已撤回、旧版本或已失效注释的向量，当前依赖 MySQL 回查丢弃，尚需对账和清理。
- 候选放大倍数固定为 5、最大 200；需要真实语料评估延迟、召回和过滤后的截断效果。
- 余弦分数会限制到 `[0, 1]`；如果后续切换 `Dot` 距离，分数语义需要重新定义。
- 当前查询没有改写、Sparse 召回、RRF 或 Rerank，Dense 效果不能提前宣称优于词法基线。

#### 下一步

1. 启动真实 Qdrant，完成 Collection、upsert、query 和 delete 联调。
2. 用真实 Qwen Embedding 对当前 chunks 建索引，执行 `--strategy dense --top-k 5`。
3. 记录 Dense 与 `lexical-baseline-v1` 的 Recall@5、MRR、拒答、延迟和失败样例。
4. 根据评估结果决定查询改写、Sparse、RRF、Rerank 和公开 HTTP 切换。
5. 设计旧向量清理、active index 切换和 MySQL/Qdrant 对账。

### [2026-09-19] 内部 Hybrid RRF 检索

#### 本次目标

- 在词法基线和 Dense 检索之上实现可测试的混合召回基线。
- 避免直接相加规则分数和向量相似度，使用排名融合保留两路优势。
- 同一 chunk 被两路命中时只返回一次，并保留来源匹配类型。
- 让离线评估脚本支持 `--strategy hybrid`，继续使用同一 27 条评估集。

#### 上下文

- `lexical-baseline-v1` 在精确引用、短语和结构化查询上表现稳定，但三条自然语言样本全部失败。
- `dense-baseline-v1` 已完成内部 Service 和 Fake 测试，但真实 Qdrant、Qwen 和同集指标尚未完成。
- 两个检索分支共享同一个 `AsyncSession`，第一版不能并发调用。
- 在真实联调前，不能宣称 Hybrid 优于任何单路基线。

#### 做出的决定

- 新增 `HybridRetrievalService` 和策略名 `hybrid-rrf-v1`。
- 使用 Reciprocal Rank Fusion，初始 `rank_constant=60`，不直接比较异构原始分数。
- 两路各取 `limit * 5`、最多 200 个候选；按 `chunk_id` 去重。
- 排序使用 RRF 分数降序、最佳源排名升序、`chunk_id` 升序，保证同分结果稳定。
- 输出分数按两路都排第一的理论上限归一化到 `[0, 1]`，不改 `RetrievalEvidence` Schema。
- 任一分支失败即整体失败，避免把 Qdrant、Embedding 或数据库故障误判为融合效果。
- 公开 `/api/v1/search/evidence` 继续使用 `lexical-baseline-v1`。

#### 完成内容

- 新增 `apps/api/app/services/hybrid_retrieval.py`。
- 新增 `apps/api/tests/test_hybrid_retrieval.py`。
- 扩展 `apps/api/scripts/evaluate_retrieval.py`，增加 `--strategy hybrid`。
- 新增 `docs/features/20260919-hybrid-rrf-retrieval.md`。
- 更新功能索引、项目说明、接口契约和 README。

#### 验证结果

- Hybrid 专项测试：`5 passed`。
- 后端完整测试：`77 passed`，有 3 条第三方弃用或连接警告。
- 后端静态检查：Ruff 通过。
- 类型检查：AI、词法检索、Dense、Hybrid、chunk 仓储和评估脚本 mypy 通过。
- 真实 Qdrant 未启动，真实 DashScope/Qwen 未调用，因此尚未产生 Hybrid 真实指标。
- 本切片没有新增迁移，没有修改公开 HTTP 接口。

#### 问题与风险

- 两路顺序执行会增加延迟，真实 Embedding 和 Qdrant 网络调用成本尚未测量。
- 固定 `rank_constant=60` 和等权融合尚未根据真实语料调参。
- 分支失败会直接失败，正式切换前需要超时、降级、熔断和监控。
- RRF 归一化上限基于当前两路等权假设；增加分支或权重后必须重新定义。
- 当前没有 Sparse/BM25、Rerank 和查询改写，不能把 Hybrid 当作最终问答检索策略。

#### 下一步

1. 启动真实 Qdrant，完成 Collection、upsert、query 和 delete 联调。
2. 用真实 Qwen Embedding 对当前 chunks 建索引，执行 `--strategy dense --top-k 5`。
3. 在同一环境执行 `--strategy hybrid --top-k 5`，与词法和 Dense 比较。
4. 记录 Recall@5、MRR、拒答、延迟、成本和失败样例。
5. 根据真实结果决定 Sparse、Rerank、查询改写和公开 HTTP 切换。

### [2026-09-19] 查询改写与多查询 RRF 检索

#### 本次目标

- 修复词法基线上三条现代自然语言查询全部失败的问题。
- 先建立不依赖 LLM、Qdrant 和 Qwen 的确定性查询理解基线。
- 保留原查询的精确匹配能力，用多路召回和 RRF 融合提升自然语言召回。
- 在相同 27 条评估集和 6 首种子语料上记录真实 MySQL 对比，不修改公开 HTTP。

#### 上下文

- `lexical-baseline-v1` 在精确引用、短语、标题、作者、朝代和多证据类别上稳定，但
  `李白写月亮的诗句`、`苏轼关于中秋的词` 和 `表达思乡情绪的诗句` 全部失败。
- `dense-baseline-v1` 和 `hybrid-rrf-v1` 已完成内部 Service，但真实 Qdrant 和
  DashScope/Qwen 尚未联调，无法立即判断语义召回的真实增益。
- 直接使用 LLM 改写会引入模型、提示词、超时和输出校验变量，不利于先定位查询理解
  本身是否有效。

#### 做出的决定

- 新增 `QueryRewrite`、`QueryRewriter` 和 `LexiconQueryRewriter`，把改写策略与检索
  执行解耦。
- 首版只覆盖月亮、思乡、中秋和已知作者实体；只有检测到诗词意图词时才应用概念扩展，
  避免普通单字“月”被过度解释。
- 原查询始终参与召回，改写变体只作为补充，防止破坏精确引用和短语匹配。
- 新增 `expanded-lexical-v1`，每个变体分别召回，按 `chunk_id` 去重后使用
  `1 / (60 + rank)` 做 RRF 融合。
- 排序固定为 RRF 分数降序、最佳源排名升序和 `chunk_id` 升序，分数归一化到
  `[0, 1]`，匹配类型追加 `query_expansion` 和 `rrf_fusion`。
- 任一子查询失败即整体失败，不返回部分融合结果。
- 公开 `GET /api/v1/search/evidence` 继续使用 `lexical-baseline-v1`；新策略只供内部
  Service、测试和离线评估使用。

#### 完成内容

- 新增 `apps/api/app/services/query_expansion.py`。
- 新增 `apps/api/app/schemas/query_expansion.py` 和
  `data/query_expansion/lexicon_v1.json`，把词典从代码常量改为可版本化、加载时校验的
  数据配置。
- 新增 `apps/api/tests/test_query_expansion.py`，覆盖词典改写、实体识别、变体去重、
  RRF 融合、过滤透传、空查询、默认词典加载、重复项拒绝和自定义词典注入。
- 扩展 `apps/api/scripts/evaluate_retrieval.py`，增加 `--strategy expanded`。
- 新增 `docs/features/20260919-query-expansion-retrieval.md`。
- 更新功能索引、项目说明、前后端契约、检索评估文档和 README。

#### 验证结果

- 查询改写专项测试：`8 passed`。
- 后端完整测试：`85 passed`，有 3 条第三方弃用或连接警告；Ruff 和 mypy 通过。
- 相关回归测试：Hybrid 与 Dense 共 `10 passed`。
- 真实 MySQL `lexical-baseline-v1`：`24/27`，Recall@5 `0.869565`，
  MRR `0.869565`，平均延迟 `2.542 ms`。
- 真实 MySQL `expanded-lexical-v1`：`27/27`，Recall@5 `1.000000`，
  MRR `0.978261`，平均延迟 `3.769 ms`。
- 三条自然语言样本全部通过，精确引用、短语、标题、作者、朝代、多证据和拒答类别
  均未回退。
- 本切片没有新增迁移，没有调用真实 DashScope/Qwen，也没有修改公开 HTTP 接口。

#### 问题与风险

- 结果只覆盖当前 6 首种子作品，不能外推为开放语料或生产准确率。
- 词典已外置为 JSON，但仍只覆盖两条概念规则和 6 位作者，无法代表真实意象、典故和
  别名分布；当前也没有在线审核、数据库版本和热更新机制。
- 多路查询顺序复用同一个 `AsyncSession`，增加数据库调用次数和平均延迟；高并发下
  需要缓存、批量查询或独立读连接优化。
- RRF 等权融合和 `rank_constant=60` 尚未在扩展语料上调参，宽泛扩展词可能放大误召回。
- Dense、Hybrid 和 Rerank 尚未在同一真实模型环境中完成联调，不能比较最终策略优劣。

#### 下一步

1. 为词典增加来源、审批状态和数据库管理能力，并建立变更后的自动回归。
2. 扩展开放许可真实语料，复核现有金标准并新增数据集版本。
3. 启动真实 Qdrant 和 DashScope/Qwen，执行 Dense、Hybrid 与查询改写的同集对比。
4. 评估 LLM 查询改写相对规则改写的增益、延迟和成本。
5. 根据真实指标决定 Sparse、Rerank 和公开 HTTP 策略切换。

### [2026-09-19] 真实 Qdrant 联调与向量链路阻塞核对

#### 本次目标

- 启动项目专用 Qdrant，验证现有适配器不只通过 Fake 测试。
- 用确定性向量覆盖 Collection 创建、维度校验、upsert、过滤检索和删除。
- 在不污染正式 `poem_chunks_v1` 的前提下执行真实烟测并清理测试数据。
- 核对真实 Qwen Embedding 是否具备继续完成 Dense/Hybrid 评估的条件。

#### 上下文

- Qdrant 适配器、最小索引闭环、Dense Service 和 Hybrid RRF 已实现并通过 Fake 测试。
- 真实 MySQL 有 6 首种子作品、6 个版本和 21 个 `pending` chunks；没有
  `vector_id`，也没有索引运行记录。
- DashScope Key 已配置，模型为 `text-embedding-v4`，但 `QWEN_EMBEDDING_DIMENSION`
  尚未设置，真实模型维度尚未确认。

#### 做出的决定

- 使用项目专用容器 `poem-qdrant` 和命名卷 `poem_qdrant_data`，端口映射为 `6333/6334`。
- 新增 `smoke_qdrant.py`，只接受 Collection 前缀，实际名称始终附加随机后缀，
  并在 `finally` 中删除测试 Collection。
- 新增 `smoke_qwen_embedding.py`，只输出模型、配置维度、实际维度和向量范数，
  不输出向量内容或密钥。
- 在真实 Qwen 调用成功前，不索引 21 个 chunks，不切换公开 HTTP，也不声称
  Dense 或 Hybrid 有指标增益。

#### 完成内容

- 拉取并启动 Qdrant `1.19.1`，REST API `http://127.0.0.1:6333` 正常响应。
- 新增 `apps/api/scripts/smoke_qdrant.py`。
- 新增 `apps/api/scripts/smoke_qwen_embedding.py`。
- 更新 README、项目说明、前后端契约、Qdrant/Dense/Hybrid 功能文档。

#### 验证结果

- Qdrant 真实烟测通过：临时 Collection 创建、维度不匹配拒绝、upsert、
  过滤检索和删除均成功，测试 Collection 已清理。
- 后端完整测试：`85 passed`，有 3 条第三方弃用或连接警告。
- Ruff：通过。
- 相关模块 mypy：AI Provider、索引、Dense、Qdrant 烟测和 Qwen 烟测通过。
- 真实 MySQL 只读核对：`poems=6`、`versions=6`、`chunks=21`、
  `chunks_with_vector=0`、`index_runs=0`。
- 真实 MySQL `lexical-baseline-v1` 复核：`24/27`，Recall@5 `0.869565`，
  MRR `0.869565`，平均延迟 `3.098 ms`；报告已保存到
  `data/eval/reports/retrieval_lexical_baseline_v1_20260919.json`。
- 真实 MySQL `expanded-lexical-v1` 复核：`27/27`，Recall@5 `1.000000`，
  MRR `0.978261`，平均延迟 `3.445 ms`；报告已保存到
  `data/eval/reports/retrieval_expanded_lexical_v1_20260919.json`。
- 真实 Qwen 烟测未完成：沙箱内请求返回网络失败；连续三次外网审批均遇到自动审核
  服务临时故障，没有执行，因此不能据此判断 Key、模型或账号是否有效。

#### 问题与风险

- Qdrant 容器和命名卷是本地开发依赖，尚未形成项目内 Docker Compose。
- 真实模型维度未确认前不能建立正式 Collection 的固定维度契约。
- 21 个 chunks 仍未索引，Dense 和 Hybrid 只有 Fake 测试与词法/查询改写基线，
  没有真实向量指标。
- 全量 mypy 当前仍有项目既有错误，不在本次切片中扩大修改范围。

#### 下一步

1. 由用户手动执行或待网络审批恢复后执行
   `smoke_qwen_embedding.py --text 明月`，记录模型和维度。
2. 将确认后的维度写入本地 `.env`，再执行 21 个 chunks 的真实索引。
3. 依次执行 lexical、expanded、dense、hybrid 的同集评估并保存报告。
4. 根据真实指标决定是否切换公开 HTTP，以及是否需要 Rerank 或更细的意象处理。

### [2026-09-20] 在线问答与 SSE 闭环

#### 本次目标

- 把已经实现的检索和模型适配器串成一个面向登录用户的最小 RAG 问答闭环。
- 使用 LangGraph 明确查询改写、检索、生成和校验的节点边界。
- 通过 POST SSE 输出检索状态、增量回答、引用、完成和错误事件。
- 将会话、消息和引用快照持久化到 MySQL，并确保无证据时不调用生成模型。
- 在 Vue 3 中实现会话切换、流式回答、停止生成、引用展示和历史恢复。

#### 上下文

- 真实 MySQL 已有用户、诗词目录、版本、注释和 `structural-v1` chunks。
- `expanded-lexical-v1` 已在 6 首种子语料和 27 条样本上达到 `27/27`，
  因此作为本切片在线检索策略；Dense、Hybrid 和 Rerank 仍只供内部评估。
- 已有 Chat Provider 接口和 DeepSeek OpenAI-compatible 适配器，但还没有会话、
  消息、SSE 路由或前端问答页。

#### 做出的决定

- 新增 `conversations`、`messages` 和 `message_citations` 三张表，MySQL 作为长期事实
  来源；SSE 只表达一次请求的过程状态。
- 新增最小四节点 LangGraph：`rewrite -> retrieve -> generate -> validate`。
- 在线检索固定使用 `expanded-lexical-v1`，不把未完成真实同集比较的 Dense 或
  Hybrid 提前暴露给用户。
- 生成上下文最多注入 5 条证据；有证据时最终回答必须有引用，否则校验失败。
- 检索为空时返回固定拒答，不调用 Chat Provider，也不创建引用记录。
- Chat Provider 未配置时在 SSE 建立前返回 `503 CHAT_MODEL_NOT_CONFIGURED`，并且
  不写入用户消息和助手占位消息。
- 流式请求使用原生 `fetch` + 自定义 SSE 解析，不使用不支持鉴权 Header 和 POST
  JSON 的 `EventSource`。
- 引用保存完整展示快照，并将 `chunk_id` 设为可空外键，避免 chunk 重建后历史回答
  失去可读依据。

#### 完成内容

- 新增迁移 `20260920_0005_create_conversations_and_messages.py`。
- 新增会话、消息和引用模型、Repository、Schema 和 Chat Service。
- 新增 `app/ai/providers/chat.py`、`app/ai/providers/deepseek.py` 和
  `app/ai/graphs/rag.py`。
- 新增 `/api/v1/conversations` 会话 CRUD、消息历史和
  `/messages:stream` POST SSE 接口。
- 新增 Vue 问答页、`src/api/chat.ts` 流客户端和 `src/features/chat/sse.ts` 分块解析器。
- 新增后端会话/SSE 测试和前端 SSE 解析、流终态、中断及 Token 刷新重试测试。
- 新增 `docs/features/20260920-chat-rag-sse.md`，并同步项目说明、接口契约和 README。

#### 验证结果

- 后端完整测试：`91 passed`，有 3 条第三方警告。
- 后端静态检查：`ruff check apps\api` 通过。
- 前端类型检查：`pnpm --dir apps\web typecheck` 通过。
- 前端测试：`pnpm --dir apps\web test` 共 `9 passed`。
- 前端生产构建：`pnpm --dir apps\web build` 通过，仅保留既有的大 chunk 警告。
- 真实 MySQL 已执行迁移到 `0005 (head)`。
- 真实 HTTP/SSE 无证据链路联调通过：事件顺序为
  `meta -> retrieval -> delta -> done`，用户消息和助手消息均在 MySQL 中保存为
  `completed`。
- 真实 DeepSeek 生成请求和真实 Qwen Embedding 调用尚未完成账号级联调，因此本切片
  只能确认接口、编排、持久化和失败边界，不能确认真实生成质量。

#### 问题与风险

- 代码默认模型 ID 是 `deepseek-chat`；“DeepSeek 4.1 Flash”仍是待确认方向，不能
  宣称已经接通。
- 在线检索依赖规则词典和 MySQL 词法检索，开放语料下的召回质量尚未评估。
- SSE 建立后的错误仍可能以 HTTP `200` 返回，客户端必须以 `done` 或 `error` 事件
  判断终态；缺少终态事件时应按连接中断处理。
- 客户端断开与进程崩溃之间仍存在消息状态不能及时更新的窗口。
- 尚未实现会话级限流、Token 成本审计、Redis 短期记忆和消息反馈。

#### 下一步

1. 使用真实 DeepSeek 账号确认模型 ID、流式行为、限流和错误格式，并完成一次有证据
   的真实生成联调。
2. 确认 Qwen Embedding 维度、批量和真实调用，建立正式 Qdrant Collection 并完成
   21 个 chunks 的真实索引。
3. 在同一评估集比较 lexical、expanded、dense 和 hybrid，保留每条策略的报告。
4. 根据真实指标决定在线检索切换、Rerank、引用忠实度和生成质量评估方案。
5. 增加会话限流、成本审计、消息反馈和更完整的前端 E2E；之后再进入爬虫、语料扩充
   与云服务器部署。

### [2026-09-20] 真实索引 CLI 与 Qdrant 复核

#### 本次目标

- 在真实 Qwen 调用恢复前，把已经测试过的 `IndexingService` 封装成可执行入口。
- 支持按版本或批量处理当前所有 `pending` chunks，并保留每个版本的索引运行记录。
- 确认本地 Qdrant 服务仍能完成临时 Collection 的创建、写入、过滤检索和删除。

#### 上下文

- 真实 MySQL 已有 6 个版本和 21 个 `pending` chunks，尚无 `vector_id` 和索引运行记录。
- Qwen Provider、Qdrant 适配器、索引 Service 和失败补偿都已实现，但此前只能通过
  测试代码调用，缺少可审计的运维入口。
- 沙箱内调用真实 Qwen 仍失败；外网升级审批遇到自动审核服务临时故障，不能据此判断
  Key、模型或账号是否有效。

#### 做出的决定

- 新增 `apps/api/scripts/index_chunks.py`，只负责连接现有 Provider、Store 和 Service，
  不复制索引业务逻辑。
- CLI 默认复用已有 chunks，不隐式重建切块；只有显式传入 `--rebuild-chunks` 才重建。
- 支持 `--version-id` 重复指定，以及 `--all-pending` 按数据库状态发现目标版本。
- 输出只包含版本、运行 ID、chunk 数、实际维度和 Collection，不输出向量、响应正文
  或任何密钥。

#### 完成内容

- 新增 `apps/api/scripts/index_chunks.py`。
- 更新 README、项目说明和 Qdrant 功能文档中的索引操作入口。
- 本次没有修改 HTTP 接口、数据库迁移或在线检索策略。

#### 验证结果

- Qdrant 真实烟测：`smoke_qdrant.py` 通过，临时 Collection 完成创建、8 维向量
  upsert、过滤检索和删除。
- CLI 自检：`index_chunks.py --help` 正常输出参数说明。
- Ruff：`apps/api/scripts/index_chunks.py` 通过。
- mypy：从 `apps/api` 目录检查脚本通过。
- 真实 Qwen 调用仍未执行，原因是沙箱网络和外网自动审批服务均不可用。

#### 问题与风险

- CLI 仍同步执行 Embedding 和 upsert；大语料会导致命令长时间运行，正式导入需要
  Worker、租约和超时回收。
- `--all-pending` 只按 chunk 状态发现版本；如果版本中的 chunk 因注释可见性等原因
  不可索引，Service 会按现有规则拒绝并记录失败。
- 旧向量清理、模型切换和 Qdrant/MySQL 对账仍未实现。

#### 下一步

1. 外网审批恢复后执行 Qwen Embedding 烟测并记录模型、配置维度和实际维度。
2. 使用 `index_chunks.py --all-pending` 完成 21 个 chunks 的真实索引。
3. 对同一 27 条评估集执行 dense 和 hybrid 对比并保存报告。
4. 根据真实指标决定是否切换在线检索策略，再进入 DeepSeek 真实生成联调。

### [2026-09-20] DeepSeek 流式烟测入口

#### 本次目标

- 在真实账号联调前提供可重复执行的 DeepSeek Chat 流式验证入口。
- 确认模型 ID、流式增量、字符数和耗时，同时避免把完整回答写入终端或文档。

#### 上下文

- DeepSeek Provider 和在线 SSE 编排已经实现并通过 Fake Provider 测试。
- 当前没有专用 Chat 烟测脚本，真实生成只能通过完整会话链路触发，定位成本较高。
- 沙箱外网调用仍受自动审批服务故障阻塞，本切片不能声称账号级联调已经完成。

#### 做出的决定

- 新增 `apps/api/scripts/smoke_deepseek_chat.py`，直接调用现有 Provider 接口。
- 默认提示词只问一个短问题，默认最大输出限制为 64 tokens。
- 输出只包含模型 ID、增量片段数、字符数和耗时；不输出回答正文、请求头或 Key。

#### 完成内容

- 新增 DeepSeek 流式烟测脚本。
- 更新 README、项目说明和问答功能文档。
- 没有修改 HTTP 接口、数据库结构或在线问答行为。

#### 验证结果

- 脚本通过 Ruff 和 mypy。
- `--help` 自检通过。
- 真实 DeepSeek 网络调用尚未执行。

#### 问题与风险

- 烟测成功只能证明账号、模型 ID 和流式协议可用，不能证明 RAG 回答质量。
- 脚本不验证 Token 计费、并发限流或长上下文行为。

#### 下一步

1. 审批恢复后依次执行 Qwen 和 DeepSeek 烟测并记录模型与耗时。
2. 完成 21 个 chunks 的真实索引和 dense/hybrid 同集评估。
3. 使用真实模型完成一次有证据、带引用的在线 SSE 问答。

### [2026-09-20] 真实索引与四条检索策略同集评估

#### 本次目标

- 用真实 Qwen Embedding 和真实 Qdrant 完成 21 个 chunks 的索引。
- 在同一个 27 条金标准集上对比词法、查询改写、Dense 和 Hybrid，替代此前的推断。

#### 上下文

- MySQL 中 6 个版本共 21 个 chunks 处于 `pending`，没有 `vector_id` 和索引运行记录。
- Qdrant 1.19.1 已在 `127.0.0.1:6335` 运行，Collection 为 `poem_chunks_v1`。
- 此前只能证明 Provider 和 Store 单点可用，无法回答“在线检索该用哪条路径”。

#### 做出的决定

- 在线问答继续使用 `expanded-lexical-v1`，不因为“已经有向量库”就切换策略。
- 评估结论以同一数据集、同一 Top-K 的可复现报告为准，不记录主观印象。
- 真实账号联调结果（模型 ID、维度、延迟）写入文档，不写入任何密钥或响应正文。

#### 完成内容

- 执行 `index_chunks.py --all-pending`，21 个 chunks 全部完成 Embedding、Qdrant upsert
  和 MySQL 回写，实际维度 `1024`。
- 新增两份真实评估报告：
  `data/eval/reports/retrieval_dense_v1_20260920.json`、
  `data/eval/reports/retrieval_hybrid_v1_20260920.json`。
- 更新功能文档中的检索对比表。

#### 验证结果

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 | P95 |
| --- | --- | --- | --- | --- | --- | --- |
| `lexical-baseline-v1` | 24/27 | 0.869565 | 0.869565 | 1.000000 | 3.098 ms | 2.764 ms |
| `expanded-lexical-v1` | 27/27 | 1.000000 | 0.978261 | 1.000000 | 3.445 ms | 8.824 ms |
| `dense-baseline-v1` | 22/27 | 0.956522 | 0.934783 | 0.000000 | 233.622 ms | 485.307 ms |
| `hybrid-rrf-v1` | 23/27 | 1.000000 | 0.956522 | 0.000000 | 184.868 ms | 282.572 ms |

#### 问题与风险

- Dense 和 Hybrid 对 4 条跨域无答案样本全部误召回，直接上线会产生“有出处的错误回答”。
- Dense 的 `dynasty-tang-01` 仍然失败：金标准证据没有进入 Top-5，说明短查询的语义区分
  能力有限。
- 评估集只有 6 首种子诗词，指标不能外推到开放语料。

#### 下一步

1. 为检索层增加相关性门槛，修复无答案误召回。
2. 把拒答判定升级为 LangGraph 显式条件分支。
3. 生成层评估：答案正确率、引用准确率、拒答 F1。

### [2026-09-20] 引用忠实度约束与证据充分性条件路由

#### 本次目标

- 让 `message_citations` 只保留模型回答中真正使用的证据。
- 把“证据是否足够”从生成函数的早返回升级为可测试的 LangGraph 条件路由。
- 用真实评估确定检索相关性门槛，并证明它不牺牲召回。

#### 上下文

- 此前实现把所有入选证据都写入 `message_citations`，引用数等于检索数，无法回答
  “这条结论依据哪一句”。
- `dense-baseline-v1` 和 `hybrid-rrf-v1` 的无答案准确率为 `0`。
- 观察到一个关键事实：RRF 归一化后，自然语言可回答样本和跨域无答案样本的融合分数
  同为 `0.5`，融合分数不能作为拒答信号。

#### 做出的决定

- 生成提示要求用 `[1]`、`[2]` 标注实际使用的证据，系统只保存被引用的证据。
- 有证据但没有引用标记报 `CHAT_CITATION_MISSING`，引用越界报 `CHAT_CITATION_INVALID`，
  助手消息标记 `failed`。
- 相关性门槛放在 `DenseRetrievalService`，不放在融合结果上；Hybrid 通过注入 Dense
  分支自动继承门槛。
- `assess` 节点只判断“证据是否可用”，语义阈值由检索分支负责。
- 在线检索仍为 `expanded-lexical-v1`。

#### 完成内容

- `app/ai/graphs/rag.py`：新增 `assess`、`refuse` 节点和条件边，新增引用标记解析。
- `app/core/errors.py`：新增 `CHAT_CITATION_MISSING`、`CHAT_CITATION_INVALID`。
- `app/services/dense_retrieval.py`：新增 `min_score` 余弦相似度下限。
- `apps/api/scripts/evaluate_retrieval.py`：新增 `--min-score`。
- 更新契约文档、项目说明、问答功能文档，新增
  `docs/features/20260920-evidence-relevance-floor.md`。

#### 验证结果

- 后端：`93 passed`（新增 2 条引用校验用例和 1 条门槛用例后仍全绿）。
- Ruff：`apps/api` 全部通过。
- 前端：`vue-tsc` 通过，Vitest `9 passed`。
- 真实评估：Dense 加 `min_score=0.22` 后无答案准确率 `0 → 1`、通过数 `22 → 26`、
  Recall@5 保持 `0.956522`；Hybrid 加同一门槛后通过数 `23 → 27`、无答案准确率
  `0 → 1`。`0.30` 会让 `dynasty-song-01` 无结果，Recall@5 降到 `0.913043`。

#### 问题与风险

- 引用校验只能证明编号有效，不能证明每个事实都被对应证据支持；忠实度仍需
  entailment 或人工评估。
- 无效引用发生在流式输出之后，用户可能已经收到部分文本再收到 `error`。
- 门槛只由 4 条跨域样本标定，缺少“领域内但语料无答案”的样本。
- 当前解析不支持 `[1-3]` 区间和全角括号写法。

#### 下一步

1. 补充领域内无答案样本，重新标定门槛并验证拒答 F1。
2. 在 `assess` 上扩展低召回重写重试和 Rerank 分支。
3. 建立生成层评估集，覆盖答案正确率、引用准确率和拒答表现。

### [2026-09-20] 可答性评估集 v2 与拒答指标

#### 本次目标

- 补上“领域内但语料无答案”的负样本，检查门槛是否真的解决拒答。
- 增加拒答精确率、召回率和 F1，避免用“全都拒答”换好看的指标。
- 在 v2 上重跑四条策略并重新标定 `min_score`。

#### 上下文

- v1 的 4 条无答案样本全部是跨域问题，任何合理阈值都能拒绝，门槛的有效性被高估。
- 评估只有 `unanswerable_accuracy`，它不看有答案样本是否被误拒。
- 当前 6 首种子作品没有注释 chunk，正文之外的生平、年代和经历在检索层确实不存在。

#### 做出的决定

- 冻结 `retrieval_lexical_v1.json`，新增 `retrieval_lexical_v2.json`（31 条），
  不原地修改历史数据集语义。
- 把 `expected=no_evidence` 明确定义为**可答性相关**：话题命中但答不出所问属性的
  证据仍记为失败。
- 无答案样本拆分为 `no_answer_cross_domain`（4）、
  `no_answer_in_domain_missing_entity`（1）、
  `no_answer_in_domain_missing_attribute`（3）。
- 门槛职责收窄为“防跨域漂移”；可答性判定留给后续 `assess` 节点。
- 不把 Hybrid 在 `0.50` 下的 31/31 写入在线配置。

#### 完成内容

- `data/eval/retrieval_lexical_v2.json`：31 条样本，三类无答案负样本。
- `app/schemas/evaluation.py`、`app/evaluation/retrieval.py`：新增拒答 P/R/F1 与
  控制台输出。
- `apps/api/scripts/evaluate_retrieval.py`：默认数据集切换为 v2，支持 `--dataset` 复现 v1。
- 新增 3 条单元测试：拒答算术、误拒惩罚、v2 类别覆盖。
- 新增 `docs/features/20260920-answerability-evaluation-v2.md`，并更新门槛文档、
  检索评估文档、功能索引、项目说明。

#### 验证结果

同一数据集、Top-5、真实 MySQL + Qdrant + `text-embedding-v4`：

| 策略 | 通过 | Recall@5 | 拒答 P | 拒答 R | 拒答 F1 | 平均延迟 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `lexical-baseline-v1` | 28/31 | 0.869565 | 0.727273 | 1.000000 | 0.842105 | 2.635 ms |
| `expanded-lexical-v1` | 29/31 | 1.000000 | 1.000000 | 0.750000 | 0.857143 | 3.515 ms |
| `dense-baseline-v1` | 22/31 | 0.956522 | 0.000000 | 0.000000 | 0.000000 | 193.874 ms |
| `dense-baseline-v1` + `0.22` | 26/31 | 0.956522 | 1.000000 | 0.500000 | 0.666667 | 228.367 ms |
| `dense-baseline-v1` + `0.50` | 26/31 | 0.804348 | 0.666667 | 1.000000 | 0.800000 | 172.280 ms |
| `hybrid-rrf-v1` | 23/31 | 1.000000 | 0.000000 | 0.000000 | 0.000000 | 194.042 ms |
| `hybrid-rrf-v1` + `0.22` | 27/31 | 1.000000 | 1.000000 | 0.500000 | 0.666667 | 191.882 ms |
| `hybrid-rrf-v1` + `0.50` | 31/31 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 190.100 ms |

关键数据：跨域负样本最高相似度 `0.1947`，领域内负样本最低 `0.3652`，最弱可回答
样本 `0.2647`。领域内负样本与可回答样本分数交错，Dense 单路不存在可分离阈值。
Hybrid 在 `0.50` 下召回不掉，是因为词法分支独立召回了 4 条低相似度可回答样本。

#### 问题与风险

- 领域内负样本只有 4 条，集中在生平、年代、经历三类事实，不代表全部不可答类型。
- `expanded-lexical-v1` 在 v2 上漏拒 2 条：查询改写命中“李白”“苏轼”后召回其诗作，
  而问题问的是生平与贬谪经历。在线路径会把话题相关证据交给生成模型。
- 当前语料没有赏析和背景 chunk，“无答案”成立；导入赏析语料后这些样本必须重新标注。
- 新增字段使旧报告 JSON 不再符合当前 Schema，旧文件保留为历史产物。

#### 下一步

1. 在 `assess` 节点实现可答性判定（LLM 结构化输出或 Cross-Encoder），并保持 SSE
   事件结构不变。
2. 建立生成层评估集，覆盖答案正确率、引用准确率、忠实度和拒答 F1。
3. 用真实 DeepSeek 完成一次有证据、带引用的在线问答联调并记录延迟与成本。

### [2026-09-20] `assess` 可答性判定与 fail-open

#### 目标

- 让 `assess` 判断“检索证据能否回答用户问题的核心事实”，而不是继续用相似度
  阈值近似可答性。
- 保持现有 SSE 事件结构、消息持久化语义和引用校验行为不变。
- 在判定服务异常时不把系统故障伪装成用户不可答。

#### 决策

- 使用单一路径的 LLM 结构化判定，不实现双策略或两套在线流程。
- `assess` 采用独立、非流式 `response_format=json_object` 调用，输出
  `answerable`、`reason_code` 和 `missing`。
- 无证据时直接 `refuse`，不调用 `assess`，也不调用生成模型。
- `answerable=false` 时走 `refuse`，返回固定拒答文本；`refuse` 分支跳过引用要求，
  但仍经过 `validate`。
- 超时、网络错误、非法 JSON 或 Schema 校验失败时 fail-open，继续调用生成模型。
  引用校验只能验证引用编号和存在性，不能验证事实蕴含，因此这仍是需要后续评估
  覆盖的风险。
- 新增 `CHAT_ASSESS_MAX_OUTPUT_TOKENS`，默认 `200`，上限 `1000`。

#### 完成内容

- `app/ai/providers/chat.py`：`ChatModelPort` 增加非流式 `generate()` 和
  `ChatResponseFormat`。
- `app/ai/providers/deepseek.py`：实现非流式 JSON chat completions、响应解析、
  超时和空回答映射。
- `app/ai/graphs/rag.py`：新增 `EvidenceAssessment`、可答性判定、`refuse` 路由、
  fail-open 状态和证据上下文复用。
- `apps/api/scripts/smoke_deepseek_chat.py`：新增 `--json` 烟测模式。
- `apps/api/tests/test_chat.py`、`apps/api/tests/test_deepseek_chat.py`：覆盖拒答、
  fail-open、非法 JSON、非法 reason code、HTTP 请求格式和错误映射。
- `.env.example`、`README.md`、`PROJECT_GUIDE.md`、前后端契约和功能文档同步更新。

#### 验证结果

- 针对性测试：`15 passed`。
- 后端全量测试：`103 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- mypy：`rag.py`、`chat.py`、`deepseek.py` 和 `config.py` 通过。
- 前端：`vue-tsc -b` 通过，Vitest `9 passed`，生产构建通过。
- 真实 `deepseek-chat` 流式烟测：`delta_count=41`、`char_count=63`、
  `elapsed_ms=982.91`。
- 真实 `deepseek-chat` JSON 烟测：`delta_count=0`、`char_count=63`、
  `elapsed_ms=444.78`。

#### 问题与风险

- `assess` 增加一次模型调用和端到端延迟；当前没有会话级成本审计和限流。
- fail-open 时，话题相关但核心事实缺失的问题仍可能进入生成；引用校验只能保证
  引用编号有效，不能保证回答被证据蕴含。
- 现有领域内负样本只有 4 条，不能代表全部不可答类型，仍需生成层评估集验证
  拒答精确率和召回率。
- 真实 Provider 烟测只证明上游链路连通，不代表完整 MySQL + SSE 在线问答已经
  完成端到端验收。

#### 下一步

1. 建立生成层评估集，覆盖答案正确率、引用准确率、忠实度和拒答 P/R/F1。
2. 用真实 MySQL、真实 DeepSeek 和 SSE 完成一次有证据、带引用的在线问答联调，
   记录延迟、Token 成本和失败路径。
3. 根据评估结果决定是否引入 Rerank、低召回重写重试，以及是否需要切换更高维度
   Embedding 或更高成本问答模型。

### [2026-09-20] `assess` 真实 MySQL + SSE 端到端验收

#### 本次目标

- 验证 `assess -> generate|refuse` 条件路由在真实 HTTP/SSE、真实 DeepSeek 和
  真实 MySQL 环境下可运行。
- 同时覆盖有证据问答和无答案拒答，确认事件顺序和引用持久化语义。

#### 环境

- MySQL、Redis、Qdrant 和 FastAPI 均在本机运行。
- 在线检索固定为 `expanded-lexical-v1`。
- Embedding 为 `text-embedding-v4`，实际维度 `1024`。
- Chat 模型为 `deepseek-chat`。
- 真实模型调用需要网络权限，因此 API 在升级权限下启动；沙箱内网络失败不是代码问题。

#### 验证结果

有证据问题：

```text
请结合诗句说明《静夜思》里明月和思乡的关系。
```

- 事件顺序：`meta -> retrieval -> delta* -> citation -> done`。
- 耗时：`2527.81 ms`。
- 策略：`expanded-lexical-v1`；候选 `10` 条，入选 `5` 条。
- 回答包含 `[1]`，正确围绕“明月触发思乡”生成。
- 助手消息状态：`completed`；持久化引用：`1` 条。

无答案问题：

```text
李白的出生地在哪里？
```

- 事件顺序：`meta -> retrieval -> delta -> done`。
- 耗时：`1074.54 ms`。
- 返回固定拒答文案：
  `没有在当前诗词库中找到足够依据，暂时无法回答这个问题。`
- `citation` 事件：`0` 条；助手消息状态：`completed`；持久化引用：`0` 条。

#### 结论

- `assess` 能识别“话题命中但核心属性缺失”的问题，并跳过生成模型。
- 有证据路径的引用解析和 MySQL 快照持久化正常。
- PowerShell 的 `Invoke-WebRequest` 会缓冲 SSE，因此本轮验证了真实 HTTP/SSE
  事件、模型调用和持久化，不等于浏览器实时逐块渲染验收。

#### 问题与风险

- 样本只有一正一负两条，不能代表生成质量；需要独立生成层评估集。
- 本地 JWT 密钥长度低于 HMAC 推荐值，部署前必须替换为至少 32 字节随机值。
- 尚未记录 Token 成本和会话级限流数据。

#### 下一步

1. 建立生成层评估骨架，覆盖答案正确率、引用精确率/召回率和拒答 P/R/F1。
2. 用固定评估集运行真实 DeepSeek，保存可复现报告和失败样本。
3. 再评估忠实度判定、Rerank、低召回重写重试和模型成本策略。

### [2026-09-20] 生成层评估骨架与确定性指标

#### 本次目标

- 让生成质量从“人工看看回答”变成固定数据集上的可重复回归。
- 直接运行在线 `RagChatGraph`，避免评估复制一套 Prompt 或检索逻辑。
- 同时覆盖答案事实、引用精确率/召回率、拒答 P/R/F1 和延迟。

#### 决策

- 首版只做确定性指标，不引入 LLM-as-judge，避免模型自评掩盖事实错误。
- `required_facts` 和 `forbidden_facts` 使用带 `any_of` 候选词的事实对象，降低同义
  表达造成的假失败。
- 引用金标准复用 `EvidenceSelector`；生成层不支持行号选择器，因为当前
  `CitationDraft` 不保存行号。
- `passed` 是严格判定，要求事实、拒答决策和引用召回同时满足；
  `answer_accuracy` 单独表示回答事实是否正确。
- 每个样本使用独立数据库 Session，复用同一个真实 Chat Provider；单样本异常只记录
  受控错误码，不中断整份报告。

#### 完成内容

- `data/eval/generation_rag_v1.json`：12 条样本，8 条有答案、4 条拒答。
- `app/schemas/generation_evaluation.py`：数据集、事实要求、引用快照和报告 Schema。
- `app/evaluation/generation.py`：在线图运行、事件收集、事实/引用匹配和指标汇总。
- `apps/api/scripts/evaluate_generation.py`：真实 Provider CLI、逐样本 Session 工厂和
  可选 JSON 报告。
- `apps/api/tests/test_generation_evaluation.py`：指标算术、引用召回、拒答 P/R/F1、
  单样本错误隔离、数据集覆盖和 Schema 约束。
- 新增 `docs/features/20260920-generation-evaluation.md`，同步功能索引、README、
  项目说明和契约变更记录。

#### 验证结果

- 针对性测试：`4 passed`。
- Ruff：新增模块全部通过。
- mypy：新增 4 个文件 `Success: no issues found`。
- CLI `--help`：数据集默认路径和 `--json-output` 参数正常。
- 首版仍未运行真实 DeepSeek 基线，因此不能给出任何生成质量结论。

#### 问题与风险

- 12 条样本只覆盖当前 6 首种子诗词，不能代表开放语料。
- 关键词事实匹配只能验证回答是否提到关键信息，不能证明事实被证据蕴含。
- 评估会消耗真实 Token；当前没有 Token 成本和费用字段。
- 供应商侧即使温度为 `0`，仍可能存在响应差异。

#### 下一步

1. 运行真实 DeepSeek 生成基线并保存 JSON 报告。
2. 根据失败样本决定是否调整 Prompt、引用规则、检索策略或模型。
3. 再评估 LLM-as-judge、人工忠实度评分、Rerank 和低召回重写重试。

### [2026-09-20] 生成层真实基线、字面量改写与语料漂移修复

#### 本次目标

- 用真实 `deepseek-chat` 跑通 12 条生成评估集，拿到第一份可复现的生成质量基线。
- 把失败样本区分成“检索没给对证据”“语料本身不完整”“评估口径不合理”三类，
  避免用调 Prompt 掩盖结构问题。

#### 上下文

- 生成评估骨架已实现，但从未跑过真实模型，没有任何生成质量结论。
- 首轮报告 `data/eval/reports/generation_rag_v1_20260920.json`：`5/12`，7 条失败，
  `answer_accuracy=0.125`、`citation_recall=0.125`。
- 失败样本集中在带《标题》或“诗句”引号的查询上：整句提问被直接当作检索 query，
  精确匹配和短语匹配都命中不了。

#### 做出的决定

- 查询改写增加字面量抽取：`《...》`、`“...”`、`‘...’`、`"..."` 中的内容作为额外
  检索变体，不再只拿整句提问去检索。
- 种子数据改为声明式：标题和作者命中已有作品但正文漂移时，走正常的版本化更新修复，
  而不是新建一条重复作品。
- 评估事实口径按“回答里可验证的最小事实”修正，不放宽匹配器来凑通过率。

#### 完成内容

- `app/services/query_expansion.py`：新增 `_LITERAL_PATTERNS` 和 `_extract_literals`。
- `app/services/query_expansion.py`：修复单变体分支未按 `limit` 截断的缺陷，该分支此前
  会把分支检索的全部候选（最多 `limit * 5`）返回给调用方。
- `app/db/seed.py`：《水调歌头·明月几时有》补全下阕正文和 summary，新增
  `repaired_poems` 计数与漂移修复路径。
- `data/eval/generation_rag_v1.json`：修正“登鹳雀楼”样本的 `required_facts` 口径。
- `apps/api/tests/test_seed.py`、`test_query_expansion.py`：新增幂等、漂移修复、
  字面量抽取和单变体截断用例。

#### 验证结果

| 报告 | 通过 | 关键变化 |
| --- | ---: | --- |
| `generation_rag_v1_20260920.json` | 5/12 | 真实模型首跑，7 条失败 |
| `generation_rag_v1_after_literal_20260920.json` | 10/12 | 加入字面量改写 |
| `generation_rag_v1_after_corpus_repair_20260920.json` | 11/12 | 修语料和事实口径后只剩《水调歌头》 |

`gen-denggueque-reason` 在 `after_literal` 报告里仍显示失败，是因为该报告早于数据集
口径修正和语料修复，属于过期结论；`after_corpus_repair` 报告里该样本已经通过。
历史报告保留原样，不回写、不覆盖。

#### 问题与风险

- 12 条样本只覆盖 6 首种子作品，不能代表开放语料分布。
- 关键词事实匹配只能验证回答是否提到关键信息，不能证明事实被证据蕴含。
- 语料修复走版本化更新，线上库必须重新执行 seed 才生效；`repaired_poems` 是对账
  入口，不是自动巡检机制。

#### 下一步

1. 定位最后一条失败样本 `gen-shuidiaogetou-moon`：判定为检索证据组装问题还是
   可答性判定问题。
2. 根据根因选择修复位置，不用调 Prompt 掩盖证据缺失。

### [2026-09-20] 诗词级父级上下文补全

#### 本次目标

- 修复 `gen-shuidiaogetou-moon`：`assess` 判定“缺少事实”并拒答，但语料里确实有依据。
- 让行级命中也能把整篇作品交给 `assess` 和生成节点，而不是只给前 5 行。

#### 上下文

- 真实库 dump：《水调歌头》版本 7 有 1 条诗词级 chunk（`85`）和 8 条行级 chunk
  （`86`-`93`）。
- 行级 chunk 的标题短语权重和 RRF 融合分全部高于诗词级 chunk，`chat_retrieval_limit=5`
  时只有上阕 5 行入选，下阕（“不应有恨”“但愿人长久”）从未进入上下文。
- `assess` 因此正确判定“证据无法回答借明月表达什么情感”，拒答是证据组装的缺陷，
  不是判定逻辑的缺陷。

#### 做出的决定

- 不改 `assess` 的判定 Prompt：判定行为正确，改判定只会掩盖证据缺失。
- 在检索服务外层加装饰器：命中的作品如果没有任何诗词级 chunk 入选，就追加该作品
  当前版本的诗词级 chunk，最多 3 条。
- 追加项排在原有排序结果之后，`score` 沿用该作品入选证据的最高分，`match_types`
  标记为 `parent_context`，保证引用 `rank` 连续、`[1]` 到 `[n]` 语义不变。
- 抽取 `EvidenceRetriever` 协议和 `to_retrieval_evidence` 函数，让装饰器和具体检索
  实现解耦，在线问答与评估脚本共用同一条组装链。

#### 完成内容

- `app/services/evidence_context.py`：新增 `PoemContextRetrievalService`，含上下文预算
  `DEFAULT_MAX_CONTEXT_CHUNKS=3`、负预算校验和策略/候选数透传。
- `app/repositories/chunks.py`：新增 `list_poem_chunks_by_version_ids`，并抽出
  `_candidate_statement`、`_candidate_from_row` 消除三处重复 SELECT。
- `app/services/chat.py`：新增 `build_chat_retrieval(session)`，在线问答和生成评估
  脚本共用同一条检索组装链。
- `app/ai/graphs/rag.py`：`RagChatGraph` 依赖从具体 Service 改为 `EvidenceRetriever`。
- `apps/api/tests/test_evidence_context.py` 等：新增 5 条上下文补全用例、单变体截断
  用例和 7 行作品流式问答用例。

#### 验证结果

- 后端全量测试：`117 passed, 3 warnings`。
- Ruff：`apps/api` 全部通过。
- mypy：本次改动的 7 个文件通过；全量 mypy 仍有 105 条历史错误（`poems` 仓储、
  seed 和测试 `client.portal` 等），不在本次范围内。
- 检索层评估（`expanded-lexical-v1`，31 条）：`29/31`、`Recall@5=1.0`、
  `MRR=0.945652`、平均延迟 `3.800 ms`。评估脚本未接入上下文装饰器，因此该结果只
  验证单变体截断修复，不体现父级上下文效果。
- 生成层评估：`12/12`，`answer_accuracy=1.0`、引用精确率和召回率均为 `1.0`、
  拒答 F1 `1.0`、平均延迟 `1510.694 ms`、P95 `3230.334 ms`。
- 报告 `data/eval/reports/generation_rag_v1_after_parent_context_20260920.json` 中，
  《水调歌头》样本的引用从 5 条行级证据扩展为 6 条，诗词级 chunk `85` 以
  `parent_context` 排在第 6 位，候选 `9` 条、入选 `6` 条。

#### 问题与风险

- 父级上下文会占用生成 Prompt 的 token 预算；长诗、词和组诗在开放语料下需要按
  长度重新设定预算或截断规则，当前只覆盖种子语料。
- 追加项排在末尾，排序本身没有改善；如果未来引入 Rerank，父级上下文需要显式
  参与排序决策，而不是继续追加。
- `evaluate_retrieval.py` 没有接入上下文装饰器，检索层指标无法体现该改动，需要
  后续补一条针对组装链的评估入口。
- 12/12 只能说明当前 12 条固定样本通过，不能代表开放语料上的生成质量。

#### 下一步

1. 让检索评估覆盖“检索 + 上下文组装”的完整链路，避免评估口径与在线链路不一致。
2. 根据下一阶段目标决定是先扩语料（爬取 + 清洗 + 赏析 chunk），还是先补 Rerank、
   低召回重写重试和忠实度评估。

### [2026-09-20] 固定来源 100 首真实语料闭环与扩库评估

#### 本次目标

- 不使用爬虫，先用固定版本的真实诗词数据验证完整语料闭环。
- 只导入 100 首分层样本，验证来源、版本、注释、切块、向量索引和评估方法。
- 记录扩库对旧检索集的影响，决定下一步是继续扩量还是先修检索。

#### 上下文

- 此前真实库只有 6 首种子诗词和 21 个 chunks，无法验证开放语料下的字段清洗、
  长文本、注释和检索歧义。
- `aopao/chinese-gushiwen` 的 `guwen0-1000.json` 同时包含诗词和非诗词记录，原始
  NDJSON 与现有 `CorpusImportDataset` 不一致。
- 原始数据没有 LICENSE，README 只说明来源网络、仅供交流学习。

#### 做出的决定

- 固定来源 commit `c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8`，记录文件 SHA256。
- 不使用爬虫；转换器只负责把固定 NDJSON 转成现有导入契约。
- 从 1000 条中排除 534 条非诗词、1 条来源内重复，再从 465 条中按朝代和正文长度
  分层抽取 100 首。
- 映射 `remark -> note`、`translation -> translation`、`shangxi -> appreciation`；
  第三方内容不得标记为 AI 生成。
- 转换默认 `publish=false`；本次验证显式使用 `--publish`，让公开浏览和在线检索能
  覆盖新语料。
- 原始 NDJSON、转换后的完整正文和含第三方诗句的扩库评估报告不提交 Git。

#### 完成内容

- `app/services/chinese_gushiwen_conversion.py`：NDJSON 解析、诗词筛选、来源内去重、
  朝代与长度分层抽样、字段映射、manifest 生成。
- `apps/api/scripts/convert_chinese_gushiwen.py`：新增转换 CLI，支持输出数据集、
  manifest、`--limit` 和显式 `--publish`。
- `apps/api/tests/test_chinese_gushiwen_conversion.py`：覆盖非法 NDJSON、字段映射、
  发布语义、非诗词与重复排除、分层抽样和候选不足。
- `docs/features/20260920-chinese-gushiwen-100-corpus.md`：记录来源、抽样、导入、
  索引、评估、许可风险和复现命令。
- `.gitignore`：忽略原始语料、转换正文和本轮扩库评估报告。

#### 真实结果

- 输入 1000 条，排除非诗词 534 条、来源内重复 1 条，可抽样 465 条，最终选中 100 首。
- 选中分布：唐 37、宋 36、先秦 10、汉 4，其余 9 个朝代共 13；短 50、中 40、长 10。
- 注释 98 首、译文 100 首、赏析 97 首。
- 导入：100 created、0 failed；数据库新增 2039 个 chunks。
- 真实库：106 首已发布作品、100 条本轮来源记录、2069 个 chunks。
- Qdrant `poem_chunks_v1`：`green`、2069 points、1024 维；其中 30 个为原种子向量，
  2039 个为本轮新增。`indexed_vectors_count=0` 是因为 points 未达到 HNSW
  `indexing_threshold=10000`，查询仍走全扫描。

#### 扩库后评估

原 31 条检索集、Top-5、真实 MySQL + Qdrant + Qwen：

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `lexical-baseline-v1` | 28/31 | 0.869565 | 0.775362 | 1.000000 | 21.036 ms |
| `expanded-lexical-v1` | 25/31 | 0.869565 | 0.768116 | 0.625000 | 21.841 ms |
| `dense-baseline-v1` | 17/31 | 0.760870 | 0.718841 | 0.000000 | 217.912 ms |
| `dense-baseline-v1` + `0.22` | 18/31 | 0.760870 | 0.718841 | 0.125000 | 203.762 ms |
| `hybrid-rrf-v1` + `0.22` | 20/31 | 0.847826 | 0.834783 | 0.125000 | 202.499 ms |
| `hybrid-rrf-v1` + `0.50` | 23/31 | 0.847826 | 0.813043 | 0.500000 | 246.967 ms |

扩库前 `expanded-lexical-v1` 为 29/31、Hybrid + `0.50` 为 31/31。扩库后退化集中在
自然语言、作者、朝代和领域内负样本；不能通过调高 `min_score` 掩盖。原 12 条生成
样本仍为 `12/12`，引用精确率 `0.961538`、引用召回率 `1.0`、平均延迟 `1404.935 ms`、
P95 `2697.422 ms`，但该集合仍只覆盖种子问题。

#### 验证结果

- 转换专项测试：`6 passed, 2 warnings`。
- 后端完整测试：`123 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- 导入预检：`dry_run ... records=100`。
- 真实导入：100 created、0 failed。
- 真实索引：2039 个新增 chunks 全部 1024 维，0 失败。
- 检索评估：六组扩库后对照已写入本地报告。
- 生成评估：原 12 条样本 `12/12`。

#### 问题与风险

- 原 31 条金标准只覆盖 6 首种子作品，已不能代表扩库后的候选歧义。
- 导入作品和种子作品存在内容重复但 ID 不同，跨来源合并尚未实现。
- 查询改写词典覆盖不足，自然语言问题在扩库后全部失败。
- Dense 和 Hybrid 的门槛无法解决“话题相关但答案属性缺失”。
- 生成集没有覆盖新导入作品、长诗、组诗和开放语料问题。
- 来源没有 LICENSE，公开部署前必须复核授权并提供来源与移除入口。

#### 下一步

1. 建立开放语料检索评估 v1，重新标注金标准并覆盖新导入作品（已在下一节完成）。
2. 设计跨来源作品去重与合并，优先消除种子作品和导入作品的 ID 歧义。
3. 增加作者、朝代、体裁和标签的结构化过滤。
4. 引入 Rerank，分别比较召回与排序阶段的变化。
5. 在开放语料评估稳定后，再决定全量导入、Embedding 维度升级和云部署。

### [2026-09-20] 开放语料检索评估 v1 与默认评估集切换

#### 本次目标

- 让检索评估与 100 首真实语料同步，不再用 6 首种子集解释开放语料结果。
- 覆盖精确引用、短语、标题、作者、朝代、多证据、自然语言、长文本和拒答边界。
- 在不修改公开 HTTP 契约的前提下，对 Lexical、Expanded、Dense 和 Hybrid 做同集对比。

#### 做出的决定

- 新增 `data/eval/retrieval_open_corpus_v1.json`，版本 `open-corpus-100-v1`，共 50 条：
  42 条可回答、8 条无答案。
- 作者和朝代查询使用元数据选择器，允许任意同作者、同朝代证据命中，避免把某一首
  代表作误写成唯一答案。
- 默认离线评估入口切换到开放语料集；旧 v1/v2 文件冻结，仍可通过 `--dataset` 复现。
- `hybrid-rrf-v1 + 0.60` 只记录为候选工作点，不直接切换在线策略。

#### 完成内容

- `data/eval/retrieval_open_corpus_v1.json`：50 条版本化开放语料金标准。
- `apps/api/scripts/evaluate_retrieval.py`：默认数据集切换为开放语料 v1。
- `apps/api/tests/test_retrieval_evaluation.py`：新增规模、答案类型、唯一性和分类覆盖测试。
- `docs/features/20260920-open-corpus-retrieval-evaluation.md`：记录契约、真实指标、
  失败类型、风险和后续验证要求。

#### 真实结果

环境为真实 MySQL、Qdrant `poem_chunks_v1`、Qwen `text-embedding-v4`，Top-5：

| 策略 | 通过 | Recall@5 | MRR | 可回答无结果率 | 无答案准确率 | 平均延迟 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `lexical-baseline-v1` | 36/50 | 0.678571 | 0.650794 | 0.309524 | 1.000000 | 16.435 ms |
| `expanded-lexical-v1` | 35/50 | 0.773810 | 0.682540 | 0.071429 | 0.375000 | 19.812 ms |
| `dense-baseline-v1` | 40/50 | 0.964286 | 0.895635 | 0.000000 | 0.000000 | 215.830 ms |
| `hybrid-rrf-v1 + 0.50` | 43/50 | 0.976190 | 0.921429 | 0.000000 | 0.375000 | 200.804 ms |
| `hybrid-rrf-v1 + 0.60` | 47/50 | 0.988095 | 0.927381 | 0.000000 | 0.750000 | 189.771 ms |

Lexical 的精确引用、短语、标题、作者和朝代全部通过，但自然语言和长文本全部失败。
Dense 将自然语言和长文本召回提升到 9/9、4/4，但无阈值时无法拒绝跨域负样本。
Hybrid + `0.60` 仍漏拒《相思》缺实体和《将进酒》缺年份两类问题，证明阈值不能替代
可答性判定。

#### 验证结果

- 检索评估专项测试：`5 passed, 2 warnings`。
- 默认评估集：`open-corpus-100-v1`，50 条。
- 真实策略对照：已完成 Lexical、Expanded、Dense、Hybrid 及两个阈值组合。

#### 问题与风险

- 50 条样本适合发现策略边界，不足以完成独立阈值校准。
- 跨来源重复作品仍可能影响多证据排名。
- 当前检索评估尚未接入父级上下文装饰器和在线 `assess` 节点。
- `0.60` 是在观察集上的候选值，需要 holdout 或人工盲评复核。

#### 下一步

1. 增加 20 至 30 条 holdout，评估完整“检索 + 上下文组装 + 可答性判定”链路。
2. 对多证据查询增加按作品去重和证据扩展，不继续抬高单一阈值。
3. 为作者、朝代、体裁和标签设计结构化过滤，并保持公开契约兼容。
4. 在 holdout 上复核 Hybrid 阈值后再决定在线策略切换。

### [2026-09-20] 开放语料生成层 holdout v1 与默认评估集切换

#### 本次目标

- 不再用 6 首种子作品上的生成评估结论代表 100 首开放语料。
- 用独立问题集验证完整在线链路：
  `rewrite -> retrieve -> parent_context -> assess -> generate|refuse -> validate`。
- 区分“检索命中作品”和“回答所需事实进入有效证据”这两种质量口径。

#### 做出的决定

- 新增 28 条开放语料生成 holdout，包含 21 条有答案和 7 条拒答；不直接复用 50 条
  检索评估问题，降低过拟合同一批样本的风险。
- 默认生成评估入口切换到 `generation_rag_open_corpus_v1.json`；旧 12 条种子集保持
  冻结，仍可通过 `--dataset` 复现。
- 四条失败不通过修改 `assess` Prompt 或放宽事实匹配来掩盖；判定拒绝的是证据不足，
  应优先修检索召回和上下文组装。
- 含模型回答和第三方引用正文的报告继续写入 Git 忽略目录。

#### 完成内容

- `data/eval/generation_rag_open_corpus_v1.json`：28 条开放语料 holdout。
- `apps/api/scripts/evaluate_generation.py`：默认数据集切换到开放语料 holdout。
- `apps/api/tests/test_generation_evaluation.py`：新增版本、规模、答案/拒答分布、
  分类覆盖、ID 和问题唯一性契约测试。
- `.gitignore`：统一忽略 `data/eval/reports/*open_corpus*.json`，避免第三方正文进入
  Git。
- `docs/features/20260920-open-corpus-generation-evaluation.md`：记录数据契约、真实
  指标、失败分析和后续方向。

#### 真实结果

环境为真实 MySQL、Qdrant `poem_chunks_v1`、Qwen `text-embedding-v4`、
`deepseek-chat`，在线策略为 `expanded-lexical-v1 + parent_context + assess`：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 24/28 |
| 有答案准确率 | 0.809524 |
| 拒答准确率 | 1.000000 |
| 拒答 P/R/F1 | 0.636364 / 1.000000 / 0.777778 |
| 引用精确率 | 1.000000 |
| 引用召回率 | 0.772727 |
| 平均延迟 | 1748.391 ms |
| P95 延迟 | 3549.023 ms |

失败样本为 `gen-open-qingyuan-lantern`、`gen-open-pipa-music`、
`gen-open-kongque-tragedy` 和 `gen-open-multi-moon`，全部是有答案问题被 `assess`
判为 `missing_fact`。根因是目标事实句未进入有效证据、长诗父级上下文在 1200 字处
截断，以及多证据问题未保证两首目标作品同时入选。拒答边界 7/7 全部通过。

#### 验证结果

- 生成评估专项测试：`5 passed, 2 warnings`。
- Ruff：`All checks passed!`。
- CLI `--help`：默认数据集路径已指向开放语料 holdout。
- 真实 DeepSeek 评估：`24/28`，报告保存在本地忽略目录。

#### 问题与风险

- 28 条样本仍不足以完成统计显著评估，只能作为当前语料快照的 holdout。
- `required_facts` 仍是关键词匹配，不能证明回答被引用证据蕴含。
- 当前引用金标准验证作品级定位，不能保证引用片段本身覆盖目标事实。
- 作品标题命中可能掩盖事实句缺失，长诗和多证据问题尤其明显。

#### 下一步

1. 设计答案证据选择器，区分作品命中、事实片段命中和上下文补充命中。
2. 为长诗建立按段、韵脚或事实位置的上下文扩展，取消固定只取前 1200 字。
3. 为多证据问题增加目标作品去重和证据槽位，不继续抬高全局 `top_k`。
4. 用同一 28 条 holdout 复核 `hybrid-rrf-v1 + 0.60`、父级上下文和 `assess` 的组合。
5. holdout 稳定后再决定在线检索策略切换和 Embedding 维度升级。

### [2026-09-20] 修复开放语料长文本、多证据和领域查询召回

#### 本次目标

- 修复开放语料生成 holdout 中剩余的有答案失败，不用放宽 `assess` 或伪造引用通过。
- 同时验证查询改写改动不会让开放语料检索基线回归。
- 保持公开 HTTP、SSE 事件和数据库契约不变。

#### 背景与问题

上一轮 28 条生成 holdout 为 `24/28`，四个失败样本分别暴露三类问题：

1. 《青玉案·元夕》的“元宵”没有触发“元夕、灯火、花灯”等领域扩展，且“元”被
   误识别为朝代实体。
2. 多证据问题允许一个作品占满 Top-K，导致《静夜思》和《水调歌头》无法同时进入
   有效证据。
3. 长诗父级上下文只保留固定前 1200 字，导致《琵琶行》和《孔雀东南飞》的尾部事实
   没有进入 `assess`。
4. 《江城子》的评估短语过于精确，模型实际回答已包含同义表达。

#### 做出的决定

- 继续使用确定性、可审查的词典扩展，不把失败样本直接交给 LLM 查询改写。
- 只对显式“两首、分别、各自、对比”等问题启用多证据槽位限制，避免影响普通查询。
- 领域概念触发词覆盖的字符不再同时触发朝代实体，修复“元宵”与“元”的冲突。
- 长诗上下文按命中作品轮转选择，而不是让第一个作品占满预算。
- 金标准只补充事实同义表达，不删除原要求，也不修改 `assess` Prompt。

#### 完成内容

- `data/query_expansion/lexicon_v1.json`：新增 `lantern_festival`、`longing` 和
  作者“辛弃疾”。
- `app/services/query_expansion.py`：新增概念触发区间、显式多证据识别和单作品
  最多 2 个候选槽位的选择逻辑。
- `app/services/evidence_context.py`：上下文预算调整为 40 chunks / 4800 字符，
  长文本按作品轮转补全，支持长诗尾部事实。
- `data/eval/generation_rag_open_corpus_v1.json`：补充《江城子》的答案同义表达。
- 查询改写、生成评估、上下文选择和聊天图相关测试同步补齐。

#### 真实结果

环境为真实 MySQL、Qdrant `poem_chunks_v1`、Qwen `text-embedding-v4`、
`deepseek-chat`，在线策略为 `expanded-lexical-v1 + parent_context + assess`：

| 指标 | 修复前 | 修复后 |
| --- | ---: | ---: |
| 生成 holdout 通过 | 24/28 | 28/28 |
| 有答案准确率 | 0.809524 | 1.000000 |
| 拒答 P/R/F1 | 0.636364 / 1.000000 / 0.777778 | 1.000000 / 1.000000 / 1.000000 |
| 引用精确率 | 1.000000 | 1.000000 |
| 引用召回率 | 0.772727 | 1.000000 |
| 平均延迟 | 1748.391 ms | 2087.159 ms |
| P95 延迟 | 3549.023 ms | 4075.593 ms |

检索侧同一 50 条开放语料、Top-5：

| 策略 | 修复前 | 修复后 | Recall@5 | MRR |
| --- | ---: | ---: | ---: | ---: |
| `lexical-baseline-v1` | 36/50 | 36/50 | 0.678571 | 0.650794 |
| `expanded-lexical-v1` | 35/50 | 36/50 | 0.797619 | 0.722222 |

`expanded-lexical-v1` 的自然语言从 3/9 提升到 4/9，长文本从 0/4 提升到 1/4；
词法基线未回归。生成修复和检索提升不能互相替代：当前在线问答仍依赖 `assess`
兜底，Hybrid + `0.60` 仍需在独立 holdout 上复核。

#### 验证结果

- 定向测试：`40 passed, 2 warnings`。
- Ruff：`All checks passed!`。
- 真实生成评估：`28/28`、拒答 `7/7`、引用 P/R `1.0`。
- 真实检索评估：`expanded-lexical-v1` 36/50，`lexical-baseline-v1` 36/50。
- 评估报告继续保存在 Git 忽略的 `data/eval/reports/`。

#### 问题与风险

- 词典和候选槽位针对当前 28 条 holdout 的失败类型修改，存在小样本过拟合风险。
- 4800 字上下文预算尚未按模型 token 成本和长尾长诗做系统校准。
- 引用金标准仍是作品级，不能证明引用片段本身覆盖回答事实。
- 多证据检索集仍有 1/3 失败，生成集通过不代表检索层已经通用解决。

#### 下一步

1. 新增独立生成和检索 holdout，复核本轮修改的泛化。
2. 实现答案证据选择器，区分作品命中、事实命中与上下文补充。
3. 对比 `hybrid-rrf-v1 + 0.60`、Rerank、结构化过滤和当前在线策略。
4. 再决定在线检索策略切换、Embedding 维度升级和全量语料导入。

### [2026-09-23] 固定来源扩库到 1000 首与扩库冲击回归

#### 本次目标

- 把固定来源 `aopao/chinese-gushiwen` 从 100 首扩展到 1000 首。
- 复用现有转换、导入、切块和索引契约，不新增爬虫和数据库迁移。
- 观察 10 个分片、跨分片筛选和候选规模增长后的真实 RAG 退化。
- 把旧 50 条检索集明确降级为扩库冲击回归，停止在同一观察集上继续调参。

#### 做出的决定

- 固定 commit `c2345d0abf2404b8b3601e4afc2e8fd12f90d6c8`，使用
  `guwen0-1000.json` 至 `guwen9001-10000.json` 共 10 个分片。
- 转换器新增 `--input-dir`，按自然排序读取 `guwen*.json`，默认选择 1000 条。
- 先排除非诗词、明确文言文和低置信度记录，再做来源内去重和
  `dynasty_and_content_length_stratified_v1` 分层选择。
- 数据集版本升级为 `chinese-gushiwen-c2345d0-guwen-10000-v2`，避免与 100 首
  验证共用版本标识。
- 本轮显式 `--publish` 以验证公开浏览和在线检索；代码默认仍为草稿。
- 保留 100 首历史文档和结论，不覆盖为“当前指标”。

#### 完成内容

- `app/services/chinese_gushiwen_conversion.py`：支持 10 个分片、跨分片筛选、
  来源内去重、分层抽样和 v2 manifest。
- `apps/api/scripts/convert_chinese_gushiwen.py`：新增 `--input-dir`、
  `--output`、`--manifest` 和 `--limit` 组合。
- `apps/api/tests/test_chinese_gushiwen_conversion.py`：覆盖多分片、非法输入、
  字段映射、筛选、重复排除、分层抽样和候选不足。
- `data/import/generated/chinese-gushiwen-1000-v2.json`：本地生成的导入数据集，
  不进入 Git。
- `data/import/reports/chinese-gushiwen-1000-v2.manifest.json`：本地记录 10 个
  分片的 URL、SHA256、输入记录数和筛选分布，位于 Git 忽略目录。
- `data/import/reports/chinese-gushiwen-1000-v2.import.json`：本地记录 1000 条
  真实导入结果，位于 Git 忽略目录。
- `docs/features/20260923-chinese-gushiwen-1000-corpus.md`：记录来源、筛选、
  导入、索引、检索冲击、生成评估、风险和复现命令。

#### 真实结果

转换和筛选：

| 阶段 | 数量 |
| --- | ---: |
| 原始记录 | 10000 |
| 排除非诗词 | 4088 |
| 排除明确文言文 | 203 |
| 排除低置信度记录 | 3885 |
| 重复候选 | 37 |
| 候选唯一诗词 | 5875 |
| 最终选择 | 1000 |

选中分布：宋 435、唐 206、明 149、清 89、元 28、先秦 20、近代 16、当代 15、
南北朝 11、魏晋 9、汉 7、五代 6、金 3、隋 3、现代 2、未知 1；short 466、
medium 458、long 76。注释 624 首、译文 664 首、赏析 537 首。

真实导入和索引：

| 指标 | 结果 |
| --- | ---: |
| 导入总数 | 1000 |
| created | 902 |
| unchanged | 98 |
| failed | 0 |
| MySQL 已发布作品 | 1008 |
| MySQL 作品版本 | 1009 |
| MySQL chunks | 12415 |
| 扩库新增 chunks | 10346 |
| ready / pending chunks | 12415 / 0 |
| 本轮索引版本 | 902 |
| `poem_index_runs` 累计成功 / 失败 | 1009 / 0 |
| Qdrant points | 12415 |
| Qdrant 状态 | `green` |

1000 首候选池上的旧 50 条检索集，Top-5：

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `lexical-baseline-v1` | 36/50 | 0.678571 | 0.638889 | 1.000000 | 114.194 ms |
| `expanded-lexical-v1` | 34/50 | 0.761905 | 0.662698 | 0.375000 | 182.992 ms |
| `dense-baseline-v1` | 37/50 | 0.880952 | 0.815476 | 0.000000 | 176.095 ms |
| `hybrid-rrf-v1 + 0.50` | 42/50 | 0.940476 | 0.876984 | 0.375000 | 211.241 ms |
| `hybrid-rrf-v1 + 0.60` | 43/50 | 0.952381 | 0.888889 | 0.500000 | 218.330 ms |

100 首时 Hybrid + `0.60` 为 47/50、Recall@5 `0.988095`、MRR `0.927381`、无答案
准确率 `0.75`。扩库后召回仍高，但无答案准确率降到 `0.5`，多证据和领域内拒答
明显受挤压。

生成层在 1000 首真实语料快照上的结果：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 28/28 |
| 答案准确率 | 1.000000 |
| 拒答 P/R/F1 | 1.000000 / 1.000000 / 1.000000 |
| 引用精确率 | 0.933333 |
| 引用召回率 | 1.000000 |
| 平均延迟 | 2198.164 ms |
| P95 延迟 | 4325.333 ms |

生成结果仍然通过，但引用精确率从 `1.0` 降到 `0.933333`，说明回答正确时仍会有额外
引用噪声。28 条样本已经经历多轮修复，不能用来证明 1000 首语料上的泛化能力。

#### 验证结果

- 后端全量测试：`135 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- 转换专项测试：多分片、筛选、去重和分层抽样全部通过。
- 真实导入：902 created、98 unchanged、0 failed。
- 真实索引：902 个版本、10346 个新增 chunks、0 failed。
- 检索评估：五组 1000 首候选池对照已完成。
- 生成评估：28/28、拒答 7/7、引用精确率 `0.933333`。
- 评估报告继续保存在 Git 忽略的 `data/eval/reports/`。

#### 问题与风险

- 原 50 条检索集和 28 条生成集已被用于多轮调参，不能继续代表独立测试集。
- 扩库后 Dense/Hybrid 的召回更高，但领域内“作品在库、答案属性缺失”仍会漏拒。
- 引用精确率下降，说明答案事实正确和引用集合精确仍是两个指标。
- 跨来源作品合并、作者消歧和来源内版本差异审核仍未实现。
- `aopao/chinese-gushiwen` 未声明 LICENSE，只适合学习和非公开技术展示。
- Qdrant 当前 points 虽已超过 10000，但 `indexed_vectors_count=0` 仍需做性能验证，
  不能直接修改正式 collection。

#### 下一步

1. 新建独立于当前 50/28 条样本的 1000 首 holdout。
2. 重点覆盖多证据、领域内缺属性、引用噪声和作者/朝代/体裁结构化过滤。
3. 在同一独立 holdout 上对比在线 `expanded-lexical-v1`、
   `hybrid-rrf-v1 + 0.60` 和 Rerank。
4. 验证 Qdrant 检索延迟、HNSW 参数和 Embedding 维度升级成本。
5. 独立 holdout 稳定后再决定在线检索策略切换和云部署展示。

### [2026-09-23] 独立 1000 首 holdout 与在线 Hybrid 检索切换

#### 本次目标

- 新建独立于旧 50/28 条调参集的检索和生成 holdout。
- 在同一候选池和真实模型环境中比较词法扩展、Dense 和融合检索。
- 只在独立 holdout 支持时切换在线策略，并保留基础设施故障降级和回滚路径。
- 公开 HTTP、SSE 事件和数据库契约保持不变。

#### 背景与问题

扩库后旧 50 条检索集的无答案准确率明显下降，Dense/Hybrid 虽然召回更高，但该集
已经被多轮观察和调参，不能继续作为策略选择依据。在线问答此前固定使用
`expanded-lexical-v1`，导致已经完成真实联调的 Dense 和 Hybrid 无法进入端到端链路。

#### 做出的决定

- 新建 `retrieval-holdout-1000-v1` 和 `generation-holdout-1000-v1`，不把旧 50/28
  条样本混入新 holdout 结论。
- 在线组合使用 `expanded-lexical-v1 + Dense + RRF`，实际公开策略名为
  `hybrid-rrf-v1`。
- Dense 在线分支使用 `CHAT_DENSE_MIN_SCORE=0.60`，只负责过滤明显跨域候选，不承担
  可答性判定。
- 构造阶段缺少 Qdrant/DashScope 配置或初始化失败时直接降级到
  `expanded-lexical-v1`。
- 运行期只对 `EMBEDDING_PROVIDER_ERROR` 和 `VECTOR_STORE_ERROR` 降级，其他错误
  继续抛出。
- 不为唯一检索失败样例增加金标准特例，不继续用旧调参集搜索阈值。

#### 完成内容

- `app/services/chat.py`：`build_chat_retrieval()` 改为异步组合在线检索，并在 SSE
  和生成评估的 `finally` 中关闭 Embedding、Qdrant 资源。
- `app/services/hybrid_retrieval.py`：支持 `fallback_on_dense_error`，只对指定基础设施
  错误降级到词法分支。
- `app/core/config.py` 和 `.env.example`：新增 `CHAT_DENSE_MIN_SCORE=0.60`。
- `apps/api/scripts/evaluate_generation.py`：评估在线图时复用真实检索栈并正确释放资源。
- `apps/api/tests/test_chat.py` 和 `apps/api/tests/test_hybrid_retrieval.py`：覆盖在线
  组合、降级、非降级异常和资源生命周期。
- `data/eval/retrieval_holdout_1000_v1.json`、`data/eval/generation_holdout_1000_v1.json`：
  新增独立 holdout。
- `docs/features/20260923-independent-1000-holdout.md`：记录数据集、指标、失败边界、
  降级和回滚方式。

#### 真实结果

独立 `retrieval-holdout-1000-v1`，Top-5：

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `expanded-lexical-v1` | 44/50 | 0.857143 | 0.758730 | 1.0 | 348.243 ms | 1087.670 ms |
| `hybrid-rrf-v1` | 40/50 | 0.869048 | 0.735714 | 0.5 | 289.602 ms | 433.798 ms |
| `expanded-lexical-v1 + Dense + RRF` | 49/50 | 0.976190 | 0.842857 | 1.0 | 489.661 ms | 1198.665 ms |

在线组合的唯一检索失败为 `long-holdout-qiupuge-white-hair-02`，未增加特例。

独立 `generation-holdout-1000-v1`：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 26/28 |
| 有答案准确率 | 0.904762 |
| 拒答准确率 | 1.000000 |
| 拒答 P/R/F1 | 0.777778 / 1.000000 / 0.875000 |
| 引用精确率 | 0.937500 |
| 引用召回率 | 0.833333 |
| 平均延迟 | 4098.369 ms |
| P95 延迟 | 5721.679 ms |

两条失败样例为 `gen-holdout-multi-farewell-home` 和
`gen-holdout-multi-hero-people`，均被 `assess` 判为 `missing_fact`。失败集中在
多证据覆盖与可答性判定，不应通过放宽引用校验或金标准特例掩盖。

#### 验证结果

- 后端全量测试：`151 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- Chat/Hybrid 定向测试：`20 passed`。
- 真实检索评估：三条策略在同一 holdout 完成，在线组合 49/50。
- 真实生成评估：`26/28`、拒答 `7/7`。
- 真实服务：MySQL、Qdrant、Qwen Embedding 和 `deepseek-chat` 均完成调用。

#### 问题与风险

- 50/28 条 holdout 仍属小样本，不能表述为生产泛化能力。
- 在线 Hybrid 的平均延迟和 P95 高于纯词法分支。
- `assess` 对多证据问题存在过度严格拒答，仍需要新的独立样本复核。
- 基础设施故障降级只保证可用性，不代表降级结果与在线 Hybrid 等价。
- 当前没有旧向量清理、active index 切换和跨库对账。

#### 回滚方式

如果真实线上指标恶化，把在线检索组合退回 `ExpandedRetrievalService`，移除 Hybrid
分支，保留 Qdrant 索引和离线评估能力。该回滚不涉及数据库迁移，也不改变公开 HTTP
和 SSE 事件结构。

#### 下一步

1. 为多证据问题建立明确的证据覆盖评估和 `assess` 判定口径。
2. 新建下一批独立样本，重点覆盖多证据、引用噪声和结构化过滤。
3. 评估 Rerank、低召回重写重试和作者/朝代/体裁过滤。
4. 验证 Qdrant HNSW 参数、检索延迟和 Embedding 维度升级成本。
5. 下一批样本稳定后再考虑云部署展示。

### [2026-09-23] 加权 RRF v2 与 holdout 回归复跑

#### 本次目标

- 修复独立 holdout 暴露的通用检索排序问题，不增加样本 ID 或金标准作品特例。
- 让生成评估 CLI 的默认入口与当前 1000 首独立 holdout 保持一致。
- 用同一批 50/28 条样本复跑完整在线链路，记录收益和性能代价。
- 明确该批样本转为回归集后，不能再用于证明未观察泛化能力。

#### 背景与问题

首次独立 holdout 中，在线组合为检索 49/50、生成 `26/28`。检索失败集中在秋浦歌
白发案例；生成失败集中在两个多证据问题。根因不是缺少某一条金标准，而是：

1. 查询扩展后所有召回路径等权融合，显式标题、概念扩展和普通内容词没有区分。
2. 单个显式标题命中的作品可能被多条 note chunk 占满，完整作品没有保留槽位。
3. `所见` 等自然语言疑问词仍参与内容匹配，白发夸张没有可审查的领域规则。

#### 做出的决定

- 在现有查询改写和 RRF 融合内做通用权重，不按样本 ID、问题文本或金标准作品 ID
  增加特例。
- 显式标题命中的作品保留一个 poem 粒度完整篇章槽位，其余候选继续按融合分排序。
- 将 `所见` 等查询脚手架加入停用词，把“白发三千丈”映射为版本化
  `white_hair_exaggeration` 受控概念。
- 生成评估 CLI 默认数据集切换为 `generation_holdout_1000_v1.json`；旧开放语料
  和 12 条种子集仍可通过 `--dataset` 复现。
- 当前 50/28 条样本完成诊断后转为回归集，下一轮泛化结论必须使用新样本。

#### 完成内容

- `app/services/query_expansion.py`：增加查询来源权重、加权 RRF、显式标题完整作品
  槽位和通用停用词处理。
- `data/query_expansion/lexicon_v1.json`：新增可审查的 `white_hair_exaggeration`
  概念规则。
- `apps/api/scripts/evaluate_generation.py`：默认数据集切换到 1000 首独立 holdout。
- `apps/api/tests/test_query_expansion.py`：增加白发夸张直接回归测试。
- `apps/api/tests/test_generation_evaluation.py`：增加生成评估 CLI 默认数据集契约
  测试。
- 更新 README、项目导览、前后端契约和本开发日志的当前指标；历史章节保留旧结果。

#### 真实结果

同一 `retrieval-holdout-1000-v1`、Top-5：

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `expanded-lexical-v1` | 48/50 | 0.952381 | 0.880952 | 1.0 | 399.557 ms | 1082.055 ms |
| `hybrid-rrf-v1` | 40/50 | 0.869048 | 0.735714 | 0.5 | 273.208 ms | 431.425 ms |
| `expanded-lexical-v1 + Dense + RRF` | 50/50 | 1.000000 | 0.887698 | 1.0 | 1006.362 ms | 2944.838 ms |

在线组合的检索失败已经清零。加权后的成本也很明确：平均延迟从此前同集
`489.661 ms` 增至 `1006.362 ms`，P95 从 `1198.665 ms` 增至 `2944.838 ms`。

生成回归结果：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 28/28 |
| 有答案准确率 | 1.000000 |
| 拒答准确率 | 1.000000 |
| 拒答 P/R/F1 | 1.000000 / 1.000000 / 1.000000 |
| 引用精确率 | 0.971429 |
| 引用召回率 | 1.000000 |
| 平均延迟 | 5687.155 ms |
| P95 延迟 | 9481.742 ms |

多证据类平均延迟 `8817.328 ms`、P95 `9940.227 ms`。回答正确率提升的代价是延迟，
不能把 `28/28` 单独表述为生产级质量。

报告位置：

- `data/eval/reports/retrieval_holdout_1000_v1_expanded_after_weighting_v2.json`
- `data/eval/reports/retrieval_holdout_1000_v1_hybrid_after_weighting_v2.json`
- `data/eval/reports/retrieval_holdout_1000_v1_expanded_hybrid_after_weighting_v2.json`
- `data/eval/reports/generation_holdout_1000_v1_after_weighting_v2.json`

#### 验证结果

- 后端全量测试：`160 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- 真实检索回归：三条策略同集完成，在线组合 50/50。
- 真实生成回归：`28/28`、拒答 `7/7`。
- 真实服务：MySQL、Qdrant、Qwen Embedding 和 `deepseek-chat` 均完成调用。

#### 问题与风险

- 50/28 条样本已经参与失败诊断和修复，只能作为回归集，不能继续声称独立泛化。
- 加权 RRF 提高了检索延迟，在线组合 P95 已接近 3 秒。
- 多证据生成 P95 已接近 10 秒，是当前最明显的端到端性能瓶颈。
- 白发规则仍是受控词典能力，需要验证是否能泛化到更多夸张、愁绪和时间流逝问题。
- 当前没有 Rerank、低召回重写重试、结构化过滤、缓存和并发压测。

#### 下一步

1. 新建下一批未观察的检索和生成 holdout，覆盖夸张愁绪、多证据和引用噪声。
2. 优化检索并发、候选裁剪、缓存和上下文预算，先降低在线与多证据延迟。
3. 在性能预算内评估 Rerank、结构化过滤和低召回重写重试。
4. 验证 Qdrant HNSW 参数、Embedding 维度升级成本和跨库索引对账。
5. 本地性能和质量门槛稳定后，再启动云服务器、域名和 HTTPS 部署。

### [2026-09-24] 独立 holdout v2 与粒度感知 Dense 阈值

#### 本次目标

- 新建第二批未观察的检索和生成 holdout，替换已经转为回归集的 50/28 条样本。
- 修复 v2 暴露的通用检索问题，不按样本 ID、问题文本或金标准作品 ID 增加特例。
- 重新标定 Dense 分数下限，避免“为了拒答把主文本证据一起过滤掉”。
- 把 v2 的数据契约、真实指标和失败边界写入文档，冻结为回归集。

#### 背景与问题

v1 的 50/28 条样本已经参与失败诊断和修复，只能作为回归集。为了继续获得未观察证据，
本轮新建：

1. `retrieval-holdout-1000-v2`：46 条，38 条有答案 + 8 条无答案。
2. `generation-holdout-1000-v2`：26 条，16 条有答案 + 10 条拒答。

两份数据集的问题与 v1 完全不重叠，金标准和引用都通过选择器在转换后语料中核对。
首轮真实评估暴露的问题集中在三处：

1. 结构化主题查询（作者 + 朝代 + 体裁 + 主题）被显式标题槽位挤掉正文证据。
2. 多标题查询优先命中单行 chunk，完整作品块没有保留槽位。
3. 白居易长诗类主文本候选的余弦分数落在 `0.58` 到 `0.60` 之间，被全局阈值整段过滤。

#### 做出的决定

- 保持全局 `CHAT_DENSE_MIN_SCORE=0.60` 不变，不做“整体降到 `0.55`”的粗放调整。
- Dense 过滤按粒度区分：`poem` 和 `line` 主文本允许 `0.02` 容差（有效下限
  `0.58`），`note` 仍严格使用调用方阈值。理由是短诗和单行向量天然比长注释向量
  分数低，同一阈值不能同时服务两种粒度。
- 结构化主题查询保留一个正文候选，多标题查询优先完整 `poem` 块而不是单行。
- `no-answer-v2-xinqiji-office-08` 保持在检索层失败，不加金标准特例，由在线
  `assess` 节点负责拒答。
- v2 的 46/26 条样本完成诊断后同样转为回归集，下一轮泛化结论必须使用 v3。

#### 完成内容

- `apps/api/app/services/dense_retrieval.py`：新增 `_PRIMARY_TEXT_SCORE_TOLERANCE = 0.02`
  和 `_effective_min_score`，只对 `poem`/`line` 放宽下限。
- `apps/api/app/services/query_expansion.py`：结构化主题查询保留正文候选；多标题查询优先
  完整作品块。
- `apps/api/tests/test_dense_retrieval.py`：新增粒度感知阈值回归测试，同时验证
  `poem`/`line` 保留和 `note` 过滤。
- `apps/api/tests/test_query_expansion.py`：新增结构化主题和多标题回归测试。
- `data/eval/retrieval_holdout_1000_v2.json`、`data/eval/generation_holdout_1000_v2.json`：
  新建第二批独立 holdout。
- `apps/api/tests/test_retrieval_evaluation.py`、`test_generation_evaluation.py`：
  增加 v2 覆盖度、唯一性和金标准可定位性契约测试。
- `apps/api/scripts/profile_retrieval.py`：新增只读检索剖析脚本，输出候选排名和
  分数，用于定位失败而不是猜测。
- 更新 README、项目导览、前后端契约和检索相关功能文档的当前指标。

#### 真实结果

`retrieval-holdout-1000-v2`，Top-5：

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `expanded-lexical-v1` | 38/46 | 0.815789 | 0.763158 | 0.875 | 411.059 ms | 1222.852 ms |
| `hybrid-rrf-v1` | 36/46 | 0.855263 | 0.761842 | 0.500 | 301.742 ms | 572.421 ms |
| `expanded-lexical-v1 + Dense + RRF`（修复前） | 40/46 | 0.868421 | 0.789474 | 0.875 | 952.536 ms | 2717.191 ms |
| `expanded-lexical-v1 + Dense + RRF`（本轮修复后） | 45/46 | 1.000000 | 0.907895 | 0.875 | 874.575 ms | 2770.212 ms |

剩余唯一失败为 `no-answer-v2-xinqiji-office-08`，属于“话题命中、答案缺失”的
领域内缺属性样本。检索层召回相关诗句是正确行为，拒答由在线 `assess` 负责，
因此该条不计入本轮检索修复目标。

`generation-holdout-1000-v2`（26 条，真实 `deepseek-chat`）：

| 阶段 | 通过 | 有答案准确率 | 拒答准确率 | 引用 P/R | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 检索修复前 | 24/26 | 0.875000 | 1.000000 | 1.0 / 1.0 | 4633.567 ms | 7782.879 ms |
| 检索修复后 | 26/26 | 1.000000 | 1.000000 | 1.0 / 1.0 | 4699.931 ms | 8422.616 ms |

此前两条失败样例 `gen-v2-tianmu-freedom` 和 `gen-v2-qingyuan-search` 都缺必需事实：
《梦游天姥吟留别》缺“且放白鹿青崖间”，《青玉案·元夕》缺“东风夜放花千树”。
修复后两条都能引用完整 `poem` 块并命中全部必需事实，说明完整作品槽位的修复同时
改善了端到端回答覆盖。该结果不改变“v2 已转为回归集”的结论。

报告位置：

- `data/eval/reports/retrieval_holdout_1000_v2_expanded_baseline.json`
- `data/eval/reports/retrieval_holdout_1000_v2_hybrid_baseline.json`
- `data/eval/reports/retrieval_holdout_1000_v2_expanded_hybrid_baseline.json`
- `data/eval/reports/retrieval_holdout_1000_v2_expanded_hybrid_final.json`
- `data/eval/reports/generation_holdout_1000_v2_baseline.json`
- `data/eval/reports/generation_holdout_1000_v2_after_retrieval_fixes.json`

#### 验证结果

- Dense 定向测试：`7 passed, 2 warnings`。
- 检索相关定向测试（query expansion / hybrid / evidence context / dense）：
  `60 passed, 2 warnings`。
- Ruff：`All checks passed!`。
- 真实检索评估：三条策略同集完成，在线组合从 40/46 提升到 45/46。
- 真实生成评估：检索修复后 `26/26`、拒答 `10/10`、引用 P/R 均为 `1.0`。
- 真实服务：MySQL、Qdrant（宿主机 `6335/6336`）、Qwen Embedding、DeepSeek 均完成调用。

#### 问题与风险

- 46/26 条样本已经参与失败诊断，只能作为回归集，不能继续声称独立泛化。
- 粒度容差是一个通用规则，但它只覆盖“主文本分数略低于阈值”这一种情况；
  更长的作品和更短的词牌仍需在 v3 上复核。
- 无答案准确率仍为 `0.875`，检索层不能独立完成拒答判定。
- 在线组合 P95 仍在 `2.7 s` 量级，性能优化仍未开始。

#### 回滚方式

把 `_effective_min_score` 的调用还原为 `item.score >= self.min_score`，即恢复所有
粒度统一阈值。该回滚只影响 Dense 候选过滤，不涉及数据库迁移、公开 HTTP 或 SSE 事件。

#### 下一步

1. 用新样本验证粒度容差是否泛化到更多长诗、短词和小令。
2. 降低在线检索 P95，先做候选裁剪、并发和缓存，再考虑 Rerank。
3. 用 v3 样本复核 v2 上的检索和生成收益，避免继续在同一批样本上调参。
4. 建立 v3 样本前，不把 v2 结果写成生产级质量结论。
5. 本地质量和性能门槛稳定后，再启动云服务器、域名和 HTTPS 部署。

### [2026-09-24] 在线 RAG 可观测性与查询变体上限

#### 本次目标

- 补齐在线 RAG 每个阶段的耗时观测，定位慢请求发生在改写、检索、判定、生成还是校验。
- 让流结束日志能够按请求、会话和助手消息关联，并记录策略、候选数、判定状态、TTFT
  和总耗时。
- 增加查询变体上限，限制扩展分支数量，同时保留原查询和可解释的权重顺序。
- 保持公开 HTTP、SSE 和数据库契约不变，并在 v2 回归集上确认没有质量回退。

#### 背景与问题

此前只有整次问答的总耗时和最终消息状态。在线链路包含查询改写、Hybrid 检索、
LLM 可答性判定、流式生成和引用校验，任一阶段变慢时都无法从现有日志区分。查询扩展
也没有统一上限，长查询或多实体查询可能扩大检索扇出。

本轮不引入指标系统，而是先用 LangGraph 内部事件和结构化日志建立最小可观测闭环，
为后续并发、候选裁剪、缓存和 Rerank 优化提供基线。

#### 做出的决定

- `rewrite`、`retrieval`、`assess`、`generation` 和 `validate` 使用 `perf_counter`
  计时，并在节点 `finally` 中发出内部 `timing` 事件。
- `ChatService` 只消费 `timing`，不把它转换为公开 SSE；`done` 仍严格为
  `{finish_reason, latency_ms}`。
- 查询扩展默认上限设为 `8`，配置范围为 `1-20`。先按权重选变体，再恢复原始顺序，
  原查询权重最高，不会被裁剪。
- 本轮只在 v2 回归集做同集复跑。单次延迟下降不能归因于变体裁剪，也不替代正式
  A/B 或 v3 独立泛化验证。

#### 完成内容

- `apps/api/app/core/config.py`：新增 `chat_query_variant_limit`，默认 `8`、
  范围 `1-20`。
- `.env.example`：新增 `CHAT_QUERY_VARIANT_LIMIT=8`。
- `apps/api/app/services/query_expansion.py`：新增 `max_variants` 参数、权重表、
  稳定裁剪和非法值校验。
- `apps/api/app/ai/graphs/rag.py`：为五个节点增加内部 `timing` 事件，失败路径也在
  `finally` 中记录耗时。
- `apps/api/app/services/chat.py`：聚合阶段耗时，记录候选/入选数量、策略、判定状态、
  判定原因、查询变体上限、TTFT 和总耗时；完成使用 info，失败使用 warning。
- `apps/api/tests/test_query_expansion.py`：覆盖非法上限、按权重裁剪、保留原查询和
  恢复原顺序。
- `apps/api/tests/test_chat.py`：覆盖公开 SSE 不含 `timing`、`done` 字段严格不变，
  以及完成日志字段和值。
- 新建 `docs/features/20260924-online-rag-observability.md`，并同步 README、项目导览、
  接口契约和本开发日志。

#### 真实结果

`retrieval-holdout-1000-v2`，Top-5 在线组合：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 45/46 |
| Recall@5 | 1.000000 |
| MRR | 0.907895 |
| 无答案准确率 | 0.875 |
| 平均延迟 | 738.465 ms |
| P95 | 1970.978 ms |

唯一检索失败仍是 `no-answer-v2-xinqiji-office-08`，属于领域内缺属性样本，拒答由
在线 `assess` 负责。

`generation-holdout-1000-v2`，真实 `deepseek-chat`：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 26/26 |
| 有答案准确率 | 1.000000 |
| 拒答 | 10/10 |
| 引用 P/R | 1.0 / 1.0 |
| 平均延迟 | 4043.728 ms |
| P95 | 6566.794 ms |

报告位置：

- `data/eval/reports/retrieval_holdout_1000_v2_after_observability.json`
- `data/eval/reports/generation_holdout_1000_v2_after_observability.json`

本轮延迟低于上一版同集记录，但只有单次环境复跑，不能作为变体裁剪的因果结论。

#### 验证结果

- 后端全量测试：`176 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- 公开 SSE：不包含 `timing`；`done` 仍严格只有 `finish_reason` 和 `latency_ms`。
- 真实检索：在线组合 45/46、Recall@5 `1.0`、MRR `0.907895`。
- 真实生成：`26/26`、拒答 `10/10`、引用 P/R 均为 `1.0`。
- 真实服务：MySQL、Qdrant、Qwen Embedding 和 `deepseek-chat` 均完成调用。

#### 问题与风险

- 当前指标只写入日志，没有聚合、采样、保留策略或告警。
- 变体上限是静态配置，没有按查询类型或实时延迟动态调整。
- 单次 v2 复跑只能证明本轮没有明显质量回退，不能证明所有查询都能泛化。
- `timing` 是内部实现事件，未来若公开必须单独做契约评审。

#### 回滚方式

短期可将 `CHAT_QUERY_VARIANT_LIMIT` 调到上限 `20`；完整回滚需在 `ChatService`
构造检索服务时移除 `max_variants` 参数，并移除内部计时事件的消费。回滚不涉及
数据库迁移、公开 HTTP 或 SSE 变更。

#### 下一步

1. 为在线 RAG 日志增加指标聚合、采样和慢请求告警。
2. 基于阶段耗时评估检索并发、候选裁剪和缓存，而不是先引入 Rerank。
3. 新建 v3 检索和生成 holdout，复核变体上限和粒度容差的泛化能力。
4. 在本地质量和性能门槛稳定后，再启动云服务器、域名和 HTTPS 部署。

### [2026-09-24] 在线 RAG 性能优化：资源复用与批量 Embedding

#### 本次目标

- 定位并降低在线检索的固定开销，在不牺牲 v2 回归质量的前提下缩短平均延迟和 P95。
- 复用应用进程级的模型与向量库连接，消除每个请求重复构造客户端和连接的成本。
- 把一次查询的所有扩展变体合并为一次 Embedding 请求和一次向量 ID 回查。
- 统一离线检索评估与在线检索的阈值口径，避免同一实现出现两套通过率。
- 保持公开 HTTP、SSE 和数据库契约不变，本轮不引入 Rerank，不做云部署。

#### 背景与问题

加权 RRF 和在线上线后，v2 回归集检索质量达到 45/46、MRR `0.907895`，但性能代价
明显：

1. 在线组合平均延迟 `874.575 ms`、P95 `2770.212 ms`，多证据长查询更慢。
2. 每个问答请求都重新构造 Qwen Embedding Provider 和 Qdrant Client，重复付出
   初始化与连接建立成本。
3. 查询扩展产生的每个变体分别调用一次 Embedding，网络往返随变体数线性增长。
4. 每个变体的向量候选分别回查 MySQL，产生重复查询和重复 ORM 映射。
5. `evaluate_retrieval.py` 不传 `--min-score` 时使用脚本内部默认值，与线上
   `CHAT_DENSE_MIN_SCORE=0.60` 不一致，同一实现出现 `42/46` 与 `45/46` 的口径分裂。

#### 做出的决定

- Qwen Embedding Provider 和 `AsyncQdrantClient` 提升为应用进程级共享实例，通过
  应用生命周期管理和依赖注入复用，不再按请求构造。
- `ExpandedRetrievalService` 一次性批量 Embedding 所有查询变体，再按变体顺序执行
  Qdrant 搜索，最后按 `chunk_id` 去重融合。
- 跨变体的向量 ID 回查合并为一次 MySQL 查询，减少数据库往返。
- Qdrant 搜索本轮仍保持串行：在线请求持有的 `AsyncSession` 不能并发复用，只有在
  引入独立会话或连接池隔离后才适合并行。先保证正确性，再评估并发收益。
- 本轮不引入 Rerank。先降低现有链路的固定开销并统一评估口径，避免在慢链路上继续
  叠加模型调用。
- `evaluate_retrieval.py` 的 `--min-score` 默认改为 `None`：`dense`、`hybrid`、
  `expanded-hybrid` 未显式传参时读取 `settings.chat_dense_min_score`，使报告与在线
  一致；`lexical`、`expanded` 输出 `min_score=not-applicable`。显式传参仍可覆盖，
  便于做阈值诊断。
- 公开 `GET /api/v1/search/evidence` 的参数和响应、在线 SSE 事件结构、引用编号规则
  和数据库表结构均不变。

#### 完成内容

- `apps/api/app/main.py`、`apps/api/app/api/deps.py`：在应用生命周期内创建并复用
  Qwen Embedding Provider、Qdrant Client 和检索 Service 依赖。
- `apps/api/app/services/chat.py`：改为消费共享检索依赖，不再按请求构造。
- `apps/api/app/services/retrieval.py`：新增 `search_evidence_batch()` 批量协议，
  `ExpandedRetrievalService` 优先调用批量能力。
- `apps/api/app/services/dense_retrieval.py`、`hybrid_retrieval.py`：实现批量
  Embedding 与合并向量 ID 回查，保持单查询路径兼容。
- `apps/api/scripts/profile_retrieval.py`：支持记录批量 Embedding 调用和 Qdrant
  调用次数，用于区分固定开销和检索耗时。
- `apps/api/scripts/evaluate_retrieval.py`：新增 `resolve_min_score()`，默认口径
  对齐线上 `CHAT_DENSE_MIN_SCORE`。
- `apps/api/tests/`：补充批量检索、资源生命周期、降级路径和阈值默认值回归测试；
  修正 `test_hybrid_retrieval.py` 对字典调用记录的断言。
- `docs/features/20260924-online-rag-performance.md`：记录资源生命周期、批量策略、
  串行原因、性能数据和回滚方式。

#### 真实结果

`retrieval-holdout-1000-v2`，Top-5 在线组合：

| 指标 | 优化前 | 优化后 |
| --- | ---: | ---: |
| 通过 | 45/46 | 45/46 |
| Recall@5 | 1.000000 | 1.000000 |
| MRR | 0.907895 | 0.907895 |
| 无答案准确率 | 0.875 | 0.875 |
| 平均延迟 | 874.575 ms | 483.760 ms |
| P95 | 2770.212 ms | 1239.925 ms |

唯一失败仍是 `no-answer-v2-xinqiji-office-08`，属于领域内缺属性样本，拒答由在线
`assess` 负责。正式报告为
`data/eval/reports/retrieval_holdout_1000_v2_after_batch_perf_min060.json`，必须显式
带线上 `0.60` 阈值口径；不带 `--min-score` 的旧诊断报告 `42/46` 不再作为正式结果。

批量 Embedding 剖析结果：

| 样本 | 批量化后总耗时 | Embedding | Qdrant |
| --- | ---: | ---: | ---: |
| `long-v2-changhen-tail-01` | 2021.648 ms | 一次 8 输入，432.784 ms | 8 次，合计 546.926 ms |
| `multi-v2-changhen-yulin-01` | 1451.410 ms | 一次 8 输入，264.318 ms | - |
| `structured-v2-song-ci-sorrow-02` | 484.000 ms | 一次 6 输入，197.615 ms | - |

旧逐变体版本的 `multi-v2-changhen-yulin-01` 总耗时为 `4451.233 ms`，
`structured-v2-song-ci-sorrow-02` 为 `1715.326 ms`，说明批量 Embedding 是长查询
和多变体查询的主要收益来源。剖析中同批请求共享批量耗时，属于近似统计。

真实 `deepseek-chat` 生成评估在同一 v2 集复跑两次：

| 指标 | 第一次 | 第二次 |
| --- | ---: | ---: |
| 通过 | 25/26 | 25/26 |
| 拒答 | 10/10 | 10/10 |
| 引用 P/R | 1.0 / 1.0 | 1.0 / 1.0 |
| 平均延迟 | 3768.214 ms | 3596.143 ms |
| P95 | 6856.405 ms | 6490.154 ms |

两次失败样本分别为 `gen-v2-qingyuan-search` 和 `gen-v2-tianmu-freedom`，答案语义基本
正确，只是没有逐字命中评估使用的严格短语。此前为提高逐字命中率临时加入的引用提示词
已经撤回，对应报告 `generation_holdout_1000_v2_after_quote_prompt.json` 不作为最终
结果。生成波动说明当前评估对措辞仍敏感，不能用单次复跑判断检索优化造成质量回退。

#### 验证结果

- 后端全量测试：`180 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- 定向测试曾达到 `70 passed`；`evaluate_retrieval.py --help` 正常。
- 公开 SSE 和数据库契约未变；批量检索仅新增内部协议。
- 真实服务：MySQL、Qdrant、Qwen Embedding 和 `deepseek-chat` 均完成调用。

#### 问题与风险

- 共享 `QwenEmbeddingProvider` 和 `AsyncQdrantClient` 尚未做跨请求并发负载验证，
  当前只能证明单请求和串行回归正确。
- 在线 `AsyncSession` 不能跨并发搜索复用，因此 Qdrant 搜索仍串行；真正的并发收益
  需要先解决会话隔离和连接池边界。
- 向量 ID 全量回查在 1000 首规模可用，语料继续增长后需要分块、限制候选量或改为
  只回查 Top-K 候选。
- 剖析脚本把同一批请求的耗时归属到每个变体，数据只能用于趋势判断，不能当作精确
  分摊。
- 生成评估对短语措辞敏感，两次复跑失败样本不同，仍缺少更稳定的语义级引用评估。
- 本轮未引入 Rerank、缓存和候选裁剪，检索质量上限和进一步延迟优化空间仍在。

#### 回滚方式

如果共享资源或批量检索在生产负载下出现并发问题，可恢复按请求构造 Provider 和
Client、逐变体 Embedding 与逐变体回查的实现；该回滚不涉及数据库迁移、公开 HTTP
或 SSE 契约。阈值口径修复应保留：如需复现旧诊断结果，显式传
`--min-score 0` 即可，不应恢复脚本内部与线上不一致的默认值。

#### 下一步

1. 新建 v3 检索和生成 holdout，复核批量 Embedding、粒度容差和变体上限的泛化能力。
2. 在独立数据库会话前提下压测共享 Provider/Client 的跨请求并发和 Qdrant 并行搜索。
3. 评估候选裁剪、Embedding 缓存和查询结果缓存，再决定是否引入 Rerank。
4. 把生成评估从严格短语命中升级为引用证据覆盖与语义一致性指标。
5. 本地质量、性能和并发门槛稳定后，再启动云服务器、域名和 HTTPS 部署。

### [2026-09-24] 第三批独立 holdout v3

#### 本次目标

- 新建第三批未观察的检索和生成 holdout，复核批量 Embedding、资源复用、粒度容差和
  查询变体上限的泛化能力。
- 覆盖精确引用、短语、标题、作者、朝代、多证据、自然语言、长诗尾部、结构化筛选，
  以及跨域、领域内缺实体和缺属性拒答。
- 用在线实现执行真实评估，记录质量、延迟、失败边界和复现命令。
- 创建后冻结 v3；不再根据 v3 失败选择实现参数，下一次泛化验证必须新建 v4。

#### 背景与问题

v1 和 v2 都已经参与失败诊断或修复，只能作为回归集。在线检索随后完成了资源复用和
批量 Embedding，并增加了查询变体上限。需要在问题不重叠的新样本上确认这些改动没有
只在旧集有效，同时观察粒度感知 Dense 阈值是否适用于更多长诗、短词和小令。

#### 做出的决定

- 新建 `retrieval-holdout-1000-v3`（46 条）和
  `generation-holdout-1000-v3`（26 条），问题文本与 v1/v2 完全不重叠。
- 检索集使用 38 条有答案 + 8 条无答案，生成集使用 16 条答案 + 10 条拒答。
- 契约测试增加 v3 的版本、数量、分类、唯一性和问题不相交检查，并复用选择器
  验证金标准可在 1000 首转换语料中定位。
- 创建后做集合校验，确认 v3 检索金标准作品和生成引用作品均与 v1/v2 无交集。
- 真实报告落盘后即冻结 v3。两个失败样本都不触发实现修改。

#### 完成内容

- `data/eval/retrieval_holdout_1000_v3.json`：46 条第三批独立检索 holdout。
- `data/eval/generation_holdout_1000_v3.json`：26 条第三批独立生成 holdout。
- `apps/api/tests/test_retrieval_evaluation.py`：增加 v3 契约覆盖。
- `apps/api/tests/test_generation_evaluation.py`：增加 v3 契约覆盖。
- `data/eval/reports/retrieval_holdout_1000_v3_expanded_hybrid.json`：在线组合报告。
- `data/eval/reports/retrieval_holdout_1000_v3_expanded.json`：查询扩展词法报告。
- `data/eval/reports/retrieval_holdout_1000_v3_hybrid.json`：普通 Hybrid 报告。
- `data/eval/reports/generation_holdout_1000_v3.json`：真实 `deepseek-chat` 报告。
- 同步 README、项目导览、功能文档索引、在线性能文档和本开发日志。

#### 真实结果

`retrieval-holdout-1000-v3`，Top-5：

| 策略 | 通过 | Recall@5 | MRR | 无答案准确率 | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `expanded-lexical-v1 + Dense + RRF` | 45/46 | 1.000000 | 0.929825 | 0.875 | 519.561 ms | 1280.804 ms |
| `expanded-lexical-v1` | 44/46 | 0.973684 | 0.890351 | 0.875 | 220.978 ms | 776.836 ms |
| `hybrid-rrf-v1` | 35/46 | 0.815789 | 0.759649 | 0.625 | 266.291 ms | 431.833 ms |

在线组合仍是质量最高的路径。唯一失败为
`no-answer-v3-dufu-death-year-08`：检索层召回了杜甫相关注释，但没有直接年份证据。
该条属于领域内缺属性问题，在线 `assess` 已正确拒答，不增加检索层特例。

`generation-holdout-1000-v3`（26 条，真实 `deepseek-chat`）：

| 指标 | 结果 |
| --- | ---: |
| 通过 | 25/26 |
| 有答案准确率 | 0.937500 |
| 拒答准确率 | 1.000000 |
| 拒答 P/R/F1 | 1.0 / 1.0 / 1.0 |
| 引用精确率/召回率 | 1.0 / 1.0 |
| 平均延迟 | 4100.890 ms |
| P95 | 6456.598 ms |

唯一失败为 `gen-v3-guazhou-homesick`。回答命中了“春风又绿江南岸”，但缺少
`distance` 事实“京口瓜洲一水间 / 钟山只隔数重山”；引用 P/R 仍为 `1.0`，语义
基本正确，主要是严格事实覆盖不足。

#### 验证结果

- 检索评估契约测试：`12 passed, 2 warnings`。
- 生成评估契约测试：`12 passed, 2 warnings`。
- 真实检索：在线组合 45/46、Recall@5 `1.0`、MRR `0.929825`。
- 真实生成：25/26、拒答 `10/10`、引用 P/R `1.0 / 1.0`。
- 真实服务：MySQL、Qdrant、Qwen Embedding 和 `deepseek-chat` 均完成调用。

#### 问题与风险

- v3 已经完成真实观察，只能作为回归集，不能继续作为未观察泛化证据。
- 检索层仍不能独立判定“话题命中但答案缺失”，无答案准确率保持 `0.875`。
- 生成评估仍对严格事实短语敏感，单条失败不足以证明通用实现缺陷。
- v3 生成报告只有一次运行，延迟和措辞都会受模型服务状态影响。
- 跨请求并发、缓存、候选裁剪和更大语料下的性能上限仍未验证。

#### 回滚方式

v3 是评估数据，不涉及生产实现回滚。停止使用 v3 时不删除报告，只把新实现变更放到
v4 上独立复核；如需继续保留回归价值，应在 CI 或本地验证中运行 v3 契约测试。

#### 下一步

1. 不再基于 v3 失败修实现；需要调整时新建 v4 检索和生成 holdout。
2. 把生成评估从严格短语命中升级为引用证据覆盖与语义一致性指标。
3. 在独立数据库会话前提下验证共享 Provider/Client 的跨请求并发。
4. 评估候选裁剪、Embedding 缓存和查询结果缓存，再决定是否引入 Rerank。
5. 本地质量、性能和并发门槛稳定后，再启动云服务器、域名和 HTTPS 部署。

### [2026-09-24] 质量门禁与 v3 基线冻结

#### 本次目标

- 把后端 lint/test 和前端 typecheck/test/build 收口为一个可重复执行的本地质量门禁。
- 在 GitHub Actions 中建立等价的后端与前端检查，不调用真实 MySQL、Redis、Qdrant、
  Qwen 或 DeepSeek。
- 区分正式评估基线与 `_probe`、`profile` 等可重复生成的诊断产物。
- 完成 P0 收口后冻结当前 v3 回归状态，后续实现变更使用新的 v4 独立验证。

#### 做出的决定

- 使用 `scripts/verify.ps1` 作为本地统一入口，并提供 `-BackendOnly`、`-FrontendOnly`。
- 后端 pytest 使用项目内 `.verify-tmp/pytest/`，同时关闭 pytest 缓存写入，避免 Windows
  系统临时目录权限导致与业务无关的测试失败。
- CI 后端测试使用 runner 临时目录和相同 pytest 参数；前端并行执行类型检查、Vitest
  与生产构建。
- 正式 holdout 数据集和最终报告继续版本化；`_probe_*.py`、`_probe_*.json` 和
  `profile_*.json` 不进入 Git 基线。
- 本轮不修改检索、生成、Prompt、阈值、SSE、数据库契约或 v3 报告。

#### 完成内容

- `scripts/verify.ps1`：本地全量、后端独有和前端独有质量门禁。
- `.github/workflows/ci.yml`：push 与 pull request 的后端、前端并行检查。
- `docs/features/20260924-quality-gate.md`：验收标准、边界、风险和回滚设计。
- `.gitignore`：忽略 `.verify-tmp/` 和诊断产物，保留正式评估文件。
- 同步更新 README、开发流程和功能文档索引。

#### 验证结果

执行 `.\scripts\verify.ps1`：

| 阶段 | 结果 |
| --- | --- |
| 后端 Ruff | `All checks passed!` |
| 后端 pytest | `184 passed, 3 warnings` |
| 前端 typecheck | 通过 |
| 前端 Vitest | `3` 个文件，`9 passed` |
| 前端生产构建 | `1723` 个模块转换成功 |

完整命令退出码为 `0`。构建仍提示主 bundle 超过 `500 kB`，不影响当前验收，但应作为
后续前端性能优化项处理。

#### 问题与风险

- 该门禁验证代码契约和基础行为，不证明真实模型回答质量；RAG 质量仍以 holdout 和人工
  评估为准。
- GitHub Actions 尚未在远程仓库实际触发，首次推送后需要确认 workflow 权限和 runner
  环境。
- v3 已被真实观察，只能在后续作为回归集；不能根据 v3 失败继续调整实现后仍把 v3
  当作泛化证据。

#### 回滚方式

删除质量脚本、CI workflow、质量门禁文档和对应 `.gitignore` 规则即可回滚本轮改动。
回滚不涉及应用运行时、数据库迁移或公开 API 契约。

#### 下一步

1. 启动 P1 生成评估升级：忠实度、引用支撑度、答案相关性和拒答正确性。
2. 设计 LLM-as-judge 的稳定结构、校准样本和人工盲评流程。
3. 后续任何影响回答质量的实现变更使用新的 v4 holdout 独立验证。
4. 本地质量、性能和评估协议稳定后，再处理 Rerank、缓存和云部署。

### [2026-09-24] 生成质量 LLM-as-judge 与 v3 复核

#### 本次目标

- 在确定性生成指标之外，增加忠实度、回答相关性、claim 引用支撑度和拒答正确性检查。
- judge 读取已有生成评估报告，不重新运行检索或回答生成，不改变在线 RAG 链路。
- 保留 JSON 报告、单样本错误隔离和人工盲评导出，便于后续面试复盘与指标解释。

#### 做出的决定

- judge 作为离线 CLI 增量，不进入公开 API、SSE 或用户请求路径。
- 模型只输出 relevance、claims 和理由；总体 `faithfulness` 由 claims 的 support 状态
  确定性推导，避免模型自报与事实声明冲突。
- `supported` claim 必须关联实际存在的引用 rank；rank 校验使用证据集合，不假设编号
  连续。
- refusal、空回答和生成错误不调用 judge；单样本 judge 失败记录错误码并继续。
- 当前 judge 与生成器同为 `deepseek-chat`，只作为辅助信号，不能替代人工评价。

#### 完成内容

- `apps/api/app/schemas/generation_judge.py`：claim、assessment、case、summary 和 report
  schema。
- `apps/api/app/evaluation/generation_judge.py`：报告读取、judge Prompt、claims 校验、
  faithfulness 推导、指标聚合和人工盲评导出。
- `apps/api/scripts/judge_generation.py`：支持 `--limit`、`--json-output` 和
  `--review-output`。
- `apps/api/tests/test_generation_judge.py`：覆盖正常评分、部分支撑、冗余 verdict、
  稀疏引用 rank、非法 JSON、Provider 错误和盲评导出。
- `docs/features/20260924-generation-judge.md`：完整设计、契约、真实结果和风险边界。

#### 真实结果

首次 2 条真实冒烟暴露两个独立问题：

1. 模型把部分 claims 标为 `partially_supported`，却把总体 faithfulness 错报为
   `supported`。修复方式是由 claims 确定性推导总体 verdict，而不是放宽校验。
2. 某样本证据 rank 为 `1,2,4,5`，原实现把引用数量 4 误当成最大 rank，导致合法 rank 5
   被判越界。修复后按实际 rank 集合做成员校验。

修复后真实结果：

| 项目 | 结果 |
| --- | ---: |
| 输入样本 | 26 |
| 已 judge | 16 |
| judge 错误 | 0 |
| 拒答正确率 | 1.000000 |
| 忠实度通过率 | 0.812500 |
| 回答相关性 | 1.000000 |
| claim 支撑率 | 0.950920 |
| 平均完全无支撑 claims | 0.000000 |

报告：

- `data/eval/reports/generation_holdout_1000_v3_judge.json`
- `data/eval/reports/generation_holdout_1000_v3_blind_review.md`

三条复核候选为 `gen-v3-duange-talent`、`gen-v3-pozhenzi-dream` 和
`gen-v3-multi-dufu-life`，均属于“回答相关，但部分文学解释在引用中没有直接展开”的保守
判定，不是 judge 执行失败。

#### 验证结果

- judge 定向测试：`8 passed, 2 warnings`。
- judge Ruff：`All checks passed!`。
- 真实 2 条冒烟：`judged=2, judge_errors=0`。
- 真实 v3 全量：`judged=16, judge_errors=0`。
- 完整质量门禁：后端 Ruff 通过、pytest `192 passed, 3 warnings`；前端 typecheck 通过、
  Vitest `9 passed`、生产构建通过。

#### 问题与风险

- judge 与生成器同模型，存在同源偏差；自动指标仍需人工盲评校准。
- claims 数量、文学解释粒度和模型措辞仍会影响忠实度结果。
- JSON 报告包含回答和引用快照，只保存在本地评估目录，不输出密钥。
- 该增量不修改 v3 数据集，也不用于继续调在线实现。

#### 回滚方式

删除 judge schema、evaluator、CLI、测试和功能文档即可回滚，不影响在线问答、数据库、
公开 API 或已归档的 v3 生成报告。

#### 下一步

1. 完成三条 v3 复核候选的人工盲评，建立自动 judge 与人工评分的校准记录。
2. 保持 v3 只作为回归集，任何在线实现改动使用新的 v4 holdout 独立验证。
3. 在 Rerank、缓存、并发和云部署之前，先明确下一阶段的质量、性能和成本门槛。

### [2026-09-24] 生成质量 judge 人工校准工具

#### 本次目标

- 把“需要人工盲评”从手工 Markdown 复核推进为可重复的 CSV 评分和自动校准。
- 只复核 judge 已标出的分歧候选，不重新调用模型，不修改在线 RAG 链路。
- 明确自动 judge 与人工评分的一致性、覆盖率以及偏严/偏松方向。

#### 做出的决定

- 校准作为纯离线工具，与 judge 共用同一份 JSON 报告，不访问模型、数据库或 Qdrant。
- 默认只导出 `judge_failure_case_ids` 中仍为 `judged` 的候选；`--scope all` 才导出全部
  可判断样本。
- 人工评分采用 `relevance_0_2`、`faithfulness_0_2` 的 `0/1/2` 三档，并允许备注。
- 严格通过要求相关性和忠实度都为 `2`；严格通过不一致时再区分 `judge_stricter` 与
  `judge_looser`。
- CSV 解析支持 BOM、空行和带引号备注，并拒绝空评分、非法分数、重复或未知 `case_id`。

#### 完成内容

- `apps/api/app/schemas/generation_judge_calibration.py`：人工评分、逐样本校准结果和
  汇总报告 schema。
- `apps/api/app/evaluation/generation_judge_calibration.py`：CSV 模板导出、人工评分
  校验、覆盖率与一致率计算、分歧方向判定和摘要格式化。
- `apps/api/scripts/calibrate_generation_judge.py`：支持候选导出和填写后统计两种模式。
- `apps/api/tests/test_generation_judge_calibration.py`：覆盖 judge 成功样本过滤、候选
  过滤、BOM/空行、非法分数、重复与未知样本、部分覆盖率、指标方向和 CLI 导出。
- `apps/api/app/evaluation/generation_judge.py`：盲评 Markdown 支持按 `case_ids` 聚焦。

#### 真实产物

基于 `generation_holdout_1000_v3_judge.json` 已生成：

- `data/eval/reports/generation_holdout_1000_v3_calibration.csv`
- `data/eval/reports/generation_holdout_1000_v3_calibration_review.md`

CSV 当前包含三条待人工评分样本：

- `gen-v3-duange-talent`
- `gen-v3-pozhenzi-dream`
- `gen-v3-multi-dufu-life`

该轮只完成模板导出，未提前生成校准 JSON 或汇总结论；填写后的实际执行命令为：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\calibrate_generation_judge.py `
  --review-input data\eval\reports\generation_holdout_1000_v3_calibration.csv `
  --json-output data\eval\reports\generation_holdout_1000_v3_calibration.json `
  --summary-output data\eval\reports\generation_holdout_1000_v3_calibration_summary.md
```

#### 验证结果

- 校准定向测试：`11 passed, 2 warnings`。
- 校准模块 Ruff：`All checks passed!`。
- 模板真实导出：`scope=flagged cases=3`。
- 完整质量门禁：后端 Ruff 通过、pytest `203 passed, 3 warnings`；前端 typecheck 通过、
  Vitest `9 passed`、生产构建通过。

#### 问题与风险

- 三条候选的人工评分仍是对文学解释保守程度的主观判断，需要保留备注说明分歧原因。
- 当前样本只覆盖三条 judge 已标出的失败候选，不能代表 16 条可答样本的整体一致率。
- CSV 需要人工保证逐个阅读问题和引用证据；脚本只校验格式，不能代替判断。

#### 回滚方式

删除校准 schema、校准模块、CLI、测试和本文档段落即可回滚；不影响 judge 报告、在线
问答、数据库、公开 API 或已归档的评估结果。

#### 下一步

1. [已完成] 由人工填写三条候选的 `relevance_0_2`、`faithfulness_0_2` 和备注。
2. [已完成] 运行校准统计，记录 exact agreement、strict-pass agreement 和 judge 偏严/偏松方向。
3. [改为待执行] 在独立 v4 分层校准集上决定 judge Prompt 是否需要收紧或放宽；v3 仍只作为回归集。

### [2026-09-25] v3 高难候选人工校准结果

#### 本次目标

- 校验并执行三条 `judge_failure_case_ids` 候选的人工评分，形成可复现的校准结论。
- 明确当前判定的适用边界，避免把定向高难题集结果扩大为 judge 总体准确率。

#### 输入校验

人工填写的原始评分表达了三条样本均通过严格评审的意图，但不符合 CSV 契约：字段应为
裸数值 `0/1/2`，不能写成 `relevance：2`，列名也不能写成 `relevance_：2`。已按原始评分
意图规范为 `relevance_0_2=2`、`faithfulness_0_2=2`；解析器不放宽数字契约。

#### 真实结果

执行：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\calibrate_generation_judge.py `
  --review-input data\eval\reports\generation_holdout_1000_v3_calibration.csv `
  --json-output data\eval\reports\generation_holdout_1000_v3_calibration.json `
  --summary-output data\eval\reports\generation_holdout_1000_v3_calibration_summary.md
```

| 指标 | 结果 |
| --- | ---: |
| 已复核 / 覆盖率 | 3 / 16，`0.187500` |
| 相关性精确一致率 | 1.000000 |
| 忠实度精确一致率 | 0.000000 |
| 严格通过一致率 | 0.000000 |
| `judge_stricter` / `judge_looser` | 3 / 0 |

三条人工评分均为严格通过，judge 也判定相关性为 `relevant`，但忠实度为
`partially_supported`。这与候选选择方式一致，当前只能得出“judge 对隐含文学解释偏保守”
的定向结论，不能得出 judge 总体偏严或总体错误的结论。

#### 决策与下一步

- 暂不根据 v3 回归集修改 judge Prompt、阈值或在线 RAG。
- 新建立包含通过和失败样本的 v4 分层校准集，再决定是否调整 judge。
- 将检索重排、性能成本、产品体验和云部署分别绑定可验收指标后推进。

#### 产物与验证

- `data/eval/reports/generation_holdout_1000_v3_calibration.json`
- `data/eval/reports/generation_holdout_1000_v3_calibration_summary.md`
- 校准命令执行成功；文档更新后运行 `git diff --check`。

### [2026-09-25] 修复 CI 对本地生成语料的隐式依赖

#### 本次目标

- 解释 GitHub Actions 后端 job 在全新 checkout 中失败的原因，并让本地与 CI 门禁语义一致。
- 保持第三方语料不进入 Git，同时不把缺失生成产物伪装成业务测试失败。

#### 根因

四个 retrieval/generation holdout 对照测试直接读取被 `.gitignore` 排除的
`data/import/generated/chinese-gushiwen-1000-v2.json`。本地已生成该文件，所以完整
测试通过；CI checkout 不包含第三方正文，因此以 `FileNotFoundError` 失败。

#### 修复

- `apps/api/tests/conftest.py`：新增统一 `converted_corpus_records` fixture，文件不存在时
  以可读原因跳过，并校验存在时 JSON 必须包含 `records` 列表。
- `apps/api/tests/test_retrieval_evaluation.py`、`test_generation_evaluation.py`：四个
  对照测试改用该 fixture，删除对本地路径和 `json` 模块的重复依赖。
- `README.md` 与质量门禁说明：记录 CI 跳过条件和本地完整校验边界。

#### 验证

- 本地包含生成语料：后端质量门禁通过，pytest `203 passed`。
- Python 3.12 容器且不含生成语料：预期变为 `199 passed, 4 skipped`，不再出现文件缺失失败。

#### 风险与后续

- CI 不再替代本地扩库后的 holdout 对照校验；发布前仍需在本机保留或重新生成第三方语料并
  执行完整门禁。

### [2026-09-26] 统一 v0.7.0 RAG 评估基线发布元数据

#### 本次目标

- 消除项目指南、FastAPI OpenAPI 元数据和前端包版本之间的版本漂移。
- 在不改变业务行为的前提下，为 RAG 评估基线建立统一的发布标识。

#### 变更

- `docs/PROJECT_GUIDE.md`：快照标记更新为 `v0.7.0-rag-eval-baseline`。
- `apps/api/app/main.py`：FastAPI 应用版本更新为 `0.7.0`。
- `apps/web/package.json`：前端包版本更新为 `0.7.0`。
- `.gitignore`：忽略 pnpm 在项目根目录生成的本地内容仓库 `.pnpm-store/`。

#### 验证

- `.\scripts\verify.ps1` 通过。
- 后端 Ruff 通过，pytest `203 passed, 3 warnings`。
- 前端 typecheck 通过，Vitest `9 passed`，生产构建通过。
- `git diff --check` 通过。

#### 风险与后续

- 本次只调整版本元数据和本地缓存忽略规则，不修改 API、数据库、检索或生成行为。
- GitHub 上的基线分支合并到 `main` 后，再创建并推送
  `v0.7.0-rag-eval-baseline` 标签，避免标签指向未合并提交。

### [2026-09-26] Retrieval 2.0：候选扩展、离线重排与 v4 泛化集

#### 本次目标

- 在不修改在线问答、SSE、公开 API、数据库和前端的边界内，建立模型无关的离线 Rerank
  接口、版本化策略和评估闭环。
- 冻结新的未观察 `retrieval-holdout-1000-v4`，用独立样本决定是否把重排接入在线。
- 增加 `nDCG@k` 和唯一 Gold 匹配，区分“召回正确”和“排序靠前”。
- 验证 `expanded-hybrid-rrf-v1 -> Top-30 候选 -> Rerank -> Top-5` 是否达到切换门槛。

#### 做出的决定

- 先冻结 v4，再实现和调参，避免用待验证数据反向选择策略。
- 首版使用 `deterministic-evidence-v1`，不引入模型下载、显存、外部 API 和新增费用。
- 策略名独立为 `expanded-hybrid-rerank-v1`，默认在线策略保持
  `expanded-hybrid-rrf-v1`。
- v3 只作回归，v4 才作为本轮独立泛化证据。
- Rerank 异常不静默降级到未重排结果，问题应在离线验证阶段暴露。
- 如果 v4 不达标，保留接口和报告，不切换在线；删除组合层即可回滚。

#### 完成内容

- `apps/api/app/services/reranking.py`：`EvidenceReranker` 协议、
  `DeterministicEvidenceReranker` 和 `RerankedRetrievalService`。
- `apps/api/app/evaluation/retrieval.py`：唯一 Gold 分配、`nDCG@k` 和汇总口径。
- `apps/api/scripts/evaluate_retrieval.py`：新增 `expanded-hybrid-rerank` 策略和
  `--rerank-candidate-limit`，默认 30。
- `apps/api/schemas/evaluation.py`：case 和 summary 增加 `ndcg_at_k`。
- `apps/api/tests/test_reranking.py`、`apps/api/tests/test_retrieval_evaluation.py`：
  覆盖排序、稳定 tie-break、候选预算、per-poem 限制、过滤透传、异常、nDCG 和 v4 契约。
- `data/eval/retrieval_holdout_1000_v4.json`：46 条新样本，38 有答案 + 8 无答案，
  问题与 v1/v2/v3 不相交。
- `docs/adr/ADR-001-offline-rerank-before-online-switch.md`：记录先离线验证、后在线
  切换的架构决策和回滚条件。
- `docs/features/20260926-retrieval-2-rerank-v4.md`：记录设计、真实指标、失败模式
  和最终结论。

#### 真实结果

v3 回归集，Top-5、`min-score=0.60`：

| 策略 | 通过 | Recall@5 | nDCG@5 | MRR | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `expanded-hybrid-rrf-v1` | 45/46 | 1.000000 | 0.947993 | 0.929825 | 545.027 ms | 1322.895 ms |
| `expanded-hybrid-rerank-v1` | 43/46 | 0.947368 | 0.893808 | 0.877193 | 489.194 ms | 1367.635 ms |

v4 泛化集，Top-5、`min-score=0.60`：

| 策略 | 通过 | Recall@5 | nDCG@5 | MRR | 平均延迟 | P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `expanded-hybrid-rrf-v1` | 45/46 | 1.000000 | 0.915410 | 0.885965 | 543.553 ms | 1361.468 ms |
| `expanded-hybrid-rerank-v1`，Top-30 候选 | 38/46 | 0.828947 | 0.776326 | 0.757456 | 550.844 ms | 1285.898 ms |
| `expanded-hybrid-rerank-v1`，Top-10 候选 | 41/46 | 0.907895 | 0.821863 | 0.792544 | 550.525 ms | 1257.585 ms |
| `expanded-hybrid-rerank-v1`，Top-5 候选 | 45/46 | 1.000000 | 0.860899 | 0.807895 | 552.056 ms | 1254.318 ms |

结论：确定性 Reranker 明确未达到切换门槛。Top-30 和 Top-10 都损失 Recall@5；
Top-5 不丢召回，但 nDCG@5 和 MRR 仍低于不重排基线。在线检索保持
`expanded-hybrid-rrf-v1`，不启用 Rerank。

报告：

- `data/eval/reports/retrieval_holdout_1000_v3_expanded_hybrid_v0.8.json`
- `data/eval/reports/retrieval_holdout_1000_v3_expanded_hybrid_rerank.json`
- `data/eval/reports/retrieval_holdout_1000_v4_expanded_hybrid.json`
- `data/eval/reports/retrieval_holdout_1000_v4_expanded_hybrid_rerank.json`
- `data/eval/reports/retrieval_holdout_1000_v4_expanded_hybrid_rerank_c10.json`
- `data/eval/reports/retrieval_holdout_1000_v4_expanded_hybrid_rerank_c5.json`

#### 失败原因

- 字符 bigram 覆盖与文本长度正相关，长注释或赏析 chunk 容易在正文问题中挤掉真正的
  正文证据。
- per-poem 限制只控制同作品占位数量，不能保证多证据问题所需的互补 chunk 同时进入
  Top-5。
- 确定性标题、作者和朝代权重不足以稳定处理结构化主题查询。
- `no-answer-v4-lushan-location-07` 在四种候选预算下均失败，说明检索层仍不能独立
  处理“话题命中、答案缺失”，该场景继续依赖在线 `assess` 拒答。

#### 验证结果

- 重排与检索评估定向测试：`22 passed, 2 warnings`。
- Ruff：`All checks passed!`。
- v3/v4 真实评估使用 MySQL、Qdrant `poem_chunks_v1` 和 Qwen `text-embedding-v4`，
  未调用生成模型。
- 完整 `.\scripts\verify.ps1` 作为提交前门禁执行。

#### 问题与风险

- v4 只有 46 条，只能支持本阶段策略筛选，不能声明生产级泛化能力。
- 本轮唯一未观察集 v4 已被真实观察，后续任何基于失败样本的调整都需要另建 v5。
- 不继续基于 v4 单条失败调整 bigram 权重、词典或阈值，否则会把泛化集变成调参集。
- 模型型 Cross-Encoder/BGE Reranker 仍有研究价值，但必须先补齐延迟、显存、依赖源、
  许可、失败降级和成本 ADR，不能直接替换当前在线链路。

#### 回滚方式

在线路径未改变，不需要运行时回滚。若后续要移除本轮离线能力，删除
`apps/api/app/services/reranking.py`、评估脚本策略分支、对应测试和报告引用即可；
不涉及数据库迁移、公开 API、SSE 或前端契约。

#### 下一步

1. 先优化候选去重、正文优先和同作品互补证据覆盖，再考虑模型型 Rerank。
2. 模型型 Rerank 需要独立 ADR 和新的未观察 v5，不能复用 v4 作为泛化证据。
3. 同步评估 Rerank 之外更可能影响用户感知的方向：多证据上下文预算、生成 P95、
   缓存和在线并发。
4. 本地质量、性能和检索策略稳定后，再启动云服务器、域名和 HTTPS 部署。

### [2026-09-26] 生成延迟、TTFT 与有界并发评估

#### 本次目标

- 补齐生成评估的 TTFT 和 `rewrite/retrieval/assess/generation/validate`
  阶段耗时。
- 在固定 v3 生成回归集上实测 `concurrency=1` 与 `concurrency=4` 的质量、吞吐和
  单请求延迟变化。
- 只建立离线测量能力，不修改在线 RAG、SSE、公开 API、数据库和前端。

#### 完成内容

- `apps/api/app/evaluation/generation.py`：用 `asyncio.Semaphore` 限制并发，保持
  `asyncio.gather` 结果顺序；采集首个非空 `delta` 的 TTFT 和内部 `timing` 事件。
- `apps/api/app/schemas/generation_evaluation.py`：case、summary 和 report 新增
  TTFT、阶段平均/P95、wall time、吞吐和评估并发数；新增字段全部提供默认值。
- `apps/api/scripts/evaluate_generation.py`：新增 `--concurrency`，默认 `1`，
  非法值在调用模型前退出。
- `apps/api/tests/test_generation_evaluation.py`：覆盖 timing 解析、TTFT、并发上限、
  结果顺序、非法并发和旧报告兼容性。
- `docs/features/20260926-generation-performance-concurrency.md`：记录契约、真实
  结果、风险边界和复现命令。

#### 真实结果

`generation-holdout-1000-v3`、真实 `deepseek-chat`、在线策略
`expanded-hybrid-rrf-v1`：

| 指标 | `c1` | `c4` |
| --- | ---: | ---: |
| 通过 | 25/26 | 25/26 |
| 拒答 | 10/10 | 10/10 |
| 引用 P/R | 1.0 / 1.0 | 1.0 / 1.0 |
| wall time | 96499.338 ms | 40381.079 ms |
| 吞吐 | 0.269 cases/s | 0.644 cases/s |
| 平均延迟 | 3711.359 ms | 5888.418 ms |
| P95 延迟 | 6100.595 ms | 9330.414 ms |
| 平均 TTFT | 2602.745 ms | 4291.510 ms |
| P95 TTFT | 4204.813 ms | 6583.609 ms |

两组都只失败 `gen-v3-guazhou-homesick`。`c4` 吞吐提升约 `2.39x`，但单请求延迟、
P95 和 TTFT 同时上升；阶段统计显示 `retrieval` 的 P95 从 `1831.997 ms` 增至
`4676.794 ms`，是并发下最明显的延迟变化。当前只能判断存在资源竞争，不能把原因
单独归因到 Qdrant、MySQL、Embedding 或 Chat Provider。

报告：

- `data/eval/reports/generation_holdout_1000_v3_performance_c1.json`
- `data/eval/reports/generation_holdout_1000_v3_performance_c4.json`

#### 决策与边界

- `--concurrency` 仅属于离线评估 CLI，不接入 FastAPI 服务或反向代理。
- 默认仍为 `1`，保证旧评估行为可复现，也不制造非预期出网压力。
- 吞吐提升不能替代单请求延迟优化；当前不把 `c4` 写成在线容量结论。
- 旧生成报告可继续被 judge 和人工校准脚本读取，缺失字段使用默认值。

#### 验证结果

- 生成评估定向测试：`14 passed, 2 warnings`。
- Ruff：`All checks passed!`。
- `scripts/verify.ps1` 改为每次使用唯一 pytest basetemp，避免 Windows 权限残留导致
  清理失败；统一门禁结果为后端 `215 passed`、前端 `9 passed`，类型检查和构建通过。
- 真实评估使用 MySQL、Qdrant、Qwen `text-embedding-v4` 和 `deepseek-chat`；
  `c1/c4` 均无 Provider 错误或被隐藏的样本失败。
- 提交前继续执行后端全量测试、前端门禁和 `.\scripts\verify.ps1`。

#### 风险与后续

- 26 条单次运行只能支持当前环境下的工程判断，不能代表生产负载。
- 共享 Provider、Embedding 和 Qdrant 客户端仍需用独立会话与重复试验拆解并发边界。
- 后续优先验证检索资源竞争、连接池预算和单请求 P95，再决定是否启用缓存或在线并发。
- 性能与资源边界稳定后，再进入云服务器、域名和 HTTPS 部署阶段。

### [2026-09-26] 检索与 Provider 并发边界诊断

#### 本次目标

- 拆分生成并发评估中观察到的检索资源竞争和 Provider 延迟变化。
- 为 Qdrant、词法检索、Retrieval 评估和 Provider 建立可重复的批量与并发诊断。
- 判断是否可以通过减少查询变体或候选池扩大来换取性能。

#### 完成内容

- `apps/api/app/ai/providers/vector_store.py`：新增运行时可检查的
  `BatchVectorStorePort`。
- `apps/api/app/ai/providers/qdrant.py`：新增 `search_batch()`，底层使用
  `query_batch_points()`，校验请求与响应数量并保持输入顺序。
- `apps/api/app/services/dense_retrieval.py`：优先使用批量搜索；不支持批量时以最大
  并发 `4` 逐条回退。
- `apps/api/app/repositories/chunks.py`：新增 `search_lexical_batch()`，用
  `UNION ALL + ROW_NUMBER()` 在一次数据库往返内处理多个查询变体；结果通过标签读取
  `query_index`，不再依赖固定列下标。
- `apps/api/app/services/retrieval.py`、`hybrid_retrieval.py`：接入批量词法路径，
  批量层不重复扩大候选预算。
- `apps/api/app/evaluation/retrieval.py`、`schemas/evaluation.py`、
  `scripts/evaluate_retrieval.py`：新增 `--concurrency`、每样本独立检索栈、
  wall time 和吞吐；共享 Embedding 与 Qdrant 资源。
- `apps/api/scripts/profile_graph_concurrency.py`：支持假/真检索与假/真 Provider
  四种隔离组合，并记录 Embedding 逻辑调用、HTTP 调用、重试和长尾。
- `apps/api/scripts/profile_provider_concurrency.py`：支持 generate、stream、mixed
  三种真实 Provider 并发诊断。
- 新增四个测试文件/扩展，覆盖批量顺序、过滤、并发上限、结果顺序、非法参数、重试
  关联和 CLI 契约。

#### 真实结果

批量修复后的 v3 检索 `c1` 为 45/46、Recall@5 `1.000000`、nDCG@5 `0.947993`、
MRR `0.929825`、平均延迟 `436.045 ms`、P95 `1149.235 ms`。候选池消融同为
45/46，平均延迟 `447.135 ms`、P95 `1196.559 ms`，没有收益，已撤回。

查询变体消融：

| 变体上限 | 通过 | Recall@5 | nDCG@5 | MRR | 平均延迟 | P95 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 45/46 | 1.000000 | 0.947993 | 0.929825 | 436.045 ms | 1149.235 ms |
| 4 | 44/46 | 0.973684 | 0.921677 | 0.903509 | 331.981 ms | 663.489 ms |
| 2 | 43/46 | 0.947368 | 0.920741 | 0.929825 | 232.926 ms | 384.667 ms |
| 1 | 36/46 | 0.815789 | 0.771020 | 0.759649 | 216.564 ms | 348.324 ms |

结论是 8 个查询变体必须保留，不能用截断查询表达换取延迟。

检索评估 v3 `c1/c4` 的质量、nDCG 和 MRR 完全一致；wall time 从
`26384.588 ms` 降到 `6742.179 ms`，吞吐从 `1.743` 提升到 `6.823 cases/s`。
图级隔离中，真实比例越高延迟越大；真实 Provider 是主要来源。Provider 独立诊断的
generate、mixed、stream 在 `c4` 下吞吐约提升 `2.8x` 至 `2.9x`，但单请求平均延迟
同时上升。Embedding 的 24 次逻辑调用严格对应 24 次 HTTP 调用，最大 HTTP 并发为
`4`，平均延迟 `266.943 ms`、P95 `445.109 ms`、最大 `1521.541 ms`，存在明显长尾。

为确认长尾不是单次现象，又对同一生成数据集 26 个请求执行 `repeat=4`，共 104 次
真实 Embedding 请求。`c1` 为 104/104 成功、0 重试，wall time `69601.611 ms`、
吞吐 `1.494 req/s`、平均请求延迟 `669.223 ms`、P95 `1382.033 ms`；Embedding 平均
HTTP 延迟 `225.055 ms`、P95 `297.020 ms`、最大 `1513.087 ms`。`c4` 同样
104/104 成功、0 重试，wall time `16938.778 ms`、吞吐 `6.140 req/s`、平均请求
延迟 `643.098 ms`、P95 `1306.759 ms`；Embedding 平均 HTTP 延迟 `202.665 ms`、
P95 `293.950 ms`、最大 `487.796 ms`。复跑确认 `c1` 长尾稳定存在；本轮 `c4` 未
观察到重试或限流，但该结果仍只代表当前单机与上游网络状态。

#### 决策与边界

- 保留批量检索、有界回退和离线并发评估能力。
- 不启用候选池放大，不减少 8 个查询变体。
- 不修改在线默认并发、公开 API、SSE、数据库、Qdrant Collection 和前端。
- 当前结果只支持本机单次诊断，不代表生产容量；并发改善吞吐，不降低真实 Provider
  下单请求等待时间。

#### 验证结果

- 批量检索、评估和诊断定向测试通过。
- Ruff 通过。
- 真实诊断使用 MySQL、Qdrant `poem_chunks_v1`、Qwen `text-embedding-v4` 和
  `deepseek-chat`。
- 提交前执行完整 `.\scripts\verify.ps1` 与 `git diff --check`。

#### 报告

- `data/eval/reports/retrieval_holdout_1000_v3_batch_limit_c1_restored.json`
- `data/eval/reports/retrieval_holdout_1000_v3_performance_c1.json`
- `data/eval/reports/retrieval_holdout_1000_v3_performance_c4.json`
- `data/eval/reports/retrieval_holdout_1000_v3_candidate_pool_c1.json`
- `data/eval/reports/graph_isolation_*_c1/c4.json`
- `data/eval/reports/provider_concurrency_*_c1/c4.json`
- `data/eval/reports/graph_embedding_v3_real_retrieval_fake_provider_c1/c4.json`
- `data/eval/reports/graph_embedding_v3_stability_rerun_c1.json`
- `data/eval/reports/graph_embedding_v3_stability_rerun_c4.json`

#### 下一步

1. 用重复试验验证检索连接池、Qdrant 批量上限和 Embedding 长尾稳定性。
2. 保持 v3 只作回归，评估缓存和正式压测工具前先冻结新的质量门槛。
3. 本地性能与质量稳定后，再进入云服务器、域名和 HTTPS 部署阶段。

### [2026-09-26] Embedding 精确缓存

#### 本次目标

- 在并发诊断确认 Embedding 存在长尾后，先验证边界最小、结果确定的精确缓存。
- 只复用相同文本、模型、配置维度和用途的向量，不缓存检索、回答或 Chat 响应。
- Redis 未配置、超时、连接失败、值损坏或初始化异常时 fail-open。
- 默认关闭，保留离线诊断开关，不修改公开 API、SSE、MySQL、Qdrant Collection 和前端。

#### 做出的决定

- 缓存键使用规范化 JSON 的 SHA-256，输入为缓存版本、用途、模型 ID、配置维度和原始
  文本；不做大小写、空白或标点归一化。
- 用途严格区分 `documents` 和 `query`，避免文档向量与查询向量语义混用。
- 一次批量请求先去重，再对 Redis 批量读取、批量写入，最后恢复原始输入顺序。
- Redis 缓存值是仅包含格式版本和向量的 JSON；不保存原文、用户、会话或问题。
- 缓存异常只记录 warning 和计数，Provider 异常保持原样抛出，`CancelledError` 继续传播。
- 首版不实现分布式 single-flight；并发 miss 可以重复调用 Provider，但不影响正确性。
- 默认 `EMBEDDING_CACHE_ENABLED=false`，TTL `3600 s`，Redis 超时 `0.5 s`。

#### 完成内容

- `apps/api/app/ai/providers/embedding_cache.py`：新增 `EmbeddingCacheStore`、
  `RedisEmbeddingCache`、`CachedEmbeddingProvider` 和统计结构；实现批内去重、
  跨调用命中、用途/模型/维度隔离、损坏值 miss 和读写 fail-open。
- `apps/api/app/core/config.py`：新增缓存开关、TTL 和超时 Settings 及边界校验。
- `apps/api/app/services/chat.py`：仅在开关开启且 `REDIS_URL` 已配置时包装共享
  Qwen Provider；Redis 初始化失败时回退原始 Provider。
- `apps/api/scripts/profile_graph_concurrency.py`：新增 `--embedding-cache`，只在
  `--retrieval real` 下允许，并要求 `REDIS_URL`；报告增加 hits、misses、writes、
  errors 和 hit rate。
- `apps/api/tests/test_embedding_cache.py`、`test_graph_concurrency_profile.py`：
  覆盖批内去重、顺序、跨调用、隔离、损坏值、Redis 故障、Provider 异常、取消、
  空批量、配置边界、初始化失败降级和 CLI 报告契约。
- `.env.example`、功能文档、功能索引、README 和项目导览同步记录配置与边界。

#### 真实结果

环境为真实 MySQL、Qdrant `poem_chunks_v1`、Qwen `text-embedding-v4` 和 Redis，
生成 Provider 使用 fake。每个请求重复 4 次，共 104 次请求：

| 场景 | 成功 | Cache hits | Misses | Writes | Errors | 逻辑调用 | HTTP 调用 | Hit rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 冷缓存 | 104/104 | 453 | 135 | 135 | 0 | 96 | 24 | 0.770408 |
| 热缓存复跑 | 104/104 | 588 | 0 | 0 | 0 | 96 | 0 | 1.000000 |

冷缓存已经能复用同一次查询内重复变体和跨 case 的重复文本；热缓存复跑时全部 24 个
Embedding HTTP 批量结果都从 Redis 命中，物理 HTTP 调用降为 `0`。该结果证明精确缓存
的复用与隔离行为有效，但不能替代生产容量、Redis value 体积和淘汰策略评估。

报告：

- `data/eval/reports/graph_embedding_cache_c1.json`
- `data/eval/reports/graph_embedding_cache_c1_warm.json`

#### Redis 容量只读检查

对真实 Redis 只读检查后，项目前缀共有 135 个键，总占用 `3,335,040 bytes`，平均
单键 `24,704 bytes`；所有键均有 TTL，剩余 TTL 为 `3,095,704-3,133,741 ms`。
当前实例仍为 `maxmemory=0` 和 `maxmemory-policy=noeviction`，说明它可以完成功能
验证，但不具备生产缓存所需的容量边界和淘汰策略。

本阶段不修改该共享实例配置，也不开启在线缓存。后续启用前应优先使用独立 Redis
实例并设置 `maxmemory`；专用实例使用 `allkeys-lru`，与持久键共享实例时使用
`volatile-lru`，并保留缓存 TTL。

#### 验证结果

- 定向检查：Ruff 通过，pytest `40 passed, 2 warnings`。
- 完整门禁：`.\scripts\verify.ps1` 通过；后端 `248 passed, 3 warnings`，
  前端 typecheck、Vitest `9 passed` 和生产构建通过。
- 前端构建仍只有既有主 bundle 超过 `500 kB` 的警告。
- 真实 Redis `6379`、Qdrant `6335` 在线；冷/热缓存实际结果均无缓存错误。

#### 风险与回滚

- 键设计错误可能返回错误向量，因此保留用途、模型、维度和原始文本隔离，不使用语义
  近似命中。
- Redis 故障会增加一次短超时尝试；在线初始化失败直接回退原始 Provider，不让缓存
  连带关闭向量检索。
- 未实现 single-flight，并发冷 miss 仍可能重复调用 Provider；正确性不受影响。
- 回滚只需设置 `EMBEDDING_CACHE_ENABLED=false`；该缓存不是事实来源，不涉及迁移。

#### 下一步

1. 在线默认保持关闭，先补 Redis 容量、淘汰策略和命中收益的独立验证。
2. 不缓存检索结果或回答，直到语料版本、权限、过滤条件和质量校验边界明确。
3. 缓存与性能门禁稳定后，再进入云服务器、域名和 HTTPS 部署阶段。

### [2026-09-27] v0.9.0 发布基线收口

#### 本次目标

- 将已经通过性能、并发和缓存验证的实现整理为可识别的候选发布基线。
- 统一后端 OpenAPI、前端包和项目文档中的版本信息。
- 明确未跟踪评估报告的保留规则，不在未确认前提交、删除或静默忽略证据。

#### 做出的决定

- Python 包版本使用 `apps/api/app/__init__.py` 中的 `__version__` 作为单一来源，
  FastAPI 在应用工厂中直接读取该值。
- 当前候选版本为 `0.9.0`，文档快照和候选 tag 使用
  `v0.9.0-performance-concurrency`。
- 本阶段只处理发布身份和验证入口，不修改在线检索、SSE、数据库、Qdrant
  Collection 或前端交互。
- 重复性能、隔离诊断、探针和中间调参报告默认保留为本地可复现产物；
  文档引用的最终报告在提交前逐项决定是否纳入版本管理。
- 本地 `verify.ps1` 优先使用 `apps/web/node_modules/.bin`，依赖缺失时才回退
  pnpm，避免已有依赖环境下因注册表不可用阻断门禁。

#### 完成内容

- `apps/api/app/__init__.py`：增加 `__version__ = "0.9.0"`。
- `apps/api/app/main.py`：OpenAPI 版本改为读取包版本，不再硬编码 `0.7.0`。
- `apps/api/tests/test_health.py`：增加应用版本与包版本一致性测试。
- `apps/web/package.json`：前端包版本更新为 `0.9.0`。
- `scripts/verify.ps1`：前端类型检查、Vitest 和生产构建支持本地二进制优先执行。
- `README.md`、`docs/features/README.md`：增加当前快照和发布基线文档入口。
- `docs/features/20260927-v0.9-release-baseline.md`：记录版本身份、验收标准、
  报告保留规则和待用户确认的提交/tag 动作。

#### 验证结果

- OpenAPI `info.version` 实际输出为 `0.9.0`。
- 完整 `.\scripts\verify.ps1` 通过：Ruff 通过，pytest `249 passed, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，生产构建通过。
- 前端构建仅有既存的主 bundle 超过 `500 kB` 警告，本次未新增构建错误。
- `git diff --check` 通过；仅报告 Windows 工作区的 LF/CRLF 转换提示。
- 评估报告仍然保留在本地，不因版本收口而删除；未执行 commit、push 或 tag。

#### 风险与下一步

1. 在提交前逐项审阅当前未跟踪报告，决定哪些最终证据需要纳入版本管理。
2. 用户确认后提交候选基线并创建 `v0.9.0-performance-concurrency` tag。
3. 基线提交完成后，进入异步数据平面：导入/切块/Embedding/索引任务 API、
   Worker 幂等、重试、租约和状态查询。

### [2026-09-27] 索引任务控制面

#### 本次目标

- 把索引运行从仅有数据库状态推进为可执行的管理员 API + Celery Worker 切片。
- 保证重复创建、并发领取、进程崩溃恢复和失败重试不会破坏索引运行状态。
- 队列默认关闭，先验证控制面正确性，不改变在线问答和现有检索路径。

#### 做出的决定

- MySQL 保存业务事实，Celery 和 Redis 只负责投递与执行。
- 创建接口支持 `Idempotency-Key`，重复请求返回原运行，不重复入队。
- Worker 每次领取原子增加 `attempt_count`，`max_attempts` 只由数据库判断；
  Celery `self.retry(max_retries=None)` 不再维护第二套重试上限。
- 使用 `lease_owner`、`lease_expires_at` 和 `heartbeat_at` 防御并发 Worker；
  过期租约允许重新领取，失去租约的运行不能继续写入。
- 取消采用协作式跳过，不尝试强杀已经发出的模型或网络调用。
- 本阶段暂不实现 outbox、孤儿 `pending` reaper、active index 切换和旧向量清理；
  孤儿任务补偿已由同日后续“索引任务补偿扫描”切片补齐。

#### 完成内容

- `apps/api/app/api/v1/admin/index_runs.py`：新增管理员列表、创建、详情、重试和取消接口。
- `apps/api/app/services/index_runs.py`：新增幂等创建、领取、心跳、过期重领、
  数据库重试上限、取消和租约校验。
- `apps/api/app/services/task_queue.py`、`apps/api/app/tasks/celery_app.py`、
  `apps/api/app/tasks/indexing.py`：新增 Celery + Redis 队列、Worker 执行和
  可重试失败处理。
- `apps/api/app/models/index_run.py`、`apps/api/migrations/versions/20260927_0006_add_index_run_task_control.py`：
  增加幂等键、Celery ID、尝试次数、租约、心跳、取消请求和错误码字段。
- `.env.example`：增加队列开关、broker、队列名、租约、心跳、尝试次数和退避配置。
- `apps/api/tests/test_index_task_queue.py`：覆盖队列关闭、幂等创建、重试入队、
  Worker 成功、数据库重试上限和取消后跳过。
- `docs/features/20260927-index-run-task-control.md`：记录控制面契约、数据、运维和风险。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/FRONTEND_BACKEND_CONTRACT.md`：
  同步当前实现状态、API、错误码和契约边界。

#### 验证结果

- 定向测试：

  ```powershell
  .\.venv\Scripts\python.exe -m pytest `
    apps\api\tests\test_index_task_queue.py `
    apps\api\tests\test_index_runs.py `
    apps\api\tests\test_indexing.py -q
  ```

  结果：`24 passed, 2 warnings`。

- Ruff：

  ```powershell
  .\.venv\Scripts\python.exe -m ruff check `
    apps\api\tests\test_index_task_queue.py `
    apps\api\app\tasks\indexing.py `
    apps\api\app\api\v1\admin\index_runs.py
  ```

  结果：`All checks passed!`。

- 真实 MySQL 已完成 `0005 -> 0006 -> 0005 -> 0006` 往返验证，当前 head 为
  `20260927_0006`。

- 完整门禁 `.\scripts\verify.ps1` 通过：Ruff 通过，后端 `262 passed, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，生产构建通过。前端构建仍只有既存主
  bundle 超过 `500 kB` 的警告。

#### 风险与下一步

1. API 提交运行后、broker 入队前发生进程崩溃时，会留下没有消息的 `pending` 运行。
2. 本切片中过期租约只有在 Celery 再次投递任务时才能被领取；该缺口随后由
   “索引任务补偿扫描”切片补齐。
3. 队列开启前需要验证独立 Redis、broker 超时、Worker 并发和故障恢复。
4. 真实迁移验证通过后，运行完整 `.\scripts\verify.ps1` 和 `git diff --check`。
5. 控制面稳定后再设计 active index 原子切换、对账、旧点清理和前端任务页。

### [2026-09-27] 索引任务补偿扫描

#### 本次目标

- 收口异步索引任务的数据可靠性缺口：API 提交后消息丢失、Worker 崩溃后租约长期
  停留在 `running`、最后一次尝试租约过期后无法进入终态。
- 保持任务队列和补偿扫描默认关闭，不改变在线问答、检索路径、公开 API 和前端。
- 先用轻量补偿扫描覆盖故障窗口，不在当前规模下立即引入事务 outbox。

#### 做出的决定

- 采用 at-least-once 投递语义：重复消息只有通过数据库原子 `claim` 的运行才会执行。
- `pending` 超过宽限期后允许重新投递；`running` 租约过期且仍有尝试次数时重置为
  `pending` 后重投。
- 租约过期且 `attempt_count >= max_attempts` 的运行直接进入 `failed`，避免持续
  投递永远无法领取的消息。
- Celery Beat 只在 `INDEX_TASK_RECONCILE_ENABLED=true` 时注册周期任务。

#### 完成内容

- `apps/api/app/services/index_runs.py`：新增补偿候选查询和过期租约原子恢复。
- `apps/api/app/tasks/reconciliation.py`：新增批量补偿扫描、分项错误计数和 Celery 任务。
- `apps/api/app/tasks/celery_app.py`：注册补偿任务并配置可选 Beat schedule。
- `apps/api/app/core/config.py`、`.env.example`：增加补偿开关、扫描间隔、宽限期和批量大小。
- `apps/api/app/core/errors.py`：增加 `INDEX_RUN_LEASE_EXPIRED` 运行错误码。
- `apps/api/tests/test_index_task_queue.py`：增加超时 `pending`、过期租约恢复、
  尝试耗尽失败和队列关闭短路测试。
- `docs/features/20260927-index-run-task-control.md`：同步补偿语义、运维和风险边界。

#### 验证结果

- 定向测试：

  ```powershell
  .\.venv\Scripts\python.exe -m pytest `
    apps\api\tests\test_index_task_queue.py `
    apps\api\tests\test_index_runs.py `
    apps\api\tests\test_indexing.py -q
  ```

  结果：`28 passed, 2 warnings`。

- 完整门禁：`.\scripts\verify.ps1` 通过，Ruff 通过，后端
  `266 passed, 3 warnings`，前端 typecheck、Vitest `9 passed` 和 production
  build 通过。前端仍只有既存主 bundle 超过 `500 kB` 的警告。

#### 风险与下一步

1. 补偿扫描缩短故障窗口，但恢复时间至少为 `scan interval + stale grace`；若业务
   要求更低恢复时间，再评估事务 outbox。
2. 当前只验证了进程内状态机与任务编排，尚未在独立 Redis 上验证 Broker 断连、
   Worker 重启和容量边界；该缺口已在下一节完成真实 Redis/Celery 验证。
3. 下一步优先做真实 Redis/Celery 故障演练，再决定是否把队列开关写入本地或部署
   环境；active index 原子切换和旧 Qdrant 点清理仍排在后面。

### [2026-09-27] 异步索引任务可靠性收口

#### 本次目标

- 在独立 Redis 上验证 Broker 断连、消息保留、Worker 重启恢复和快速失败。
- 避免同步 Celery 发布调用阻塞 FastAPI 事件循环。
- 区分“API 发布快速失败”和“Worker 启动/掉线恢复”，不因 API 熔断需求牺牲
  Worker 的 broker 重连能力。

#### 做出的决定

- API 和补偿扫描通过 `asyncio.to_thread()` 调用同步的 Celery 发布接口。
- `task_publish_retry=false`，每次 API 发布显式传入 `retry=false`。
- Redis transport 的发布连接使用单次连接尝试和 2 秒 socket 超时；Worker 启动仍
  使用 `broker_connection_retry_on_startup=true`。
- 仍以 MySQL 作为权威状态。发布失败返回 `503 TASK_QUEUE_UNAVAILABLE`，由幂等创建
  或补偿扫描负责后续恢复。

#### 完成内容

- `apps/api/app/tasks/celery_app.py`：关闭任务发布重试，为 Redis transport 增加
  socket 超时、单次连接尝试和无退避配置。
- `apps/api/app/services/task_queue.py`：Celery 入队显式关闭发布重试，并把底层
  异常映射为统一的队列不可用错误。
- `apps/api/app/api/v1/admin/index_runs.py`、`apps/api/app/tasks/reconciliation.py`：
  使用工作线程执行同步发布，避免阻塞事件循环。
- `apps/api/tests/test_task_queue.py`：覆盖发布重试关闭、错误映射、事件循环隔离
  和 Celery 配置边界。
- `docs/features/20260927-index-run-task-control.md`：同步快速失败、连接恢复和
  真实验证边界。

#### 验证结果

- 定向测试：`test_task_queue.py` 与 `test_index_task_queue.py` 共 `14 passed,
  2 warnings`。
- Ruff：`All checks passed!`。
- 真实 Redis/Celery：
  - Worker 未启动时发布消息，队列深度为 `1`；Worker 启动后消费成功，队列深度为
    `0`。
  - 停止独立 Redis 后，入队约 `2.83s` 返回 `503 TASK_QUEUE_UNAVAILABLE`。
  - `poem-redis` 验证结束后重新启动，监听 `6380`。
- 完整门禁 `.\scripts\verify.ps1` 通过：Ruff 通过，后端 `270 passed, 3 warnings`，
  前端 typecheck、Vitest `9 passed` 和生产构建通过。前端仍只有既存主 bundle
  超过 `500 kB` 的警告。

#### 风险与下一步

1. 当前只验证单实例 Redis 和单 Worker 的离线恢复，尚未完成多 Worker 竞争、队列
   容量、长期连接抖动和监控告警验证。
2. active index 原子切换、旧 Qdrant 点清理和跨库对账仍不属于本切片。
3. 下一步可以进入部署前的任务监控与容量验证，或继续完善索引切换和前端任务页。

### [2026-09-27] Active index 原子发布与半成品隔离

#### 本次目标

- 把“索引运行成功”和“线上正式发布”拆开，避免新版本 chunk 尚未全部写入时
  被问答检索读取。
- 让作品版本的切换、chunk 运行标签和检索过滤只依赖 MySQL 事务，不引入
  Qdrant alias 或跨库分布式事务。
- 兼容迁移前没有发布 pointer 的 1008 首历史作品，并提供可审计、可 dry-run 的
  回填路径。

#### 做出的决定

- `poems.active_index_run_id` 是唯一发布事实源；Qdrant 只保存可重建的向量。
- `poem_chunks.index_run_id` 记录 chunk 由哪次索引运行写入，检索只读取与当前
  pointer 相等的 chunk。
- chunk 标记和 pointer 切换在同一个数据库事务中提交；Qdrant 可以先写入，但在
  事务提交前新索引不可见。
- pointer 只在运行对应的 `poem_versions.version_no` 仍等于作品当前版本时移动；
  旧版本运行晚完成时保留成功审计记录，但不抢回发布权。
- 不在发布事务中同步删除旧 Qdrant 点；旧点 GC 和对账继续作为独立数据治理任务。
- pointer 为空时保持旧的版本可见性，回填脚本只填补空值，不覆盖已有发布状态。

#### 完成内容

- `apps/api/app/models/poem.py`、`apps/api/app/models/chunk.py`：增加
  `active_index_run_id` 和 `index_run_id`。
- `apps/api/migrations/versions/20260927_0007_add_active_index_pointer.py`：新增
  pointer、chunk 标签、索引和外键；pointer 故意不建外键，避免约束循环。
- `apps/api/app/repositories/chunks.py`：增加统一的 `_published_index_filter()`，
  覆盖 lexical、dense 和证据上下文查询；`mark_indexed()` 在同一事务中标记 chunks
  并切换 pointer。
- `apps/api/app/services/indexing.py`：运行旧版本时只完成 chunk 审计，不移动 pointer；
  pointer 未移动时记录 warning 而不伪造失败。
- `apps/api/scripts/backfill_active_index.py`：默认 dry-run，输出待标记 chunk 数；
  `--apply` 只更新空 pointer 和空 `index_run_id`，冲突作品会跳过并报告。
- `apps/api/tests/test_active_index_publication.py`：覆盖新版本发布前不可见、
  发布后切换、旧运行晚完成不覆盖、历史兼容和非 active run 过滤。
- 新增 `docs/features/20260927-active-index-publication.md`，并同步索引运行元数据、
  任务控制面、项目导览和前后端契约中的数据字段与发布边界。

#### 验证结果

- 真实 MySQL 迁移往返：
  `0006 -> 0007 -> 0006 -> 0007` 成功，当前 head 为 `20260927_0007`。
- 定向回归：索引、发布、任务队列、dense、lexical、hybrid 共
  `57 passed, 2 warnings`；Ruff `All checks passed!`。
- 真实库回填前 dry-run：

  ```text
  poems_total=1008
  poems_without_pointer=1008
  publishable_poems=1008
  chunks_to_tag=12410
  tagged_chunks=0
  skipped_ambiguous=0
  ```

- 执行 `backfill_active_index.py --apply` 后实际标记 `12410` 个 chunks；再次
  dry-run 得到 `poems_without_pointer=0`、`chunks_to_tag=0`、
  `skipped_ambiguous=0`。
- 完整 `.\scripts\verify.ps1` 通过：Ruff 通过，后端 `274 passed, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，生产构建通过。前端仍只有既存主
  bundle 超过 `500 kB` 的警告。
- `git diff --check` 通过；仅报告 Windows 工作区既存 LF/CRLF 转换提示。

#### 风险与下一步

1. 旧 Qdrant 点不会在 pointer 切换时删除，后续需要实现可审计的 GC 和跨库对账。
2. 当前只保证 MySQL 发布事务和检索过滤正确；若进程在 Qdrant upsert 后、MySQL
   提交前崩溃，需要靠运行记录、重试和对账处理孤立点。
3. 管理端尚未展示发布 pointer 和运行详情；后续任务页应展示运行状态、版本和
   是否需要重建。
4. 本次不执行 commit、push 或 tag；工作区仍保留其他未提交的性能、评估和文档
   改动，提交前需要按主题分开审阅。

### [2026-09-27] Index 向量对账与旧点 GC

#### 本次目标

- 清理 active index 切换后不再被 MySQL 引用的 Qdrant 点，但不把网络删除放入
  发布事务。
- 在并发发布下避免把“Qdrant 已写入、MySQL 尚未提交引用”的点误判为孤儿。
- 区分可安全删除的终态旧点、活跃运行保护点、无法识别的历史点和缺失向量。

#### 做出的决定

- MySQL 继续是发布和向量引用的事实源，Qdrant inventory 只用于核对。
- 默认执行 dry-run；只有显式 `--apply` 才允许删除。
- `pending/running` 运行产生的点一律保护；无法识别来源的点进入 `unknown`，
  不自动删除。
- inspect 结束后，apply 先结束数据库快照，再锁定全部作品发布目标，重新查询候选
  point ID 是否已被 MySQL 引用；只有仍然未被引用的点才发送 Qdrant delete。
- 索引 upsert 前锁对应作品行，并持有到 chunk 标签和 active pointer 提交，使索引
  发布与 GC 使用同一发布协调锁。
- `missing` 只报告，不自动补向量；修复策略留给后续数据治理切片。

#### 完成内容

- `apps/api/app/ai/providers/vector_store.py`、`qdrant.py`：新增 inventory 端口、
  point snapshot 和 1000 条分页的 `list_points()`。
- `apps/api/app/services/index_publication.py`：集中提供单作品发布锁和全量发布锁。
- `apps/api/app/services/index_reconciliation.py`：实现 inspect、五种分类、apply
  和删除前引用二次查询。
- `apps/api/app/services/indexing.py`：Qdrant payload 增加 `index_run_id`，upsert
  前获取作品发布锁。
- `apps/api/scripts/reconcile_index_vectors.py`：新增默认 dry-run 的运维 CLI。
- `apps/api/tests/test_index_reconciliation.py`、`test_qdrant_vector_store.py`、
  `test_indexing.py`：覆盖分页盘点、活跃保护、未知点、缺失点、终态候选和锁内
  二次引用校验。
- 新增 `docs/features/20260927-index-vector-reconciliation.md`，并同步功能索引、
  发布、任务控制、项目导览、前后端契约和 README。

#### 验证结果

- 定向测试：索引、发布、Qdrant 和对账相关测试共 `24 passed, 3 warnings`。
- Ruff：`All checks passed!`。
- 真实 MySQL + Qdrant 只读 dry-run：

  ```text
  mode=dry-run collection=poem_chunks_v1 expected_points=12415 actual_points=12415
  live_points=12415 orphan_points=0 delete_candidates=0 protected_points=0
  unknown_points=0 missing_points=0 deleted_points=0
  ```

- 没有删除真实数据，也没有修改 `.env` 或 Qdrant collection。

#### 风险与下一步

1. 真实库当前没有孤儿点，因此 `--apply` 的真实 Qdrant 删除分支尚未执行；应在
   隔离 collection 构造旧点和活跃保护点后再验证。
2. SQLite 测试不能证明 MySQL InnoDB 的 `FOR UPDATE` 争用和间隙锁行为；真实并发
   发布与 GC 需要单独演练。
3. `list_points()` 当前把全量快照放入内存，12415 点规模可用；更大规模应改为
   分批流式处理或临时 collection 快照。
4. 完整门禁、`git diff --check`、提交和 tag 仍待本次收尾执行；不清理未跟踪评估
   报告。

### [2026-09-27] 旧向量 GC 隔离验证与数据来源路线收口

#### 本次目标

- 在真实 Qdrant 上验证 `IndexReconciliationService.apply()` 的删除网络路径，而不是只
  使用 fake adapter 断言调用参数。
- 确保隔离验证不接触正式 `poem_chunks_v1`，并在测试结束后清理临时 collection。
- 明确网站爬虫不再属于当前实施路线，诗词数据统一来自固定版本、可追溯的公开数据集。

#### 做出的决定

- 新增显式环境变量 `POEM_QDRANT_INTEGRATION=1` 控制的真实 Qdrant 集成测试；默认
  跳过，CI 不依赖外部 Qdrant。
- 隔离测试继续使用测试数据库生成 MySQL 引用关系，但 Qdrant 使用真实随机临时
  collection，验证 live、stale、protected 和 unknown 点的真实删除结果。
- 公开数据集导入链路成为唯一数据处理主线；历史契约中的爬取表、接口和适配器章节
  保留为未来扩展边界，不属于当前目标。

#### 完成内容

- `apps/api/tests/test_qdrant_reconciliation_integration.py`：新增真实 Qdrant 隔离测试，
  验证只删除 stale 点、保留其余三类点，并销毁临时 collection。
- `docs/features/20260927-index-vector-reconciliation.md`：记录隔离验证命令、结果和
  仍未覆盖的 MySQL 锁争用边界。
- `docs/PROJECT_GUIDE.md`、`docs/FRONTEND_BACKEND_CONTRACT.md`：将数据导入说明改为
  公开数据集主线，并标注爬取章节仅为未来扩展。

#### 验证结果

- 真实 Qdrant 隔离测试：`1 passed`；测试后 collection 列表只剩正式
  `poem_chunks_v1`。
- 定向 Ruff：`All checks passed!`。
- 正式 `poem_chunks_v1`、`.env` 和真实 MySQL 数据均未修改。

#### 风险与下一步

1. 该测试证明真实 Qdrant 删除和隔离清理可工作，但不证明 MySQL InnoDB 在真实并发
   `FOR UPDATE` 下的等待、死锁和间隙锁行为。
2. 正式 collection 上仍不执行 `--apply`，直到真实 dry-run 出现可证明安全的候选并
   完成人工确认。
3. 下一步收口 `v0.9`：按主题审阅工作区改动、分组提交、执行完整门禁，并在用户确认后
   再推送和创建 tag。

### [2026-09-27] v0.9 评估报告引用审计

#### 本次目标

- 把文档引用的评估报告逐一映射到本地文件、Git 跟踪状态和实际用途。
- 区分发布基线需要长期保留的里程碑证据，以及可重复生成的 smoke、slow-tail、
  消融和中间调参产物。
- 消除指向未入库文件的“正式报告”表述，不删除任何 `data/eval/reports/*.json`。

#### 做出的决定

- 以下 24 个命名报告作为 `v0.9` 检索、Provider 并发、Embedding 长尾和缓存验证
  的里程碑证据，随发布基线纳入版本管理：
  - `retrieval_holdout_1000_v3_batch_limit_c1_restored.json`
  - `retrieval_holdout_1000_v3_candidate_pool_c1.json`
  - `retrieval_holdout_1000_v3_performance_c1.json`
  - `retrieval_holdout_1000_v3_performance_c4.json`
  - `graph_isolation_*_{c1,c4}.json`
  - `provider_concurrency_*_{c1,c4}.json`
  - `graph_embedding_v3_real_retrieval_fake_provider_{c1,c4}.json`
  - `graph_embedding_v3_stability_rerun_{c1,c4}.json`
  - `graph_embedding_cache_c1.json`
  - `graph_embedding_cache_c1_warm.json`
- smoke、slow-tail、查询变体和其他重复诊断继续保存在本地，但由 `.gitignore`
  明确排除，不再形成“未跟踪文件就是遗漏证据”的歧义。
- 功能文档只把纳入基线的报告称为“本版纳入 Git 的里程碑报告”；中间产物正文只保留
  指标和可复现命令。

#### 完成内容

- `.gitignore`：新增 v0.9 smoke、slow-tail 和查询变体诊断的忽略规则；命名里程碑
  报告不受这些规则影响。
- `docs/features/20260927-v0.9-release-baseline.md`：记录最终报告清单、本地诊断清单
  和敏感信息检查边界。
- `docs/features/20260926-retrieval-provider-concurrency-diagnosis.md`：修正
  `c1/c4` 简写为可识别的 `{c1,c4}`，明确报告归属。
- `docs/features/20260926-embedding-exact-cache.md`：补充缓存里程碑报告和数据最小化
  说明。

#### 验证结果

- 文档引用、实际文件、`git ls-files` 和 `git ls-files --others` 逐项对照完成。
- 纳入基线的报告共约 2.2 MB，扫描未发现密钥、Token、Cookie、请求头或用户凭证。
- 完整 `.\scripts\verify.ps1` 通过：Ruff 通过，后端 `278 passed, 1 skipped, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，生产构建通过。跳过项是默认关闭的真实
  Qdrant 集成测试；本阶段已在前一项独立验证中通过显式环境变量执行。
- `git diff --check` 通过；只有 Windows 工作区既存 LF/CRLF 转换提示，无空白错误。

#### 风险与下一步

1. 报告可以复现，但性能数值仍受本机负载、网络和上游状态影响，不能视为生产容量承诺。
2. 当前尚未执行 `git add`、commit、push 或 tag；提交时需要把这些命名报告与对应的
   性能、缓存、任务控制和文档改动分到可审阅的主题中。
3. 后续新增报告必须在功能文档合并前完成一次归属检查，避免重新引入失效引用。

### [2026-09-27] v0.9 发布收口

#### 本次目标

- 将已通过门禁的本地提交整理为可识别的 `v0.9.0-performance-concurrency` 发布基线。
- 消除发布文档和前后端契约中的路线漂移。
- 明确网站爬虫不再是当前项目路线，公开数据集导入是唯一语料入口。

#### 做出的决定

- `v0.9.0-performance-concurrency` 作为性能、并发、缓存、索引任务控制和跨库对账的
  回归基线，不声明生产就绪。
- 前后端契约保留通用导入、审核、版本和索引边界，但删除爬取源、爬取任务和网站
  适配器作为当前契约的内容。
- 新公开数据集必须先确认版本与许可证，再通过固定 Fixture 和转换器接入同一导入
  Service。

#### 完成内容

- `docs/features/20260927-v0.9-release-baseline.md`：更新发布状态、tag 身份和任务
  清单，明确本版不创建 GitHub Release。
- `docs/FRONTEND_BACKEND_CONTRACT.md`：移除爬虫页面、接口、错误码和增量切片，
  将导入主线统一为手工、公开数据集文件和后续任务化导入。
- `docs/DEVELOPMENT_LOG.md`：记录本次发布文档收口和爬虫路线移除。

#### 验证结果

- 文档更新完成后执行完整 `.\scripts\verify.ps1`、`git diff --check` 和爬虫术语扫描。
- 验证通过后提交、推送当前分支，并创建 `v0.9.0-performance-concurrency` tag。

#### 风险与下一步

1. 本版仍缺少真实 Cross-Encoder、意象与情感标注、docker-compose 部署、监控、
   限流和云环境 HTTPS。
2. 下一阶段先从冻结 v5 holdout 和领域标注 schema 开始，不直接扩大语料或上线
   未经验证的重排策略。

### [2026-09-27] v5 独立 Holdout 与领域标注 Schema

#### 本次目标

- 在 1000 首公开语料上冻结检索与生成 v5 holdout，为后续领域检索、标签和问答策略
  提供未观察的泛化集。
- 在引入意象、情感、题材和典故标签前，先冻结可追溯、可审核的数据模型。
- 不修改当前在线 Embedding、分块、检索、重排、生成或数据库结构。

#### 做出的决定

- v5 检索集包含 46 条：38 条有答案、8 条无答案；生成集包含 26 条：16 条回答、
  10 条拒答。
- v5 在运行策略前冻结；若需要根据 v5 的失败样本修复实现，后续验证必须另建 v6。
- 冻结审计时发现并修正一个确定问题：检索样本 `author-v5-luyou-02` 的问题文本
  `陆游` 与 v3 重复，替换为 `author-v5-wanganshi-02` 和 `王安石`。
- 领域标签不复用通用 `tags/categories`，设计为 `domain_labels`、
  `domain_label_aliases` 和 `poem_version_domain_labels` 三张表。
- 标签关联绑定 `poem_version_id`，保留来源、生成方式、置信度、证据、模型版本和
  审核状态；AI 标签默认不得进入在线检索。

#### 完成内容

- `data/eval/retrieval_holdout_1000_v5.json`、`data/eval/generation_holdout_1000_v5.json`：
  冻结独立检索与生成评估集。
- `apps/api/tests/test_retrieval_evaluation.py`、`test_generation_evaluation.py`：
  增加 v5 数量、分类、唯一性、跨集独立性和语料可定位契约测试。
- `docs/features/20260927-independent-1000-holdout-v5.md`：记录冻结边界、审计结果和
  后续使用规则。
- `docs/features/20260927-domain-annotation-schema.md`：记录领域标注表结构、来源治理、
  审核规则和未来 RAG 接入顺序。

#### 验证结果

- v5 定向测试通过：`35 passed, 2 warnings`。
- Ruff 通过：`All checks passed!`。
- 完整 `.\scripts\verify.ps1` 通过：后端 `282 passed, 1 skipped, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，生产构建通过。
- 跳过项仍是默认关闭的真实 Qdrant 集成测试；前端只有既存的 bundle 超过 `500 kB`
  警告。
- `git diff --check` 通过，只有 Windows 工作区既存 LF/CRLF 转换提示。

#### 风险与下一步

1. v5 当前尚未进入 Git 基线；文件提交后，其冻结语义才完整成立。
2. 标题不交叉不代表主题语义完全独立，后续仍需对高相似样本做人工抽样复核。
3. 下一步先实现领域标注 Alembic 迁移和受控标签种子，不直接接入在线过滤或重排。
4. 标签过滤必须先在旧集回归，再在未观察 v5/v6 上验证，不能以标签证据替代正文
   引用。

### [2026-09-27] 领域标注迁移与受控标签种子

#### 本次目标

- 把领域标注 Schema 落成可回滚的 Alembic 迁移和 ORM 模型。
- 建立首批受控标签与别名，验证重复执行不会产生重复记录。
- 继续保持业务范围不包含管理 API、在线标签过滤或重排接入。

#### 做出的决定

- 三张表分别保存规范标签、别名和版本级标签关联，不把领域标签塞进通用
  `tags/categories`。
- 标签关联唯一键使用
  `(poem_version_id, domain_label_id, origin_ref)`，以非空来源键避免 MySQL 多
  NULL 唯一索引问题。
- AI 标签的数据库约束要求 `model_name` 和 `task_version` 同时存在，默认审核状态
  为 `pending`。
- `merged_into_id` 保留 `ON DELETE SET NULL` 外键；由于 MySQL 不允许该列同时进入
  CHECK 约束，自合并限制继续放在服务层。

#### 完成内容

- `apps/api/app/models/domain_label.py`：新增三类模型、维度/生命周期/来源/审核状态
  枚举和关键 CHECK 约束。
- `apps/api/migrations/versions/20260927_0008_create_domain_labels.py`：新增
  `domain_labels`、`domain_label_aliases`、`poem_version_domain_labels` 及索引和
  外键。
- `apps/api/app/db/seed.py`：增加 `seed_domain_labels()`，首批写入 18 个标签和
  35 个别名；已有标签不会因重跑 seed 被重新激活。
- `apps/api/tests/test_domain_labels.py`：覆盖种子幂等、废弃状态保留、AI 元数据
  必填和默认 `pending` 审核状态。
- `docs/features/20260927-domain-annotation-schema.md`：同步实现状态与 MySQL
  方言限制。

#### 验证结果

- 定向 Ruff：`All checks passed!`。
- 领域标签与既有种子测试：`10 passed, 2 warnings`。
- 真实 MySQL `alembic upgrade head`：从 `20260927_0007` 成功升级到
  `20260927_0008`。
- 真实 MySQL `alembic current`：`20260927_0008 (head)`。
- `alembic check`：`No new upgrade operations detected.`。
- 首次执行 `app.db.seed` 写入 18 个标签和 35 个别名；第二次执行结果为
  `labels=0, existing_labels=18, aliases=0`。

#### 风险与下一步

1. 当前只建立受控词表和版本级关联表，没有任何自动标签写入或公开查询接口。
2. 标签合并、人工审核和别名冲突仍需要后续 Service/API 层实现，数据库不负责全部
   业务不变量。
3. 下一步实现管理端领域标签 CRUD 与审核状态流转，并补 Repository/Service/API
   测试；仍不直接启用在线过滤。

### [2026-09-27] 领域标签管理 API 与审核状态机

#### 本次目标

- 在已落地的三张领域标注表上实现 Repository、Service 和管理 API。
- 让人工、公开数据集和 AI 标签都通过同一条版本级关联流程进入审核。
- 公开读取只暴露当前版本已审核通过的标签，同时继续隔离在线检索和重排。

#### 做出的决定

- 领域标签是版本级治理数据，不接入本轮在线检索、查询改写或重排。
- 新增关联默认进入 `pending`；只有 `approved` 可以公开读取。
- `pending -> approved/rejected`、`approved -> archived`、`rejected -> pending`
  构成显式审核状态机，非法流转返回业务错误码。
- 标签合并只允许同维度 active 目标，禁止自合并、跨维度合并和多级合并链。
- 公开数据集和 AI 标签必须提供 `origin_ref`；AI 标签还必须提供 `model_name` 和
  `task_version`。
- 同一规范标签同时存在多来源 approved 记录时，按
  `manual > public_dataset > ai` 选择公开结果；标签只辅助结构化检索，不替代正文
  chunks 和引用证据。

#### 完成内容

- `apps/api/app/core/errors.py`：新增领域标签不存在、重名、非法合并、关联不存在和
  非法审核流转错误码。
- `apps/api/app/schemas/domain_label.py`：新增标签、别名、关联、审核请求和公开
  读取 Schema；别名按 `normalize_lookup` 归一化去重，单项限制 `1..80`。
- `apps/api/app/repositories/domain_labels.py`：新增标签分页、当前版本、公开
  approved 关联和 `origin_ref` 幂等查询。
- `apps/api/app/services/domain_labels.py`：实现标签 CRUD、别名替换、同维度唯一、
  标签合并、默认待审核关联、审核状态机和公开可见性解析。
- `apps/api/app/api/v1/admin/domain_labels.py`、`apps/api/app/api/v1/admin/poems.py`
  和 `apps/api/app/api/v1/poems.py`：新增管理端与公开领域标签路由。
- `apps/api/tests/test_domain_labels.py`：覆盖权限、CRUD、别名、幂等、审核、公开
  可见性、AI 元数据、非法流转、合并和废弃。
- `docs/FRONTEND_BACKEND_CONTRACT.md`、`docs/features/20260927-domain-annotation-schema.md`
  和 `docs/PROJECT_GUIDE.md`：同步接口、数据模型、迁移 head 和验证状态。

#### 验证结果

- 定向 Ruff：`All checks passed!`。
- 领域标签定向测试：`5 passed, 2 warnings`。
- 后端全量测试：`287 passed, 1 skipped, 3 warnings`。
- 完整 `.\scripts\verify.ps1` 通过：后端 Ruff 和全量测试通过，前端 typecheck 通过，
  Vitest `9 passed`，生产构建通过。
- `git diff --check` 通过；只有 Windows 工作区既存 LF/CRLF 转换提示，无空白错误。
- 跳过项仍是默认关闭的真实 Qdrant 集成测试；前端只有既存的 bundle 超过 `500 kB`
  警告。

#### 风险与下一步

1. 当前没有前端领域标签管理页，管理能力只能通过 API 和 OpenAPI 使用。
2. 还没有离线标签评估集和标签质量指标；在积累金标准前不能把标签过滤切到在线。
3. 标签合并已保留历史关联并解析到 active 目标，但尚未实现管理端“从上一版本复制”
   的批量操作。
4. 下一步先补前端标签治理界面或离线评估其中的一环，再决定是否进入在线结构化过滤。

### [2026-09-27] 前端领域标签治理页

#### 本次目标

- 让领域标签、别名、合并和废弃不再只能通过 API 或 OpenAPI 操作。
- 让作品版本级标签关联能够按审核状态和来源筛选，并完成通过、驳回、归档和
  重新评估。
- 延续现有管理后台的表格、弹窗、页签和筛选交互，不引入新的设计体系。

#### 完成内容

- `apps/web/src/views/AdminDomainLabelView.vue`：新增“标签库”和“关联审核”两个
  工作区；标签库支持名称/别名搜索、维度和状态筛选、分页、创建、编辑、合并和
  废弃/重新启用；关联审核支持标签查询、审核状态/来源筛选和状态机动作。
- `apps/web/src/api/admin.ts`、`apps/web/src/types/api.ts`：增加领域标签列表、
  创建、更新、关联查询和审核 API，补齐领域标签、别名和关联类型。
- `apps/web/src/router/routes.ts`、`apps/web/src/components/AdminNav.vue`：新增
  `/admin/domain-labels` 管理员路由和“领域标签”管理导航。
- `apps/web/src/styles/main.css`：仅增加领域页专用工具栏、关联元数据和合并摘要
  样式，复用现有 ink/jade/cinnabar 色彩、表格和弹窗组件。
- `docs/FRONTEND_BACKEND_CONTRACT.md`、`docs/PROJECT_GUIDE.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步页面路由、实现状态、
  接口过滤说明和验证记录。

#### 做出的决定

- 标签合并和废弃属于标签库治理，作品版本关联审核属于独立工作区，避免把两种
  状态机混在同一张表中操作。
- 编辑标签只更新名称、说明和别名；状态变化继续通过明确动作触发，防止普通保存
  意外改变公开可见性。
- 合并目标只从同维度 `active` 标签中选择，服务端仍执行最终校验。
- 本轮仍不提供“新增作品标签关联”和“从上一版本复制”的界面操作，后续在诗词
  详情治理页中实现更合适。

#### 验证结果

- 完整 `.\scripts\verify.ps1` 通过。
- 后端 Ruff 通过；后端测试 `287 passed, 1 skipped, 3 warnings`。
- 前端 typecheck 通过；Vitest `9 passed`；Vite 生产构建通过。
- `git diff --check` 通过；只有 Windows 工作区既存 LF/CRLF 转换提示。

#### 风险与下一步

1. 管理页尚未接入在线标签过滤，标签质量仍不能直接影响 RAG 召回。
2. 作品标签录入还停留在 API 层；下一步应先补诗词版本详情中的关联创建和审核
   入口，再推进离线标签评估。
3. 领域标签治理覆盖 1000 首语料后，应统计待审核积压、合并冲突和各维度覆盖率，
   再决定是否进入结构化检索过滤。

### [2026-09-27] 诗词版本级领域标签治理入口

#### 本次目标

- 在诗词编辑流程中直接查看当前版本的领域标签关联，不再要求管理员切换到标签库
  反查作品。
- 支持人工、公开数据集和 AI 三种来源的版本级关联录入，并沿用统一审核状态机。
- 保持标签绑定的版本边界：新版本不自动继承旧版本标签，公开读取仍只使用
  `approved`。

#### 做出的决定

- 新增管理员只读接口
  `GET /api/v1/admin/poems/{poem_id}/domain-labels`，固定查询当前
  `PoemVersion`，支持分页、审核状态和生成方式过滤。
- 诗词编辑弹窗负责当前作品的关联创建与审核；全局标签库页面继续负责标签名称、
  别名、合并和废弃，避免两类治理动作混在同一张表中。
- 前端只允许选择 `active` 标签；公开数据集必须填写来源键，AI 标签必须填写来源键、
  模型名和任务版本，服务端仍执行最终校验。
- 面板内的 `Enter` 拦截只作用于文本输入和下拉选择，避免误提交外层诗词表单，同时
  保留按钮键盘操作和文本域换行。

#### 完成内容

- `apps/api/app/repositories/domain_labels.py`：抽取通用关联列表查询，新增按当前
  版本查询关联的分页方法。
- `apps/api/app/services/domain_labels.py`：新增当前版本关联列表用例，版本不存在时
  返回 `POEM_VERSION_NOT_FOUND`。
- `apps/api/app/api/v1/admin/poems.py`：新增管理员当前版本关联列表接口。
- `apps/api/tests/test_domain_labels.py`：覆盖按审核状态筛选、分页元数据、版本号和
  权限路径。
- `apps/web/src/api/admin.ts`：增加版本级关联列表、创建方法和请求 payload 类型。
- `apps/web/src/components/PoemDomainLabelPanel.vue`：新增关联列表、来源录入、
  行号/置信度/证据/AI 元数据和审核动作组件。
- `apps/web/src/views/AdminPoemView.vue`：在编辑弹窗接入版本级领域标签面板。
- `docs/FRONTEND_BACKEND_CONTRACT.md`、`docs/PROJECT_GUIDE.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步接口、页面状态和治理边界。

#### 验证结果

- 完整 `.\scripts\verify.ps1` 通过。
- 后端 Ruff 通过；后端测试 `287 passed, 1 skipped, 3 warnings`。
- 前端 typecheck 通过；Vitest `9 passed`；Vite 生产构建通过。
- 构建仍只有既存的主包超过 `500 kB` 警告，本轮未新增构建错误。

#### 风险与下一步

1. 当前版本关联列表一次最多读取 100 条；受控标签库扩大后需要补搜索或服务端选择器。
2. 尚未实现“从上一版本复制标签”的批量操作，复制后仍必须进入 `pending`。
3. 标签仍未接入在线检索、过滤或重排。下一步应先在 1000 首语料上建立标签覆盖率、
   审核积压和人工金标准质量指标，再决定是否启用结构化过滤。

### [2026-09-27] 领域标签离线语料审计

#### 本次目标

- 在当前真实语料上建立领域标签覆盖率、审核积压、来源构成和治理风险的只读
  统计口径。
- 用真实 MySQL 数据确认当前是否具备进入在线标签过滤的基础。
- 不创建标签关联、不修改审核状态、不接入在线检索、过滤或重排。

#### 做出的决定

- 审计范围固定为已发布且未删除作品的当前 `PoemVersion`，避免草稿、旧版本和已删除
  作品污染覆盖率。
- 在线可见标签沿用公开读取规则：只计算当前版本的 `approved` 记录，并把合法合并
  标签解析到同维度 active 目标。
- 审计同时输出 10 类治理风险：非当前版本关联、非发布/已删除作品关联、approved
  关联指向 merged/deprecated 标签、active 标签无在线关联、公开数据集/AI 关联缺来源、
  AI 关联缺模型或任务版本、非法合并目标、`origin_ref` 与生成方式不一致、跨维度
  同别名。
- 当前审计只回答“覆盖和治理是否就绪”，不替代后续人工金标准的 precision、recall
  和 macro F1 评估。

#### 完成内容

- `apps/api/app/schemas/domain_label_evaluation.py`：定义审计范围、维度覆盖率、
  审核构成、数量分布和治理风险的 Pydantic 报告结构。
- `apps/api/app/evaluation/domain_labels.py`：实现只读 `DomainLabelAuditor` 和控制台
  摘要格式化。
- `apps/api/scripts/audit_domain_labels.py`：新增 CLI，支持 `--json-output` 保存完整
  报告。
- `apps/api/tests/test_domain_label_audit.py`：覆盖当前版本过滤、合并解析、审核构成、
  deprecated/merged 风险、非法合并和 AI 来源元数据风险。
- `data/eval/reports/domain_label_audit_20260927.json`：保存首个真实语料审计结果。
- `docs/features/20260927-domain-annotation-schema.md`、`docs/PROJECT_GUIDE.md` 和
  `README.md`：记录审计命令、指标口径和当前零覆盖结论。

#### 验证结果

- Ruff 通过：`All checks passed!`。
- 领域标签审计定向测试通过：`2 passed, 2 warnings`。
- 真实 MySQL 审计：已发布作品 `1008`、当前版本 `1008`、标签关联 `0`、
  `approved` `0`、在线标签覆盖率 `0.0`、标签库 `18 active`。
- `active_labels_without_online_visible_assignments=18`，其余治理风险均为 `0`。
- 完整 `.\scripts\verify.ps1` 通过：后端 `289 passed, 1 skipped, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，生产构建通过。
- 构建仍只有既存的主包超过 `500 kB` 警告，本轮未新增构建错误。

#### 风险与下一步

1. 当前没有任何领域标签关联，`0.0` 覆盖率不是“标签质量差”，而是尚未开始标注。
2. 审计不会验证标签是否正确，只验证覆盖与治理结构；缺少人工金标准前不能计算标签
   precision、recall 或 macro F1。
3. 在线标签过滤继续关闭。下一步先设计少量可审核的人工或公开数据集标签导入，
   标注后重新运行审计，再评估结构化过滤或重排。

### [2026-09-27] 领域标签批量导入与首批样本

#### 本次目标

- 让已审核或公开数据集标签能够批量进入版本级治理流程，不再依赖逐条管理 API 或
  前端弹窗录入。
- 在不绕过审核的前提下，用少量真实样本验证来源定位、别名解析、幂等、失败隔离和
  dry-run 预检。
- 导入后重新运行审计，确认在线可见性与在线检索边界没有被意外打开。

#### 做出的决定

- 导入记录使用 `PoemSource(source_key, external_id)` 定位作品，不使用本地自增
  `poem_id`，保证数据集可在不同环境和重复执行时稳定重放。
- 标签名称按维度解析规范标签或别名；同一维度存在多个候选时判定歧义并拒绝，不做
  静默选择。
- `origin_ref` 基于解析后的规范标签归一化名构造，避免“月亮/月”等别名重复写入。
- 所有新关联固定为 `pending`；导入不会自动批准、拒绝或覆盖已有审核状态。
- 单条记录使用独立 savepoint；坏记录不会影响其他记录，CLI 输出逐条状态。
- AI 数据集必须提供 `model_name` 和 `task_version`；人工或公开数据集允许不提供。
- dry-run 连接真实数据库执行只读预检，不写入、不提交、不改变审核状态。

#### 完成内容

- `apps/api/app/schemas/domain_label_import.py`：定义导入来源、标签、记录、数据集和
  报告 Schema，校验重复 `external_id`、行号范围、AI 元数据和 `origin_ref` 长度。
- `apps/api/app/repositories/domain_labels.py`：新增按维度和归一化名称解析 active
  规范标签及别名的查询。
- `apps/api/app/services/domain_label_import.py`：实现来源定位、当前版本读取、标签
  解析、幂等写入、savepoint 失败隔离和 dry-run。
- `apps/api/scripts/import_domain_labels.py`：新增 CLI，支持 `--input`、`--dry-run`
  和可选完整 JSON 报告。
- `apps/api/tests/test_domain_label_import.py`：覆盖 dry-run 只读、规范标签与别名、
  来源和版本绑定、幂等保留审核状态、失败隔离、歧义拒绝、AI 元数据和样本可解析。
- `data/import/example_domain_labels_v1.json`：新增 5 首人工审核样本，共 15 条标签。
- `README.md`、`docs/PROJECT_GUIDE.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步导入契约、命令、状态和
  真实结果。

#### 验证结果

- 定向 Ruff：`All checks passed!`。
- 领域标签导入定向测试：`9 passed, 2 warnings`。
- 真实 MySQL dry-run：`5 records / 15 labels / 0 failed`，未写入关联。
- 真实 MySQL 首次导入：`5 created / 15 created assignments / 0 failed`。
- 真实 MySQL 重复导入：`5 unchanged / 15 unchanged assignments / 0 failed`。
- 导入后审计：1008 首已发布作品中 5 首存在关联，15 条均为 `pending`，`approved`
  为 0，在线标签覆盖率仍为 `0.0`，其余治理风险为 0。
- 导入报告：`data/eval/reports/domain_label_import_20260927.json`；dry-run 报告：
  `data/eval/reports/domain_label_import_dry_run_20260927.json`；导入后审计：
  `data/eval/reports/domain_label_audit_20260927_after_import.json`。

#### 风险与下一步

1. 首批样本只验证导入机制，不证明标签质量；仍需人工审核并建立金标准，计算
   precision、recall 和 macro F1。
2. 当前只支持 JSON 离线导入，没有 HTTP 导入任务、进度查询或失败重试界面。
3. 在线标签过滤和重排继续关闭，标签必须完成审核且质量达标后才能进入检索链路。

### [2026-09-27] 首批 15 条领域标签人工审核

#### 本次目标

- 对首批导入的 15 条领域标签逐条核对语义、证据文本和行号。
- 不绕过审核状态机，修正错误证据后通过 `DomainLabelService.review_assignment()`
  正式批准。
- 重新运行只读审计，确认在线可见标签、覆盖率和剩余治理风险。

#### 做出的决定

- 审核动作保持显式状态机；审核时新增可选的 `evidence_text`、`line_start` 和
  `line_end`，只在 `pending -> approve/reject` 时于状态流转前生效。
- 审核修正后的有效行号必须满足 `line_end >= line_start`；非法范围返回
  `422 VALIDATION_ERROR`，不得先批准再补证据。
- 当前数据库没有 active `admin` 用户，因此本轮 `reviewed_by_id` 保持为空；审核时间
  和状态仍正常记录。
- 7 条行号按当前 `PoemVersion.snapshot` 的实际行结构修正；其中
  《水调歌头·明月几时有》的 `theme:中秋` 同时修正为序言证据，行号仍为 `1-1`。
- 审核后仍不接入在线标签过滤、查询改写或重排；5/1008 的覆盖率只用于验证治理链路。

#### 完成内容

- `apps/api/app/schemas/domain_label.py`：审核请求新增可选证据修正字段和行号范围
  校验。
- `apps/api/app/services/domain_labels.py`：审核状态流转前应用修正，并校验部分修正
  后的有效行号范围。
- `apps/api/tests/test_domain_labels.py`：覆盖审核修正、公开读取修正结果和非法行号
  返回 `422`。
- `data/import/example_domain_labels_v1.json`：修正 7 条错误行号和 1 条证据文本，
  使后续新环境导入与当前快照一致。
- 真实 MySQL：通过 Service 审核 15 条，最终 `approved=15`、`pending=0`、
  `rejected=0`、`archived=0`。
- `data/eval/reports/domain_label_audit_20260927_reviewed.json`：保存审核后审计结果。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/FRONTEND_BACKEND_CONTRACT.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步审核契约、覆盖率、风险项
  和复现路径。

#### 验证结果

- 领域标签定向测试：`5 passed, 2 warnings`。
- 真实 MySQL 审核：15/15 条批准成功；7 条行号修正成功，其中 1 条证据文本修正成功。
- 审核后审计：1008 首已发布作品中有 5 首存在在线可见标签，在线标签覆盖率
  `0.004960`；`imagery` 5 条关联、`emotion` 6 条关联、`theme` 4 条关联、
  `allusion` 0 条关联。
- 审核后仍有 7 个 active 标签没有在线可见关联，其余治理风险均为 `0`。
- 完整 `.\scripts\verify.ps1` 通过：后端 `298 passed, 1 skipped, 3 warnings`、
  Ruff、前端 typecheck、Vitest `9 passed` 和生产构建均通过。

#### 风险与下一步

1. 当前只有 5/1008 首作品有在线可见标签，覆盖率不足以证明标签过滤的检索收益。
2. 本轮只完成语义和证据人工核对，还没有独立标签金标准，不能计算 precision、
   recall 或 macro F1。
3. 下一步应扩大标签样本并建立标签评估集；在未验证标签质量前，在线过滤和重排继续
   保持关闭。

### [2026-09-27] 首批领域标签人工复查与退审

#### 本次目标

- 对首批 15 条领域标签的执行结果进行第二层人工复查，区分“语义正确”和“证据不足”。
- 不删除历史证据、不直接改库，通过既有 `approved -> archived` 状态流转处理错误标签。
- 为新环境提供不会重新引入错误标签的重放数据集，并以真实审计结果更新文档。

#### 做出的决定

- 序号 3 的《静夜思》`theme:羁旅` 证据只能支持“望月思乡”，诗中缺少“客居、旅途、
  他乡、天涯、漂泊、行旅”等直接证据，因此归档为 `archived`。
- 不新增或替换主题标签；“思乡”已经由序号 2 的 `emotion:思乡` 正确覆盖。
- `v1` 数据集保留为人工复查历史输入；新增 `v2` 文件移除错误标签，并沿用
  `manual-review-5-v1` 批次号，避免因更改 `origin_ref` 而重复写入关联。
- 在线标签过滤和重排继续保持关闭。

#### 完成内容

- `docs/reviews/20260927-domain-label-first-batch-review.md`：记录 14 条通过、1 条
  需修改，以及序号 3 的归档决定和复查人。
- 真实 MySQL：通过 `DomainLabelService.review_assignment()` 将序号 3 从
  `approved` 归档为 `archived`；当前没有 active `admin` 用户，`reviewed_by_id`
  保持为空，`reviewed_at` 和 `archived_at` 正常记录。
- `data/import/example_domain_labels_v2.json`：新增 5 首作品、14 条标签的重放数据，
  移除已归档的《静夜思》`theme:羁旅`。
- `apps/api/tests/test_domain_label_import.py`：同时校验 v1 历史数据集和 v2 重放
  数据集，确认 v2 的《静夜思》只保留 `imagery:月` 与 `emotion:思乡`。
- `data/eval/reports/domain_label_audit_20260927_human_review.json`：保存人工复查后
  的真实审计结果。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/FRONTEND_BACKEND_CONTRACT.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步最终状态、覆盖率、v2
  重放路径和人工复查边界。

#### 验证结果

- 领域标签导入定向测试：`10 passed, 3 warnings`。
- v2 真实 MySQL dry-run：`5 unchanged / 14 unchanged assignments / 0 failed`，
  未写入关联、未改变审核状态。
- 人工复查后审计：1008 首已发布作品中有 5 首拥有在线可见标签，在线标签覆盖率
  `0.004960`；`approved=14`、`archived=1`、`pending=0`、`rejected=0`。
- `imagery` 为 5 条关联、3 个在线标签、覆盖 5 首；`emotion` 为 6 条关联、
  5 个在线标签、覆盖 4 首；`theme` 为 3 条关联、3 个在线标签、覆盖 3 首；
  `allusion` 仍为 0 条。
- 除 7 个 active 标签尚无在线可见关联外，其余治理风险均为 `0`。

#### 风险与下一步

1. 当前样本仍只有 5/1008 首作品，人工复查不能替代规模化标签金标准。
2. `theme:思乡` 当前不在受控主题标签库中，后续新增标签前必须以检索需求、审核规范
   和单独评估为准，不能因为一次样本直接扩表。
3. 下一步应建立覆盖各维度的离线金标准，并计算 precision、recall 和 macro F1；
   未达到阈值前不接入在线过滤或重排。

### [2026-09-27] v5 一次性盲测与观察集冻结

#### 本次目标

- 使用真实 MySQL、Qdrant、Qwen Embedding 和 DeepSeek 执行已冻结的 v5 检索与生成
  盲测。
- 检验当前在线策略在未参与开发的问题上的泛化表现，同时保持策略、阈值、词典和
  Prompt 不变。
- 记录失败边界并把 v5 转为观察集，避免根据盲测结果反向调参。

#### 做出的决定

- 检索继续使用在线组合 `expanded-hybrid-rrf-v1`，Dense 门槛保持 `0.60`。
- 生成继续使用真实 `deepseek-chat` 和在线 `RagChatGraph`，评估并发固定为 `1`。
- v5 只运行一次；无论结果好坏，都不根据 v5 修改阈值、权重、词典、Prompt 或在线
  检索策略。
- 两条生成失败都保留严格 `required_facts` 字面匹配定义，不把观察结果写回数据集。
- 后续如果需要针对 v5 暴露的问题修复实现，必须另建 v6 作为验证集。

#### 完成内容

- `data/eval/reports/retrieval_holdout_1000_v5_expanded_hybrid_20260927.json`：
  保存 v5 检索盲测完整报告。
- `data/eval/reports/generation_holdout_1000_v5_20260927.json`：保存 v5 生成盲测
  完整报告。
- `docs/features/20260927-independent-1000-holdout-v5.md`：补充盲测结果、失败样本、
  复现命令和观察集边界。
- `README.md`、`docs/PROJECT_GUIDE.md`：同步当前评估结论和 v5 状态。

#### 验证结果

- 检索：46 条中通过 45 条、Recall@5 `1.0`、nDCG@5 `0.917031`、MRR `0.888158`、
  无答案准确率 `0.875`、拒答 F1 `0.933333`，平均延迟 `455.984 ms`、P95
  `962.792 ms`。
- 检索唯一失败为 `no-answer-v5-change-location-08`，类别为领域内缺属性；没有根据该
  样本增加特例或修改门槛。
- 生成：26 条中通过 24 条、有答案准确率 `0.875`、拒答 `10/10`、引用精确率和
  召回率均为 `1.0`，平均延迟 `3786.185 ms`、P95 `5727.210 ms`。
- 生成失败为 `gen-v5-huanghelou-farewell` 与 `gen-v5-multi-family`；两条均已作答、
  未被误拒、没有运行错误且引用召回为 `1.0`，失败原因是完整原文联句未通过严格字面
  事实匹配。

#### 风险与下一步

1. v5 样本量仍较小，结果只能作为阶段筛选和泛化证据，不能替代生产流量或人工质量
   评估。
2. 两条生成失败说明自动事实匹配可能漏掉语义等价但未逐字复述的回答，后续应把这类
   边界纳入人工复核，而不是直接修改被观察的 v5。
3. 下一阶段转向标签金标准与覆盖率建设，优先建立覆盖 imagery、emotion、theme 和
   allusion 的少量人工样本，再计算标签 precision、recall 和 macro F1。
4. 在线标签过滤和重排继续保持关闭；达到质量和覆盖率门槛后再单独设计 v6 验证。

### [2026-09-27] 领域标签人工金标准评估

#### 本次目标

- 把已完成人工审核与复查的首批标签冻结为可复现金标准，验证评估器、在线可见标签
  规则和人工确认结果是否一致。
- 计算标签层 micro/macro precision、recall、F1、critical 漏标率和证据错误率，
  同时显式输出当前覆盖缺口。
- 保持 CLI 只读：不写数据库、不改变审核状态、不重建索引、不接入在线检索。

#### 做出的决定

- 金标准作品使用 `poem_source_key + external_id` 定位，并记录当前正文的
  `expected_source_content_hash`；正文变化后评估必须失败，不能静默对比不同版本。
- 匹配单位固定为 `(external_id, label_id)`；别名和合并标签先解析到 active 规范
  标签，同一标签的 `manual > public_dataset > ai` 优先级继续用于在线视图去重。
- `micro` 汇总所有维度的 TP/FP/FN；`macro` 只平均当前有金标准标签的维度，避免
  allusion 空集合进入分母。
- `critical_error_rate` 使用 critical 漏标数 / critical 金标准标签数；
  `evidence_error_rate` 使用证据异常数 / micro TP，两个分母为空时均返回 `0.0`。
- 首批金标准与已审核样本同源，因此 `1.0` 只作为一致性基线；在独立、覆盖四维度的
  20 至 30 首金标准建立前，不用该结果开启在线过滤或重排。

#### 完成内容

- `apps/api/app/schemas/domain_label_gold.py`：定义来源、证据、标签、作品、维度目标、
  micro/macro 指标、覆盖率、质量摘要和逐作品报告 Schema。
- `apps/api/app/evaluation/domain_label_gold.py`：实现只读评估、内容哈希校验、证据
  行号边界、别名与合并解析、优先级去重、P/R/F1、critical 漏标和证据错误统计。
- `apps/api/scripts/evaluate_domain_labels.py`：新增 CLI，支持控制台摘要和完整 JSON
  报告输出。
- `apps/api/tests/test_domain_label_gold.py`：覆盖 Schema、空集合、micro/macro、
  critical 漏标、额外预测、证据行号、内容哈希、冻结数据集和转换语料哈希一致性。
- `data/eval/domain_label_gold_v1.json`：冻结 5 首作品、14 条人工确认标签、8 条
  `critical` 标签，目标覆盖 imagery `12`、emotion `12`、theme `8`、allusion `4`。
- `data/eval/reports/domain_label_gold_v1_20260927.json`：保存真实运行报告。
- `README.md`、`docs/PROJECT_GUIDE.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步命令、指标口径、
  当前结果和解释边界。

#### 验证结果

- Ruff：`All checks passed!`。
- 金标准定向测试：`13 passed, 2 warnings`；警告来自既存 LangGraph 和 Starlette
  依赖。
- 完整 `.\scripts\verify.ps1` 通过：后端 `312 passed, 1 skipped, 3 warnings`，
  前端 typecheck 通过，Vitest `9 passed`，Vite 生产构建通过；仅有既存的主包超过
  `500 kB` 警告。
- 真实 MySQL 评估：micro P/R/F1 `1.0 / 1.0 / 1.0`，macro P/R/F1
  `1.0 / 1.0 / 1.0`，TP/FP/FN `14/0/0`，critical 漏标 `0`，证据错误 `0`。
- 覆盖率：已发布作品 `1008`、金标准作品 `5`、作品覆盖率 `0.004960`；维度覆盖为
  imagery `5/12`、emotion `4/12`、theme `3/8`、allusion `0/4`，macro 计划覆盖率
  `0.281250`，总缺口 `24`。
- macro 当前只统计 imagery、emotion 和 theme；allusion 无样本，不进入均值。

#### 风险与下一步

1. 金标准来自已审核样本，`14/14` 只能证明评估链路与既有审核结果一致，不能证明
   标签器或公开数据集标签对未观察作品的泛化精度。
2. 当前 `theme` 计划覆盖不足一半，allusion 完全没有样本，5/1008 的作品覆盖率也
   不足以支持在线结构化过滤。
3. 下一步建立 20 至 30 首、覆盖四维度且独立于 AI/导入结果的人工金标准，再评估
   过滤与重排；在线标签策略继续保持关闭。

### [2026-09-27] 领域标签独立盲标采样

#### 本次目标

- 在首批同源金标准之外建立独立的 20 至 30 首人工标注候选，补足四个标签维度的
  泛化评估基础。
- 在人工标注前冻结样本，避免根据 AI 预测、公开数据集标签或既有审核结论反向选样。
- 只生成离线清单，不写标签关联、不改审核状态、不接入在线过滤或重排。

#### 做出的决定

- 本轮固定采样 24 首，按唐代诗、宋代作品、其他朝代、长文本或词曲四层各取 6 首。
- 默认来源固定为 `aopao-chinese-gushiwen`，并排除 `domain-label-gold-v1` 的 5 个
  `external_id`。
- 每层使用 `sha256(seed + "\0" + external_id)` 确定性排序；单个作者最多 2 首，
  名额不足时在同一分层内按确定性顺序补足。
- 采样前校验 `PoemSource.content_hash` 与当前 `PoemVersion.snapshot` 正文哈希一致，
  不一致时直接失败，避免人工标注落在错误版本上。
- 每个候选记录行号正文、来源信息、正文哈希和四个空白人工标签维度；Schema 明确
  禁止在采样阶段预填标签。
- 分层使用可解释启发式，不声明为严格体裁分类。标题不含 `·` 且正文较短的词作仍
  可能进入朝代分层；本轮不在看过候选后调整规则。

#### 完成内容

- `apps/api/app/schemas/domain_label_sampling.py`：定义采样清单、逐作品记录、空白
  人工标签位、分层枚举和数量/唯一性/排除项校验。
- `apps/api/app/evaluation/domain_label_sampling.py`：实现只读候选加载、正文哈希
  校验、四层配额、作者上限和确定性采样。
- `apps/api/scripts/prepare_domain_label_gold_sampling.py`：新增采样 CLI，默认输出
  `data/eval/domain_label_gold_v2_sampling.json`。
- `apps/api/tests/test_domain_label_sampling.py`：覆盖确定性、分层、排除、哈希
  不一致、Schema 和冻结文件契约。
- `data/eval/domain_label_gold_v2_sampling.json`：保存 24 首待人工标注作品，四层
  各 6 首，所有人工标签位为空。
- `docs/features/20260927-independent-domain-label-sampling.md`：记录目标、非目标、
  采样规则、命令、输出契约和人工标注边界。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/features/README.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步当前状态、命令和后续
  v2 金标准冻结要求。

#### 验证结果

- 采样定向测试：`5 passed, 2 warnings`；警告来自既存 LangGraph 和 Starlette 依赖。
- 完整 `.\scripts\verify.ps1` 通过：Ruff 通过，后端 `317 passed, 1 skipped,
  3 warnings`，前端 typecheck 通过、Vitest `9 passed`、Vite 生产构建通过；仅保留
  既存的前端主包超过 `500 kB` 警告。
- 真实 MySQL 只读采样：24 首，四层各 6 首，单作者最多 2 首；排除 v1 的 5 首，
  所有 `manual_labels` 为空。
- 部分文本在控制台显示时可能受 PowerShell 编码影响而乱码，但冻结 JSON 为正常
  UTF-8。
- 采样输出保留 `generated_at`，因此同参数重复运行的选择结果稳定，但文件字节不会
  完全一致。

#### 风险与下一步

1. 当前清单仍是候选池，不等于 `domain-label-gold-v2`。人工标签必须独立填写并完成
   复核后，才能冻结为正式金标准。
2. 分层规则是采样启发式，不能用于作品体裁分类或在线过滤。
3. 人工标注需要严格按证据行号和 `critical` 规则执行，避免把作品常识或模型记忆
   当成原文证据。
4. 在线标签过滤和重排继续保持关闭；v2 覆盖和质量达标后再设计单独实验。

### [2026-09-27] 领域标签独立人工盲标工作区

#### 本次目标

- 为已冻结的 24 首独立盲标候选建立不覆盖原始采样清单的人工填写工作区。
- 在填写过程中持续校验清单绑定、作品覆盖、受控标签和证据行号，避免人工结果与
  AI 预测、导入标签或错误正文版本混用。
- 只准备空白草稿和审阅材料，不代填任何人工金标准，也不接入在线标签策略。

#### 做出的决定

- 冻结的 `data/eval/domain_label_gold_v2_sampling.json` 保持只读，人工结果写入
  独立的 `domain_label_gold_v2_annotation.json`。
- 草稿绑定采样清单版本、生成时间和文件字节 SHA-256；清单变化后旧草稿必须失效。
- 草稿必须精确覆盖 24 个 `external_id`，不能漏填或追加作品。
- 标签必须属于对应维度的受控标签库；证据 `line_start`、`line_end` 必须位于冻结
  正文行数内，空行仍计入行号。
- 单个作品完成复核后允许没有标签；只有全部作品 reviewed 且至少存在一条标签时，
  草稿才能进入 `ready_for_review`。
- Markdown 审阅稿只展示正文、来源和空白标注位，不展示任何预测、标签 JSON 字段或
  在线审核结果，保持人工盲标属性。

#### 完成内容

- `apps/api/app/schemas/domain_label_annotation.py`：定义草稿级状态、逐作品状态、
  标签唯一性和 `ready_for_review` 完整性规则。
- `apps/api/app/evaluation/domain_label_annotation.py`：实现确定性草稿、清单哈希
  绑定、精确覆盖、受控标签、证据行号边界、Markdown 导出和摘要格式化。
- `apps/api/scripts/manage_domain_label_annotation.py`：新增 `--init` 和
  `--validate`；初始化拒绝覆盖已有人工文件。
- `apps/api/tests/test_domain_label_annotation.py`：覆盖确定性、盲标、哈希绑定、
  24 首覆盖、状态规则、受控标签、重复标签、证据越界和预测防泄漏。
- `data/eval/domain_label_gold_v2_annotation.json`：生成 24 首空白草稿，全部
  `pending`、0 条标签，绑定采样清单 SHA-256
  `6888e0c79748dff90a14005592845f9ae501992cef7d93b38d8e8ef84838fe15`。
- `docs/reviews/20260927-domain-label-v2-annotation.md`：生成人工审阅稿，只包含
  正文、来源和空白标注位。
- `docs/features/20260927-domain-label-annotation-workspace.md`：记录目标、非目标、
  契约、数据设计、测试计划、风险和人工完成后的冻结边界。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/features/README.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步命令、当前状态和说明。

#### 验证结果

- 定向 Ruff：`All checks passed!`。
- 领域标签标注与采样定向测试：`16 passed, 2 warnings`；警告来自既存 LangGraph
  和 Starlette 依赖。
- 初始化命令：`records=24 reviewed=0 pending=24 labels=0 critical=0`，四个维度
  标签数均为 `0`。
- `--validate`：同一空白草稿校验通过，绑定清单哈希与冻结清单一致。
- 完整 `.\scripts\verify.ps1` 通过：后端 `328 passed, 1 skipped, 3 warnings`，
  Ruff、前端 typecheck、Vitest `9 passed` 和 Vite 生产构建均通过；仅保留既存的主包
  超过 `500 kB` 警告。

#### 风险与下一步

1. 当前草稿全部为空，只证明工作区和校验链路可用，不能证明标签质量或独立泛化能力。
2. 人工标注必须逐首依据冻结正文填写，作品常识、作者生平、模型记忆和检索预测均不能
   作为证据。
3. 下一阶段由用户完成 24 首人工标注和独立复核，再将结果转换为
   `domain-label-gold-v2`，另行冻结正文哈希、证据、critical 规则和维度目标。
4. 在线标签过滤和重排继续保持关闭；独立金标准建立并达到覆盖门槛后再设计实验。

### [2026-09-27] 领域标签 v2 独立人工盲标填写与校验

#### 本次目标

- 将用户在独立审阅稿中填写的 24 首正文盲标逐字转录为可校验草稿。
- 校验受控标签、证据行号和采样清单哈希绑定，确认人工结果仍对应冻结样本。
- 记录 41 条标签的维度分布、空标签结论和背景知识分歧，为独立复核与 v2 冻结做准备。

#### 做出的决定

- 逐字转录人工填写结果，不新增、删除或推断标签；用户没有填写的维度继续保持为空。
- 冻结的 `data/eval/domain_label_gold_v2_sampling.json` 保持只读，人工结果只写入
  `data/eval/domain_label_gold_v2_annotation.json`。
- 单标注者填写完成只把草稿置为 `ready_for_review`，不直接冻结为
  `domain-label-gold-v2`。
- 正文盲标与背景知识分层：作者生平、编年和创作背景是独立证据来源，后续另建知识
  增强评估层，不回填当前数据集。

#### 完成内容

- `data/eval/domain_label_gold_v2_annotation.json`：24 首全部 `reviewed`，共 41 条
  标签，`status=ready_for_review`，仍绑定采样清单 SHA-256
  `6888e0c79748dff90a14005592845f9ae501992cef7d93b38d8e8ef84838fe15`。
- `docs/reviews/20260927-domain-label-v2-annotation.md`：保留用户填写的人工标注位和
  两条 `review_note`。
- `docs/features/20260927-domain-label-annotation-workspace.md`：新增人工结果、
  背景知识分层和 v2 冻结步骤，更新任务清单与决策记录。
- `docs/features/20260927-domain-annotation-schema.md`、
  `docs/features/20260927-independent-domain-label-sampling.md`、
  `docs/PROJECT_GUIDE.md` 和 `README.md`：同步状态、校验输出和 v2 边界。

#### 验证结果

- `manage_domain_label_annotation.py --validate`：`records=24 reviewed=24 pending=0
  labels=41 critical=0`；维度为 imagery 9、emotion 24、theme 8、allusion 0。
- 分布：imagery 为月 5、杨柳 3、落花 1；emotion 为孤独 8、思乡 5、离别 5、
  旷达 4、伤春 2；theme 为羁旅 4、登临 2、山水田园 2。
- 18 首作品有标签，6 首作品人工结论为空标签：《江南春》《春日》
  《晓出净慈寺送林子方》《海气》《粤大饥》《蝶恋花·春景》。
- 每条 `evidence_text` 都能在对应冻结正文行中匹配，采样清单哈希未变化。
- 领域标签定向测试：`16 passed, 2 warnings`；`git diff --check` 通过。
- 完整 `.\scripts\verify.ps1` 通过：后端 `328 passed, 1 skipped, 3 warnings`，Ruff、
  前端 typecheck、Vitest `9 passed` 和 Vite 生产构建均通过；仅保留既存的主包
  超过 `500 kB` 警告。

#### 风险与下一步

1. 单标注者结果不构成金标准，`ready_for_review` 只表示填写完成。
2. 41 条标签的证据边界和 6 首空标签结论仍需独立复核，避免遗漏或越界标注。
3. 两条 `review_note` 记录了纯文本与背景知识的天然分歧，说明依赖作者履历的标签
   需要单独的增强评估层。
4. 后续先完成独立复核，再冻结 `domain-label-gold-v2` 与 `critical` 规则；在线标签
   过滤和重排继续保持关闭。

### [2026-10-16] 领域标签 v2 独立复核工作区

#### 本次目标

- 在冻结 `domain-label-gold-v2` 前，为 24 首独立人工盲标建立可校验的独立复核流程。
- 把复核决定从标注草稿中分离出来，保留原始盲标证据，同时记录修正和拒绝过程。
- 只准备空白复核 JSON 和复核单，不代填任何决定，也不接入在线标签策略。

#### 做出的决定

- 复核结果独立写入 `data/eval/domain_label_gold_v2_review.json`，不再修改冻结采样
  清单和人工盲标草稿。
- 复核绑定标注草稿与采样清单的版本和文件字节级 SHA-256；任一上游文件变化都使旧
  复核失效。
- `original_label` 不可变；只有 `needs_change` 可以提交 `corrected_label`，空标签
  结论文成 `corrected_labels`。
- `approve` 与修正标签都要通过证据预审：行号落在冻结正文内，证据文本能在对应行中
  匹配；`needs_change` 的修正证据不匹配时直接失败，避免写入错误证据。
- `pending / uncertain` 和空标签 `reject` 都是阻塞项；空标签结论应改用
  `needs_change` 补充正确标签。
- 全部决定完成后最终金标准仍须至少保留一条标签，避免空标签金标准削弱指标判别力。
- 当前只建立工作区和空白产物，不冻结 v2、不定义 `critical` 规则和维度目标，在线
  标签过滤、查询改写和重排继续保持关闭。

#### 完成内容

- `apps/api/app/schemas/domain_label_review.py`：定义复核决定、状态、标签复核、
  空标签复核、复核数据集和校验摘要，并约束决定与修正标签的一致性。
- `apps/api/app/evaluation/domain_label_review.py`：实现哈希绑定、确定性生成、精确
  覆盖、不可变原标签、证据预审、冻结边界、Markdown 复核单导出和摘要格式化。
- `apps/api/scripts/manage_domain_label_review.py`：新增 `--init` 和 `--validate`
  离线入口，拒绝覆盖已有复核文件；命令不调用模型、不连接 MySQL、不改变在线
  标签可见性。
- `apps/api/tests/test_domain_label_review.py`：覆盖 41+6 初始化、哈希不一致、覆盖
  缺失/额外项、不可变原标签、证据错误、未决状态、`needs_change`、空标签结论、冻结
  条件和最终零标签拒绝。
- `data/eval/domain_label_gold_v2_review.json`：空白复核 JSON，41 条标签复核、
  6 条空标签复核，47 条决定全部 `pending`，绑定标注草稿 SHA-256
  `17283005f45a895eac606ca284b2a6e7eec4a8e3379e6008c896dd035337bcbc`。
- `docs/reviews/20261016-domain-label-v2-independent-review.md`：人工复核单，只包含
  正文、原标签、原证据和空白复核位，不包含预测或标签 JSON 字段。
- `docs/features/20261016-domain-label-independent-review.md`：记录目标、非目标、
  复核契约、数据设计、冻结边界、测试计划、风险和决策。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/features/README.md`、
  `docs/features/20260927-domain-label-annotation-workspace.md` 和
  `docs/features/20260927-domain-annotation-schema.md`：同步命令、当前状态和说明。

#### 验证结果

- `manage_domain_label_review.py --validate`：`status=pending`、`labels=41
  decided_labels=0`、`empty_records=6 decided_empty_records=0`、`pending=47`、
  `ready_to_freeze=false`，47 条阻塞 ID 全部列出。
- 复核 JSON 绑定标注草稿 SHA-256
  `17283005f45a895eac606ca284b2a6e7eec4a8e3379e6008c896dd035337bcbc` 和采样清单
  SHA-256 `6888e0c79748dff90a14005592845f9ae501992cef7d93b38d8e8ef84838fe15`，
  与冻结文件一致。
- 领域标签复核定向测试：`13 passed, 2 warnings`；警告来自既存 LangGraph 和
  Starlette 依赖。领域标签复核定向 Ruff：`All checks passed!`。
- PowerShell 控制台打印中文 `review_id` 时可能受代码页影响而显示乱码，JSON 和
  Markdown 均为正常 UTF-8，不影响复核文件内容。

#### 风险与下一步

1. 复核只降低单标注者偏差，24 首样本不能证明标签体系本身完备。
2. 复核必须逐条给出决定，批量 `approve` 会弱化复核价值，应在复核单上保留依据。
3. 复核完成前不冻结 `domain-label-gold-v2`；冻结后仍需定义 v2 的 `critical` 规则和
   `target_record_counts`，再单独计算独立泛化指标。
4. 依赖作者生平与创作背景的标签继续另建知识增强评估层，不回填正文盲标数据集。
5. 在线标签过滤、查询改写和重排继续保持关闭，待 v2 冻结并达标后再设计单独实验。

### [2026-10-17] 领域标签金标准 v2 冻结

#### 本次目标

- 复核完成后冻结 `domain-label-gold-v2` 金标准，为在线领域标签建立独立于 v1 的
  泛化评估基线。
- 用规则表统一 severity 赋值，消除 v1 逐首主观定级的不一致。
- 冻结前后用正则审计校验 critical 标签与正文触发词的一致性。

#### 做出的决定

- severity 只由（dimension, name）是否命中 critical 规则表决定，不做“证据必须含触发
  词”的硬校验；正则仅用于冻结前的审计报告。
- critical 规则表共 11 条：意象 6（夕阳、月、杨柳/柳、流水、落花、鸿雁/雁）+ 题材
  5（中秋、边塞、山水田园、登临、羁旅）。
- 规则表只提升不降级：命中规则的标签直接定为 critical，未命中的保持人工复核结论。
- 审计发现的问题如实记录为规则表软肋，不回填标签，冻结产物保持复核后的原样。
- 冻结命令不连 MySQL、不调模型，只读 manifest、标注草稿和复核文件，绑定上游文件
  字节级 SHA-256；产物文件已存在时拒绝覆盖。

#### 完成内容

- `apps/api/app/evaluation/domain_label_gold_freeze.py`：实现规则表、审计、冻结边界和
  产物组装，`label_counts` 此前恒为 0 的统计 bug 已修复。
- `apps/api/app/schemas/domain_label_gold_freeze.py`：定义冻结产物、审计结果和冻结
  摘要的校验结构。
- `apps/api/scripts/freeze_domain_label_gold.py`：离线 CLI，默认读取 manifest、标注
  草稿、复核文件并写入金标准与审计报告，拒绝覆盖已有产物。
- `apps/api/tests/test_domain_label_gold_freeze.py`：18 个用例覆盖规则表赋值、排除
  语义、审计、冻结边界、产物不变量、确定性和 CLI 拒绝覆盖。
- `data/eval/domain_label_gold_v2.json`：冻结产物，24 条记录、45 条标签（意象 10、
  情感 27、题材 8、典故 0）、18 条 critical、4 条空标签记录；17 条标签由规则表从
  normal 提升为 critical；文件 SHA-256
  `9c15f59fcb6623f538c8b73bb059fbd3f30d9ea1ca84f39a5fd497874d12901f`。
- `data/eval/reports/domain_label_gold_v2_critical_audit.json`：仅 1 条审计问题
  （`5b9a147f367d5cab1866880f` 题材“羁旅”证据“桃李春风一杯酒，江湖夜雨十年灯。”不含
  强触发词，记为规则表软肋）。
- `data/eval/reports/domain_label_gold_v2_20261017.json`：首个独立泛化评估报告。
- `docs/features/20261017-domain-label-gold-v2-freeze.md`：完整记录规则表设计、冻结
  契约与零覆盖基线解读。
- `README.md`、`docs/PROJECT_GUIDE.md`、`docs/features/README.md`、标注工作区和
  Schema 功能文档：同步命令、任务勾选与状态叙述。

#### 验证结果

- `freeze_domain_label_gold.py`：成功生成金标准与审计报告，产物 SHA-256 与上述一致；
  二次执行因拒绝覆盖以退出码 2 结束。
- 规则表补漏后重新冻结：意象“柳”字符类补充“斜”（此前“风细柳斜斜”漏审计），只剩
  1 条审计问题。
- `domain_label_gold_v2_20261017.json`：micro/macro precision、recall、F1 全为 0.0，
  tp=0、fp=0、fn=45，critical_missing=18、critical_rate=1.0，gold_scope=0.023810，
  predicted_records=0。
- 零覆盖根因：数据库 `PoemVersionDomainLabel` 仅 15 条 v1 导入记录，AI 标签生成
  管线在代码中尚不存在（`GenerationMethod.AI` 只有枚举值，无生成服务或 CLI）。v1
  的 1.0 分是回环自洽（金标准从在线标签导入再评估自身），v2 零覆盖是真实基线。
- 领域标签冻结定向测试：`18 passed`；复核测试 `13 passed`；定向 Ruff 全部通过。

#### 风险与下一步

1. 零覆盖只说明 AI 标签管线缺失，不是标签质量结论；下一步需实现 AI 标签生成服务
   与 CLI，再跑独立泛化评估。
2. 规则表覆盖 11 条（dimension, name），情感维度全部不在表内，依赖人工复核结论。
3. 审计发现的“羁旅”软肋说明 theme 的 critical 白名单仍需按语料逐步校准。
4. 知识增强评估层（依赖作者生平与创作背景）仍未建设，不回填正文盲标数据集。
5. 在线标签过滤、查询改写和重排继续保持关闭，待 AI 标签管线产出可评估结果后再定。

### [2026-12-11] 领域标签原始预测 v2 对照

- 实现只读语料文件的离线预测 CLI，并以代码中的种子名称和别名作为字面规则。
  对照报告绑定词表、提示词、冻结清单和金标准的 SHA-256。
- 复用 DeepSeek JSON 适配器，评估显式传入 `deepseek-flash` 和非思考模式。先对 v2 之外
  的 3 首完成联调，再以相同配置跑 v2 的 24 首。
- 《元夕二首》的模型输出因重复规范标签校验失败。同一 23 首可比较作品的 micro F1
  为规则 0.367、模型 0.585，critical 漏标为规则 6/16、模型 2/16。
- Ruff 通过，后端全量 368 通过、1 跳过。
- 保留首轮数据作为观察基线。下一步在独立样本上验证重复标签处理、典故误报和
  羁旅漏标，再衡量人工审核成本。[功能说明](features/20261211-domain-label-offline-prediction.md)

### [2026-12-11] 领域标签小批待审试点

- 建立 8 首独立盲标材料。抽样按 ID 和正文哈希排除 v1、v2，保留四层分布。
- 离线预测支持直接读取未标注清单并导出版本绑定候选。导入检查实际版本和正文
  SHA-256，版本绑定的 AI 候选还校验原文证据。
- Flash 运行部分超时或收到 HTTP 503，同一清单用 V4 Pro 完成 8/8。隔离 SQLite
  实写 16 条候选，重复导入均返回 unchanged，8 首公共读取均为空。
- 测试副本验证批准后可见、作品版本变更后旧标签隐藏及陈旧候选拒绝。Ruff 通过，
  后端 370 通过、1 跳过。本机 MySQL 服务停止，行锁行为待后续实库验收。
- 下一步收集人工盲标与审核决定。[试点说明](features/20261211-domain-label-review-pilot.md)

### [2026-12-11] 试点人工盲标对照

- 将 Markdown 中的 8 首人工判断同步到结构化草稿，保留备注和行号。共 14 条标签，
  其中 7 条 critical，1 首为空标签。
- V4 Pro 命中 10 条、额外 6 条、漏 4 条。micro F1 为 0.667，critical 漏标为 1/7。
- 生成 16 条候选的复核表。初筛标出 6 条额外标签和 1 条证据行覆盖差异，实际审核
  决定和耗时留待人工复核。[试点说明](features/20261211-domain-label-review-pilot.md)

### 简历主项目收尾计划（Python 后端与 AI 应用方向）

目标是让面试官能从一条带引用的回答，追到检索策略、证据版本、故障恢复和可复查的指标。
下表为后续计划，估时按单人有效开发日计算。

| 优先级 | 交付 | 验收 |
| --- | --- | --- |
| P0，1–2 天 | 整理工作区中的评估代码和最终报告，准备本地演示入口，核对模型配置、依赖版本与启动说明 | 从干净检出用一套可展示的小语料启动服务。在浏览器完成登录、带引用问答、证据不足拒答和重开会话。保存复现命令及短录屏 |
| P1，2–3 天 | 在隔离的真实 MySQL、Redis、Worker 与 Qdrant 环境演示索引更新、失败恢复和读侧降级 | 在发布指针切换前中断索引，读请求仍使用上次成功发布的索引。恢复后重复投递只发布一次，对账解释残留点。停用向量服务后验证词法降级 |
| P1，1–2 天 | 对真实 HTTP/SSE 用户路径做有界并发测试，并将一个冒烟用例加入自动化 | 分别记录首字 P95、总耗时 P95、吞吐、错误/超时和降级数。标注真实与替代 Provider、并发、样本、缓存状态，保留单请求阶段耗时 |
| P1，约 1 天 | 整理简历条目、架构图、演示脚本与三个技术决策 | 每个简历数字都能追到报告，现场能说明 v4 重排为何没有上线、索引发布的事务边界、批量 Embedding 优化了哪一段 |
| P2，核心演示稳定后 | 用已审核标签做一次检索加权的离线对照 | 预先定义可验证的用户问题、固定语料、同一批新题与开关。报告意象/情感/主题的收益和作者、原句、拒答的回归；据结果决定是否上线 |

标签试点逐条复核后，11/16 原样接受，0 条修正，5 条拒绝。复核者估计每条约 30 秒，
本批合计约 8 分钟。公开演示另行选取可分发的原文与自写注释。投递时优先展示已有检索性能和质量
基线，本地演示、端到端负载测试及公开部署分别按实际完成状态表述。
