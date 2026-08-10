"""Dify 客户端 — 抽象基类 + Mock（开发/测试） + Cloud（生产）

切换方式：.env 中 DIFY_MODE=mock 或 DIFY_MODE=cloud
"""

import json
import uuid
import random
import logging
from abc import ABC, abstractmethod

import httpx

from app.config import settings
from app.ai.exceptions import DifyWorkflowError
from app.ai.schemas import (
    DiagnosisOutput,
    RAGQueryOutput,
    SummaryOutput,
)

logger = logging.getLogger("zhishu.ai.client")


# ============================================================
# 抽象基类
# ============================================================

class BaseDifyClient(ABC):
    """Dify 客户端抽象基类 — 定义 3 个工作流接口（diagnosis / rag / summary）"""

    @abstractmethod
    async def run_diagnosis(self, title: str, description: str, attachments: list | None = None) -> dict:
        ...

    @abstractmethod
    async def run_rag(self, query: str) -> dict:
        ...

    @abstractmethod
    async def run_summary(self, description: str, report: str) -> dict:
        ...


# ============================================================
# Mock 客户端（开发/测试）
# ============================================================

class MockDifyClient(BaseDifyClient):
    """Mock Dify Workflow 客户端，模拟三个 AI 工作流的输出"""

    @staticmethod
    async def run_diagnosis(title: str, description: str, attachments: list | None = None) -> dict:
        """故障诊断工作流"""
        categories = [
            ("系统故障-数据库异常", ["连接池耗尽", "慢查询", "死锁"]),
            ("网络故障-连通性问题", ["DNS解析失败", "防火墙拦截", "端口未开放"]),
            ("硬件故障-服务器宕机", ["CPU过载", "内存不足", "磁盘故障"]),
            ("操作问题-配置错误", ["参数设置错误", "权限不足", "版本不兼容"]),
        ]
        cat, causes = random.choice(categories)
        diag = random.choice(causes)
        pri = random.choices(["P1", "P2", "P3"], weights=[0.2, 0.5, 0.3])[0]

        return {
            "ticket_id": None,  # 由调用方填充
            "category": cat,
            "priority": pri,
            "possible_causes": [diag, random.choice(causes)],
            "suggestions": [
                f"检查{diag}相关配置与服务状态",
                f"查看{cat.split('-')[1]}相关日志，定位具体报错",
                "如有历史同类工单，建议参考既有处理方案",
            ],
            "related_knowledge": [f"kb-mock-{uuid.uuid4().hex[:6]}" for _ in range(random.randint(1, 3))],
        }

    @staticmethod
    async def run_rag(query: str) -> dict:
        """知识库 RAG 问答工作流"""
        return {
            "query": query,
            "solution": [
                "第一步：确认故障现象并记录关键信息",
                "第二步：检查相关服务运行状态与日志",
                "第三步：根据日志定位具体报错原因",
                "第四步：执行修复操作并验证结果",
            ],
            "references": [
                {"id": "kb-mock-001", "title": f"关于{query[:10]}的常见排查方案", "type": "知识库"},
                {"id": "ticket-mock-2305", "title": f"生产环境{query[:8]}故障处理案例", "type": "历史工单"},
            ],
            "tips": f"处理{query[:8]}问题时，建议先备份配置再做修改，避免二次故障",
        }

    @staticmethod
    async def run_summary(description: str, report: str) -> dict:
        """工单总结 — 生成结构化故障总结 + 知识库草稿"""
        return {
            "ticket_id": None,
            "similarity_score": random.uniform(30, 95),
            "similarity_level": random.choice(["high", "medium", "low"]),
            "related_article": None,
            "summary": {
                "fault_phenomenon": f"用户反馈{description[:30]}...",
                "root_cause": f"经排查，根因为{random.choice(['配置错误', '资源不足', '网络中断', '版本兼容'])}导致",
                "solution": report[:80] if report else f"通过{random.choice(['调整配置参数', '扩容资源', '重启服务', '回滚版本'])}解决",
                "duration": f"{random.randint(15, 180)}分钟",
            },
            "knowledge_draft": {
                "title": f"{description[:20]}解决方案",
                "category": "系统故障",
                "content": f"### 问题现象\n{description[:60]}...\n### 处理报告\n{report[:120] if report else '详见工单处理日志'}",
                "tags": ["故障", "排查"],
            },
            "suggestion": "新故障模式，建议审核后发布为知识库条目",
        }


# ============================================================
# Dify Cloud 真实客户端
# ============================================================

