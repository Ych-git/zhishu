"""派单超时处理 — MQ 消费者（TTL + DLX 方案）

工程师报价超时 → 检查是否全部超时 → 转人工派单。

消息来源：dispatch.timeout 队列（由死信交换机投递，消息在暂存队列中 TTL 到期后自动进入）。
业务逻辑（方案C）：
  - 消息到达时按 dispatch_id 主键查询单条记录
  - 如果 dispatch 仍是 pending → 标记 timeout
  - 检查该工单下是否还有其他 dispatch 是 quoted 状态
  - 有 quoted → 不转人工（已有工程师报价，客户可以选择）
  - 全部超时 → 工单转 manual_dispatch
"""

import logging
from datetime import datetime

from sqlalchemy import select

from app.shared.database import async_session_factory
from app.shared.event_publisher import publish_event
from app.ticket.models import TicketDispatch, ServiceTicket
from app.ticket.service import TicketService, SystemOperator
from app.common.enums import TicketStatus as TS
from tasks.consumer import on

logger = logging.getLogger("zhishu.dispatch_timeout")


@on("dispatch.timeout", ["dispatch.timeout"])
async def handle_dispatch_timeout(payload: dict, routing_key: str):
    """处理单条派单超时消息"""
    dispatch_id = payload.get("dispatch_id")
    ticket_id = payload.get("ticket_id")

    if not dispatch_id or not ticket_id:
        logger.warning(f"Invalid dispatch timeout payload: {payload}")
        return

    async with async_session_factory() as db:
        try:
            # 按主键查单条（走索引，非全表扫描）
            stmt = select(TicketDispatch).where(TicketDispatch.id == dispatch_id)
            r = await db.execute(stmt)
            dispatch = r.scalar_one_or_none()

            if not dispatch:
                logger.warning(f"Dispatch {dispatch_id} not found, skip")
                return

            # 方案C：已经报价了，跳过
            if dispatch.status != "pending":
                logger.info(f"Dispatch {dispatch_id} status={dispatch.status}, already handled, skip")
                return

            # dispatch 确实超时 → 标记 timeout
            dispatch.status = "timeout"
            logger.info(f"Dispatch {dispatch_id} → timeout")

            # 检查该工单下是否还有 quoted 状态的 dispatch（有工程师报价了）
            quoted_stmt = select(TicketDispatch).where(
                TicketDispatch.ticket_id == ticket_id,
                TicketDispatch.status == "quoted",
            )
            quoted_r = await db.execute(quoted_stmt)
            has_quoted = quoted_r.scalar_one_or_none() is not None

            if has_quoted:
                # 方案C：有工程师报价了，不转人工
                logger.info(f"Ticket {ticket_id} has quoted dispatches, skip manual_dispatch")
                await db.commit()
                return

            # 检查是否所有 dispatch 都已超时或取消（没有仍在 pending 的）
            pending_stmt = select(TicketDispatch).where(
                TicketDispatch.ticket_id == ticket_id,
                TicketDispatch.status == "pending",
            )
            pending_r = await db.execute(pending_stmt)
            has_pending = pending_r.scalar_one_or_none() is not None

            if has_pending:
                # 还有其他 pending 的 dispatch，等它们的消息到了再判断
                logger.info(f"Ticket {ticket_id} still has pending dispatches, wait")
                await db.commit()
                return

            # 所有 dispatch 都已超时/取消，且无 quoted → 转人工派单
            ticket_stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            ticket_r = await db.execute(ticket_stmt)
            ticket = ticket_r.scalar_one_or_none()

            if not ticket:
                logger.warning(f"Ticket {ticket_id} not found")
                await db.commit()
                return

            if ticket.status not in (TS.QUOTING.value, TS.QUOTED.value):
                logger.info(f"Ticket {ticket_id} status={ticket.status}, not in quoting/quoted, skip")
                await db.commit()
                return

            tsvc = TicketService(db)
            await tsvc.transition_status(
                ticket, TS.MANUAL_DISPATCH,
                SystemOperator("dispatch_timeout"),
                "dispatch_timeout",
                "多方报价超时，无工程师提交报价，转人工派单",
            )

            await db.commit()

            # 通知管理员：工单已转人工派单
            await publish_event("ticket.manual_dispatch", {
                "ticket_id": ticket_id,
                "reason": "多方报价超时: 无工程师在时限内提交报价",
            })
            logger.warning(f"Ticket {ticket_id} → manual_dispatch (all dispatches timed out)")
        except Exception as e:
            await db.rollback()
            logger.error(f"Dispatch timeout handler failed: {e}", exc_info=True)


