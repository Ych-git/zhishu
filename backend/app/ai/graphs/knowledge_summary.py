"""工单总结图：抽取事实、检索相似知识、生成知识候选。"""

from __future__ import annotations

import hashlib
from typing import Literal, TypedDict

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from app.config import settings
from app.rag.service import RAGService

load_dotenv(override=True)


class KnowledgeProposal(BaseModel):
    proposal_type: Literal["create", "merge", "skip", "review"] = "review"
    target_article_id: str | None = None
    title: str = ""
    content: str = ""
    tags: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""


class SummaryState(TypedDict, total=False):
    ticket_id: str
    description: str
    report: str
    references: list[dict]
    proposal: dict


def _mock_proposal(state: SummaryState) -> dict:
    description = state.get("description", "").strip()
    report = state.get("report", "").strip()
    digest = hashlib.sha1(f"{description}\n{report}".encode()).hexdigest()[:10]
    return KnowledgeProposal(
        proposal_type="review",
        title=f"工单案例：{description[:40] or '未命名故障'}",
        content=f"问题现象：{description}\n\n处理报告：{report}",
        tags=["工单案例"],
        confidence=0.5,
        reason=f"mock proposal {digest}",
    ).model_dump()


def run_knowledge_summary(ticket_id: str, description: str, report: str) -> dict:
    """Run the workflow; Mock mode remains deterministic and dependency-free."""
    state: SummaryState = {"ticket_id": ticket_id, "description": description, "report": report}
    if settings.is_ai_mock:
        return {**state, "references": [], "proposal": _mock_proposal(state)}

    references = RAGService().retrieve(f"{description}\n{report}")
    state["references"] = [r.__dict__ for r in references]
    try:
        from langgraph.graph import END, START, StateGraph
        from langchain_openai import ChatOpenAI
    except ImportError as exc:
        raise RuntimeError("LangGraph/DeepSeek dependencies are not installed") from exc

    model = ChatOpenAI(
        model=settings.DEEPSEEK_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
        temperature=0,
    ).with_structured_output(KnowledgeProposal, method="function_calling")

    def generate(s: SummaryState) -> dict:
        context = "\n\n".join(
            f"[来源 {i + 1}] {r['title'] or ''}\n{r['text']}"
            for i, r in enumerate(s.get("references", []))
        ) or "无可用历史知识"
        result = model.invoke([
            ("system", "你是企业售后知识审核助手，只生成候选，不发布知识。proposal_type只能是create、merge、skip、review。"),
            ("human", f"工单描述：{s.get('description', '')}\n处理报告：{s.get('report', '')}\n历史知识：{context}"),
        ])
        return {"proposal": result.model_dump()}

    builder = StateGraph(SummaryState)
    builder.add_node("generate_proposal", generate)
    builder.add_edge(START, "generate_proposal")
    builder.add_edge("generate_proposal", END)
    graph = builder.compile()
    return graph.invoke(state, config={"recursion_limit": 5})
