"""订单模块业务逻辑"""

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.common.enums import OrderStatus as OS
from app.common.enums import QuotationStatus as QS
from app.order.models import ServiceOrder
from app.order.state_machine import check_transition
from app.exception import StateTransitionException, NotFoundException, BusinessException, ForbiddenException
from sqlalchemy import or_
from app.shared.audit import write_audit
from app.user.models import User


class OrderRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, o: ServiceOrder) -> ServiceOrder:
        self.db.add(o)
        await self.db.flush()
        return o

    async def get_by_id(self, oid: str) -> ServiceOrder | None:
        stmt = select(ServiceOrder).where(ServiceOrder.id == oid)
        r = await self.db.execute(stmt)
        return r.scalar_one_or_none()

    async def get_by_order_no(self, order_no: str) -> ServiceOrder | None:
        stmt = select(ServiceOrder).where(ServiceOrder.order_no == order_no)
        r = await self.db.execute(stmt)
        return r.scalar_one_or_none()

    async def get_by_ticket(self, ticket_id: str) -> list[ServiceOrder]:
        stmt = (select(ServiceOrder).where(ServiceOrder.ticket_id == ticket_id)
                .order_by(ServiceOrder.created_at.desc()))
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    async def get_by_customer(self, customer_id: str, page: int, size: int, status: str | None = None, search: str | None = None) -> tuple[list[ServiceOrder], int]:
        offset = (page - 1) * size
        conditions = [ServiceOrder.customer_id == customer_id]
        if status:
            conditions.append(ServiceOrder.status == status)
        if search:
            conditions.append(ServiceOrder.order_no.contains(search))
        where_clause = and_(*conditions) if len(conditions) > 1 else conditions[0]
        total = (await self.db.execute(select(func.count(ServiceOrder.id)).where(where_clause))).scalar() or 0
        stmt = (select(ServiceOrder).where(where_clause).order_by(ServiceOrder.created_at.desc())
                .offset(offset).limit(size))
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def list_all(self, page: int, size: int, status: str | None = None, search: str | None = None) -> tuple[list[ServiceOrder], int]:
        offset = (page - 1) * size
        conditions = []
        if status:
            conditions.append(ServiceOrder.status == status)
        if search:
            conditions.append(or_(ServiceOrder.order_no.contains(search)))

        if conditions:
            where_clause = and_(*conditions)
            total = (await self.db.execute(select(func.count(ServiceOrder.id)).where(where_clause))).scalar() or 0
            stmt = (select(ServiceOrder).where(where_clause).order_by(ServiceOrder.created_at.desc()).offset(offset).limit(size))
        else:
            total = (await self.db.execute(select(func.count(ServiceOrder.id)))).scalar() or 0
            stmt = (select(ServiceOrder).order_by(ServiceOrder.created_at.desc()).offset(offset).limit(size))

        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def save(self, o: ServiceOrder) -> ServiceOrder:
        await self.db.flush()
        return o


class OrderService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = OrderRepository(db)

    # ================================================================
    # 创建订单（从报价单）
    # ================================================================
    async def create_from_quotation(self, quotation, customer_id: str) -> ServiceOrder:
        """报价确认后创建订单，同时锁定报价单；追加报价自动创建子订单"""
        if quotation.status != QS.CONFIRMED.value:
            raise BusinessException("报价单未确认，无法创建订单")

        # 追加报价：查找同工单下的主订单作为父订单
        existing_stmt = select(ServiceOrder).where(ServiceOrder.quotation_id == quotation.id)
        existing_r = await self.db.execute(existing_stmt)
        existing_order = existing_r.scalar_one_or_none()
        if existing_order:
            if existing_order.customer_id != customer_id:
                raise ForbiddenException("只能操作自己的订单")
            return existing_order

        parent_order_id = None
        if quotation.quotation_type == "additional":
            main_orders = await self.repo.get_by_ticket(quotation.ticket_id)
            # 取第一个非子订单的主订单
            for o in main_orders:
                if not o.parent_order_id:
                    parent_order_id = o.id
                    break
            if not parent_order_id:
                raise BusinessException("未找到主订单，无法创建追加报价子订单")

        order = ServiceOrder(
            order_no=self._gen_no("ORD"),
            ticket_id=quotation.ticket_id,
            quotation_id=quotation.id,
            parent_order_id=parent_order_id,
            customer_id=customer_id,
            total_amount=quotation.total_amount,
            status=OS.PENDING.value,
        )
        order = await self.repo.create(order)

        await write_audit(self.db, customer_id, "创建订单", "order", order.id,
                          detail={"quotation_id": quotation.id, "total": order.total_amount,
                                  "parent_order_id": parent_order_id})
        return order

    # ================================================================
    # 支付相关
    # ================================================================
    async def mark_paid(self, order_id: str, pay_channel: str, transaction_id: str, amount: int) -> ServiceOrder:
        """支付成功回调处理（幂等）"""
        order = await self.repo.get_by_id(order_id)
        if not order:
            raise NotFoundException("订单", order_id)

        # 幂等：已支付直接返回
        if order.status == OS.PAID.value:
            return order

        err = check_transition(OS(order.status), OS.PAID)
        if err:
            raise StateTransitionException(order.status, OS.PAID.value)

        # 金额二次校验：以服务端报价为准
        if amount != order.total_amount:
            raise BusinessException(f"支付金额不一致: expected={order.total_amount}, got={amount}")

        order.status = OS.PAID.value
        order.pay_channel = pay_channel
        order.transaction_id = transaction_id
        order.pay_amount = amount
        order.pay_time = datetime.now()
        await self.repo.save(order)

        await write_audit(self.db, "system", "支付成功", "order", order_id,
                          detail={"channel": pay_channel, "amount": amount})
        return order

    async def complete(self, order_id: str) -> ServiceOrder:
        """工单完成后标记订单完成"""
        order = await self.repo.get_by_id(order_id)
        if not order:
            raise NotFoundException("订单", order_id)
        if order.status != OS.PAID.value:
            raise BusinessException("订单未支付，无法完成")
        order.status = OS.COMPLETED.value
        await self.repo.save(order)
        return order

    async def cancel(self, order_id: str) -> ServiceOrder:
        order = await self.repo.get_by_id(order_id)
        if not order:
            raise NotFoundException("订单", order_id)
        err = check_transition(OS(order.status), OS.CANCELLED)
        if err:
            raise StateTransitionException(order.status, OS.CANCELLED.value)
        order.status = OS.CANCELLED.value
        await self.repo.save(order)
        return order

    # ================================================================
    # 查询
    # ================================================================
    async def get_detail(self, order_id: str) -> ServiceOrder:
        o = await self.repo.get_by_id(order_id)
        if not o:
            raise NotFoundException("订单", order_id)
        return o

    async def get_customer_orders(self, customer_id: str, page: int = 1, size: int = 20, status: str | None = None, search: str | None = None):
        return await self.repo.get_by_customer(customer_id, page, size, status=status, search=search)

    async def get_all(self, page: int = 1, size: int = 20, status: str | None = None, search: str | None = None):
        return await self.repo.list_all(page, size, status=status, search=search)

    async def get_sub_orders(self, parent_order_id: str) -> list[ServiceOrder]:
        stmt = (select(ServiceOrder).where(ServiceOrder.parent_order_id == parent_order_id)
                .order_by(ServiceOrder.created_at))
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    def _gen_no(self, prefix: str) -> str:
        return f"{prefix}{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
