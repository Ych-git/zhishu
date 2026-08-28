# 智枢售后工单平台

智枢是一个面向客户、工程师和管理员的 AI 辅助售后工单平台。它覆盖工单提交、派单/竞价、报价确认、支付、处理报告、AI 诊断与总结，以及管理员审核知识文章后进入 RAG 知识库的完整闭环。

## 能力概览

- 客户端：提交带附件的工单、查看处理阶段、选择报价、支付订单、评价服务。
- 工程师端：接收派单、提交报价、运行 AI 初诊、记录处理日志、提交处理报告。
- 管理端：工单与订单运营、人工派单、知识草稿审核、候选文章审核、审计和异步任务运维。
- AI/RAG：LangGraph 编排诊断/总结/知识问答，DeepSeek 生成，硅基流动 `BAAI/bge-m3` 向量化，LlamaIndex + Chroma 检索。

## 技术栈

后端使用 FastAPI、SQLAlchemy 2、MySQL、Redis、Elasticsearch、Celery 和 RabbitMQ。RabbitMQ 只作为 Celery broker，Outbox 保证数据库事件可靠投递。前端为三个独立的 Vue 3 + TypeScript + Vite 应用，`vue-tsc` 已升级到 `2.2.12`，兼容 Node 22。

## 快速启动

```powershell
Copy-Item .env.example .env
# 编辑根目录 .env，至少填写 JWT_SECRET、DEEPSEEK_API_KEY、SILICONFLOW_API_KEY
docker compose -p zhishu up -d --build
docker compose -p zhishu exec backend alembic upgrade head
docker compose -p zhishu exec backend python seed.py
```

浏览器入口由 Nginx 提供：`http://localhost`。本地开发也可以分别启动三个前端：

```powershell
npm run dev --prefix frontend/client -- --port 5173
npm run dev --prefix frontend/engineer -- --port 5174
npm run dev --prefix frontend/admin -- --port 5175
```

测试账号（执行 seed 后）：`customer1`、`engineer1`、`engineer2`、`admin1`，统一密码为 `Test123456`。生产环境请立即修改。

完整部署、升级和验收步骤见 [docs/部署与升级.md](docs/部署与升级.md)。

## 业务主链路

```text
客户提交工单 -> AI 初诊 -> 管理员派单/工程师报价 -> 客户确认并支付
-> 工程师处理并提交报告 -> AI 总结 -> 管理员审核知识候选
-> 发布后异步向量化 -> Chroma RAG 检索
```

AI、索引和超时扫描都由 Celery Worker 执行；任务执行记录和 Outbox 事件可在管理端运维中心追踪。

## 验证

```powershell
npm run build --prefix frontend/client
npm run build --prefix frontend/engineer
npm run build --prefix frontend/admin
docker compose -p zhishu exec backend python -m pytest tests -q
```

当前后端测试套件为 108 个用例，真实 AI/RAG 冒烟覆盖 BGE-M3、DeepSeek、LangGraph、Chroma 幂等入库/检索/删除和 Celery/Outbox 链路。
