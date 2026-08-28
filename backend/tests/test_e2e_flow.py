"""Live acceptance: ticket -> AI -> payment -> candidate review -> RAG."""

import asyncio
from datetime import datetime

import httpx


BASE = "http://localhost:8000/api/v1"
PASSWORD = "Test123456"
CATEGORIES = {
    "系统故障-数据库异常",
    "系统故障-中间件异常",
    "网络故障-连通性问题",
    "硬件故障-服务器资源",
    "操作问题-配置错误",
    "应用故障-代码逻辑",
}


def require_ok(response: httpx.Response, step: str) -> dict:
    if response.status_code >= 400:
        raise AssertionError(f"{step}: HTTP {response.status_code}: {response.text[:800]}")
    payload = response.json()
    if payload.get("code") != 200:
        raise AssertionError(f"{step}: {payload}")
    return payload.get("data")


async def login(client: httpx.AsyncClient, username: str) -> tuple[dict, dict]:
    data = require_ok(
        await client.post("/auth/login", json={"username": username, "password": PASSWORD}),
        f"登录 {username}",
    )
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


async def run() -> dict:
    marker = f"ZHISHU-E2E-{datetime.now():%Y%m%d%H%M%S}"
    async with httpx.AsyncClient(base_url=BASE, timeout=90) as client:
        print("1. 登录客户、工程师和管理员")
        customer_headers, _ = await login(client, "customer1")
        engineer_headers, engineer = await login(client, "engineer1")
        admin_headers, _ = await login(client, "admin1")

        print("2. 客户创建工单，等待 LangGraph + DeepSeek 诊断和多方派单")
        ticket = require_ok(
            await client.post(
                "/tickets",
                headers=customer_headers,
                json={
                    "title": f"{marker} Redis TLS 证书轮换后连接失败",
                    "description": (
                        f"验收标记 {marker}。生产 Redis 开启 TLS 后客户端持续报 "
                        "CERTIFICATE_VERIFY_FAILED，根因是客户端仍加载旧 CA 证书。"
                    ),
                },
            ),
            "创建工单",
        )
        ticket_id = ticket["id"]
        for _ in range(45):
            await asyncio.sleep(2)
            ticket = require_ok(
                await client.get(f"/tickets/{ticket_id}", headers=customer_headers),
                "等待 AI 诊断",
            )
            if ticket.get("ai_analysis") and ticket["status"] in {"quoting", "manual_dispatch"}:
                break
        else:
            raise AssertionError("AI 诊断或派单在 90 秒内未完成")
        if ticket.get("ai_analysis", {}).get("degraded"):
            raise AssertionError(f"AI 诊断发生降级: {ticket['ai_analysis']}")
        if ticket.get("category") not in CATEGORIES:
            raise AssertionError(f"AI 分类越界: {ticket.get('category')}")
        if ticket["status"] != "quoting":
            raise AssertionError(f"预期自动派单进入 quoting，实际为 {ticket['status']}")
        print(f"   工单 {ticket_id}，分类={ticket['category']}，优先级={ticket['priority']}")

        print("3. 工程师按派单报价，客户选择报价并生成订单")
        dispatches = require_ok(
            await client.get("/engineer/dispatches", headers=engineer_headers),
            "查询工程师派单",
        )
        dispatch = next(
            (item for item in dispatches if item["ticket_id"] == ticket_id and item["status"] == "pending"),
            None,
        )
        if not dispatch:
            raise AssertionError("engineer1 未收到该工单的待报价派单")
        quotation = require_ok(
            await client.post(
                "/engineer/quotations",
                headers=engineer_headers,
                json={
                    "ticket_id": ticket_id,
                    "dispatch_id": dispatch["dispatch_id"],
                    "service_fee": 30000,
                    "repair_fee": 50000,
                    "parts_fee": 20000,
                    "remark": f"{marker} 更新 CA 信任链并滚动重启客户端",
                },
            ),
            "工程师报价",
        )
        selection = require_ok(
            await client.post(
                f"/client/quotations/{quotation['id']}/select",
                headers=customer_headers,
            ),
            "客户选择报价",
        )
        order_id = selection["order"]["id"]

        print("4. Mock 支付，等待 Celery 绑定工程师并推进到处理中")
        require_ok(
            await client.post(
                f"/payment/create/{order_id}",
                headers=customer_headers,
                json={"channel": "wechat"},
            ),
            "创建支付",
        )
        for _ in range(30):
            await asyncio.sleep(2)
            ticket = require_ok(
                await client.get(f"/tickets/{ticket_id}", headers=customer_headers),
                "等待支付成功事件",
            )
            if ticket["status"] == "processing" and ticket.get("assignee_id") == engineer["id"]:
                break
        else:
            raise AssertionError(f"支付后工单未进入 processing: {ticket}")

        print("5. 工程师记录处理过程并提交正式报告，客户验收完成")
        require_ok(
            await client.put(
                f"/engineer/tickets/{ticket_id}/process",
                headers=engineer_headers,
                json={
                    "content": (
                        f"{marker} 已替换客户端 CA bundle，校验证书链和 SNI，"
                        "滚动重启后 TLS 连接恢复。"
                    )
                },
            ),
            "提交处理日志",
        )
        require_ok(
            await client.put(
                f"/engineer/tickets/{ticket_id}/report",
                headers=engineer_headers,
                json={
                    "content": (
                        f"{marker} 根因：Redis TLS 证书轮换后客户端仍使用旧 CA。"
                        "解决：更新 CA bundle，校验证书链与 SNI，滚动重启并验证连接。"
                    ),
                    "action": "submit",
                },
            ),
            "提交处理报告",
        )
        ticket = require_ok(
            await client.post(
                f"/tickets/{ticket_id}/confirm",
                headers=customer_headers,
                json={"score": 5, "comment": f"{marker} 验收通过"},
            ),
            "客户确认完成",
        )
        if ticket["status"] != "completed":
            raise AssertionError(f"工单终态错误: {ticket['status']}")
        order = require_ok(
            await client.get(f"/client/orders/{order_id}", headers=customer_headers),
            "查询完结订单",
        )
        if order["status"] != "completed":
            raise AssertionError(f"工单完成后订单状态错误: {order['status']}")

        print("6. 等待 AI 总结生成待审核知识候选")
        candidate = None
        for _ in range(60):
            await asyncio.sleep(2)
            page = require_ok(
                await client.get(
                    "/admin/knowledge-candidates",
                    headers=admin_headers,
                    params={"page": 1, "size": 100},
                ),
                "查询知识候选",
            )
            candidate = next(
                (item for item in page["rows"] if item["source_ticket_id"] == ticket_id),
                None,
            )
            if candidate:
                break
        if not candidate:
            raise AssertionError("AI 总结在 120 秒内未生成知识候选")

        print("7. 管理员编辑并批准候选，等待 Celery 写入 Chroma")
        article = require_ok(
            await client.post(
                f"/admin/knowledge-candidates/{candidate['id']}/approve",
                headers=admin_headers,
                json={
                    "proposal_type": "create",
                    "title": f"{marker} Redis TLS 证书轮换故障处理",
                    "content": (
                        f"验收标记 {marker}。现象：Redis TLS 握手报 CERTIFICATE_VERIFY_FAILED。"
                        "根因：证书轮换后客户端仍加载旧 CA。处理：更新 CA bundle，"
                        "校验证书链与 SNI，滚动重启客户端并验证连接。"
                    ),
                    "tags": ["Redis", "TLS", "证书轮换", marker],
                    "review_note": "端到端验收批准",
                },
            ),
            "批准知识候选",
        )
        article_id = article["id"]
        for _ in range(30):
            await asyncio.sleep(2)
            article = require_ok(await client.get(f"/knowledge/{article_id}"), "等待向量索引")
            if article["index_status"] == "indexed":
                break
            if article["index_status"] == "failed":
                raise AssertionError(f"向量索引失败: {article.get('index_error')}")
        else:
            raise AssertionError(f"向量索引超时: {article['index_status']}")

        print("8. 通过 LangGraph RAG 查询，验证答案引用刚批准的文章")
        answer = require_ok(
            await client.post(
                "/ai/rag/query",
                headers=customer_headers,
                json={
                    "query": f"{marker} 出现 CERTIFICATE_VERIFY_FAILED 应该如何处理？",
                    "ticket_id": ticket_id,
                },
            ),
            "RAG 查询",
        )
        reference_ids = {item.get("id") for item in answer.get("references", [])}
        if article_id not in reference_ids:
            raise AssertionError(f"RAG 未引用验收文章: {answer.get('references')}")

        require_ok(
            await client.delete(
                f"/admin/knowledge/{article_id}",
                headers=admin_headers,
            ),
            "清理 E2E 知识文章",
        )

        result = {
            "marker": marker,
            "ticket_id": ticket_id,
            "ticket_status": ticket["status"],
            "order_status": order["status"],
            "candidate_id": candidate["id"],
            "candidate_status": "approved",
            "article_id": article_id,
            "article_index_status": article["index_status"],
            "article_cleanup": "deleted",
            "rag_workflow": answer.get("workflow"),
            "rag_references": answer.get("references", []),
        }
        print("\n验收通过")
        for key, value in result.items():
            print(f"{key}: {value}")
        return result


if __name__ == "__main__":
    asyncio.run(run())
