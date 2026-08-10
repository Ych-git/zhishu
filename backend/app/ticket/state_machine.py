"""工单状态机 — 9 状态完整流转矩阵

所有状态跳转必须通过此模块的 can_transition() 校验，禁止业务代码直接修改 status 字段。
"""

from app.common.enums import TicketStatus as TS

# ============================================================
# 流转矩阵 — PRD 3.2.4 节表格
# ============================================================
TRANSITION_MATRIX: dict[TS, set[TS]] = {
    TS.PENDING:          {TS.QUOTING, TS.CANCELLED},
    TS.QUOTING:          {TS.QUOTED, TS.CANCELLED, TS.PENDING, TS.MANUAL_DISPATCH, TS.PROCESSING},
    TS.QUOTED:           {TS.PAYING, TS.CANCELLED, TS.QUOTING, TS.MANUAL_DISPATCH, TS.PROCESSING},
    TS.PAYING:           {TS.PROCESSING, TS.CANCELLED},
    TS.MANUAL_DISPATCH:  {TS.PROCESSING, TS.PAYING, TS.QUOTED},
    TS.PROCESSING:       {TS.CONFIRMING},
    TS.CONFIRMING:       {TS.COMPLETED},
    TS.COMPLETED:        set(),
    TS.CANCELLED:        set(),
}

# 每步操作对应的角色权限
TRANSITION_ROLES: dict[tuple[TS, TS], set[str]] = {
    (TS.PENDING, TS.QUOTING):            {"engineer", "admin", "system"},
    (TS.PENDING, TS.CANCELLED):           {"customer"},
    (TS.QUOTING, TS.QUOTED):              {"system", "admin"},   # 工程师提交报价自动跳转
    (TS.QUOTING, TS.CANCELLED):           {"customer"},
    (TS.QUOTING, TS.PENDING):             {"admin"},
    (TS.QUOTING, TS.MANUAL_DISPATCH):     {"system", "admin"},
    (TS.QUOTING, TS.PROCESSING):          {"admin"},
    (TS.QUOTED, TS.PAYING):               {"customer"},         # 客户选择报价
    (TS.QUOTED, TS.CANCELLED):            {"customer"},
    (TS.QUOTED, TS.QUOTING):              {"admin"},            # 驳回所有报价回退
    (TS.QUOTED, TS.MANUAL_DISPATCH):      {"system", "admin"},
    (TS.QUOTED, TS.PROCESSING):           {"admin"},
    (TS.PAYING, TS.PROCESSING):           {"system"},           # 支付后直接进入处理中
    (TS.PAYING, TS.CANCELLED):            {"customer"},
    (TS.MANUAL_DISPATCH, TS.PROCESSING):  {"admin"},
    (TS.MANUAL_DISPATCH, TS.PAYING):      {"admin"},
    (TS.MANUAL_DISPATCH, TS.QUOTED):      {"admin", "system"},
    (TS.PROCESSING, TS.CONFIRMING):       {"engineer"},
    (TS.CONFIRMING, TS.COMPLETED):        {"customer"},
}

# 状态中文名
STATUS_LABELS: dict[TS, str] = {
    TS.PENDING:          "待受理",
    TS.QUOTING:          "待报价",
    TS.QUOTED:           "已报价",
    TS.PAYING:           "待支付",
    TS.MANUAL_DISPATCH:  "待人工派单",
    TS.PROCESSING:       "处理中",
    TS.CONFIRMING:       "待确认",
    TS.COMPLETED:        "已完成",
    TS.CANCELLED:        "已取消",
}


def can_transition(from_status: TS, to_status: TS) -> bool:
    """检查状态跳转是否合法"""
    allowed = TRANSITION_MATRIX.get(from_status, set())
    return to_status in allowed


def check_transition(from_status: TS, to_status: TS, role: str | None = None) -> "str | None":
    """
    校验状态跳转。成功返回 None，失败返回错误信息字符串。
    role 为 None 时跳过角色检查（纯状态校验）。
    """
    if not can_transition(from_status, to_status):
        from_label = STATUS_LABELS.get(from_status, from_status.value)
        to_label = STATUS_LABELS.get(to_status, to_status.value)
        return f"工单状态跳转非法：{from_label} → {to_label}"

    if role is not None:
        allowed_roles = TRANSITION_ROLES.get((from_status, to_status), set())
        if role not in allowed_roles:
            return f"您没有权限执行此操作"

    return None


def is_terminal(status: TS) -> bool:
    """是否为终态（不可再流转）"""
    return len(TRANSITION_MATRIX.get(status, set())) == 0
