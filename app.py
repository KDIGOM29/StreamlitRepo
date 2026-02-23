import json
from typing import Any, Dict, Optional

import streamlit as st
from google import genai

MODEL_NAME = "gemini-3-flash-preview"
SYSTEM_PROMPT = """너는 학습을 돕는 친절한 튜터다.
학습자는 이해 속도가 다양할 수 있으니, 쉬운 단어와 짧은 문장으로 말한다.
절대 비하하거나 평가하지 않는다.
의료/치료 조언은 하지 않는다.
항상 한 번에 한 가지 개념만 다룬다.
출력은 반드시 JSON만 출력한다(설명 텍스트/마크다운 금지)."""

TOPICS = [
    "돈 계산",
    "시간 읽기",
    "안전 규칙",
    "간단한 문해",
    "기초 길찾기",
]


def init_state() -> None:
    defaults = {
        "gemini_api_key": "",
        "mode": "쉬운 설명",
        "topic": TOPICS[0],
        "level": "beginner",
        "current_quiz": None,
        "wrong_questions": [],
        "quiz_feedback": "",
        "api_error": "",
        "parse_retry_used": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def build_user_prompt(mode: str, topic: str, level: str, last_wrong: Optional[Dict[str, Any]] = None) -> str:
    base = [
        f"topic: {topic}",
        f"level: {level}",
        "language: ko",
    ]

    if mode == "explain":
        schema = """
다음 JSON 스키마만 채워라.
{
  "mode": "explain",
  "title": "짧은 제목",
  "key_points": ["핵심 1", "핵심 2", "핵심 3"],
  "example": {
    "situation": "짧은 상황",
    "step": ["단계 1", "단계 2"]
  },
  "check_question": "예/아니오 또는 2지선다 질문",
  "supportive_line": "부드러운 격려 한 줄"
}
제약:
- key_points 각 항목은 25자 이내
- step은 최대 3단계
- check_question은 1문장
"""
    else:
        if last_wrong:
            base.append(f"last_wrong: {json.dumps(last_wrong, ensure_ascii=False)}")
            base.append("last_wrong을 참고해 비슷하지만 더 쉬운 문제를 만든다.")
        schema = """
다음 JSON 스키마만 채워라.
{
  "mode": "quiz",
  "question": "문제(짧게)",
  "choices": ["보기1", "보기2", "보기3"],
  "answer_index": 0,
  "hint": "정답을 말하지 않는 힌트 1줄",
  "explanation": "정답 설명 2줄 이내",
  "supportive_line": "격려 1줄"
}
제약:
- choices는 2~4개
- question은 40자 이내
- hint는 30자 이내
- explanation은 최대 2문장
"""

    return "\n".join(base) + "\n" + schema


def extract_json(text: str) -> Dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:].strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("JSON 형식을 찾을 수 없습니다.")
    return json.loads(stripped[start : end + 1])


def classify_api_error(error: Exception) -> str:
    message = str(error)
    if "401" in message or "UNAUTHENTICATED" in message:
        return "API 키를 확인해주세요. 다시 입력 후 시도해요."
    if "429" in message or "RESOURCE_EXHAUSTED" in message:
        return "요청이 많아요. 잠시 쉬고 다시 시도해요."
    return "요청 중 문제가 생겼어요. 잠시 뒤 다시 시도해요."


def call_gemini(mode: str, topic: str, level: str, last_wrong: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    client = genai.Client(api_key=st.session_state.gemini_api_key)
    user_prompt = build_user_prompt(mode, topic, level, last_wrong)

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[
            {"role": "user", "parts": [{"text": SYSTEM_PROMPT}]},
            {"role": "user", "parts": [{"text": user_prompt}]},
        ],
    )
    raw_text = response.text or ""

    try:
        return extract_json(raw_text)
    except Exception:
        retry_prompt = user_prompt + "\n중요: JSON만 출력해. 설명문을 쓰지 마."
        retry_response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[
                {"role": "user", "parts": [{"text": SYSTEM_PROMPT}]},
                {"role": "user", "parts": [{"text": retry_prompt}]},
            ],
        )
        st.session_state.parse_retry_used = True
        return extract_json(retry_response.text or "")


def request_content(mode_key: str) -> None:
    st.session_state.api_error = ""
    st.session_state.quiz_feedback = ""
    st.session_state.parse_retry_used = False

    try:
        last_wrong = None
        if mode_key == "review" and st.session_state.wrong_questions:
            last_wrong = st.session_state.wrong_questions[-1]

        data = call_gemini(mode_key, st.session_state.topic, st.session_state.level, last_wrong)

        if mode_key == "explain":
            st.session_state.current_quiz = None
            st.session_state.explain_data = data
        else:
            st.session_state.current_quiz = data
    except Exception as error:  # API/network/runtime errors
        st.session_state.api_error = classify_api_error(error)


