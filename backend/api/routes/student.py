import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from api.deps import get_db
from core.database import SessionLocal
from core.llm_client import chat_completion
from models.student import StudentProfile
from models.quiz_record import QuizRecord
from models.conversation import Conversation, ChatMessage
from models.mistake_question import MistakeQuestion
from schemas.student import ProfileCreate, ProfileResponse, QuestionnaireRequest
from agents.base import AgentState
from agents.profile_agent import ProfileAgent

router = APIRouter(prefix="/api/profile", tags=["画像"])

EDUCATION_LEVELS = ["专科生", "本科生", "硕士研究生", "博士研究生"]
YEARS_BY_LEVEL = {
    "专科生": ["大一", "大二", "大三"],
    "本科生": ["大一", "大二", "大三", "大四", "大五"],
    "硕士研究生": ["研一", "研二", "研三"],
    "博士研究生": ["博一", "博二及以上"],
}
DISCIPLINES = [
    "哲学", "经济学", "法学", "教育学", "文学", "历史学",
    "理学", "工学", "农学", "医学", "军事学", "管理学", "艺术学", "交叉学科",
]
COURSE_GOALS = [
    "短期应试", "长期应试", "项目驱动", "扎实基础",
]
DIFFICULTY_TYPES = [
    "概念理解不透彻", "公式/理论记不住", "解题没思路",
    "代码编写或实验操作困难", "知识太多太杂，抓不住重点",
]
IMPACTS = [
    "担心挂科或补考", "后续课程听不懂",
    "考研/保研复习受阻", "单纯想学懂，没有具体考试压力",
]


@router.get("")
def get_profile(user_id: str, db: Session = Depends(get_db)):
    profile = db.query(StudentProfile).filter(
        StudentProfile.user_id == user_id
    ).first()
    if not profile:
        return {"found": False, "user_id": user_id}
    return {"found": True, "profile": ProfileResponse.model_validate(profile).model_dump()}


@router.delete("")
def delete_profile(user_id: str, db: Session = Depends(get_db)):
    profile = db.query(StudentProfile).filter(
        StudentProfile.user_id == user_id
    ).first()
    if not profile:
        return {"ok": True, "deleted": False, "message": "画像不存在"}
    db.delete(profile)
    db.commit()
    return {"ok": True, "deleted": True, "message": "画像已删除"}


@router.get("/config")
def questionnaire_config():
    return {
        "education_levels": EDUCATION_LEVELS,
        "years_by_level": YEARS_BY_LEVEL,
        "disciplines": DISCIPLINES,
        "course_goals": COURSE_GOALS,
        "difficulty_types": DIFFICULTY_TYPES,
        "impacts": IMPACTS,
    }


@router.get("/seed_courses")
def seed_courses(discipline: str = "", level: str = ""):
    seeds = {
        ("工学", "大一"): ["高等数学", "线性代数", "大学物理", "C程序设计", "Python程序设计"],
        ("工学", "大二"): ["数据结构", "计算机组成原理", "操作系统", "计算机网络", "数字电路"],
        ("工学", "大三"): ["编译原理", "数据库系统", "软件工程", "人工智能导论", "计算机图形学"],
        ("理学", "大一"): ["高等数学", "线性代数", "力学", "热学", "C程序设计"],
        ("理学", "大二"): ["数学分析", "概率论与数理统计", "电磁学", "光学", "算法设计"],
        ("文学", "大一"): ["现代汉语", "中国文学史", "基础写作", "大学英语", "中国古代文学"],
        ("文学", "大二"): ["语言学概论", "外国文学史", "文学理论", "中国古代文论", "比较文学"],
        ("经济学", "大一"): ["高等数学", "微观经济学", "宏观经济学", "政治经济学", "会计学"],
        ("经济学", "大二"): ["计量经济学", "金融学", "财政学", "统计学", "国际贸易理论"],
        ("管理学", "大一"): ["管理学原理", "微观经济学", "高等数学", "组织行为学", "市场营销"],
        ("管理学", "大二"): ["人力资源管理", "财务管理", "运筹学", "战略管理", "管理信息系统"],
        ("医学", "大一"): ["系统解剖学", "组织胚胎学", "医用化学", "细胞生物学", "高等数学"],
        ("医学", "大二"): ["生理学", "生物化学", "病理学", "药理学", "免疫学"],
        ("医学", "大三"): ["药理学", "病理生理学", "诊断学", "内科学", "外科学"],
    }
    key = (discipline, level)
    if key in seeds:
        return {"courses": seeds[key]}
    for (d, _), courses in seeds.items():
        if d == discipline:
            return {"courses": courses}
    return {"courses": seeds.get(("工学", "大一"), [])}


