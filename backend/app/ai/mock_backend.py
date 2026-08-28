"""Deterministic local AI backend used only when AI_MODE=mock."""


class MockAIBackend:
    async def run_diagnosis(
        self, title: str, description: str, attachments: list | None = None
    ) -> dict:
        return {
            "category": "系统故障-配置异常",
            "priority": "P3",
            "possible_causes": ["服务配置或依赖不可用"],
            "suggestions": ["检查服务状态和错误日志", "核对配置后重试"],
            "related_knowledge": [],
        }

    async def run_rag(self, query: str) -> dict:
        return {
            "query": query,
            "solution": ["确认故障现象", "检查服务日志", "修复后验证"],
            "references": [],
            "tips": "修改配置前先备份。",
        }

    async def run_summary(self, description: str, report: str) -> dict:
        return {
            "similarity_score": 50.0,
            "similarity_level": "medium",
            "related_article": None,
            "summary": {
                "fault_phenomenon": description,
                "root_cause": "待管理员确认",
                "solution": report,
                "duration": "",
            },
            "knowledge_draft": {
                "title": f"{description[:40] or '工单'}解决方案",
                "category": "系统故障",
                "content": f"问题现象：{description}\n\n处理报告：{report}",
                "tags": ["工单案例"],
            },
            "suggestion": "请管理员审核后发布。",
        }
