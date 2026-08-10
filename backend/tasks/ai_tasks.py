"""AI 异步任务 — ticket.created → AI 诊断 / ticket.closed → AI 总结"""

import logging
from sqlalchemy import select
from app.shared.database import async_session_factory
from app.ai.service import AIService
from app.ticket.models import ServiceTicket
from tasks.consumer import on

logger = logging.getLogger("zhishu.ai_tasks")


@on("ticket.created", ["ticket.created"])
async def handle_ticket_created(payload: dict, routing_key: str):
    ticket_id = payload.get("ticket_id")
    title = payload.get("title", "")
    description = payload.get("description", "")
    if not ticket_id:
        return
    async with async_session_factory() as db:
        try:
            # 幂等检查：已诊断过的工单跳过 Dify 调用，仅确认状态已跳转
            stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            r = await db.execute(stmt)
            ticket = r.scalar_one_or_none()
            if ticket and ticket.ai_analysis and not ticket.ai_analysis.get("degraded"):
                logger.info(f"AI diagnosis skipped (already processed): ticket={ticket_id}")
                # 兜底：确保状态已跳转（可能之前跳转失败但数据已回填）
                if ticket.status == "pending":
                    from app.ticket.service import TicketService, SystemOperator
                    from app.common.enums import TicketStatus as TS
                    tsvc = TicketService(db)
                    await tsvc.transition_status(
                        ticket, TS.QUOTING,
                        SystemOperator("ai_diagnosis"),
                        "ai_diagnosis",
                        "AI 诊断完成（兜底跳转）",
                    )
                    await db.commit()
                return

            svc = AIService(db)
            result = await svc.diagnosis(ticket_id, title, description)
            await db.commit()
            level = "degraded" if result.get("degraded") else "success"
            logger.info(f"AI diagnosis [{level}] for ticket {ticket_id}: "
                        f"category={result.get('category')} priority={result.get('priority')}")
        except Exception as e:
            await db.rollback()
            logger.error(f"AI diagnosis failed for ticket {ticket_id}: {e}")


@on("ticket.closed", ["ticket.closed"])
async def handle_ticket_closed(payload: dict, routing_key: str):
    ticket_id = payload.get("ticket_id")
    description = payload.get("description", "")
    report = payload.get("report", "")
    if not ticket_id:
        return
    if not description.strip() and not report.strip():
        logger.info(f"AI summary skipped (empty description & report): ticket={ticket_id}")
        return
    async with async_session_factory() as db:
        try:
            svc = AIService(db)
            result = await svc.summary(ticket_id, description, report)

            # 回填工单 ai_summary 字段
            stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            r = await db.execute(stmt)
            ticket = r.scalar_one_or_none()
            if ticket:
                ticket.ai_summary = result
                await db.flush()

            # 降级 / 空结果 → 跳过草稿创建，仅回填 ai_summary
            if result.get("degraded") or not result.get("summary"):
                logger.info(f"AI summary degraded or empty, skipping draft: ticket={ticket_id}")
                await db.commit()
                return

            # 始终创建知识库草稿，由管理员审核后决定是否发布
            from app.knowledge.service import KnowledgeService
            ksvc = KnowledgeService(db)

            knowledge_draft = result.get("knowledge_draft")
            suggestion = result.get("suggestion", "")

            draft_title = knowledge_draft.get("title") if knowledge_draft else f"工单总结 #{ticket_id[:8]}"
            draft_content = knowledge_draft.get("content", "") if knowledge_draft else result.get("summary", {}).get("solution", "")
            draft_tags = knowledge_draft.get("tags", []) if knowledge_draft else []
            draft_category = knowledge_draft.get("category", "") if knowledge_draft else ""

            article = await ksvc.create_article_draft(
                title=draft_title,
                content=draft_content or description,
                category=draft_category or None,
                tags=draft_tags,
                source_ticket_id=ticket_id,
                suggestion=suggestion,
            )
            logger.info(
                f"AI summary draft created: ticket={ticket_id} draft={article.id}"
                f" similarity={result.get('similarity_level', '?')}"
            )

            await db.commit()
        except Exception as e:
            await db.rollback()
            logger.error(f"AI summary failed for ticket {ticket_id}: {e}")
