# 项目说明与代码导览

> 项目：Poem RAG  
> 更新日期：2026-12-11
>
> 初次阅读先看第 1–5 节。第 6 节起可按数据模型、页面、功能状态和验证命令查阅。

## 1. 一句话说明

Poem RAG 是一个支持古诗词浏览、检索和带原文引用问答的全栈系统。用户可以按标题、作者或正文找诗，也可以在会话中用自然语言提问，查看回答引用了哪些原句或注释。

可以沿三条路径理解整个项目。**在线请求**负责浏览、搜索和问答。**语料与索引**把作品变成可供检索的证据，并管理证据的版本。**离线评估与审核**检查回答质量、定位性能退化，并为人工审核提供带证据的标签候选。

## 2. 用户与核心流程

当前已实现的用户流程：

1. 游客浏览首页、诗词列表、诗词详情、作者列表和作者详情。
2. 游客按标题、作者或正文关键词搜索已发布诗词。
3. 用户注册、登录、刷新会话、退出和更新个人资料。
4. 管理员登录后管理诗词、作者、朝代和分类。
5. 管理员创建草稿、编辑、发布、撤回、软删除和恢复诗词。
6. 管理员在诗词编辑弹窗中维护当前版本的领域标签关联，并执行审核动作。
7. 登录用户创建、切换和删除自己的问答会话。
8. 登录用户提交诗词问题，实时接收检索状态、回答增量、引用和完成事件。
9. 用户重新打开会话时读取已持久化的消息与引用快照。

开发者可以从文件导入语料、重建索引，使用固定题集评估检索、生成与引用，也能在后台处理版本化的领域标签。

## 3. 当前架构

```mermaid
flowchart LR
    W["Vue 3 浏览器"] -->|"HTTP 请求"| A["FastAPI 路由和权限"]
    A --> S["业务服务"]
    S -->|"目录、账号、会话"| M[("MySQL")]
    S -->|"问答"| G["LangGraph"]
    G --> H["词法 + 向量 + RRF"]
    H -->|"词法与可见性回查"| M
    H -->|"向量召回"| Q[("Qdrant")]
    H -->|"问题向量"| E["Qwen Embedding"]
    G -->|"可答性判断和生成"| D["DeepSeek Chat"]
    S -->|"回答增量、引用和状态"| W
    C["语料导入 CLI"] -->|"写入作品和版本"| M
    B["索引 CLI"] --> I["索引服务"]
    S -.->|"索引任务（可选）"| R[("Redis Broker")]
    R -.-> T["Celery Worker"]
    T --> I
    I -->|"切块和发布索引版本"| M
    I -->|"切块向量"| E
    I -->|"写入向量"| Q
```

后端采用**模块化单体**。FastAPI 负责请求与权限，Service 组织用例，Repository 负责数据库访问，Provider 封装外部模型和向量库。队列开启时，Celery Worker 在独立进程中执行索引任务，复用同一套索引服务。

**MySQL 决定什么数据可读。** 它保存作品、内容版本、索引运行、会话和引用快照。Qdrant 根据向量找相似证据，候选需要回查 MySQL，确认作品及切块仍然可见。Redis 可用作 Celery broker 和 Embedding 精确缓存，两项能力均默认关闭。

## 4. 仓库结构

```text
poem_project/
├─ apps/
│  ├─ api/                    FastAPI 异步后端
│  │  ├─ app/
│  │  │  ├─ api/              路由与依赖
│  │  │  ├─ ai/               LangGraph 问答图与外部服务适配
│  │  │  ├─ tasks/            Celery 索引执行与补偿扫描
│  │  │  ├─ evaluation/       离线检索、生成和标签评估
│  │  │  ├─ core/             配置、错误、安全、响应、日志上下文
│  │  │  ├─ db/               数据库会话、Base、种子
│  │  │  ├─ models/           SQLAlchemy ORM 模型
│  │  │  ├─ repositories/     数据访问
│  │  │  ├─ schemas/          Pydantic 请求与响应
│  │  │  └─ services/         业务用例与事务编排
│  │  ├─ migrations/          Alembic 迁移
│  │  ├─ scripts/             导入、索引、评估、对账和烟测
│  │  └─ tests/               后端测试
│  └─ web/                    Vue 3 前端
│     └─ src/
│        ├─ api/              统一 HTTP 客户端和接口模块
│        ├─ components/       通用组件
│        ├─ features/         领域组合逻辑
│        ├─ layouts/          页面布局
│        ├─ router/           页面路由与守卫
│        ├─ stores/           Pinia 状态
│        ├─ styles/           全局样式
│        ├─ types/            API 类型
│        └─ views/            页面
├─ docs/                      项目文档
├─ data/                      导入样例、评估题集和报告、查询扩展词表
├─ scripts/                   仓库级验证入口
├─ .github/workflows/         持续集成
├─ .env.example               环境变量模板
└─ README.md                  启动入口
```

## 5. 沿数据走一遍

### 5.1 一首诗怎样变成可检索证据

管理员或导入脚本写入作品和来源，作品修改形成内容快照 `PoemVersion`。结构切块将同一版本拆为整首、诗句和注释等证据，Qwen 为文本生成向量，索引服务把向量写入 Qdrant，并在 MySQL 记录切块、向量关联和索引运行。

**内容版本记录作品写了什么，索引运行记录这版内容怎样被处理。** 新索引构建完成后，再切换 MySQL 中的 `active_index_run_id`。读侧按生效指针筛选证据，避免读到构建中的分片。索引可由 CLI 执行，也可启用 Celery 异步执行。可从 [语料导入脚本](../apps/api/scripts/import_corpus.py)、[切块服务](../apps/api/app/services/chunking.py) 和 [索引发布设计](features/20260927-active-index-publication.md) 开始看。

### 5.2 一次提问怎样变成带引用回答

