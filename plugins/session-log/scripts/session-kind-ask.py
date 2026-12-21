#!/usr/bin/env python3
"""UserPromptSubmit 훅: 세션마다 한 번, Claude 에게 테스크 종류 이름과 로그 위치를 사용자에게 묻게 한다.
받은 이름은 ~/.claude/session_kinds/<세션id> 에 저장되고 session-log.py 가 파일 이름에 쓴다."""
import json, os, sys

KIND_DIR = os.path.expanduser("~/.claude/session_kinds")

if os.environ.get("SESSION_LOG_SKIP"):
    sys.exit(0)
hook = json.load(sys.stdin)
sid = hook.get("session_id")
if not sid:
    sys.exit(0)
os.makedirs(KIND_DIR, exist_ok=True)
kf, asked, df = (os.path.join(KIND_DIR, sid + x) for x in ("", ".asked", ".dir"))
if os.path.exists(kf) or os.path.exists(asked):
    sys.exit(0)
open(asked, "w").close()  # 한 번만 묻는다



def used(suffix):
    """전에 쓴 값을 최근 것부터."""
    out = []
    files = [f for f in os.listdir(KIND_DIR) if (f.endswith(suffix) if suffix else "." not in f)]
    for f in sorted(files, key=lambda f: -os.path.getmtime(os.path.join(KIND_DIR, f))):
        v = open(os.path.join(KIND_DIR, f), encoding="utf-8").read().strip()
        if v and v not in out:
            out.append(v)
    return out[:6]


DEFAULT_DIR = os.environ.get("SESSION_LOG_DIR", "~/session_logs")  # settings.json 의 env 로 정한다
names = used("")
dirs = [DEFAULT_DIR] + [d for d in used(".dir") if d != DEFAULT_DIR]
hint = f" 전에 쓴 이름: {', '.join(names)}." if names else ""

msg = (f"[세션 기록 훅] 이 세션(id {sid})의 기록 설정이 아직 없다. 요청 작업을 시작하기 전에 AskUserQuestion 한 번에 질문 두 개를 물어라: "
       f"① '이 세션의 테스크 종류 이름' (질문 내용에 맞는 후보 2~4개, 짧은 한국어 낱말){hint} "
       f"② '세션 로그를 둘 위치' (첫 후보가 기본·추천, 후보: {', '.join(dirs)}; 그 아래에 연월일 폴더가 자동으로 생긴다). "
       f"답을 받으면 `printf '%s' '<이름>' > {kf}` 와 `printf '%s' '<위치>' > {df}` 로 저장하고 바로 원래 요청을 이어 하라. "
       f"이 질문은 세션당 한 번뿐이다.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": msg}}, ensure_ascii=False))
