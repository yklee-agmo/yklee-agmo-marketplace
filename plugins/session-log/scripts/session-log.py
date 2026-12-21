#!/usr/bin/env python3
"""Stop 훅: 세션 기록(질문·답변·결과물 위치·세션 id)을 <로그위치>/YYYYMMDD/<테스크종류>_<세션id>.md 로 남긴다.
매 응답 끝마다 같은 파일을 덮어쓰므로 세션이 끝난 시점의 내용이 최종본이다."""
import json, os, re, subprocess, sys
from datetime import datetime

LOG_DIR = os.path.expanduser(os.environ.get("SESSION_LOG_DIR", "~/session_logs"))  # 프로젝트 위치가 없을 때
KIND_DIR = os.path.expanduser("~/.claude/session_kinds")  # session-kind-ask.py 가 물어 받은 이름을 둔다
# 첫 질문에 먼저 걸리는 낱말로 종류를 정한다(위에서부터).
KINDS = [
    ("문서", ["문서", "정리", "보고", "노션", "notion", "readme"]),
    ("설정", ["훅", "hook", "설정", "settings", "스킬", "플러그인"]),
    ("버그", ["버그", "오류", "에러", "error", "고쳐", "fix"]),
    ("시험", ["테스트", "시험", "test", "검증"]),
    ("분석", ["분석", "비교", "채점", "원인"]),
    ("빌드", ["빌드", "build", "배포", "deploy"]),
    ("기능", ["만들어", "추가", "구현", "기능"]),
]
PROJ_MAP = os.path.join(KIND_DIR, "projects.json")  # 프로젝트(git 최상위) → 로그 위치


def project_of(cwd):
    """cwd 의 git 최상위 폴더, git 이 아니면 cwd 그대로."""
    try:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else cwd
    except (OSError, subprocess.TimeoutExpired):
        return cwd