1. [ChatView.vue](../apps/web/src/views/ChatView.vue) 提交问题，前端通过 `POST /api/v1/conversations/{conversation_id}/messages:stream` 读取 SSE。后端校验登录身份及会话所有权，由 [ChatService](../apps/api/app/services/chat.py) 准备历史和消息状态。
2. [LangGraph 问答图](../apps/api/app/ai/graphs/rag.py) 按 `rewrite → retrieve → assess → generate 或 refuse → validate` 执行。查询扩展补充相关词，词法检索寻找字面命中，向量检索寻找语义近似内容，RRF 用两路名次融合结果。向量依赖出现受支持的故障时回退到扩展词法检索。
3. 有证据时，系统先判定证据能否回答问题，随后生成或拒答。生成时持续发送文本增量，并把合法引用解析到检索证据。最终校验通过后，保存回答与引用快照，再发送完成事件。重开会话时，页面从 MySQL 读取历史。

### 5.3 一次改动怎样验证

评估脚本读入 `data/eval/` 的题集并调用检索服务或问答图，再把逐题结果、失败类型和指标写入报告。检索看目标证据能否召回及排序，生成看事实、引用和拒答，性能看分阶段耗时及首字延迟。已参与诊断的题集用于回归，评估新策略的泛化表现需要新题。[检索评估](../apps/api/scripts/evaluate_retrieval.py) · [生成评估](../apps/api/scripts/evaluate_generation.py)

领域标签独立走采样、人工盲标、离线预测、证据核验和人工审核。候选与作品版本、正文哈希绑定。获批标签可在作品详情读取，在线检索排序仍使用现有混合策略。[标签试点](features/20261211-domain-label-review-pilot.md)

### 5.4 普通目录请求怎样流转

以“公开诗词列表”为例：

```text
GET /api/v1/poems
  -> apps/api/app/api/v1/poems.py
  -> Depends(get_catalog_service)
  -> CatalogService
  -> PoemRepository
  -> SQLAlchemy AsyncSession
  -> MySQL
  -> success_response(...)
  -> Vue requestPage(...)
  -> PoemListView.vue
```

关键职责：

| 目录 | 职责 | 不应承担 |
| --- | --- | --- |
| `api/` | HTTP 参数、依赖、状态码、响应映射 | 复杂业务事务 |
| `services/` | 用例、权限规则、事务和跨仓储编排 | 直接处理 Vue 状态 |
| `repositories/` | 查询、写入、过滤与数据映射 | 决定用户是否能执行操作 |
| `schemas/` | 输入校验、输出结构和序列化 | 数据库查询 |
| `models/` | 表结构、关系和持久化字段 | HTTP 和页面逻辑 |
| `core/` | 配置、错误、安全、统一响应 | 某个具体业务用例 |

### 5.5 鉴权与权限

1. 访问令牌通过 `Authorization: Bearer <token>` 发送。
2. Refresh Token 使用 HttpOnly Cookie，并在刷新时轮换。
3. `get_current_user` 校验身份和账号状态。
4. `require_admin` 在用户身份之上校验管理员角色。
5. 前端路由守卫只决定是否展示页面，后端始终做最终授权。

### 5.6 统一响应

普通 JSON 接口使用统一响应结构。`204`、文件和 SSE 流式接口使用各自的响应形式。前端类型和错误码见 [前后端契约](FRONTEND_BACKEND_CONTRACT.md)。

