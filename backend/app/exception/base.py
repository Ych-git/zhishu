"""自定义异常基类"""

from app.common.enums import TicketStatus


class AppException(Exception):
    """应用异常基类"""
    def __init__(self, code: int, message: str, http_status_code: int = 400):
        self.code = code
        self.message = message
        self.http_status_code = http_status_code
        super().__init__(message)


class BusinessException(AppException):
    """业务异常 — 默认 HTTP 400"""
    def __init__(self, message: str, code: int = 100001):
        super().__init__(code=code, message=message, http_status_code=400)


class UnauthorizedException(AppException):
    """认证失败 — HTTP 401"""
    def __init__(self, message: str = "认证失败"):
        super().__init__(code=100006, message=message, http_status_code=401)


class StateTransitionException(AppException):
    """状态跳转非法异常"""
    def __init__(self, from_status: str, to_status: str):
        super().__init__(
            code=100002,
            message=f"工单状态跳转非法：{from_status} → {to_status}",
        )
        self.from_status = from_status
        self.to_status = to_status


class NotFoundException(AppException):
    """资源不存在"""
    def __init__(self, resource: str, resource_id: str = ""):
        msg = f"{resource}不存在" if not resource_id else f"{resource}不存在：{resource_id}"
        super().__init__(code=100003, message=msg)


class ForbiddenException(AppException):
    """权限不足"""
    def __init__(self, message: str = "无操作权限"):
        super().__init__(code=100004, message=message, http_status_code=403)


class OperationLockedException(AppException):
    """操作锁定异常"""
    def __init__(self, ticket_id: str):
        super().__init__(
            code=100005,
            message=f"工单 {ticket_id} 已锁定，当前不可进行此操作",
        )


class PaymentException(AppException):
    """支付异常"""
    def __init__(self, message: str):
        super().__init__(code=200001, message=message)