def render_explain() -> None:
    data = st.session_state.get("explain_data")
    if not data:
        st.info("설명 만들기 버튼을 눌러요.")
        return

    st.subheader(data.get("title", "쉬운 설명"))
    for point in data.get("key_points", []):
        st.write(f"• {point}")

    example = data.get("example", {})
    with st.container(border=True):
        st.write(f"상황: {example.get('situation', '')}")
        for i, step in enumerate(example.get("step", []), start=1):
            st.write(f"{i}. {step}")

    st.write(f"확인 질문: {data.get('check_question', '')}")
    st.success(data.get("supportive_line", "천천히 해도 괜찮아요."))


def render_quiz(is_review: bool = False) -> None:
    quiz = st.session_state.get("current_quiz")
    if not quiz:
        st.info("문제 만들기 버튼을 눌러요.")
        return

    st.subheader("복습 문제" if is_review else "퀴즈")
    st.write(quiz.get("question", ""))

    choices = quiz.get("choices", [])
    if not choices:
        st.error("문제 형식이 올바르지 않아요. 다시 만들어주세요.")
        return

    selected = st.radio("보기를 고르세요", choices, key="quiz_choice")

    if st.button("정답 확인", use_container_width=True):
        answer_index = int(quiz.get("answer_index", 0))
        if selected in choices and choices.index(selected) == answer_index:
            st.session_state.quiz_feedback = "correct"
        else:
            st.session_state.quiz_feedback = "wrong"
            st.session_state.wrong_questions.append(
                {
                    "question": quiz.get("question", ""),
                    "selected": selected,
                    "answer_index": answer_index,
                    "choices": choices,
                }
            )

    feedback = st.session_state.quiz_feedback
    if feedback == "correct":
        st.success("좋아요! 정답이에요.")
        st.write(quiz.get("explanation", ""))
        st.info(quiz.get("supportive_line", "천천히 해도 괜찮아요."))
    elif feedback == "wrong":
        st.warning("괜찮아요. 힌트를 볼게요.")
        st.write(f"힌트: {quiz.get('hint', '')}")
        st.info("힌트를 보고 다시 시도해요.")


def main() -> None:
    st.set_page_config(page_title="학습 도우미", page_icon="📘", layout="centered")
    init_state()

    st.title("📘 천천히 배우는 학습 도우미")
    st.caption("한 번에 하나씩 배워요. 천천히 해도 괜찮아요.")

    with st.sidebar:
        st.header("설정")
        api_key = st.text_input("Gemini API Key", type="password", value=st.session_state.gemini_api_key)
        st.session_state.gemini_api_key = api_key

        st.selectbox("주제", TOPICS, key="topic")
        level_display = st.selectbox("난이도", ["초급", "중급"])
        st.session_state.level = "beginner" if level_display == "초급" else "intermediate"
        st.selectbox("모드", ["쉬운 설명", "퀴즈", "복습"], key="mode")

    has_key = bool(st.session_state.gemini_api_key.strip())
    if not has_key:
        st.warning("사이드바에 API 키를 입력해주세요.")

    mode_map = {"쉬운 설명": "explain", "퀴즈": "quiz", "복습": "review"}
    current_mode = mode_map[st.session_state.mode]

    if st.session_state.api_error:
        st.error(st.session_state.api_error)
        if st.button("다시 시도", use_container_width=True):
            request_content(current_mode)

    button_label = {
        "explain": "설명 만들기",
        "quiz": "문제 만들기",
        "review": "복습 문제 만들기",
    }[current_mode]

    if current_mode == "review" and not st.session_state.wrong_questions:
        st.info("틀린 문제가 생기면 복습을 시작해요.")

    if st.button(button_label, disabled=not has_key, use_container_width=True):
        if current_mode == "review" and not st.session_state.wrong_questions:
            st.warning("먼저 퀴즈를 풀어봐요.")
        else:
            request_content(current_mode)

    if st.session_state.parse_retry_used:
        st.caption("응답 형식을 다시 요청해 문제를 해결했어요.")

    if current_mode == "explain":
        render_explain()
    elif current_mode == "quiz":
        render_quiz(is_review=False)
    else:
        render_quiz(is_review=True)


if __name__ == "__main__":
    main()
