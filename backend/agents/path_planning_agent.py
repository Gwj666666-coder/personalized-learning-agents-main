import json
from agents.base import BaseAgent, AgentState
from core.llm_client import chat_completion
from core.database import SessionLocal
from models.student import StudentProfile
from models.resource import LearningResource
from models.learning_path import LearningPath
from services.safety_service import check_text, hallu_rules

PATH_PLANNING_PROMPT = """你是一个学习路径规划专家。根据学生画像和学习目标，规划一条循序渐进的学习路径。

学生画像：{profile}
学习目标：{goal}
已有资源：{resources}

返回JSON格式：
{{
  "title": "路径名称",
  "summary": "路径概述",
  "steps": [
    {{
      "order": 1,
      "title": "步骤标题",
      "description": "学习内容描述",
      "duration": "预计时长",
      "resources": ["建议资源名称"],
      "checkpoint": "验收标准"
    }}
  ]
}}

规则：
- 步骤从基础到进阶排列
- 每个步骤有明确的验收标准
- 利用已有的学习资源
- 适配学生的知识基础（跳过已掌握的内容）
- {hallu}
- 只返回JSON"""


class PathPlanningAgent(BaseAgent):
    name = "path_planning"
    description = "根据画像规划个性化学习路径"

    async def process(self, state: AgentState) -> AgentState:
        user_id = state.user_id
        goal = state.user_message
        db = SessionLocal()
        try:
            profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
            resources = db.query(LearningResource).filter(LearningResource.user_id == user_id).all()
            profile_text = self._profile_text(profile)
            resource_text = self._resources_text(resources)
            resp = await chat_completion([
                {"role": "user", "content": PATH_PLANNING_PROMPT.format(profile=profile_text, goal=goal, resources=resource_text, hallu=hallu_rules())}
            ], temperature=0.5)
            raw = resp.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.strip("`").strip()
                if raw.startswith("json"):
                    raw = raw[4:].strip()
            path_data = json.loads(raw)
            summary = path_data.get("summary", "")
            safe_summary, _ = await check_text(summary)
            path_data["summary"] = safe_summary
            path = LearningPath(user_id=user_id, steps=path_data.get("steps", []), status="active")
            db.add(path)
            db.commit()
            db.refresh(path)
            state["response"] = json.dumps({
                "agent": self.name, "path_id": path.id, "title": path_data.get("title", ""),
                "summary": path_data.get("summary", ""), "steps": path.steps,
            }, ensure_ascii=False)
            return state
        finally:
            db.close()

    def _profile_text(self, profile):
        if not profile:
            return "暂无学生画像（初学者）"
        return (
            f"专业：{profile.major or '未知'}，年级：{profile.grade or '未知'}，"
            f"知识基础：{json.dumps(profile.knowledge_base or {}, ensure_ascii=False)}，"
            f"薄弱点：{json.dumps(profile.weak_points or [], ensure_ascii=False)}，"
            f"学习目标：{profile.learning_goal or '无'}"
        )

    def _resources_text(self, resources):
        if not resources:
            return "暂无已生成的学习资源"
        return "\n".join(f"- [{r.resource_type}] {r.title}" for r in resources[:10])


if __name__ == "__main__":
    import sys, asyncio
    sys.stdout.reconfigure(encoding="utf-8")
    agent = PathPlanningAgent()
    state = AgentState(user_id="test_user_1", user_message="掌握Python装饰器和生成器")
    result = asyncio.run(agent.process(state))
    print(result.get("response", "")[:500])
