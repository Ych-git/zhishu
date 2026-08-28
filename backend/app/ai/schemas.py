"""LangGraph AI 工作流的 Pydantic 输入输出契约。"""

import json
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ============================================================
# 辅助函数
# ============================================================

def _parse_json_list(v: str | list) -> list:
    """将 JSON 字符串或列表统一转为 list

    - 已是 list → 直接返回
    - 空字符串 → 空列表
    - JSON 字符串 → json.loads() 解析。解析失败不吞异常，让校验流程失败触发降级
    """
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        if not v.strip():
            return []
        return json.loads(v)  # 非法 JSON 不静默吞 — 抛 JSONDecodeError → Pydantic 校验失败 → _safe_call 降级
    return []


def _parse_json_dict(v: str | dict | None) -> dict | None:
    """将 JSON 字符串或 dict 统一转为 dict

    - None / 空字符串 → None
    - 已是 dict → 直接返回
    - JSON 字符串 → json.loads() 解析。解析失败不吞异常
    """
    if v is None or v == "":
        return None
    if isinstance(v, dict):
        return v
    if isinstance(v, str):
        if not v.strip():
            return None
        return json.loads(v)  # 非法 JSON 不静默吞
    return None


# ============================================================
# 1. 故障诊断 Diagnosis
# ============================================================

class DiagnosisOutput(BaseModel):
    """故障诊断工作流输出。"""
    category: Literal[
        "系统故障-数据库异常",
        "系统故障-中间件异常",
        "网络故障-连通性问题",
        "硬件故障-服务器资源",
        "操作问题-配置错误",
        "应用故障-代码逻辑",
    ] = Field(default="系统故障-中间件异常", description="故障分类")
    priority: Literal["P1", "P2", "P3"] = Field(default="P3", description="优先级")
    possible_causes: list[str] = Field(default_factory=list, description="可能原因列表")
    suggestions: list[str] = Field(default_factory=list, description="处理建议列表")
    related_knowledge: list[str] = Field(default_factory=list, description="关联知识库 ID 列表")

    @field_validator("possible_causes", "suggestions", "related_knowledge", mode="before")
    @classmethod
    def parse_list_fields(cls, v):
        return _parse_json_list(v)


# ============================================================
# 2. 知识库 RAG 问答
# ============================================================

class ReferenceItem(BaseModel):
    """参考来源"""
    id: str
    title: str
    type: Literal["知识库", "历史工单"] = "知识库"


class RAGQueryOutput(BaseModel):
    """RAG 问答工作流输出。"""
    query: str = ""
    solution: list[str] = Field(default_factory=list, description="分步骤解决方案")
    references: list[ReferenceItem] = Field(default_factory=list)
    tips: str = ""

    @field_validator("solution", mode="before")
    @classmethod
    def parse_solution(cls, v):
        return _parse_json_list(v)

    @field_validator("references", mode="before")
    @classmethod
    def parse_references(cls, v):
        parsed = _parse_json_list(v)
        if isinstance(parsed, list):
            return parsed
        return []


# ============================================================
# 4. 工单总结 Summary
# ============================================================

class FaultSummary(BaseModel):
    """故障总结核心信息"""
    fault_phenomenon: str = ""
    root_cause: str = ""
    solution: str = ""
    duration: str = ""


class KnowledgeDraft(BaseModel):
    """知识库草稿"""
    title: str = ""
    category: str = ""
    content: str = ""
    tags: list[str] = Field(default_factory=list)

    @field_validator("tags", mode="before")
    @classmethod
    def parse_tags(cls, v):
        return _parse_json_list(v)


class SummaryOutput(BaseModel):
    """工单总结工作流输出。"""
    similarity_score: float = Field(default=0.0, ge=0.0, le=100.0)
    similarity_level: Literal["high", "medium", "low"] = "low"
    related_article: str | None = None
    summary: FaultSummary = Field(default_factory=FaultSummary)
    knowledge_draft: KnowledgeDraft | None = None
    suggestion: str = ""

    @field_validator("similarity_score", mode="before")
    @classmethod
    def parse_score(cls, v):
        if isinstance(v, str):
            try:
                return float(v)
            except ValueError:
                return 0.0
        return float(v) if v is not None else 0.0

    @field_validator("summary", mode="before")
    @classmethod
    def parse_summary(cls, v):
        if isinstance(v, dict):
            return v
        parsed = _parse_json_dict(v)
        return parsed or {}

    @field_validator("knowledge_draft", mode="before")
    @classmethod
    def parse_knowledge_draft(cls, v):
        if v is None or v == "" or v == "null":
            return None
        if isinstance(v, dict):
            # 空 dict 视为无草稿
            if not any(v.values()):
                return None
            return v
        parsed = _parse_json_dict(v)
        if parsed and any(parsed.values()):
            return parsed
        return None


class AITaskDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    business_id: str
    inputs: dict | None
    outputs: dict | None
    status: int
    error_msg: str | None
    created_at: datetime
    updated_at: datetime | None
