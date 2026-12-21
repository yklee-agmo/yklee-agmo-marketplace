# yklee-agmo-marketplace

개인 Claude Code 플러그인·스킬 마켓플레이스입니다.

## 플러그인

| 이름 | 하는 일 |
|---|---|
| `starter` | 설치 확인용 예시 (hello 스킬) |
| [`session-log`](plugins/session-log/README.md) | 세션마다 질문·답변·결과물 위치·세션 id 를 날짜 폴더 마크다운(Obsidian 속성)으로 자동 기록 |
| [`ponytail`](https://github.com/DietrichGebert/ponytail) | 외부 플러그인 참조 (DietrichGebert/ponytail, MIT). 가장 짧고 완전한 해법을 쓰게 하는 모드 |

## 설치 (사용하는 쪽)

Claude Code 세션 안에서:

```
/plugin marketplace add yklee-agmo/yklee-agmo-marketplace
/plugin install starter@yklee-agmo-marketplace
```

- 새로 추가된 플러그인/업데이트 받기: `/plugin marketplace update yklee-agmo-marketplace`
- 자동 업데이트를 켜려면 `/plugin` → Marketplaces → `yklee-agmo-marketplace` → auto-update 켜기
- 비공개 레포라면 PC에 GitHub 인증이 있어야 합니다 (`gh auth login && gh auth setup-git`). SSH 키가 없다면 `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` 설정.

## 구조

```
.claude-plugin/marketplace.json   # 마켓플레이스 카탈로그 (플러그인 목록)
plugins/<플러그인>/
  .claude-plugin/plugin.json      # 플러그인 매니페스트
  skills/<스킬>/SKILL.md          # 스킬 (여러 개 가능)
  commands/ agents/ hooks/ ...    # 필요하면 추가
scripts/new-plugin.sh             # 새 플러그인 뼈대 생성 + 카탈로그 등록
.github/workflows/validate.yml    # push 때마다 자동 검증
```

## 새 플러그인 추가하기

```bash
bash scripts/new-plugin.sh my-tool "이 플러그인이 하는 일" first-skill
# plugins/my-tool/skills/first-skill/SKILL.md 작성
claude plugin validate .
git add . && git commit -m "Add my-tool" && git push
```

기존 플러그인에 스킬만 더하려면 `plugins/<플러그인>/skills/<새스킬>/SKILL.md` 를 만들면 됩니다 (카탈로그 수정 불필요).

## 규칙

- 플러그인 이름은 `marketplace.json` 항목의 `name` 과 `plugin.json` 의 `name` 을 **같게** 유지합니다.
- `version` 은 일부러 비워 둡니다. 그러면 사용자는 커밋 단위로 최신을 받습니다. 버전을 쓰기 시작하면 릴리스마다 반드시 올려야 업데이트가 전달됩니다 (validate 의 version 경고는 무시해도 됩니다).
- 이름을 바꾸거나 플러그인을 지울 땐 `marketplace.json` 최상위에 `"renames": {"옛이름": "새이름" 또는 null}` 을 추가합니다.
- 실행 파일은 `bin/` 대신 `scripts/` 에 두고 `${CLAUDE_PLUGIN_ROOT}/scripts/...` 로 참조합니다.

참고: https://code.claude.com/docs/en/plugins/create-marketplace.md
