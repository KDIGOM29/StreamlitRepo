# 학습자 친화 Streamlit 학습 웹앱

Gemini API(`gemini-3-flash-preview`)를 활용해 쉬운 설명, 퀴즈, 복습을 제공하는 학습 앱입니다.

## 파일 구조

- `app.py`: Streamlit 앱 메인 코드
- `requirements.txt`: 실행에 필요한 패키지 목록

## 실행 방법

```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
streamlit run app.py
```

## 사용 방법

1. 사이드바에 `Gemini API Key`를 입력합니다. (세션 상태에만 저장)
2. 주제(샘플 5개)와 난이도(초급/중급), 모드를 고릅니다.
3. 모드별 버튼으로 내용을 생성합니다.

### 샘플 주제 5개

1. 돈 계산
2. 시간 읽기
3. 안전 규칙
4. 간단한 문해
5. 기초 길찾기

## 제공 모드

- **쉬운 설명**: 핵심 요약 + 상황 예시 + 확인 질문
- **퀴즈**: 1문항씩 제시, 힌트 기반 재시도
- **복습**: 틀린 문제 유형을 더 쉽게 재출제

## 안정성/예외 처리

- API Key 미입력 시 생성 버튼 비활성화
- 401/429 등 호출 실패 시 쉬운 안내 + 재시도 버튼 제공
- JSON 파싱 실패 시 "JSON만 출력" 문구로 1회 자동 재시도
