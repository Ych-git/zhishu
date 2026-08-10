"""全局枚举定义 — 所有状态枚举的统一来源

所有业务模块的状态字段都必须引用此模块的枚举，禁止在业务代码中硬编码字符串。
数据库存储 VARCHAR，通过 StrEnum.value 转换。
"""

from enum import StrEnum


# ============================================================
# 用户角色
# ============================================================
class UserRole(StrEnum):
    CUSTOMER = "customer"
    ENGINEER = "engineer"
    ADMIN = "admin"


# ============================================================
# 工单状态 — PRD 3.2.4 节 12 状态
# ============================================================
class TicketStatus(StrEnum):
    PENDING = "pending"                      # 待受理
    QUOTING = "quoting"                      # 待报价（工程师报价中）
    QUOTED = "quoted"                        # 已报价（等待客户选择）
    PAYING = "paying"                        # 待支付
    MANUAL_DISPATCH = "manual_dispatch"      # 待人工派单
    PROCESSING = "processing"                # 处理中
    CONFIRMING = "confirming"                # 待确认
    COMPLETED = "completed"                  # 已完成
    CANCELLED = "cancelled"                  # 已取消

    @classmethod
    def terminal_states(cls) -> set["TicketStatus"]:
        """终态集合 — 不可再流转"""
        return {cls.CANCELLED, cls.COMPLETED}


# ============================================================
# 报价单状态 — PRD 3.2.5 节 6 状态
# ============================================================
class QuotationStatus(StrEnum):
    DRAFT = "draft"              # 草稿
    PENDING = "pending"          # 待确认
    CONFIRMED = "confirmed"      # 已确认
    LOCKED = "locked"            # 已锁定
    REJECTED = "rejected"        # 已驳回
    EXPIRED = "expired"          # 已过期


# ============================================================
# 订单状态 — PRD 附录 12.3 节 7 状态
# ============================================================
class OrderStatus(StrEnum):
    PENDING = "pending"              # 待支付
    PAID = "paid"                    # 已支付
    CANCELLED = "cancelled"          # 已取消
    COMPLETED = "completed"          # 已完成


# ============================================================
# 支付渠道
# ============================================================
class PayChannel(StrEnum):
    WECHAT = "wechat"
    ALIPAY = "alipay"


# ============================================================
# 报价类型
# ============================================================
class QuotationType(StrEnum):
    MAIN = "main"                # 主报价
    ADDITIONAL = "additional"    # 追加报价


# ============================================================
# 工单优先级
# ============================================================
class TicketPriority(StrEnum):
    P1 = "P1"    # 紧急
    P2 = "P2"    # 重要
    P3 = "P3"    # 一般


# ============================================================
# AI 任务类型
# ============================================================
class AITaskType(StrEnum):
    DIAGNOSIS = "diagnosis"
    RAG = "rag"
    SUMMARY = "summary"
