"""LangGraph workflow for ticket diagnosis."""

from __future__ import annotations

from typing import TypedDict

from dotenv import load_dotenv

from app.ai.schemas import DiagnosisOutput
from app.config import settings
from app.rag.service import RAGService

load_dotenv(override=True)


class DiagnosisState(TypedDict, total=False):
    ticket_id: str
    title: str
    description: str
    attachments: list
    references: list[dict]
    result: dict


def _references(title: str, description: str) -> list[dict]:
    matches = RAGService().retrieve(f"{title}\n{description}")
    return [
        {
            "article_id": item.article_id,
            "title": item.title or "",
            "text": item.text,
            "score": item.score,
            "metadata": item.metadata,
        }
        for item in matches
    ]


def run_diagnosis(ticket_id: str, title: str, description: str, attachments: list | None = None) -> dict:
    """Run diagnosis with retrieved knowledge as optional context."""
    try:
        from langchain_openai import ChatOpenAI
        from langgraph.graph import END, START, StateGraph
    except ImportError as exc:
        raise RuntimeError("LangGraph/DeepSeek dependencies are not installed") from exc

    model = ChatOpenAI(
        model=settings.DEEPSEEK_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
        temperature=0,
    ).with_structured_output(DiagnosisOutput, method="function_calling")

    def retrieve(state: DiagnosisState) -> dict:
        return {"references": _references(state.get("title", ""), state.get("description", ""))}

    def generate(state: DiagnosisState) -> dict:
        refs = state.get("references", [])
        context = "\n\n".join(
            f"[参考 {i + 1}] {ref.get('title', '')}\n{ref.get('text', '')}"
            for i, ref in enumerate(refs)
        ) or "无可用历史知识"
        result = model.invoke([
            (
                "system",
                "你是企业售后故障诊断助手。只根据工单内容和参考知识输出结构化诊断；"
                "不要编造不存在的事实。priority 只能是 P1、P2、P3；category 只能是："
                "系统故障-数据库异常、系统故障-中间件异常、网络故障-连通性问题、"
                "硬件故障-服务器资源、操作问题-配置错误、应用故障-代码逻辑。",
            ),
            (
                "human",
                f"标题：{state.get('title', '')}\n描述：{state.get('description', '')}"
                f"\n附件：{state.get('attachments', [])}\n参考知识：{context}",
            ),
        ])
        payload = result.model_dump()
        payload["related_knowledge"] = [
            ref["article_id"] for ref in refs if ref.get("article_id")
        ]
        return {"result": payload}

    builder = StateGraph(DiagnosisState)
    builder.add_node("retrieve", retrieve)
    builder.add_node("generate", generate)
    builder.add_edge(START, "retrieve")
    builder.add_edge("retrieve", "generate")
    builder.add_edge("generate", END)
    graph = builder.compile()
    state = {
        "ticket_id": ticket_id,
        "title": title,
        "description": description,
        "attachments": attachments or [],
    }
    output = graph.invoke(state, config={"recursion_limit": 5})
    return {**output.get("result", {}), "references": output.get("references", []), "workflow": "langgraph"}