## 6. 当前数据模型

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : owns
    DYNASTIES ||--o{ AUTHORS : contains
    DYNASTIES ||--o{ POEMS : classifies
    AUTHORS ||--o{ POEMS : writes
    POEMS ||--o{ POEM_CATEGORIES : has
    CATEGORIES ||--o{ POEM_CATEGORIES : labels
    POEMS ||--o{ POEM_TAGS : has
    TAGS ||--o{ POEM_TAGS : labels
    POEMS ||--o{ POEM_VERSIONS : snapshots
    POEM_VERSIONS ||--o{ POEM_ANNOTATIONS : contains
    POEM_VERSIONS ||--o{ POEM_CHUNKS : chunks
    POEM_VERSIONS ||--o{ POEM_INDEX_RUNS : indexes
    USERS ||--o{ POEM_INDEX_RUNS : creates
    USERS ||--o{ CONVERSATIONS : owns
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ MESSAGE_CITATIONS : snapshots
    POEM_CHUNKS o|--o{ MESSAGE_CITATIONS : locates
```

当前模型：

1. `users`：账号、密码哈希、角色和状态。
2. `refresh_tokens`：刷新令牌生命周期和轮换。
3. `dynasties`：朝代。
4. `authors`：作者及朝代关系。
5. `categories`：可扩展分类树。
6. `tags`：标签。
7. `poems`：标题、作者、朝代、正文、摘要、状态、版本和软删除。
8. `poem_categories`、`poem_tags`：诗词和分类、标签的多对多关系。

已实现的 RAG 语料基础模型：

1. `poem_sources`：人工、文件或公开数据集导入的来源证据。
2. `poem_versions`：诗词不可变版本快照和内容哈希。
3. `poem_annotations`：注释、译文、赏析、背景和典故。
4. `poem_chunks`：版本化文本切块和向量索引状态。
5. `poem_index_runs`：版本切块、Embedding 和向量写入的运行生命周期、配置快照与审计记录。

已实现的问答模型：

1. `conversations`：用户会话、标题、状态和最后消息时间。
2. `messages`：用户/助手消息、流式状态、模型、延迟和错误码。
3. `message_citations`：回答引用的作品、版本、注释、chunk、文本和排名快照。

领域标签通过 `domain_labels` 和 `domain_label_aliases` 维护规范词和别名。`poem_version_domain_labels` 保存标签与作品版本的关联、证据、来源及审核状态。24 首 v2 金标准已完成独立审核并冻结。后续 8 首试点验证了模型候选导入和人工复核。具体数量、状态和验证边界见第 8 节。

`poems.active_index_run_id` 指向当前生效的索引运行，`poem_chunks.index_run_id` 标记切块所属运行。正文、证据关联与发布指针由 MySQL 保存，Qdrant 保存对应的向量及检索元数据。历史库的语料和索引规模见 [千首语料验收](features/20260923-chinese-gushiwen-1000-corpus.md)。

## 7. 前端页面地图

| 路由 | 页面 | 权限 |
| --- | --- | --- |
| `/` | 首页与诗词入口 | 公开 |
| `/poems` | 诗词列表 | 公开 |
| `/poems/:poemId` | 诗词详情 | 公开 |
| `/authors` | 作者列表 | 公开 |
| `/authors/:authorId` | 作者详情 | 公开 |
| `/search` | 搜索 | 公开 |
| `/chat`、`/chat/:conversationId` | 诗词问答与会话详情 | 登录 |
| `/login`、`/register` | 登录、注册 | 仅游客 |
| `/me` | 个人中心 | 登录 |
| `/admin/poems` | 诗词管理 | 管理员 |
| `/admin/catalog` | 目录管理 | 管理员 |
| `/admin/domain-labels` | 领域标签治理 | 管理员 |
| `/403`、未知路径 | 无权限、404 | 公开 |

旧样例数据 `src/data/samplePoems.ts` 和对应搜索工具仍属于待清理技术债，不应作为新功能的参考模式。

## 8. 当前实现状态

| 能力 | 状态 | 说明 |
| --- | --- | --- |
| FastAPI 工程与统一响应 | 已实现 | 健康检查、异常处理、Request ID |
| 用户注册登录与权限 | 已实现 | JWT、Refresh Token、管理员依赖 |
| 朝代、作者、分类、标签 | 已实现 | 管理接口和公开读取 |
| 领域标签治理 | 已实现（后端、管理页与诗词编辑弹窗） | `domain_labels`、别名和版本级关联支持 CRUD、合并、审核状态机及公开 approved 读取；Vue 管理页支持标签库筛选维护、关联筛选与审核，诗词编辑弹窗支持当前版本关联创建和审核；尚未接入在线过滤或重排 |
| 领域标签批量导入 | 已实现（CLI） | JSON 数据集按 `PoemSource(source_key, external_id)` 定位作品，解析规范标签和别名后写入当前 `PoemVersion` 的 `pending` 关联；`origin_ref` 保证幂等，记录级失败隔离，dry-run 只做数据库预检；5 首人工样本首次创建 15 条关联，复查修订版 v2 干跑为 14 条 `unchanged` |
| 领域标签人工审核 | 已实现 | 首批 15 条样本完成审核与人工复查，最终 `approved=14`、`archived=1`；审核时修正 7 条行号并修正 1 条证据文本；当前 5/1008 首作品拥有在线可见标签 |
| 领域标签离线审计 | 已实现 | 只读统计当前已发布作品的标签覆盖率、审核积压、来源构成、数量分布和治理风险；人工复查后 `approved=14`、`archived=1`、在线覆盖率 `0.004960`、7 个 active 标签尚无在线可见关联，尚不能进入在线过滤 |
| 领域标签金标准评估 | 已实现（CLI，默认只读） | 校验内容哈希、标签解析和证据行号后，按 `(external_id, label_id)` 计算 micro P/R/F1、有金标准维度的 macro P/R/F1、critical 漏标率、证据错误率和维度覆盖缺口；首批 5 首、14 条标签结果为 `1.0 / 1.0 / 1.0`、TP/FP/FN `14/0/0`，但样本同源且 allusion 为 `0/4`，只证明链路一致，不证明泛化精度 |
| 领域标签独立盲标采样 | 已实现（CLI，候选已冻结） | 排除 v1 的 5 首后，从 1008 首已发布作品按四层各 6 首采样，使用固定种子、作者上限和正文哈希校验；冻结清单保持 24 首全空白标签位，不写数据库、不生成标签，也不改变在线检索策略 |
| 领域标签独立人工盲标工作区 | 已实现（CLI，24 首已标注） | 草稿绑定冻结采样清单，校验作品覆盖、受控标签、证据行号和 `ready_for_review`。初标提交 41 条标签和 6 首空标签结论。 |
| 领域标签 v2 独立复核与冻结 | 已完成 | 47 条决定均已提交，最终金标准含 24 首、45 条标签、18 条 critical。采样、标注与复核之间通过版本和哈希绑定。 |
| 领域标签离线预测 | 已实现（CLI） | 字面匹配规则与结构化模型输出使用同一词表。v2 首轮 23/24 首通过结构校验，同组 micro F1 为规则 0.367、模型 0.585。报告包含版本指纹、逐首差异、证据校验、耗时与用量。 [功能说明](features/20261211-domain-label-offline-prediction.md) |
| 领域标签 AI 候选小批导入 | 隔离库验收和人工复核完成 | 候选绑定诗词版本 ID 和正文哈希。导入验证版本和证据，新关联进入待审。8 首试点在 SQLite 验证了幂等、版本漂移拦截和待审不可见。16 条候选人工复核后 11 条原样接受、5 条拒绝，决定保存在复核记录中。 [试点说明](features/20261211-domain-label-review-pilot.md) |
| 诗词 CRUD 与发布状态 | 已实现 | 草稿、发布、撤回、软删除、恢复 |
| 诗词公开浏览与基础搜索 | 已实现 | 基于 MySQL 的目录查询 |
| MySQL 迁移与种子 | 已实现 | Alembic head 为 `20260927_0008`；真实 MySQL 已完成 `0006 -> 0007` 往返和 `0007 -> 0008` 升级，`alembic check` 无待生成操作 |
| Redis 健康检查与 Embedding 精确缓存 | 已实现（缓存和任务队列默认关闭） | Redis 健康检查保持原有行为；可选缓存按文本、模型、维度和用途隔离，失败 fail-open；任务队列可选复用 Redis 作为 Celery broker；限流和短期状态尚未使用 |
| 语料来源与版本快照 | 已实现 | 来源、不可变版本和编辑版本链已接入 |
| 结构化语料导入 | 已实现 | CLI 支持 JSON 预检、幂等创建/更新、逐条失败隔离、版本留痕和可选 chunk 重建；固定来源已扩展到 1000 首，真实结果为 902 created、98 unchanged、0 failed；尚无 HTTP 导入任务 |
| 注释与 chunk 数据模型 | 已实现 | 支持 poem/line/note 粒度和向量索引状态 |
| 结构切块器 `structural-v1` | 已实现 | 支持版本级幂等重建；真实库现有 12415 个 chunks，扩库新增 10346 个并全部完成向量索引 |
| 索引运行元数据 | 已实现 | 记录 `pending/running/succeeded/failed/cancelled` 状态和 `chunk/embed/upsert` 阶段；配置快照入库前脱敏；同一版本禁止重复活跃运行 |
| Active index 原子发布 | 已实现 | `poems.active_index_run_id` 和 `poem_chunks.index_run_id` 在 0007 中落地；chunk 标记与 pointer 切换在同一事务完成，旧运行晚完成不会覆盖新版本；真实库 1008 个 pointer 和 12410 个 chunk 标签已完成回填 |
| 旧向量清理与 Qdrant 对账 | 已实现（CLI 默认 dry-run） | `reconcile_index_vectors.py` 分页盘点 Qdrant，将点分类为 live、终态孤儿候选、活跃保护、未知和缺失；apply 前锁定发布目标并二次查询 MySQL 引用，只删除仍未被引用的终态运行点；真实库 12415/12415 点 dry-run 一致，真实删除路径已在临时 collection 验证，正式 collection 仍只允许 dry-run |
| MySQL 可解释检索基线 | 已实现 | `lexical-baseline-v1` 从当前版本的 poem/line/note chunks 返回出处、行号、得分和 `match_types`；只读取已发布且未删除作品 |
| 索引任务 API 与 Worker | 已实现（任务队列与补偿扫描默认关闭） | 管理员可创建、列表、查询、重试和取消运行；支持 `Idempotency-Key`、Celery 入队、租约/心跳、过期重领、数据库统一重试上限和协作式取消；Celery Beat 补偿扫描会重投超时 `pending` 和过期租约运行，重复消息由原子 `claim` 去重；尚无事务 outbox、生产监控和队列容量验证 |
| 公开数据集导入与任务化导入 | 部分实现 | 固定公开数据集的转换、预检、幂等导入和索引已实现；上传接口、导入任务和 Worker 尚未实现。网站爬虫已从当前路线移除 |
| Qwen Embedding Provider | 已实现（Provider 层） | 支持批量、维度、超时、有限重试和响应校验；已接入索引 Service，真实 DashScope 烟测已通过；可通过默认关闭的精确缓存包装在线 Provider |
| Qdrant 向量索引 | 已实现（最小闭环） | chunks -> Qwen Embedding -> Collection -> upsert -> chunk 映射；真实 Qdrant 1.19.1 已完成临时 Collection 烟测 |
| Dense 检索 | 已实现（在线分支） | `dense-baseline-v1` 使用 Qdrant 召回，并回查 MySQL 校验当前版本、发布状态和注释可见性；在线问答使用 `CHAT_DENSE_MIN_SCORE=0.60`，`poem`/`line` 主文本允许 `0.02` 容差、`note` 无容差，低于有效门槛的候选在检索层丢弃 |
| Hybrid RRF 检索 | 已实现（在线策略） | 加权 `hybrid-rrf-v1` 融合 `expanded-lexical-v1` 与 Dense 候选，按查询来源权重和排名去重融合；v1 回归集 Top-5 为 50/50、Recall@5 `1.0`、MRR `0.887698`；v2 独立 holdout 为 45/46、Recall@5 `1.0`、MRR `0.907895`；v3 独立 holdout 为 45/46、Recall@5 `1.0`、MRR `0.929825`。公开 HTTP 检索仍不暴露策略参数 |
| 查询改写与多查询 RRF | 已实现（在线分支与降级策略） | `expanded-lexical-v1` 用可审查词典扩展月亮、思乡、元宵、怀人、白发夸张和已知作者实体，保留原查询并用加权 RRF 融合多路召回；显式标题会保留完整作品槽位，多标题查询优先完整作品块，结构化主题查询保留正文候选，多证据问题会限制单个作品占用的候选槽位；v2 独立 holdout Top-5 为 38/46，v3 为 44/46 |
| 重排 | 离线框架已实现；确定性策略未达切换门槛；在线未启用 | 新增 `EvidenceReranker`、`RerankedRetrievalService`、`expanded-hybrid-rerank-v1` 和 nDCG@k；`deterministic-evidence-v1` 在 v4 泛化集为 38/46、Recall@5 `0.828947`、nDCG@5 `0.776326`、MRR `0.757456`，低于不重排基线的 45/46、`1.0`、`0.915410`、`0.885965`，因此仅保留离线实验能力 |
| 会话与消息持久化 | 已实现 | 会话、消息和引用快照写入 MySQL；按用户隔离会话所有权 |
| DeepSeek Chat Provider | 已实现（Provider 层） | 支持 OpenAI-compatible 流式与非流式 JSON chat completions、超时、错误映射和空回答检测；真实 `deepseek-chat` 流式与 JSON 烟测、真实 MySQL + SSE 基础联调均已通过 |
| LangGraph 问答 | 已实现（条件路由） | `rewrite -> retrieve -> assess -> generate|refuse -> validate`；在线检索使用 `expanded-lexical-v1 + Dense + RRF`，基础设施故障时降级到 `expanded-lexical-v1`；命中作品追加诗词级父级上下文，长文本按作品轮转并受 40 chunks / 4800 字符预算约束；`assess` 用 LLM 结构化判定可答性，无证据或判定不可答时走 `refuse` 且不调用生成模型；判定异常 fail-open |
| 在线 RAG 可观测性 | 已实现 | 图节点在 `finally` 中发出内部 `timing`，`ChatService` 聚合 `rewrite/retrieval/assess/generation/validate`、TTFT、候选数、策略和判定状态；流结束记录请求级日志。`timing` 不进入公开 SSE，`done` 仍为 `{finish_reason, latency_ms}`；`CHAT_QUERY_VARIANT_LIMIT` 默认 `8`、范围 `1-20` |
| 在线检索资源复用与批量 Embedding | 已实现 | Embedding Provider 和 Qdrant 客户端在应用 `lifespan` 中创建并共享，流结束不再重复初始化；`BatchEvidenceRetriever` 协议让一次查询的全部变体合并为一次 Embedding 调用，跨变体向量 ID 回查合并为一次 MySQL 查询。Qdrant 搜索仍按变体串行，因为 `AsyncSession` 不能并发复用。同一 v2 回归集下检索仍为 45/46、MRR `0.907895`，平均延迟 `874.575 ms -> 483.760 ms`、P95 `2770.212 ms -> 1239.925 ms` |
| Embedding 精确缓存 | 已实现（默认关闭） | `CachedEmbeddingProvider` 按原始文本、模型、配置维度和 `documents/query` 用途生成 SHA-256 key，支持批内去重、跨调用命中、Redis 批量读写和失败计数。真实检索加假生成 Provider 的 104 次冷缓存请求为 453 hits、135 misses、135 writes、0 errors、hit rate `0.770408`，逻辑调用 `96`、HTTP 调用 `24`；热缓存复跑为 588 hits、0 misses、0 writes、hit rate `1.0`、HTTP 调用 `0`。Redis 初始化或读写失败时回退原始 Provider |
| 生成性能与有界并发评估 | 已实现（仅离线评估） | 生成评估报告新增 TTFT、五阶段平均/P95、wall time 和吞吐；`evaluate_generation.py --concurrency` 默认 `1`，用信号量限制同时执行的样本并保持结果顺序。v3 真实 `c1 -> c4`：吞吐 `0.269 -> 0.644 cases/s`，质量保持 `25/26`、拒答 `10/10`、引用 P/R `1.0 / 1.0`，但平均延迟 `3711.359 -> 5888.418 ms`、平均 TTFT `2602.745 -> 4291.510 ms`。该参数不接入在线服务 |
| 检索与 Provider 并发诊断 | 已实现（批量路径 + 离线诊断） | Qdrant `search_batch()` 和词法 `search_lexical_batch()` 减少重复往返；Dense 不支持批量时最多并发 `4` 回退。`evaluate_retrieval.py --concurrency` 默认 `1`，v3 `c1/c4` 质量均为 45/46、Recall@5 `1.0`、nDCG@5 `0.947993`、MRR `0.929825`，吞吐 `1.743 -> 6.823 cases/s`。8/4/2/1 个查询变体分别对应 45/44/43/36，因此保留 8；图级和 Provider 诊断表明并发提高吞吐，但真实 Provider 下单请求延迟仍会上升。该能力不改变在线默认并发、公开 API、SSE、数据库和前端 |
| SSE 引用问答 | 已实现 | `meta -> retrieval -> delta* -> citation* -> done/error`；持久化最终消息和引用，无证据时不调用模型 |
| RAG 评估体系 | 已实现（检索层 + 生成层 + 离线 judge/校准） | v1 回归集 50 条中 `expanded-lexical-v1` 为 48/50、Hybrid 为 40/50、在线组合为 50/50；生成回归集 28 条为 `28/28`、拒答 `7/7`。v2 独立 holdout 检索 46 条中在线组合为 45/46、Recall@5 `1.0`、MRR `0.907895`，生成 26 条为 `26/26`、拒答 `10/10`、引用 P/R 均为 `1.0`。v3 独立 holdout 检索 46 条中在线组合为 45/46、Recall@5 `1.0`、nDCG@5 `0.947993`、MRR `0.929825`，生成 26 条为 `25/26`、拒答 `10/10`、引用 P/R `1.0 / 1.0`。v4 检索 holdout 46 条首次用于 Rerank 泛化验证：不重排基线为 45/46、Recall@5 `1.0`、nDCG@5 `0.915410`、MRR `0.885965`；`deterministic-evidence-v1` 未达标，已拒绝在线启用。v5 检索 46 条为 45/46、Recall@5 `1.0`、nDCG@5 `0.917031`、MRR `0.888158`，生成 26 条为 24/26、拒答 `10/10`、引用 P/R `1.0 / 1.0`。v3 的可答样本进一步由独立 LLM judge 复核：16/16 完成、0 错误、忠实度通过率 `0.8125`、相关性 `1.0`、claim 支撑率 `0.950920`；首次人工校准覆盖 3/16，`judge_stricter=3`。五批样本都已参与失败观察或策略筛选，只能作为回归集或观察集 |
| 云服务器部署 | 未实现 | 核心 RAG 闭环后再处理域名和 HTTPS |

## 9. 如何追踪一个功能

阅读或修改功能时按以下路径进行：

1. 从前端 `router/routes.ts` 找到页面入口。
2. 从页面找到 `api/` 中对应模块。
3. 从接口路径找到后端 Router。
4. 查看 Dependency 如何校验身份和构造 Service。
5. 从 Service 读取业务规则和事务边界。
6. 从 Repository 读取查询条件、关联加载和分页。
7. 从 Model 和 Alembic 迁移确认数据约束。
8. 从测试确认已经保护的正常、边界和失败路径。
9. 从契约确认该行为是否属于稳定承诺。

## 10. 本地验证入口

后端：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check apps\api
.\.venv\Scripts\python.exe apps\api\scripts\import_corpus.py --input data\import\example_corpus_v1.json --dry-run
.\.venv\Scripts\python.exe apps\api\scripts\import_domain_labels.py `
  --input data\import\example_domain_labels_v2.json `
  --dry-run
.\.venv\Scripts\python.exe apps\api\scripts\prepare_domain_label_gold_sampling.py
.\.venv\Scripts\python.exe apps\api\scripts\manage_domain_label_annotation.py --init
.\.venv\Scripts\python.exe apps\api\scripts\manage_domain_label_annotation.py --validate
.\.venv\Scripts\python.exe apps\api\scripts\manage_domain_label_review.py --init
.\.venv\Scripts\python.exe apps\api\scripts\manage_domain_label_review.py --validate
.\.venv\Scripts\python.exe apps\api\scripts\freeze_domain_label_gold.py
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py --top-k 5
.\.venv\Scripts\python.exe apps\api\scripts\audit_domain_labels.py `
  --json-output data\eval\reports\domain_label_audit_20260927_human_review.json
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_domain_labels.py `
  --input data\eval\domain_label_gold_v1.json `
  --json-output data\eval\reports\domain_label_gold_v1_20260927.json
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_domain_labels.py `
  --input data\eval\domain_label_gold_v2.json `
  --json-output data\eval\reports\domain_label_gold_v2_20261017.json
```

固定来源 1000 首语料转换、导入与索引：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\convert_chinese_gushiwen.py `
  --input-dir data\raw\aopao-chinese-gushiwen-c2345d0 `
  --limit 1000 `
  --publish
.\.venv\Scripts\python.exe apps\api\scripts\import_corpus.py `
  --input data\import\generated\chinese-gushiwen-1000-v2.json `
  --report data\import\reports\chinese-gushiwen-1000-v2.import.json `
  --rebuild-chunks
.\.venv\Scripts\python.exe apps\api\scripts\index_chunks.py --all-pending
```

本次验证结果：902 首新建、98 首未变化、0 失败，新增 10346 个 chunks；真实库共
1008 首已发布作品、12415 个 chunks，Qdrant 共 12415 points、1024 维且状态为
`green`。`indexed_vectors_count=0` 仍不能单独判定为故障，当前查询正常，但需要在
更大规模前单独验证 HNSW 参数。来源、10 分片筛选、评估与许可边界见
`docs/features/20260923-chinese-gushiwen-1000-corpus.md`。

真实 Qdrant 和 Qwen 已就绪，可执行内部 Dense 评估：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py --strategy dense --top-k 5
```

同一环境也可以执行内部 Hybrid RRF 评估：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py --strategy hybrid --top-k 5
```

生成层评估需要真实 Chat Provider，直接运行在线图：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_generation.py `
  --json-output data\eval\reports\generation_holdout_1000_v1_after_weighting_v2.json
```

默认数据集 `data/eval/generation_holdout_1000_v1.json` 共 28 条，指标包括答案
正确率、引用精确率/召回率、拒答 P/R/F1、总延迟、TTFT、五阶段耗时、wall time
和吞吐。`--concurrency` 默认 `1`，只限制离线评估同时执行的样本数，不接入在线服务。
每个样本使用独立 Session，单样本异常不会中断整份报告。该数据集当前回归结果为 `28/28`、拒答 `7/7`，
有答案准确率 `1.0`、拒答 P/R/F1 `1.0`、引用精确率 `0.971429`、
引用召回率 `1.0`，平均延迟 `5687.155 ms`、P95 `9481.742 ms`。多证据问题平均
`8817.328 ms`、P95 `9940.227 ms`，是当前主要性能瓶颈。旧 12 条种子集仍可通过
`--dataset data\eval\generation_rag_v1.json` 复现。评估结果仍不能替代人工忠实度
复核。

v3 的串行与有界并发对照：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_generation.py `
  --dataset data\eval\generation_holdout_1000_v3.json `
  --concurrency 1 `
  --json-output data\eval\reports\generation_holdout_1000_v3_performance_c1.json

.\.venv\Scripts\python.exe apps\api\scripts\evaluate_generation.py `
  --dataset data\eval\generation_holdout_1000_v3.json `
  --concurrency 4 `
  --json-output data\eval\reports\generation_holdout_1000_v3_performance_c4.json
```

生成报告的离线质量 judge：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\judge_generation.py `
  --json-output data\eval\reports\generation_holdout_1000_v3_judge.json `
  --review-output data\eval\reports\generation_holdout_1000_v3_blind_review.md
```

judge 读取已有报告，不重新执行检索或生成。总体忠实度由事实声明的支撑状态确定性推导，
引用 rank 按实际证据集合校验；拒答、空回答和生成错误直接跳过。每个可答样本增加一次
`deepseek-chat` 调用，单样本失败会记录 `INVALID_JUDGE_RESPONSE` 等错误码并继续。当前
v3 的 16 条可答样本为 `judge_errors=0`、忠实度通过率 `0.8125`、相关性 `1.0`、claim
支撑率 `0.950920`；三条部分支撑样本已完成人工盲评校准。详细契约见
[生成质量 LLM-as-judge](features/20260924-generation-judge.md)。

人工校准与 judge 共用同一份离线报告，不重新调用模型：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\calibrate_generation_judge.py `
  --export-template data\eval\reports\generation_holdout_1000_v3_calibration.csv `
  --review-output data\eval\reports\generation_holdout_1000_v3_calibration_review.md

.\.venv\Scripts\python.exe apps\api\scripts\calibrate_generation_judge.py `
  --review-input data\eval\reports\generation_holdout_1000_v3_calibration.csv `
  --json-output data\eval\reports\generation_holdout_1000_v3_calibration.json `
  --summary-output data\eval\reports\generation_holdout_1000_v3_calibration_summary.md
```

第一条命令只导出人工盲评模板；第二条命令读取人工填写的 `relevance_0_2` 和
`faithfulness_0_2`，自动计算相关性/忠实度精确一致率、严格通过一致率，以及
`judge_stricter`、`judge_looser` 分歧数量。人工字段必须是裸数值 `0/1/2`。首次复核
3/16 条 judge 成功样本，覆盖率 `0.187500`，相关性精确一致率 `1.0`、忠实度精确一致率
`0.0`、严格通过一致率 `0.0`，`judge_stricter=3`、`judge_looser=0`。这组样本全部来自
`judge_failure_case_ids`，只能支持“judge 对隐含文学解释偏保守”的定向结论，不能代表
judge 的总体准确率。

Dense 和 Hybrid 可额外传入余弦相似度下限，低于门槛的候选会被丢弃，用于验证拒答行为：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --strategy hybrid --min-score 0.60 --top-k 5
```

`dense`、`hybrid` 和 `expanded-hybrid` 未显式传 `--min-score` 时，现在会读取线上
`CHAT_DENSE_MIN_SCORE`，避免离线报告与在线口径分裂。命令中保留 `0.60` 是为了显式
复现当前线上阈值；需要做阈值诊断时仍可传入其他值或 `0`。

评估报告可保存到 `data/eval/reports/`。现行默认数据集是
`data/eval/retrieval_open_corpus_v1.json`（`open-corpus-100-v1`，50 条）；
复现历史种子集报告时显式传入 `--dataset`：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --dataset data\eval\retrieval_lexical_v2.json --top-k 5
```

在 1000 首候选池上重跑旧 50 条集时，Hybrid + `0.60` 为 `43/50`、
Recall@5 `0.952381`、MRR `0.888889`，无答案准确率只有 `0.5`；词法基线为
`36/50`，`expanded-lexical-v1` 为 `34/50`。新增语料明显挤压多证据和领域内拒答，
该集合不能继续承担阈值调参；完整历史指标见
`docs/features/20260923-chinese-gushiwen-1000-corpus.md`。

独立 holdout 的复现命令和同集结果见
`docs/features/20260923-independent-1000-holdout.md`。当前在线组合为
`expanded-lexical-v1 + Dense + RRF`，公开 HTTP 检索仍固定为词法基线。该批 50/28
条样本已经参与失败诊断和修复，后续只能作为回归集，不能再作为未观察泛化证据。

第二批独立 holdout 见 `docs/features/20260924-independent-1000-holdout-v2.md`。
检索 46 条（38 有答案 + 8 无答案）、生成 26 条（16 有答案 + 10 拒答），问题与 v1
完全不重叠。复现命令：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --dataset data\eval\retrieval_holdout_1000_v2.json `
  --strategy expanded-hybrid --top-k 5 --min-score 0.60 `
  --json-output data\eval\reports\retrieval_holdout_1000_v2_expanded_hybrid_final.json

.\.venv\Scripts\python.exe apps\api\scripts\evaluate_generation.py `
  --dataset data\eval\generation_holdout_1000_v2.json `
  --json-output data\eval\reports\generation_holdout_1000_v2_after_retrieval_fixes.json
```

同集结果：检索在线组合 45/46、Recall@5 `1.0`、MRR `0.907895`、无答案准确率
`0.875`，唯一失败为领域内缺属性的 `no-answer-v2-xinqiji-office-08`；生成 `26/26`、
拒答 `10/10`、引用 P/R 均为 `1.0`，平均延迟 `4699.931 ms`、P95 `8422.616 ms`。
v2 样本同样已经参与失败诊断，只能作为回归集。

第三批独立 holdout 见
`docs/features/20260924-independent-1000-holdout-v3.md`。检索 46 条、生成 26 条，
问题文本与 v1/v2 完全不重叠。复现命令：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --dataset data\eval\retrieval_holdout_1000_v3.json `
  --strategy expanded-hybrid --top-k 5 --min-score 0.60 `
  --json-output data\eval\reports\retrieval_holdout_1000_v3_expanded_hybrid.json

.\.venv\Scripts\python.exe apps\api\scripts\evaluate_generation.py `
  --dataset data\eval\generation_holdout_1000_v3.json `
  --json-output data\eval\reports\generation_holdout_1000_v3.json
```

同集结果：检索在线组合 45/46、Recall@5 `1.0`、MRR `0.929825`、无答案准确率
`0.875`，唯一失败为领域内缺属性的 `no-answer-v3-dufu-death-year-08`；生成 `25/26`、
有答案准确率 `0.9375`、拒答 `10/10`、引用 P/R `1.0 / 1.0`，唯一失败为
`gen-v3-guazhou-homesick`，缺少距离铺垫事实。v3 已经完成真实观察，后续只能作为
回归集，新的泛化结论必须使用 v4。

第四批 `retrieval-holdout-1000-v4`（46 条，38 有答案 + 8 无答案）首次用于离线
Rerank 泛化验证，`nDCG@5` 与唯一 Gold 匹配口径同时加入评估。复现命令：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --dataset data\eval\retrieval_holdout_1000_v4.json `
  --strategy expanded-hybrid --top-k 5 --min-score 0.60 `
  --json-output data\eval\reports\retrieval_holdout_1000_v4_expanded_hybrid.json

.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --dataset data\eval\retrieval_holdout_1000_v4.json `
  --strategy expanded-hybrid-rerank --top-k 5 --min-score 0.60 `
  --rerank-candidate-limit 30 `
  --json-output data\eval\reports\retrieval_holdout_1000_v4_expanded_hybrid_rerank.json
```

同集结果：不重排基线为 45/46、Recall@5 `1.0`、nDCG@5 `0.915410`、MRR `0.885965`、
平均延迟 `543.553 ms`、P95 `1361.468 ms`；`deterministic-evidence-v1` 为 38/46、
Recall@5 `0.828947`、nDCG@5 `0.776326`、MRR `0.757456`、平均延迟 `550.844 ms`、
P95 `1285.898 ms`。Top-10 和 Top-5 候选消融仍分别只有 41/46 和 45/46，MRR/nDCG
低于基线，因此拒绝在线启用。Rerank 代码只保留为离线实验能力，在线策略仍为
`expanded-hybrid-rrf-v1`；v4 已观察，后续再验证需冻结 v5。详细边界见
`docs/features/20260926-retrieval-2-rerank-v4.md`。

第五批 `retrieval-holdout-1000-v5`（46 条）与
`generation-holdout-1000-v5`（26 条）已完成一次性真实盲测。v5 在运行前冻结，运行后
转为观察集；本轮不根据结果修改阈值、权重、词典或 Prompt。复现命令：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py `
  --dataset data\eval\retrieval_holdout_1000_v5.json `
  --strategy expanded-hybrid --top-k 5 `
  --json-output data\eval\reports\retrieval_holdout_1000_v5_expanded_hybrid_20260927.json

.\.venv\Scripts\python.exe apps\api\scripts\evaluate_generation.py `
  --dataset data\eval\generation_holdout_1000_v5.json `
  --json-output data\eval\reports\generation_holdout_1000_v5_20260927.json
```

检索在线组合为 45/46、Recall@5 `1.0`、nDCG@5 `0.917031`、MRR `0.888158`、无答案
准确率 `0.875`，唯一失败为领域内缺属性的 `no-answer-v5-change-location-08`。生成层
为 24/26、有答案准确率 `0.875`、拒答 `10/10`、引用 P/R `1.0 / 1.0`，平均延迟
`3786.185 ms`、P95 `5727.210 ms`；两条失败均为严格原文事实短语未命中，且都没有
运行错误、误拒或引用缺失。v5 已完成观察，后续样本级修复或策略比较必须另建 v6。
详细边界见
`docs/features/20260927-independent-1000-holdout-v5.md`。

生成评估现在记录 TTFT 和 `rewrite/retrieval/assess/generation/validate` 的阶段
平均/P95，并支持离线有界并发。v3 在 `concurrency=1/4` 下的吞吐为
`0.269/0.644 cases/s`，质量均为 `25/26`、拒答 `10/10`、引用 P/R `1.0 / 1.0`；
但 `c4` 平均延迟从 `3711.359 ms` 升到 `5888.418 ms`，平均 TTFT 从
`2602.745 ms` 升到 `4291.510 ms`。因此当前只把并发作为评估能力，不把它写入在线
服务配置。详细契约、阶段耗时和风险边界见
`docs/features/20260926-generation-performance-concurrency.md`。

检索侧随后完成批量化和隔离诊断。Qdrant `query_batch_points()`、词法
`UNION ALL + ROW_NUMBER()` 和无批量实现的 `4` 路有界回退已经接入内部检索路径；
Retrieval 评估新增 `--concurrency`、wall time 和吞吐。v3 检索在 `c1/c4` 下质量
完全一致，吞吐从 `1.743` 提升到 `6.823 cases/s`。查询变体从 8 降到 4/2/1 时，
通过数依次降到 44/43/36，因此保留 8 个变体。图级和 Provider 诊断表明真实 Chat
Provider 是主导延迟来源，`c4` 主要提高批处理吞吐，不能降低单请求等待时间。详细
边界和报告见
`docs/features/20260926-retrieval-provider-concurrency-diagnosis.md`。

完成在线 RAG 可观测性和变体上限后，同一 v2 回归集再次运行在线组合，检索为 45/46、
平均延迟 `738.465 ms`、P95 `1970.978 ms`；生成为 `26/26`、拒答 `10/10`、引用
P/R `1.0 / 1.0`、平均延迟 `4043.728 ms`、P95 `6566.794 ms`。报告见
`data/eval/reports/retrieval_holdout_1000_v2_after_observability.json` 和
`data/eval/reports/generation_holdout_1000_v2_after_observability.json`。本轮延迟
变化只有单次复跑，不能作为正式 A/B 或因果结论；内部 `timing` 不进入公开 SSE。

Qdrant 适配器真实烟测：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\smoke_qdrant.py
```

该脚本使用随机临时 Collection，验证维度不匹配拒绝、upsert、过滤检索和删除，
最后删除测试 Collection，不写入正式 `poem_chunks_v1`。

Qwen Embedding 真实烟测：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\smoke_qwen_embedding.py --text 明月
```

该脚本只输出模型、配置维度、实际维度和向量范数，不输出向量或 Key。需要可用的
DashScope 网络环境；真实烟测已通过。

DeepSeek 流式烟测：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\smoke_deepseek_chat.py
```

`assess` 依赖非流式 JSON object 输出，可额外执行：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\smoke_deepseek_chat.py --json
```

该脚本使用短提示词验证真实 Chat Provider 的流式和 JSON 链路，只输出模型 ID、
模式、增量片段数、字符数和耗时，不输出完整回答或 Key。2026-09-20 本轮真实烟测中，
流式模式为 `delta_count=41`、`char_count=63`、`elapsed_ms=982.91`；JSON 模式为
`delta_count=0`、`char_count=63`、`elapsed_ms=444.78`。这些结果只证明 Provider
与真实服务已连通，不代表生成质量或端到端问答准确率。

真实 chunk 索引：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\index_chunks.py --all-pending
.\.venv\Scripts\python.exe apps\api\scripts\index_chunks.py --version-id 1
```

该命令默认复用已有 `structural-v1` chunks，不重建切块；每个版本会通过
`IndexingService` 完成 Embedding、Qdrant upsert 和 MySQL 回写，并保留索引运行记录。
只有 Qwen 和 Qdrant 均可用时才应执行。

不依赖 Qdrant 或 Qwen 的内部查询改写评估：

```powershell
.\.venv\Scripts\python.exe apps\api\scripts\evaluate_retrieval.py --strategy expanded --top-k 5
```

`expanded-lexical-v1` 同时是在线问答的降级检索分支；公开
`GET /api/v1/search/evidence` 仍固定为 `lexical-baseline-v1`。

前端：

```powershell
pnpm --dir apps\web typecheck
pnpm --dir apps\web test
pnpm --dir apps\web build
```

真实联调确认：

1. MySQL 监听 `3306`，Alembic 已升级到 head。
2. Redis 监听 `6379`。
3. FastAPI 运行在 `http://127.0.0.1:8000`。
4. Vite 运行在 `http://127.0.0.1:5173`。
5. `/api/v1/health/ready` 返回 `200`。

2026-09-20 已完成基础在线验收：

1. `请结合诗句说明《静夜思》里明月和思乡的关系。` 返回带 `[1]` 的回答，耗时
   `2527.81 ms`，策略 `expanded-lexical-v1`，持久化 `completed` 消息和 `1` 条引用。
2. `李白的出生地在哪里？` 返回固定拒答，耗时 `1074.54 ms`，无引用事件且持久化
   `0` 条引用。
3. PowerShell 会缓冲 SSE 响应，因此上述结果验证了真实事件、模型调用和持久化，
   不等同于浏览器逐块渲染验收。

## 11. 术语表

| 术语 | 在本项目中的含义 |
| --- | --- |
| 作品/诗词 | 一首诗、词或曲的完整作品 |
| 诗句/联句 | 检索与引用使用的较小文本单位 |
| chunk | 进入索引的文本块，不代表唯一一种粒度 |
| poem card | 整首短诗及其结构化元数据 |
| line card | 诗句或联句及其出处信息 |
| note card | 注释、译文或赏析及其关联行范围 |
| 检索 | 从语料中找出相关证据，不生成答案 |
| 生成 | 基于检索证据组织自然语言回答 |
| 引用 | 回答中指向作品、诗句和来源的可验证依据 |
| 评估集 | 固定问题、标准答案、金标准证据和判定规则 |
| ADR | 记录重要架构选择和取舍的决策文档 |