@router.post("/build")
async def build_profile(user_id: str, message: str):
    agent = ProfileAgent()
    state = AgentState(user_id=user_id, user_message=message)
    await agent.process(state)
    return {"ok": True, "reply": state.get("response", "")}


GENERATE_PROFILE_PROMPT = """你是一个教育评估专家。根据学生的问卷数据，生成学习画像，只返回JSON。

问卷数据：
- 学历层次：{education_level} {education_year}
- 学科门类：{discipline}
- 交叉学科：{cross_disciplines}
- 薄弱课程列表：{courses_json}

返回格式：
{{
  "ability_scores": {{
    "知识记忆": 1-10,
    "逻辑推理": 1-10,
    "应用实践": 1-10,
    "信息整合": 1-10,
    "应试能力": 1-10
  }},
  "ability_summary": "一句话综合评价（120字内）",
  "weak_courses": [
    {{
      "name": "课程名",
      "knowledge_points": "薄弱知识点原文",
      "difficulty_types": ["困难类型标签"],
      "impacts": ["影响范围标签"],
      "goal": "学习目标标签",
      "strategies": ["具体学习策略标签，如真题强化、概念精讲等"],
      "course_ability_scores": {{
        "知识记忆": 1-10,
        "逻辑推理": 1-10,
        "应用实践": 1-10,
        "信息整合": 1-10,
        "应试能力": 1-10
      }}
    }}
  ],
  "major": "推断的专业名称",
  "grade": "年级",
  "knowledge_base": {{"推断的学科掌握度": 0.0-1.0}},
  "cognitive_style": "视觉型/听觉型/实践型",
  "weak_points": ["综合薄弱点摘要"],
  "learning_goal": "综合学习目标",
  "preferred_format": ["偏好学习方式"]
}}

打分规则：
- 若多门课提到'公式记不住'→知识记忆低
- 若多门课提到'解题没思路'→逻辑推理+应用实践双双降低
- '涉及考试担忧'条目越多→应试能力越低
- 若提到'知识太杂抓不住重点'→信息整合低
- strategy标签选择：短期应试→真题强化、考前冲刺；长期应试→体系构建、专题突破；项目驱动→项目实战、案例驱动；扎实基础→概念精讲、循序渐进
只返回JSON，不要其他内容。"""


@router.post("/generate")
async def generate_profile_from_questionnaire(req: QuestionnaireRequest, user_id: str):
    courses_json = json.dumps([
        {
            "name": c.get("name", ""),
            "knowledge_points": c.get("knowledge_points", ""),
            "difficulty_types": c.get("difficulty_types", []),
            "impacts": c.get("impacts", []),
            "goal": c.get("goal", ""),
        }
        for c in req.courses
    ], ensure_ascii=False)

    resp = await chat_completion([
        {"role": "user", "content": GENERATE_PROFILE_PROMPT.format(
            education_level=req.education_level,
            education_year=req.education_year,
            discipline=req.discipline,
            cross_disciplines="、".join(req.cross_disciplines) if req.cross_disciplines else "无",
            courses_json=courses_json,
        )}
    ], temperature=0.4)

    raw = resp.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").strip()
        if raw.startswith("json"):
            raw = raw[4:].strip()

    data = json.loads(raw)

    db = SessionLocal()
    try:
        existing = db.query(StudentProfile).filter(
            StudentProfile.user_id == user_id
        ).first()

        if existing:
            db.delete(existing)
            db.commit()

        profile = StudentProfile(
            user_id=user_id,
            major=data.get("major", ""),
            grade=data.get("grade", ""),
            knowledge_base=data.get("knowledge_base", {}),
            cognitive_style=data.get("cognitive_style", ""),
            weak_points=data.get("weak_points", []),
            learning_goal=data.get("learning_goal", ""),
            preferred_format=data.get("preferred_format", []),
            education_level=req.education_level,
            education_year=req.education_year,
            discipline=req.discipline,
            cross_disciplines=req.cross_disciplines,
            ability_scores=data.get("ability_scores", {}),
            weak_courses=data.get("weak_courses", []),
            ability_summary=data.get("ability_summary", ""),
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)

        from services.event_service import emit
        import asyncio as _asyncio
        _asyncio.create_task(emit("profile.updated", {"user_id": user_id}))

        return {
            "ok": True,
            "profile": ProfileResponse.model_validate(profile).model_dump(),
        }
    finally:
        db.close()


