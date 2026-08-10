"""订单状态机 — 简化版（无退款）

pending → paid → completed
  └── cancelled
"""

from app.common.enums import OrderStatus as OS

TRANSITION_MATRIX: dict[OS, set[OS]] = {
    OS.PENDING:   {OS.PAID, OS.CANCELLED},
    OS.PAID:      {OS.COMPLETED},
    OS.CANCELLED: set(),           # 终态
    OS.COMPLETED: set(),           # 终态
}

STATUS_LABELS: dict[OS, str] = {
    OS.PENDING:   "待支付",
    OS.PAID:      "已支付",
    OS.CANCELLED: "已取消",
    OS.COMPLETED: "已完成",
}


def can_transition(f: OS, t: OS) -> bool:
    return t in TRANSITION_MATRIX.get(f, set())


def check_transition(f: OS, t: OS) -> "str | None":
    if not can_transition(f, t):
        fl = STATUS_LABELS.get(f, f.value)
        tl = STATUS_LABELS.get(t, t.value)
        return f"订单状态跳转非法：{fl} → {tl}"
    return None


def is_terminal(s: OS) -> bool:
    return len(TRANSITION_MATRIX.get(s, set())) == 0
