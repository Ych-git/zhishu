"""工单状态机穷举测试 — PRD 3.2.4 节完整流转矩阵"""

import pytest
from app.common.enums import TicketStatus as TS
from app.ticket.state_machine import can_transition, check_transition, is_terminal, TRANSITION_MATRIX


# 所有 9 个状态
ALL_STATES = list(TS)

# PRD 3.2.4 节合法跳转
VALID_TRANSITIONS = [
    (TS.PENDING, TS.QUOTING),
    (TS.PENDING, TS.CANCELLED),
    (TS.QUOTING, TS.QUOTED),
    (TS.QUOTING, TS.CANCELLED),
    (TS.QUOTING, TS.PENDING),
    (TS.QUOTING, TS.MANUAL_DISPATCH),
    (TS.QUOTING, TS.PROCESSING),
    (TS.QUOTED, TS.PAYING),
    (TS.QUOTED, TS.CANCELLED),
    (TS.QUOTED, TS.QUOTING),
    (TS.QUOTED, TS.MANUAL_DISPATCH),
    (TS.QUOTED, TS.PROCESSING),
    (TS.PAYING, TS.PROCESSING),
    (TS.PAYING, TS.CANCELLED),
    (TS.MANUAL_DISPATCH, TS.PROCESSING),
    (TS.MANUAL_DISPATCH, TS.PAYING),
    (TS.MANUAL_DISPATCH, TS.QUOTED),
    (TS.PROCESSING, TS.CONFIRMING),
    (TS.CONFIRMING, TS.COMPLETED),
]


@pytest.mark.parametrize("from_status,to_status", VALID_TRANSITIONS)
def test_valid_transitions(from_status, to_status):
    assert can_transition(from_status, to_status) is True
    assert check_transition(from_status, to_status) is None


def test_all_invalid_raise_errors():
    """所有非合法跳转都应被拒绝"""
    valid_set = set(VALID_TRANSITIONS)
    errors = 0
    for f in ALL_STATES:
        for t in ALL_STATES:
            if f == t:
                continue
            if (f, t) not in valid_set:
                assert can_transition(f, t) is False, f"{f} → {t} should be INVALID"
                err = check_transition(f, t)
                assert err is not None, f"{f} → {t} should return error message"
                errors += 1
    assert errors > 0  # 共 9×8=72 个组合，19 个合法 → 53 个非法

    # MANUAL_DISPATCH 应可回到 paying / quoted


def test_terminal_states():
    """终态不可再流转"""
    terminal = {TS.CANCELLED, TS.COMPLETED}
    for state in terminal:
        assert is_terminal(state) is True
    for state in ALL_STATES:
        if state not in terminal:
            assert is_terminal(state) is False


def test_transition_matrix_completeness():
    """TRANSITION_MATRIX 必须包含所有状态"""
    assert len(TRANSITION_MATRIX) == len(ALL_STATES)
    for state in ALL_STATES:
        assert state in TRANSITION_MATRIX


def test_role_based_check():
    """角色权限校验"""
    # 客户可以取消自己的工单
    assert check_transition(TS.PENDING, TS.CANCELLED, role="customer") is None
    # 客户不能进行人工派单
    err = check_transition(TS.MANUAL_DISPATCH, TS.PROCESSING, role="customer")
    assert err is not None

    # 管理员可以进行人工派单
    assert check_transition(TS.MANUAL_DISPATCH, TS.PROCESSING, role="admin") is None
    # 工程师不能确认
    err = check_transition(TS.CONFIRMING, TS.COMPLETED, role="engineer")
    assert err is not None


def test_system_role_does_not_allow_everyone():
    """system in allowed roles must not grant access to arbitrary roles."""
    assert check_transition(TS.PAYING, TS.PROCESSING, role="system") is None

    err = check_transition(TS.PAYING, TS.PROCESSING, role="customer")
    assert err is not None

    err = check_transition(TS.QUOTING, TS.MANUAL_DISPATCH, role="engineer")
    assert err is not None
