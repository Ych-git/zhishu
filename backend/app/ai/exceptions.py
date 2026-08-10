"""AI 模块自定义异常 — 被 AIService._safe_call() 捕获触发降级"""


class DifyWorkflowError(Exception):
    """Dify 工作流调用异常

    - HTTP 错误（4xx/5xx）
    - 超时（httpx.TimeoutException）
    - 返回格式校验失败（Pydantic model_validate 失败）
    - Dify 工作流执行失败（data.status != 'succeeded'）

    被 AIService._safe_call() 捕获后：
    - ai_task.status = 2（失败）
    - 返回 {"degraded": true, "reason": "..."}
    - 不阻塞主业务流程
    """

    def __init__(self, message: str, status_code: int | None = None, workflow: str | None = None):
        self.status_code = status_code
        self.workflow = workflow
        super().__init__(message)