async def run_dispatch_safety_scanner():
    """兜底扫描器 — 每 2 分钟扫描一次，补偿 DLX 消息偶尔丢失的情况"""
    import asyncio
    SCAN_INTERVAL = 120  # 2 分钟
    logger.info(f"Dispatch safety scanner started, interval={SCAN_INTERVAL}s")
    while True:
        try:
            await check_expired_dispatches()
        except Exception as e:
            logger.error(f"Dispatch safety scanner error: {e}")
        await asyncio.sleep(SCAN_INTERVAL)


async def check_expired_dispatches():
    """启动时扫描已过期的 pending dispatch，补偿丢失的延迟消息

    场景：服务重启或延迟消息丢失时，已过期的 dispatch 不会收到超时消息。
    此函数在消费者启动时执行一次，处理所有已过期但仍是 pending 状态的 dispatch。
    """
    async with async_session_factory() as db:
        try:
            stmt = select(TicketDispatch).where(
                TicketDispatch.status == "pending",
                TicketDispatch.expire_time.isnot(None),
                TicketDispatch.expire_time < datetime.now(),
            )
            r = await db.execute(stmt)
            expired = list(r.scalars().all())

            if not expired:
                logger.info("启动扫描：无过期的 pending dispatch")
                return

            # 按 ticket_id 分组
            ticket_dispatches: dict[str, list] = {}
            for d in expired:
                ticket_dispatches.setdefault(d.ticket_id, []).append(d)

            for ticket_id, dispatches in ticket_dispatches.items():
                # 检查工单状态
                t_stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
                tr = await db.execute(t_stmt)
                ticket = tr.scalar_one_or_none()
                if not ticket or ticket.status not in (TS.QUOTING.value, TS.QUOTED.value):
                    continue

                # 检查是否有 quoted 的 dispatch
                quoted_stmt = select(TicketDispatch).where(
                    TicketDispatch.ticket_id == ticket_id,
                    TicketDispatch.status == "quoted",
                )
                quoted_r = await db.execute(quoted_stmt)
                if quoted_r.scalar_one_or_none() is not None:
                    # 有工程师报价了，只标记超时的 dispatch，不转人工
                    for d in dispatches:
                        d.status = "timeout"
                    continue

                # 没有 quoted → 标记所有 pending dispatch 为 timeout
                for d in dispatches:
                    d.status = "timeout"
                await db.flush()  # 先持久化，确保下面的查询能拿到最新状态

                # 检查是否还有其他 pending 的
                pending_stmt = select(TicketDispatch).where(
                    TicketDispatch.ticket_id == ticket_id,
                    TicketDispatch.status == "pending",
                )
                pending_r = await db.execute(pending_stmt)
                if pending_r.scalar_one_or_none() is not None:
                    continue

                # 全部超时 → 转人工派单
                tsvc = TicketService(db)
                await tsvc.transition_status(
                    ticket, TS.MANUAL_DISPATCH,
                    SystemOperator("dispatch_timeout"),
                    "dispatch_timeout",
                    "多方报价超时，无工程师提交报价，转人工派单",
                )
                await publish_event("ticket.manual_dispatch", {
                    "ticket_id": ticket_id,
                    "reason": "多方报价超时: 无工程师在时限内提交报价",
                })
                logger.warning(f"启动扫描: ticket {ticket_id} → manual_dispatch")

            await db.commit()
            logger.info(f"启动扫描完成: 处理了 {len(expired)} 条过期 dispatch，涉及 {len(ticket_dispatches)} 个工单")
        except Exception as e:
            await db.rollback()
            logger.error(f"启动扫描失败: {e}", exc_info=True)