@router.post("/rebuild")
async def rebuild_profile(user_id: str):
    db = SessionLocal()
    try:
        old = db.query(StudentProfile).filter(
            StudentProfile.user_id == user_id
        ).first()

        old_profile_data = None
        if old:
            old_profile_data = {
                "major": old.major or "",
                "grade": old.grade or "",
                "knowledge_base": old.knowledge_base or {},
                "cognitive_style": old.cognitive_style or "",
                "weak_points": old.weak_points or [],
                "learning_goal": old.learning_goal or "",
                "preferred_format": old.preferred_format or [],
                "education_level": old.education_level or "",
                "education_year": old.education_year or "",
                "discipline": old.discipline or "",
                "cross_disciplines": old.cross_disciplines or [],
                "ability_scores": old.ability_scores or {},
                "weak_courses": old.weak_courses or [],
                "ability_summary": old.ability_summary or "",
            }

        convs = db.query(Conversation).filter(
            Conversation.user_id == user_id
        ).order_by(Conversation.updated_at.desc()).limit(10).all()

        quiz_records = db.query(QuizRecord).filter(
            QuizRecord.user_id == user_id
        ).order_by(QuizRecord.created_at.desc()).limit(50).all()

        chat_summary_parts = []
        for conv in convs:
            msgs = db.query(ChatMessage).filter(
                ChatMessage.conversation_id == conv.id
            ).order_by(ChatMessage.created_at.asc()).limit(20).all()
            for m in msgs:
                prefix = "用户" if m.role == "user" else "助手"
                chat_summary_parts.append(f"{prefix}: {m.content[:200]}")
        chat_summary = "\n".join(chat_summary_parts[-50:]) if chat_summary_parts else "暂无对话记录"

        quiz_text = "暂无答题记录"
        if quiz_records:
            total = len(quiz_records)
            avg = sum(r.score for r in quiz_records) / total
            quiz_text = f"共{total}次答题，平均正确率{avg:.0%}"

        mistakes = db.query(MistakeQuestion).filter(
            MistakeQuestion.user_id == user_id
        ).order_by(MistakeQuestion.created_at.desc()).limit(100).all()

        mistake_text = "暂无错题记录"
        if mistakes:
            parts = []
            for m in mistakes[:20]:
                q = m.question.get("question", "") if m.question else ""
                parts.append(f"答错题：{q[:100]}（正确答案：{m.correct_answer}，学生答案：{m.user_answer}）")
            mistake_text = "\n".join(parts) if parts else "暂无错题记录"

        prompt = """你是一个学生画像分析专家。根据以下数据综合分析学生，只返回JSON。

旧画像：{old_profile}
对话记录：{chat}
答题统计：{quiz}
错题记录：{mistakes}

返回格式：
{{
  "major": "专业名称",
  "grade": "年级",
  "knowledge_base": {{"学科": 0.0-1.0评分}},
  "cognitive_style": "视觉型/听觉型/实践型",
  "weak_points": ["薄弱知识点"],
  "learning_goal": "学习目标描述",
  "preferred_format": ["偏好资源格式"],
  "education_level": "专科生/本科生/硕士研究生/博士研究生",
  "education_year": "大一/大二/大三/大四/大五/研一/研二/研三/博一/博二及以上",
  "discipline": "哲学/经济学/法学/教育学/文学/历史学/理学/工学/农学/医学/军事学/管理学/艺术学/交叉学科",
  "cross_disciplines": ["交叉学科数组"],
  "ability_scores": {{
    "知识记忆": 1-10,
    "逻辑推理": 1-10,
    "应用实践": 1-10,
    "信息整合": 1-10,
    "应试能力": 1-10
  }},
  "weak_courses": [
    {{
      "name": "课程名",
      "knowledge_points": "薄弱知识点",
      "difficulty_types": ["困难类型"],
      "impacts": ["影响范围"],
      "goal": "学习目标",
      "strategies": ["建议策略"],
      "course_ability_scores": {{
        "知识记忆": 1-10,
        "逻辑推理": 1-10,
        "应用实践": 1-10,
        "信息整合": 1-10,
        "应试能力": 1-10
      }}
    }}
  ],
  "ability_summary": "综合能力简评（120字内）"
}}

规则：
- 旧画像是重要先验，除非新证据强，尽量保留稳定信息
- knowledge_base 基于答题正确率修正
- weak_points 根据错题记录、答题错误和对话中反复问的概念综合抽取
- 若信息不足，优先沿用旧画像字段，避免留空
- 只返回JSON，不要其他内容"""

        resp = await chat_completion([
            {"role": "user", "content": prompt.format(
                old_profile=json.dumps(old_profile_data or {}, ensure_ascii=False),
                chat=chat_summary[:3000],
                quiz=quiz_text,
                mistakes=mistake_text,
            )}
        ], temperature=0.3)

        raw = resp.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.strip("`").strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()

        extracted = json.loads(raw)

        merged = {
            "major": extracted.get("major") or (old.major if old else "") or "",
            "grade": extracted.get("grade") or (old.grade if old else "") or "",
            "knowledge_base": extracted.get("knowledge_base") or (old.knowledge_base if old else {}) or {},
            "cognitive_style": extracted.get("cognitive_style") or (old.cognitive_style if old else "") or "",
            "weak_points": extracted.get("weak_points") or (old.weak_points if old else []) or [],
            "learning_goal": extracted.get("learning_goal") or (old.learning_goal if old else "") or "",
            "preferred_format": extracted.get("preferred_format") or (old.preferred_format if old else []) or [],
            "education_level": extracted.get("education_level") or (old.education_level if old else "") or "",
            "education_year": extracted.get("education_year") or (old.education_year if old else "") or "",
            "discipline": extracted.get("discipline") or (old.discipline if old else "") or "",
            "cross_disciplines": extracted.get("cross_disciplines") or (old.cross_disciplines if old else []) or [],
            "ability_scores": extracted.get("ability_scores") or (old.ability_scores if old else {}) or {},
            "weak_courses": extracted.get("weak_courses") or (old.weak_courses if old else []) or [],
            "ability_summary": extracted.get("ability_summary") or (old.ability_summary if old else "") or "",
        }

        if old:
            for key, val in merged.items():
                setattr(old, key, val)
            db.commit()
            db.refresh(old)
            saved = old
        else:
            saved = StudentProfile(user_id=user_id, **merged)
            db.add(saved)
            db.commit()
            db.refresh(saved)

        from services.event_service import emit
        import asyncio as _asyncio
        _asyncio.create_task(emit("profile.updated", {"user_id": user_id}))

        return {
            "ok": True,
            "profile": ProfileResponse.model_validate(saved).model_dump(),
            "data_sources": {
                "conversations_analyzed": len(convs),
                "quiz_records_analyzed": len(quiz_records),
                "mistakes_analyzed": len(mistakes),
                "old_profile_loaded": old is not None,
            },
        }
    finally:
        db.close()

@router.post("")
def create_or_update_profile(req: ProfileCreate, user_id: str, db: Session = Depends(get_db)):
    profile = db.query(StudentProfile).filter(
        StudentProfile.user_id == user_id
    ).first()
    if profile:
        for key, val in req.model_dump(exclude_unset=True).items():
            if val:
                setattr(profile, key, val)
    else:
        profile = StudentProfile(user_id=user_id, **req.model_dump(exclude_unset=True))
        db.add(profile)
    db.commit()
    db.refresh(profile)
    return {"ok": True, "profile": ProfileResponse.model_validate(profile).model_dump()}
