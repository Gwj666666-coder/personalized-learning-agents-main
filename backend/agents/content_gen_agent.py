import json
from agents.base import BaseAgent, AgentState
from core.llm_client import chat_completion
from core.database import SessionLocal
from models.resource import LearningResource
from services.safety_service import check_text, hallu_rules

ARTICLE_PROMPT = """你是一个知识讲解专家。根据学生画像和需求，生成一篇结构清晰的学习文章。

学生画像：{profile}
学习需求：{topic}

要求：
- 使用Markdown格式
- 包含标题、小节、示例、总结
- 难度适配学生的知识基础
- 500-1000字
- {hallu}"""

QUIZ_PROMPT = """你是一个教学评估专家。根据学生画像和知识点，生成一套练习题。

学生画像：{profile}
知识点：{topic}

返回JSON格式：
{{
  "title": "题目集标题",
  "questions": [
    {{
      "id": 1,
      "type": "single_choice",
      "question": "题目内容",
      "options": ["A. xxx", "B. xxx", "C. xxx", "D. xxx"],
      "answer": "A",
      "explanation": "解析"
    }}
  ]
}}
生成5道题，难度适配学生水平。{hallu}
只返回JSON，不要其他内容。"""

CODE_PROMPT = """你是一个编程教学专家。根据学生画像和知识点，生成代码教学案例。

学生画像：{profile}
知识点：{topic}

要求：
- 包含完整的可运行代码示例
- 逐行注释解释关键逻辑
- 难度适配学生水平（{level}）
- 使用Markdown代码块格式
- 包含运行结果说明
- {hallu}"""

PPT_PROMPT = """你是一个课件设计专家。根据学生画像和知识点，生成一份结构化的PPT课件内容。

学生画像：{profile}
主题：{topic}

返回JSON格式：
{{
  "title": "课件标题",
  "slides": [
    {{"title": "幻灯片标题", "content": ["要点1", "要点2"], "notes": "讲师备注"}}
  ]
}}
生成5-8张幻灯片。{hallu}
只返回JSON，不要其他内容。"""


class ContentGenAgent(BaseAgent):
    name = "content_gen"
    description = "生成个性化学习资源：PPT、题库、代码案例、阅读材料"

    OUTPUT_HANDLERS = {
        "ppt": "_generate_ppt",
        "quiz": "_generate_quiz",
        "article": "_generate_article",
        "code": "_generate_code_case",
    }

    async def process(self, state: AgentState) -> AgentState:
        resource_type = state.get("resource_type", "article")
        handler_name = self.OUTPUT_HANDLERS.get(resource_type, "_generate_article")
        handler = getattr(self, handler_name)
        await handler(state)
        return state

    async def _generate_article(self, state: AgentState):
        message = state.user_message
        profile = self._profile_text(state)
        resp = await chat_completion([
            {"role": "user", "content": ARTICLE_PROMPT.format(profile=profile, topic=message, hallu=hallu_rules())}
        ], temperature=0.7)
        content = resp.choices[0].message.content
        safe_content, _ = await check_text(content)
        self._save_resource(state, "article", safe_content)
        state["response"] = json.dumps({
            "agent": self.name, "resource_type": "article", "content": safe_content
        }, ensure_ascii=False)

    async def _generate_quiz(self, state: AgentState):
        message = state.user_message
        profile = self._profile_text(state)
        resp = await chat_completion([
            {"role": "user", "content": QUIZ_PROMPT.format(profile=profile, topic=message, hallu=hallu_rules())}
        ], temperature=0.5)
        raw = resp.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.strip("`").strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
        quiz_data = json.loads(raw)
        safe_quiz, _ = await check_text(json.dumps(quiz_data, ensure_ascii=False))
        if safe_quiz != json.dumps(quiz_data, ensure_ascii=False):
            quiz_data = {"title": "内容已过滤", "questions": []}
        self._save_resource(state, "quiz", quiz_data)
        state["response"] = json.dumps({
            "agent": self.name, "resource_type": "quiz", "content": quiz_data
        }, ensure_ascii=False)

    async def _generate_code_case(self, state: AgentState):
        message = state.user_message
        profile = self._profile_text(state)
        kb = state.profile.knowledge_base if state.profile else {}
        level = "初级"
        for name, score in kb.items():
            if score >= 0.7:
                level = "高级"
            elif score >= 0.4 and level == "初级":
                level = "中级"
        resp = await chat_completion([
            {"role": "user", "content": CODE_PROMPT.format(profile=profile, topic=message, level=level, hallu=hallu_rules())}
        ], temperature=0.5)
        content = resp.choices[0].message.content
        safe_content, _ = await check_text(content)
        self._save_resource(state, "code", {"code": safe_content, "language": "python"})
        state["response"] = json.dumps({
            "agent": self.name, "resource_type": "code", "content": safe_content
        }, ensure_ascii=False)

    async def _generate_ppt(self, state: AgentState):
        message = state.user_message
        profile = self._profile_text(state)
        resp = await chat_completion([
            {"role": "user", "content": PPT_PROMPT.format(profile=profile, topic=message, hallu=hallu_rules())}
        ], temperature=0.5)
        raw = resp.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.strip("`").strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
        ppt_data = json.loads(raw)
        safe_ppt, _ = await check_text(json.dumps(ppt_data, ensure_ascii=False))
        if safe_ppt != json.dumps(ppt_data, ensure_ascii=False):
            ppt_data = {"title": "内容已过滤", "slides": []}
        self._save_resource(state, "ppt", ppt_data)
        state["response"] = json.dumps({
            "agent": self.name, "resource_type": "ppt", "content": ppt_data
        }, ensure_ascii=False)

    def _profile_text(self, state: AgentState) -> str:
        p = state.get("profile")
        if not p:
            return "暂无学生画像"
        return (
            f"专业：{p.major or '未知'}，年级：{p.grade or '未知'}，"
            f"知识基础：{json.dumps(p.knowledge_base or {}, ensure_ascii=False)}，"
            f"学习目标：{p.learning_goal or '无'}"
        )

    def _save_resource(self, state: AgentState, resource_type: str, content):
        title = self._extract_title(content, resource_type)
        db = SessionLocal()
        try:
            resource = LearningResource(
                user_id=state.user_id,
                resource_type=resource_type,
                title=title,
                content=content if isinstance(content, dict) else {"text": content},
                tags=[resource_type],
            )
            db.add(resource)
            db.commit()
        finally:
            db.close()

    def _extract_title(self, content, resource_type: str) -> str:
        topic = ""
        if isinstance(content, dict):
            topic = content.get("title", "")
        elif isinstance(content, str):
            text = content[:100]
            if text.startswith("# "):
                topic = text.split("\n")[0].replace("# ", "").strip()
        return topic or f"{resource_type}_resource"


if __name__ == "__main__":
    import sys, asyncio
    sys.stdout.reconfigure(encoding="utf-8")
    agent = ContentGenAgent()
    state = AgentState(user_id="test", user_message="Python装饰器", resource_type="article")
    result = asyncio.run(agent.process(state))
    print(result.get("response", "")[:300])
