# Celery 与 AI/RAG 故障处理

## 1. 查看任务失败

管理员登录后查询：

```text
GET /api/v1/admin/celery-tasks?status=failed&page=1&size=20
```

返回内容包括任务 ID、任务名、原始参数、重试次数和最后错误。不要直接删除失败记录，先保留错误现场。

## 2. Celery Worker 不消费

```powershell
docker compose -p zhishu ps rabbitmq celery-worker
docker compose -p zhishu logs --tail 200 celery-worker
docker compose -p zhishu exec rabbitmq rabbitmq-diagnostics ping
```

确认 Worker 日志出现 `ready`，并且连接地址是 `rabbitmq:5672`。修复连接或代码后重启 Worker：

```powershell
docker compose -p zhishu up -d --force-recreate celery-worker celery-beat
```

## 3. 手动重试失败任务

```text
POST /api/v1/admin/celery-tasks/{execution_id}/retry
```

仅 `failed` 状态允许重试。旧记录会变为 `retried`，接口返回新的执行记录；确认新记录为 `succeeded` 后再检查业务状态。

## 4. Chroma 不可用

```powershell
docker compose -p zhishu ps chroma
docker compose -p zhishu exec backend curl -f http://chroma:8000/api/v2/heartbeat
docker compose -p zhishu logs --tail 200 chroma
```

恢复 Chroma 后，查询失败的 `zhishu.knowledge.index_article` 任务并手动重试。文章应满足：

- `index_status=indexed`
- `indexed_version=current_version`
- `index_error` 为空
- `embedding_model=BAAI/bge-m3`

不要直接把草稿或未审核候选写入 Chroma。正确入口是管理员批准知识候选接口。

## 5. DeepSeek 或 Embedding 调用失败

检查容器内配置是否生效，但不要在日志中输出密钥：

```powershell
docker compose -p zhishu exec backend python -c "from app.config import settings; print(settings.AI_MODE, settings.DEEPSEEK_MODEL, settings.EMBEDDING_MODEL)"
```

确认 API 域名可访问、模型名称正确、账户额度充足。AI 任务失败后会记录到 `ai_task`；诊断失败会降级到人工流程，知识索引失败必须在恢复后重试。

## 6. Outbox 堵塞

```text
GET /api/v1/admin/outbox-events?status=failed&page=1&size=20
```

检查 `attempts`、`last_error` 和 `locked_until`。修复依赖后使用对应事件的重试接口；不要通过修改数据库状态绕过 Outbox，否则会丢失任务参数和审计记录。

