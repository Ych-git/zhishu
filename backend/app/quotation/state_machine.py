"""报价单状态机 — PRD 3.2.5 节 6 状态与锁定规则

状态跳转权限通过路由层控制（RequireEngineer/RequireAdmin/customer），
状态机本身不嵌入角色矩阵，只校验跳转合法性。
"""

from app.common.enums import QuotationStatus as QS

# draft → pending → confirmed → locked
#                ↘ rejected (终态)
# draft / pending → expired (终态)

TRANSITION_MATRIX: dict[QS, set[QS]] = {
    QS.DRAFT:     {QS.PENDING, QS.EXPIRED},
    QS.PENDING:   {QS.CONFIRMED, QS.REJECTED, QS.EXPIRED},
    QS.CONFIRMED: {QS.LOCKED},
    QS.LOCKED:    set(),           # 终态
    QS.REJECTED:  set(),           # 终态
    QS.EXPIRED:   set(),           # 终态
}

STATUS_LABELS: dict[QS, str] = {
    QS.DRAFT:     "草稿",
    QS.PENDING:   "待确认",
    QS.CONFIRMED: "已确认",
    QS.LOCKED:    "已锁定",
    QS.REJECTED:  "已驳回",
    QS.EXPIRED:   "已过期",
}


def can_transition(from_status: QS, to_status: QS) -> bool:
    allowed = TRANSITION_MATRIX.get(from_status, set())
    return to_status in allowed


def check_transition(from_status: QS, to_status: QS) -> "str | None":
    if not can_transition(from_status, to_status):
        fl = STATUS_LABELS.get(from_status, from_status.value)
        tl = STATUS_LABELS.get(to_status, to_status.value)
        return f"报价单状态跳转非法：{fl} → {tl}"
    return None


def is_terminal(status: QS) -> bool:
    return len(TRANSITION_MATRIX.get(status, set())) == 0