class DifyCloudClient(BaseDifyClient):
    """Dify Cloud SaaS API 客户端 — 通过 httpx 调用 Workflow API

    Dify API 参考: https://cloud.dify.ai
    端点: POST /v1/workflows/run
    认证: Authorization: Bearer {api_key}
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_keys: dict[str, str] | None = None,
        timeout: int | None = None,
    ):
        self.base_url = (base_url or settings.DIFY_BASE_URL).rstrip("/")
        self.api_keys = api_keys or settings.dify_api_keys
        self._timeout = timeout or settings.DIFY_TIMEOUT
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """延迟初始化 httpx 客户端（确保在同一个 event loop 中创建）"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self._timeout),
                headers={"Content-Type": "application/json"},
            )
        return self._client

    async def close(self):
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _call_workflow(self, api_key: str, inputs: dict, user: str = "zhishu-system") -> dict:
        """统一入口：调用 Dify Workflow API（blocking 模式）

        Returns:
            Dify 返回的 outputs dict（自动解析 text 字段中的 JSON）

        Raises:
            DifyWorkflowError: HTTP 错误 / 超时 / Dify 执行失败
        """
        if not api_key:
            raise DifyWorkflowError(f"Dify API key not configured for workflow")

        url = f"{self.base_url}/workflows/run"
        client = await self._get_client()

        try:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "inputs": inputs,
                    "response_mode": "blocking",
                    "user": user,
                },
            )
            response.raise_for_status()
        except httpx.TimeoutException:
            raise DifyWorkflowError(
                f"Dify workflow timeout after {self._timeout}s",
                status_code=408,
            )
        except httpx.HTTPStatusError as e:
            raise DifyWorkflowError(
                f"Dify API HTTP {e.response.status_code}: {e.response.text[:500]}",
                status_code=e.response.status_code,
            )

        body = response.json()
        data = body.get("data", {})

        if data.get("status") != "succeeded":
            error_msg = data.get("error", "unknown error")
            raise DifyWorkflowError(f"Dify workflow execution failed: {error_msg}")

        outputs = data.get("outputs", {})

        # Dify Workflow 的 End 节点输出通常在 text 字段中携带 JSON 字符串
        # 响应可能含额外元数据（reasoning_content / usage / finish_reason 等），
        # 不能假设只有 text 一个 key — 只要 text 是 JSON 字符串就解析它
        text_val = outputs.get("text")
        if isinstance(text_val, str):
            t = text_val.strip()

            # 部分 LLM 会将 JSON 包在 markdown 代码块中（```json ... ```）
            # 先去掉外层标记再解析
            if t.startswith("```"):
                lines = t.split("\n")
                # 去掉首行 ```json 和末行 ```
                if len(lines) >= 3 and lines[-1].strip() == "```":
                    t = "\n".join(lines[1:-1])
                else:
                    # 无换行的代码块：去掉前缀 ``` 或 ```json，后缀 ```
                    prefix_len = 7 if t.startswith("```json") else 3 if t.startswith("```") else 0
                    t = t[prefix_len:]
                    t = t[:-3] if t.endswith("```") else t
                t = t.strip()

            if t.startswith("{"):
                try:
                    parsed = json.loads(t)
                    if isinstance(parsed, dict):
                        return parsed
                except (json.JSONDecodeError, TypeError):
                    pass  # text 不是 JSON，保持原样返回

        return outputs

    # ---- 三个工作流实现 ----

    async def run_diagnosis(self, title: str, description: str, attachments: list | None = None) -> dict:
        outputs = await self._call_workflow(
            self.api_keys["diagnosis"],
            {
                "title": title,
                "description": description,
                "attachments": json.dumps(attachments or [], ensure_ascii=False),
            },
        )
        validated = DiagnosisOutput.model_validate(outputs)
        return validated.model_dump()

    async def run_rag(self, query: str) -> dict:
        outputs = await self._call_workflow(
            self.api_keys["rag"],
            {"query": query},
        )
        validated = RAGQueryOutput.model_validate(outputs)
        return validated.model_dump()

    async def run_summary(self, description: str, report: str) -> dict:
        outputs = await self._call_workflow(
            self.api_keys["summary"],
            {
                "description": description,
                "report": report,
            },
        )
        validated = SummaryOutput.model_validate(outputs)
        return validated.model_dump()


# ============================================================
# 工厂函数
# ============================================================

def get_dify_client() -> BaseDifyClient:
    """根据 DIFY_MODE 配置返回 Mock 或 Cloud 客户端"""
    if settings.is_dify_mock:
        return MockDifyClient()
    return DifyCloudClient()
