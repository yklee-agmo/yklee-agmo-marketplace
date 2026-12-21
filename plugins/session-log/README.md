# session-log — 세션 기록 훅

Claude Code 세션의 **질문·답변·결과물 위치·세션 id** 를 날짜 폴더의 마크다운으로 자동으로 남긴다.
Obsidian 볼트를 로그 위치로 주면 속성(Properties)·Dataview 로 바로 모아 볼 수 있다.

## 설치

```
/plugin marketplace add yklee-agmo/yklee-agmo-marketplace
/plugin install session-log@yklee-agmo-marketplace
```

필요한 것: `python3`, `claude` CLI(요약 한 줄을 Haiku 로 만든다 — 없으면 첫 질문으로 대신한다).

로그 위치는 **프로젝트(git 최상위 폴더)마다** 따로 기억한다. 처음 세션에서 고른 위치가 그 프로젝트의 기본이 되고,
다른 프로젝트에는 보이지 않는다. 아직 위치가 없는 프로젝트의 기본값은 `~/session_logs`
(`~/.claude/settings.json` 의 `env.SESSION_LOG_DIR` 로 바꿀 수 있다).

```
~/.claude/session_kinds/projects.json
{
  "/home/me/work/my-app":   "~/Documents/MyVault/1.Projects/my-app/일일기록",
  "/home/me/work/blog":     "~/Documents/MyVault/2.Areas/blog/세션기록"
}
```

## 동작

1. **첫 질문 때 한 번 묻는다** — 테스크 종류 이름과 로그 위치(후보 = 이 프로젝트에 저장된 위치, 없으면 기본값). 다른 위치를 고르면 그 프로젝트의 기본이 바뀐다.
2. **응답이 끝날 때마다 기록한다** — 백그라운드로 돌아 응답을 막지 않는다. 같은 파일을 덮어쓴다.
3. **날짜별로 나눈다** — 며칠에 걸친 세션은 그날 한 질문만 그날 폴더에 들어가고, 속성 `다른날` 로 서로 이어진다.

## 예시

로그 위치를 `~/Documents/MyVault/1.Projects/일일기록` 으로 고르고, 12-20 에 시작해 12-21 에 이어 한 세션:

```
~/Documents/MyVault/1.Projects/일일기록/
├── 20261220/
│   └── 버그_3f2a9c1e-….md        ← 12-20 에 한 질문 1~6
└── 20261221/
    ├── 버그_3f2a9c1e-….md        ← 같은 세션, 12-21 에 한 질문 7~9
    └── 문서_b81d07aa-….md        ← 다른 세션
```

`20261221/버그_3f2a9c1e-….md`:

```markdown
---
종류: "버그"
요약: "로그인 실패 원인 분석과 세션 만료 처리 수정"
날짜: 2026-12-21
시작: 2026-12-21T09:12
갱신: 2026-12-21T10:40
질문수: 3
세션질문: 7~9 / 9
프로젝트: "my-app"
브랜치: "fix/login"
작업폴더: "/home/me/work/my-app"
세션id: "3f2a9c1e-…"
이어하기: "claude --resume 3f2a9c1e-…"
대화원본: "/home/me/.claude/projects/-home-me-work-my-app/3f2a9c1e-….jsonl"
다른날:
  - "[[20261220/버그_3f2a9c1e-…|2026-12-20]]"
결과물:
  - "/home/me/work/my-app/src/auth/session.ts"
tags:
  - 세션기록
  - "버그"
---

# 버그 — 로그인 실패 원인 분석과 세션 만료 처리 수정

## 결과물 위치
- `/home/me/work/my-app/src/auth/session.ts`

## 질문과 답변

### 9. 질문 (10:40)          ← 최신이 맨 위
…
**답변**
…

---

### 8. 질문 (09:55)
…
```

| 속성 | 뜻 |
|---|---|
| 종류 | 첫 질문 때 답한 테스크 종류 (못 받았으면 질문 낱말로 추정) |
| 요약 | 그날 질문들로 만든 목표 한 줄 (Haiku, 질문 수가 바뀔 때만 다시 만든다) |
| 날짜·시작·갱신 | 그날 첫 질문·마지막 질문 시각 |
| 세션질문 | 세션 전체에서 몇 번째 질문들인지 |
| 다른날 | 같은 세션의 다른 날짜 파일 링크 |
| 결과물 | 그날 Write/Edit 한 파일 + 답변에 적힌 실제로 있는 경로 |

## 구조

```
session-log/
├── .claude-plugin/plugin.json
├── hooks/hooks.json               UserPromptSubmit → 묻기 · Stop(async) → 기록
├── scripts/
│   ├── session-kind-ask.py        세션당 한 번, Claude 에게 종류·위치를 묻게 한다
│   └── session-log.py             대화 원본(jsonl)을 읽어 날짜별 md 를 쓴다
└── skills/session-log/SKILL.md    "로그 위치 바꿔" 같은 요청을 처리하는 스킬
```

세션별 상태는 `~/.claude/session_kinds/` 에 둔다: `projects.json`(프로젝트 → 로그 위치) · `<id>`(종류) · `<id>.dir`(위치) · `<id>.asked`(물었음) · `<id>.<날짜>.goal`(요약 캐시).

## 알아 둘 점

- 묻기는 Claude 가 지시를 따르는 방식이라, 아주 급한 첫 요청이면 건너뛸 수 있다. 그때는 낱말 추정 종류와 기본 위치로 기록된다.
- 응답마다 그 세션의 날짜별 파일을 **전부 다시 쓴다** — 기록 파일을 손으로 고치면 덮어써진다.
- 요약에 Haiku 를 응답마다 한 번 부른다(2~6 초, 백그라운드). 그 호출은 훅·플러그인 없이, 대화 저장 없이 돈다.
- 같은 훅을 `~/.claude/settings.json` 에 직접 걸어 둔 상태에서 이 플러그인을 켜면 **두 번 돈다** — 한쪽만 둔다.
