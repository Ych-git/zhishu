"""AI 服务层：本地 Mock 或 LangGraph 工作流，包含业务降级策略。"""

import asyncio
import logging
from typing import ClassVar

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.mock_backend import MockAIBackend
from app.ai.models import AITask
from app.config import settings
from app.shared.audit import write_audit

logger = logging.getLogger("zhishu.ai")
client = MockAIBackend()


class AIService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _run_diagnosis_backend(self, title: str, description: str, attachments: list | None) -> dict:
        # Keep the deterministic mock client for local tests; production uses LangGraph.
        if settings.AI_MODE == "mock":
            return await client.run_diagnosis(title=title, description=description, attachments=attachments)
        from app.ai.graphs import run_diagnosis
        return await asyncio.to_thread(run_diagnosis, "", title, description, attachments)

    async def _run_rag_backend(self, query: str) -> dict:
        if settings.AI_MODE == "mock":
            return await client.run_rag(query=query)
        from app.ai.graphs import run_rag_query
        return await asyncio.to_thread(run_rag_query, query)

    async def _run_summary_backend(self, ticket_id: str, description: str, report: str) -> dict:
        if settings.AI_MODE == "mock":
            return await client.run_summary(description=description, report=report)
        from app.ai.graphs import run_knowledge_summary
        graph_result = await asyncio.to_thread(run_knowledge_summary, ticket_id, description, report)
        proposal = graph_result.get("proposal") or {}
        confidence = max(0.0, min(1.0, float(proposal.get("confidence") or 0.0)))
        level = "high" if confidence >= 0.8 else "medium" if confidence >= 0.5 else "low"
        return {
            "workflow": "langgraph",
            "similarity_score": confidence * 100,
            "similarity_level": level,
            "related_article": proposal.get("target_article_id"),
            "summary": graph_result.get("summary") or {},
            "knowledge_draft": proposal or None,
            "references": graph_result.get("references", []),
            "suggestion": proposal.get("reason", ""),
        }

    async def _safe_call(self, workflow_name: str, task_type: str, business_id: str, inputs: dict, coro, **kwargs):
        """降级策略：AI 调用失败时不阻塞主流程，记录日志；同时写入 ai_task 表"""
        task = AITask(
            type=task_type,
            business_id=business_id,
            inputs=inputs,
            status=0,  # 处理中
        )
        self.db.add(task)
        await self.db.flush()

        try:
            result = await coro(**kwargs)
            task.status = 1  # 成功
            task.outputs = result
            await self.db.flush()
            return result
        except Exception as e:
            logger.warning(f"AI {workflow_name} 调用失败，降级跳过: {e}")
            task.status = 2  # 失败
            task.error_msg = str(e)[:500]  # 完整错误写入 DB 供排查
            try:
                await self.db.flush()
            except Exception as flush_err:
                logger.error(f"AI 任务状态写入 DB 失败: {flush_err}")
            # 生产环境不暴露内部错误细节
            reason = str(e) if settings.is_development else "AI 服务暂时不可用，请稍后重试"
            return {"degraded": True, "reason": reason}

    async def diagnosis(self, ticket_id: str, title: str, description: str, attachments: list | None = None) -> dict:
        result = await self._safe_call("diagnosis", "diagnosis", ticket_id,
                                        {"title": title, "description": description},
                                        self._run_diagnosis_backend, title=title, description=description,
                                        attachments=attachments)
        result["ticket_id"] = ticket_id

        degraded = result.get("degraded")
        if degraded:
            # AI 降级时用默认值，不阻塞业务流程
            result.setdefault("category", "系统故障-中间件异常")
            result.setdefault("priority", "P3")
            logger.warning(f"AI 诊断降级，使用默认值: ticket={ticket_id}")

        if not degraded:
            await write_audit(self.db, "system", "AI诊断", "ticket", ticket_id, detail=result)

        # 回填工单：分类 / 优先级 / AI 分析结果（先做数据更新，再做状态跳转）
        # 降级时也执行，确保工单不卡在 pending
        from app.common.enums import TicketPriority, TicketStatus as TS
        from app.ticket.models import ServiceTicket
        from sqlalchemy import select
        valid_priorities = {p.value for p in TicketPriority}
        stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
        r = await self.db.execute(stmt)
        ticket = r.scalar_one_or_none()
        if ticket:
            if result.get("category"):
                ticket.category = result["category"]
            if result.get("priority") and result["priority"] in valid_priorities:
                ticket.priority = result["priority"]
            ticket.ai_analysis = result
            backfill_persisted = False

            # ① 数据回填持久化（独立 try，失败不阻塞后续状态跳转）
            try:
                await self.db.flush()
                backfill_persisted = True
            except Exception as flush_err:
                logger.warning(f"AI 诊断数据回填 flush 失败（非致命）: ticket={ticket_id}, error={flush_err}")

            # ② 状态跳转：待受理 → 待报价（降级时也执行）
            if degraded and backfill_persisted:
                await self.db.commit()

            if ticket.status == TS.PENDING.value:
                transition_ok = False
                try:
                    from app.ticket.service import TicketService, SystemOperator
                    tsvc = TicketService(self.db)
                    await tsvc.transition_status(
                        ticket, TS.QUOTING,
                        SystemOperator("ai_diagnosis"),
                        "ai_diagnosis",
                        f"AI 诊断{'降级' if degraded else '完成'}: {result.get('category', '未知')} / {result.get('priority', 'P3')}",
                    )
                    transition_ok = True
                except Exception as e:
                    logger.warning(f"AI 诊断后状态跳转失败（非致命）: ticket={ticket_id}, error={e}")

                # ③ 竞价派单：派发给 top N 工程师；空返回或异常 → 转人工派单
                if transition_ok:
                    try:
                        dispatches = await self.dispatch_to_engineers(
                            ticket_id,
                            result.get("category", ""),
                            result.get("priority", "P3"),
                        )
                        if not dispatches:
                            logger.warning(f"多方报价派单: 无可用工程师，转人工派单 ticket={ticket_id}")
                            await tsvc.transition_status(
                                ticket, TS.MANUAL_DISPATCH,
                                SystemOperator("ai_dispatch_fallback"),
                                "dispatch_fallback",
                                "无可用工程师，转人工派单",
                            )
                    except Exception as dispatch_err:
                        logger.warning(f"多方报价派单异常，转人工派单: ticket={ticket_id}, error={dispatch_err}")
                        try:
                            await tsvc.transition_status(
                                ticket, TS.MANUAL_DISPATCH,
                                SystemOperator("ai_dispatch_fallback"),
                                "dispatch_fallback",
                                f"派单异常: {str(dispatch_err)[:200]}",
                            )
                        except Exception as fallback_err:
                            logger.error(f"转人工派单也失败: ticket={ticket_id}, error={fallback_err}")

        return result

    # ================================================================
    # 多方报价派单 — AI 诊断后将工单派发给多个工程师，各自报价，客户选择
    # ================================================================
    # 按优先级设定报价截止时间（分钟）
    QUOTE_TIMEOUT_MINUTES: ClassVar[dict] = {"P1": 5, "P2": 15, "P3": 30}

    async def dispatch_to_engineers(self, ticket_id: str, category: str, priority: str, top_n: int = 3) -> list:
        """查询可用工程师 → 技能/负载/绩效打分 → 取 top N → 创建 TicketDispatch 记录

        P1/P2/P3 对应不同的报价截止时间（5min/15min/30min），超时未报价转人工派单。
        """
        import json
        from datetime import datetime, timedelta
        from sqlalchemy import select, and_
        from app.user.models import User, EngineerProfile
        from app.ticket.models import TicketDispatch
        from app.user.profile_metrics import get_engineer_realtime_loads

        # 查询所有可用工程师
        stmt = (
            select(User, EngineerProfile)
            .join(EngineerProfile, User.id == EngineerProfile.user_id)
            .where(and_(User.role == "engineer", User.status == 1))
        )
        r = await self.db.execute(stmt)
        rows = r.all()

        if not rows:
            logger.warning(f"多方报价派单: 无可用工程师 ticket={ticket_id}")
            return []

        # 一次性查出所有工程师的待报价派发数和处理中工单数（GROUP BY，避免 N+1）
        engineer_ids = [user.id for user, _ in rows]

        realtime_loads = await get_engineer_realtime_loads(self.db, engineer_ids)

        # 组装工程师数据（负载从 dict 查找，其余取画像）
        engineer_list = []
        for user, profile in rows:
            skills = []
            if profile.skill_tags:
                try:
                    skills = json.loads(profile.skill_tags)
                except (json.JSONDecodeError, TypeError):
                    skills = [t.strip() for t in str(profile.skill_tags).split(",") if t.strip()]

            engineer_list.append({
                "id": user.id,
                "name": user.real_name,
                "skills": skills if isinstance(skills, list) else [],
                "current_load": realtime_loads.get(user.id, 0),
                "rating": profile.rating if profile.rating is not None else 5.0,
                "avg_resolve_hours": (profile.avg_resolve_time or 1440) / 60,
            })

        # 打分算法：技能匹配 40分 + 负载均衡 30分 + 历史绩效 30分
        max_load = max((e.get("current_load", 0) for e in engineer_list), default=0)
        scored = []
        for eng in engineer_list:
            eng_skills = set(eng.get("skills", []))
            skill_score = 40 if category in eng_skills else 0
            load = eng.get("current_load", 0)
            load_score = 30 if max_load <= 0 else int(30 - (load / max_load * 30))
            rating = eng.get("rating", 5.0)
            rating_score = int((rating / 5.0) * 20)
            avg_hours = eng.get("avg_resolve_hours", 24.0)
            speed_score = 10 if avg_hours <= 4 else 5 if avg_hours <= 24 else 0
            total = skill_score + load_score + rating_score + speed_score
            scored.append({"engineer": eng, "score": total})

        scored.sort(key=lambda x: x["score"], reverse=True)
        top = scored[:top_n]

        # 按工单优先级计算报价截止时间
        expire_minutes = self.QUOTE_TIMEOUT_MINUTES.get(priority, 30)
        dispatches = []
        for item in top:
            eng = item["engineer"]
            d = TicketDispatch(
                ticket_id=ticket_id,
                engineer_id=eng["id"],
                status="pending",
                expire_time=datetime.now() + timedelta(minutes=expire_minutes),
            )
            self.db.add(d)
            dispatches.append(d)

        await self.db.flush()

        # Outbox 在事务提交后投递带 countdown 的 Celery 超时任务。
        from app.outbox import OutboxService
        for d in dispatches:
            await OutboxService(self.db).add(
                "dispatch.timeout",
                {
                    "ticket_id": ticket_id,
                    "dispatch_id": d.id,
                    "engineer_id": d.engineer_id,
                    "priority": priority,
                    "delay_seconds": expire_minutes * 60,
                },
                f"dispatch.timeout:{d.id}",
            )

        logger.info(f"多方报价派单: ticket={ticket_id} priority={priority} expire={expire_minutes}min → {len(dispatches)} 位工程师")
        return dispatches


    async def rag_query(self, query: str, ticket_id: str | None = None) -> dict:
        return await self._safe_call("rag", "rag", ticket_id or "general",
                                      {"query": query},
                                      self._run_rag_backend, query=query)

    async def summary(self, ticket_id: str, description: str, report: str) -> dict:
        """工单总结；生产模式使用 LangGraph，Mock 模式保留本地测试实现。"""
        result = await self._safe_call("summary", "summary", ticket_id,
                                        {"description": description, "report": report},
                                        self._run_summary_backend, ticket_id=ticket_id,
                                        description=description, report=report)
        result["ticket_id"] = ticket_id

        if not result.get("degraded"):
            await write_audit(self.db, "system", "AI总结", "ticket", ticket_id, detail=result)
        return result
