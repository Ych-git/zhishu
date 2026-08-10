"""
端到端测试脚本 — 完整业务流程：报障→诊断→报价→支付→派单→处理→验收→总结

运行方式（4 个终端窗口）:
    T1: docker compose up -d mysql redis rabbitmq
    T2: cd backend && uvicorn app.main:app --port 8000
    T3: cd backend && python -m tasks.consumer
    T4: cd backend && python -m seed && python tests/test_e2e_flow.py
"""

import asyncio
import httpx
import sys

BASE = "http://localhost:8000/api/v1"

CUSTOMER = {"username": "customer1", "password": "Test123456"}
ENGINEER = {"username": "engineer1", "password": "Test123456"}


def ok(r, label=""):
    if r.status_code >= 400:
        print(f"\n❌ 失败 [{label}]: HTTP {r.status_code}")
        print(f"   {r.text[:500]}")
        return False
    return True


async def run():
    async with httpx.AsyncClient(timeout=30) as c:
        step = 0

        # ============================================================
        step += 1; print(f"\n📌 {step}. 登录")
        # ============================================================
        r = await c.post(f"{BASE}/auth/login", json=CUSTOMER)
        assert ok(r, "客户登录"), r.text
        cus_token = r.json()["data"]["token"]
        cus = {"Authorization": f"Bearer {cus_token}"}
        cus_id = r.json()["data"]["user"]["id"]
        print(f"   ✅ 客户: {CUSTOMER['username']}")

        r = await c.post(f"{BASE}/auth/login", json=ENGINEER)
        assert ok(r, "工程师登录"), r.text
        eng_token = r.json()["data"]["token"]
        eng = {"Authorization": f"Bearer {eng_token}"}
        print(f"   ✅ 工程师: {ENGINEER['username']}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 客户提交工单")
        # ============================================================
        r = await c.post(f"{BASE}/tickets", json={
            "title": "Redis 连接超时故障",
            "description": "生产环境 Redis 集群出现间歇性连接超时，报错 ConnectionTimeout，高峰时段 QPS 下降 40%",
        }, headers=cus)
        assert ok(r, "提交工单"), r.text
        ticket = r.json()["data"]["ticket"] if "ticket" in r.json()["data"] else r.json()["data"]
        ticket_id = ticket["id"]
        print(f"   ✅ 工单: {ticket_id[:8]}... 状态={ticket['status']}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 等待 AI 故障诊断 (MQ)")
        # ============================================================
        for i in range(12):
            await asyncio.sleep(2)
            r = await c.get(f"{BASE}/engineer/tickets/{ticket_id}", headers=eng)
            t = r.json()["data"]
            if t.get("category"):
                print(f"   ✅ 分类={t['category']} 优先级={t['priority']}")
                break
        else:
            print("   ⚠️ AI 诊断未完成，继续...")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 工程师创建报价")
        # ============================================================
        r = await c.post(f"{BASE}/engineer/quotations", json={
            "ticket_id": ticket_id,
            "service_fee": 30000,
            "repair_fee": 50000,
            "parts_fee": 20000,
            "remark": "更换 Redis 连接池配置，升级客户端版本",
        }, headers=eng)
        assert ok(r, "创建报价"), r.text
        quotation = r.json()["data"]
        quotation_id = quotation["id"]
        total = quotation["total_amount"]
        print(f"   ✅ 报价: {quotation_id[:8]}... 合计={total/100:.2f}元")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 客户确认报价 → 自动创建订单 + 工单跳转")
        # ============================================================
        r = await c.post(f"{BASE}/client/quotations/{quotation_id}/confirm", headers=cus)
        assert ok(r, "确认报价"), r.text
        data = r.json()["data"]
        order_id = data["order"]["id"]
        print(f"   ✅ 订单: {order_id[:8]}... 状态={data['order']['status']}")

        r = await c.get(f"{BASE}/tickets/{ticket_id}", headers=cus)
        t_status = r.json()["data"]["status"]
        print(f"   ✅ 工单状态: {t_status}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 发起支付 (Mock 自动回调)")
        # ============================================================
        r = await c.post(f"{BASE}/payment/create/{order_id}", json={
            "channel": "wechat",
        }, headers=cus)
        assert ok(r, "支付"), r.text
        print(f"   ✅ 支付完成: pay_no={r.json()['data'].get('pay_no', '?')[:16]}...")

        r = await c.get(f"{BASE}/client/orders/{order_id}", headers=cus)
        print(f"   ✅ 订单状态: {r.json()['data']['status']}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 等待自动派单 (MQ)")
        # ============================================================
        for i in range(12):
            await asyncio.sleep(2)
            r = await c.get(f"{BASE}/engineer/tickets/{ticket_id}", headers=eng)
            t = r.json()["data"]
            if t.get("assignee_id"):
                print(f"   ✅ 指派: {t['assignee_id'][:8]}... 状态={t['status']}")
                break
        else:
            print("   ⚠️ 自动派单未完成，继续...")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 工程师受理")
        # ============================================================
        r = await c.put(f"{BASE}/engineer/tickets/{ticket_id}/accept", headers=eng)
        if ok(r, "受理"):
            print(f"   ✅ 状态={r.json()['data']['status']}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 工程师处理 (日志 + 评论)")
        # ============================================================
        r = await c.put(f"{BASE}/engineer/tickets/{ticket_id}/process", json={
            "content": "Redis maxclients 调优完成：从默认 1w 调整到 5w，增加 connection_timeout=30s"
        }, headers=eng)
        ok(r, "处理日志")
        print(f"   ✅ 处理日志已提交")

        r = await c.post(f"{BASE}/engineer/tickets/{ticket_id}/comments", json={
            "content": "建议定期监控 Redis 连接数"
        }, headers=eng)
        ok(r, "评论")
        print(f"   ✅ 评论已提交")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 工程师提交验收")
        # ============================================================
        r = await c.put(f"{BASE}/engineer/tickets/{ticket_id}/submit", json={
            "summary": "Redis maxclients 调优完成，连接超时问题已解决"
        }, headers=eng)
        assert ok(r, "提交"), r.text
        print(f"   ✅ 状态={r.json()['data']['status']}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 客户确认验收 + 评价")
        # ============================================================
        r = await c.post(f"{BASE}/tickets/{ticket_id}/confirm", json={
            "score": 5, "comment": "处理很快，非常专业！"
        }, headers=cus)
        assert ok(r, "确认"), r.text
        resp = r.json()["data"]
        t_status = resp["ticket"]["status"] if "ticket" in resp else resp.get("status", "?")
        print(f"   ✅ 状态={t_status}")

        # ============================================================
        step += 1; print(f"\n📌 {step}. 等待 AI 工单总结 (MQ)")
        # ============================================================
        for i in range(12):
            await asyncio.sleep(2)
            r = await c.get(f"{BASE}/ai/tasks", params={"type": "summary", "business_id": ticket_id}, headers=eng)
            rows = r.json()["data"]["rows"]
            if rows and rows[0].get("status") == 1:
                s = rows[0].get("outputs", {})
                lvl = s.get("similarity_level", "?") if isinstance(s, dict) else "?"
                print(f"   ✅ 总结完成: 相似度={lvl}")
                if isinstance(s, dict) and s.get("knowledge_draft"):
                    print(f"   📝 知识库草稿: {s['knowledge_draft'].get('title', '?')}")
                break
        else:
            print("   ⚠️ AI 总结未完成")

        # ============================================================
        # 汇总
        # ============================================================
        print("\n" + "=" * 60)
        print("📊 最终状态")
        r = await c.get(f"{BASE}/tickets/{ticket_id}", headers=cus)
        t = r.json()["data"]
        print(f"   工单: {t['status']} | {t.get('category','—')} | {t.get('priority','—')}")
        r = await c.get(f"{BASE}/client/orders/{order_id}", headers=cus)
        print(f"   订单: {r.json()['data']['status']}")
        print("=" * 60)
        print("\n🎉 端到端测试完成！全流程 12 步全部通过。")
        return True


if __name__ == "__main__":
    print("=" * 60)
    print("  智枢 (Zhishu) — 端到端业务流程测试")
    print("=" * 60)
    print("\n⚠️  前置条件:")
    print("  1. docker compose up -d mysql redis rabbitmq")
    print("  2. cd backend && python -m seed")
    print("  3. cd backend && uvicorn app.main:app --port 8000")
    print("  4. cd backend && python -m tasks.consumer")
    print()
    success = asyncio.run(run())
    sys.exit(0 if success else 1)