def proj_map():
    try:
        return json.load(open(PROJ_MAP, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
PATH_RE = re.compile(r"(?:~|/home|/Users|/mnt|/tmp|/data)/[^\s`'\"()<>|,]+")


def kind_of(text):
    t = text.lower()
    for name, words in KINDS:
        if any(w.lower() in t for w in words):
            return name
    return "일반"


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")


def _branch_override(sid):
    """session_kinds/<id>.branch 가 있으면 그 브랜치를 적는다(세션이 연 폴더의 브랜치와 실제 작업 판이 다를 때)."""
    p = os.path.join(KIND_DIR, sid + ".branch")
    return open(p, encoding="utf-8").read().strip() if os.path.isfile(p) else ""


def goal_of(sid, day, qs):
    """그날 질문들로 목표 한 줄을 만든다(haiku). 질문 수가 그대로면 저장해 둔 값을 쓴다."""
    cache = os.path.join(KIND_DIR, f"{sid}.{day}.goal")
    try:
        c = json.load(open(cache, encoding="utf-8"))
        if c.get("n") == len(qs) and c.get("goal"):
            return c["goal"]
    except (OSError, ValueError):
        pass
    listing = "\n".join(f"{i}) {q[:300]}" for i, q in enumerate(qs, 1))[-6000:]
    prompt = ("아래는 한 작업 세션에서 사용자가 한 질문들이다. 이 세션의 목표를 한국어 한 줄(50자 이내)로 요약하라. "
              "'이 세션은' 같은 주어 없이 명사형으로 끝내라(예: 로그인 오류 수정과 회귀 테스트 추가). "
              "머리말·따옴표·마크다운 없이 요약문만 출력하라.\n\n" + listing)
    try:
        r = subprocess.run(["claude", "-p", "--model", "haiku", "--no-session-persistence", "--setting-sources", "", "--tools", ""],
                           input=prompt, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "SESSION_LOG_SKIP": "1"}, cwd=KIND_DIR)
        goal = re.sub(r"^\W*(세션\s*)?(목표|요약)\s*[:：]\s*", "", r.stdout.strip().splitlines()[-1]).strip(" *\"'") if r.returncode == 0 and r.stdout.strip() else ""
    except (OSError, subprocess.TimeoutExpired):
        goal = ""
    if not goal:
        return qs[0].splitlines()[0][:80]  # 실패하면 첫 질문, 저장하지 않아 다음에 다시 시도한다
    json.dump({"n": len(qs), "goal": goal}, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    return goal


def main():
    if os.environ.get("SESSION_LOG_SKIP"):  # 요약용 claude -p 가 다시 이 훅을 부르지 않게
        return
    hook = json.load(sys.stdin)
    sid, tpath = hook.get("session_id", "unknown"), hook.get("transcript_path", "")
    if not os.path.isfile(tpath):
        return
    turns, first_ts, branch, cwd = [], None, "", ""
    for line in open(tpath, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("isSidechain"):
            continue
        msg = d.get("message") or {}
        content = msg.get("content")
        if d.get("type") == "user" and not d.get("isMeta"):
            if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                continue
            q = text_of(content or "").strip()
            if not q or q.startswith("<local-command") or q.startswith("<system-reminder>"):
                continue
            first_ts = first_ts or d.get("timestamp")
            cwd = cwd or d.get("cwd", "")  # 세션을 연 폴더(훅의 cwd 는 셸이 옮겨 다닌 곳일 수 있다)
            branch = d.get("gitBranch", branch)
            turns.append({"q": q, "ts": d.get("timestamp", ""), "a": "", "files": []})
        elif d.get("type") == "assistant" and turns and isinstance(content, list):
            for b in content:
                if b.get("type") == "text" and b.get("text", "").strip():
                    turns[-1]["a"] = b["text"].strip()  # 그 턴의 마지막 글이 답변
                elif b.get("type") == "tool_use" and b.get("name") in ("Write", "Edit", "NotebookEdit"):
                    p = (b.get("input") or {}).get("file_path") or (b.get("input") or {}).get("notebook_path")
                    if p and p not in turns[-1]["files"]:
                        turns[-1]["files"].append(p)
    if not turns:
        return

    def local(ts):
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
        except ValueError:
            return datetime.now().astimezone()

    df = os.path.join(KIND_DIR, sid + ".dir")  # 사용자가 고른 로그 위치, 없으면 LOG_DIR
    base = open(df, encoding="utf-8").read().strip() if os.path.isfile(df) else ""
    proj = project_of(cwd or hook.get("cwd", "") or os.getcwd())
    pm = proj_map()
    if base and pm.get(proj) != base:  # 이 세션에서 고른 위치가 이 프로젝트의 기본이 된다
        pm[proj] = base
        json.dump(pm, open(PROJ_MAP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    root = os.path.expanduser(base or pm.get(proj) or LOG_DIR)
    kind = kind_of(turns[0]["q"])  # 이름을 아직 못 받았을 때의 대체값
    kf = os.path.join(KIND_DIR, sid)
    if os.path.isfile(kf):
        kind = re.sub(r"[\\/\s]+", "_", open(kf, encoding="utf-8").read().strip()) or kind
    cwd = cwd or hook.get("cwd", "")
    q = lambda v: json.dumps(v, ensure_ascii=False)  # JSON 문자열은 그대로 올바른 YAML 값이다
    name = f"{kind}_{sid}"

    for i, t in enumerate(turns, 1):
        t["i"], t["dt"] = i, local(t["ts"])
        for p in PATH_RE.findall(t["a"]):  # 답변에 적힌 경로 중 실제로 있는 것도 결과물로 친다
            p = p.rstrip(".:;")
            if os.path.exists(os.path.expanduser(p)) and p not in t["files"]:
                t["files"].append(p)
    days = {}
    for t in turns:  # 질문한 날짜별로 나눈다 — 일일기록이라 그날 폴더에 그날 질문만 둔다
        days.setdefault(t["dt"].strftime("%Y%m%d"), []).append(t)

    for day, dts in days.items():
        out_dir = os.path.join(root, day)
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, name + ".md")
        for old in os.listdir(out_dir):  # 이름이 나중에 정해졌으면 대체값으로 쓴 파일을 지운다
            if old.endswith(f"_{sid}.md") and old != os.path.basename(out):
                os.remove(os.path.join(out_dir, old))
        files = []
        for t in dts:
            files += [p for p in t["files"] if p not in files and not p.startswith(os.path.join(root, ""))]  # 기록 파일 자신은 뺀다
        others = [f'"[[{d}/{name}|{d[:4]}-{d[4:6]}-{d[6:]}]]"' for d in days if d != day]
        first, last = dts[0], dts[-1]
        goal = goal_of(sid, day, [t["q"] for t in dts])
        lines = [
            "---",
            f"종류: {q(kind)}",
            f"요약: {q(goal)}",
            f"날짜: {first['dt']:%Y-%m-%d}",
            f"시작: {first['dt']:%Y-%m-%dT%H:%M}",
            f"갱신: {last['dt']:%Y-%m-%dT%H:%M}",
            f"질문수: {len(dts)}",
            f"세션질문: {first['i']}~{last['i']} / {len(turns)}",
            f"프로젝트: {q(os.path.basename(cwd.rstrip('/')))}",
            f"브랜치: {q(_branch_override(sid) or branch)}",
            f"작업폴더: {q(cwd)}",
            f"세션id: {q(sid)}",
            f"이어하기: {q('claude --resume ' + sid)}",
            f"대화원본: {q(tpath)}",
            "다른날:" + ("".join(f"\n  - {o}" for o in others) if others else " []"),
            "결과물:" + ("".join(f"\n  - {q(p)}" for p in files) if files else " []"),
            "tags:",
            "  - 세션기록",
            f"  - {q(kind)}",
            "---",
            "",
            f"# {kind} — {goal}",
            "",
            "## 결과물 위치",
            *([f"- `{p}`" for p in files] or ["- (없음)"]),
            "",
            "## 질문과 답변",
        ]
        for t in reversed(dts):  # 최신 질문이 맨 위
            if t is not last:
                lines += ["", "---"]  # 앞에 빈 줄이 있어야 제목(setext)이 아니라 구분선이 된다
            lines += ["", f"### {t['i']}. 질문 ({t['dt']:%H:%M})", "", t["q"], "", "**답변**", "", t["a"] or "(답변 없음)"]
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # 훅 실패가 세션을 막지 않게 한다
        print(f"session-log: {e}", file=sys.stderr)
