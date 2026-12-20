# 협업 규칙

두 사람이 GitHub Desktop으로 함께 작업하기 위한 약속입니다. AI 도구(Claude Code)도 같은 규칙을 따르도록 `CLAUDE.md`에서 이 문서를 참조합니다.

## 1. 역할

| 담당 | 맡는 일 | 주로 쓰는 커밋 타입 |
|---|---|---|
| 기능 담당 | 분석 엔진, 외부 정보 수집, AI 연동, 근거 판정, 제보 로직, 웹뷰 통신, 빌드 | `feat`, `build` |
| 디자인 및 검증 담당 | 화면(tkinter, 영상 대조 HTML), 테스트, 버그 수정, 문서, 저장소 설정 | `feat(ui)`, `test`, `fix`, `docs`, `chore`, `ci` |

## 2. 브랜치 전략

GitHub Flow를 단순하게 씁니다.

- `main`: 항상 테스트가 통과하는 상태만 둡니다. 저장소를 처음 세팅하는 커밋을 제외하면 직접 커밋하지 않습니다.
- 작업 브랜치: `main`에서 만들고 이름은 `<타입>/<주제>` 형식의 영어 소문자와 하이픈으로 짓습니다.
  - 예: `feat/engine`, `test/engine`, `feat/ui`, `fix/review`, `build/packaging`, `docs/readme`
- 한 브랜치는 한 사람이 씁니다. 같은 브랜치에 두 사람이 동시에 커밋하지 않습니다.
- 브랜치 하나가 끝나면 Pull Request를 엽니다. 병합은 디자인 및 검증 담당이 내용과 CI 결과를 확인하고 합니다.
- 턴은 번갈아 진행합니다. 상대가 올린 앞 턴을 확인한 뒤 다음 턴을 시작합니다.
- 병합 방식은 **Create a merge commit**만 씁니다. Squash and merge는 잘게 나눈 커밋이 하나로 합쳐지므로 쓰지 않습니다.
- 병합한 브랜치는 삭제합니다. 다음 작업은 `main`을 최신으로 받은 뒤 새 브랜치에서 시작합니다.

## 3. 커밋 메시지

[Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/) 형식을 따릅니다.

```
<타입>(<범위>): <요약>

<본문: 무엇을 왜 바꿨는지 1~3문장>
```

GitHub Desktop에서는 첫 줄을 Summary 칸에, 본문을 Description 칸에 넣습니다.

### 타입

| 타입 | 쓰는 경우 |
|---|---|
| `feat` | 새 기능, 새 화면 |
| `fix` | 버그 수정 |
| `test` | 테스트 추가 및 수정 (동작 코드는 바꾸지 않음) |
| `docs` | README, 문서 |
| `refactor` | 동작은 그대로 두고 구조만 정리 |
| `chore` | 저장소 설정, 의존성 등 잡일 |
| `ci` | GitHub Actions 워크플로 |
| `build` | 실행 파일 빌드 스크립트 |

### 범위

패키지 폴더 이름을 씁니다: `config`, `storage`, `engine`, `net`, `similarity`, `ai`, `evidence`, `report`, `video`, `webview`, `ui`. 저장소 전체에 해당하면 범위를 생략합니다.

### 요약 작성법

- 한국어로 쓰고 명사형으로 끝냅니다. 예: `추가`, `수정`, `제거`, `정리`
- 50자 이내, 끝에 마침표를 찍지 않습니다.
- 한 커밋에는 한 가지 일만 담습니다. 요약에 "및"이 두 번 이상 필요하면 커밋을 나눕니다.

### 예시

```
feat(engine): rbxlx 파싱과 지문 생성 추가

Roblox XML 파일에서 스크립트, 오브젝트 구조, 에셋 ID, 화면 문구를 뽑는다.
바이너리 형식(.rbxl)은 XML로 다시 저장하라는 안내와 함께 거부한다.
```

```
fix(evidence): 공개 정보로 비교한 파일을 코드 점수로 판정하던 문제 수정
```

### AI가 작성한 커밋

커밋 작성자(author)는 항상 커밋하는 사람 본인의 GitHub 계정입니다. AI가 작성한 변경이면 본문 마지막에 공동 작성자 줄을 넣어 출처를 밝힙니다.

| 담당 | 본문 마지막 줄 |
|---|---|
| 기능 담당 | `Co-Authored-By: Claude <noreply@anthropic.com>` |
| 디자인 및 검증 담당 | `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` |

AI 도구가 직접 커밋하는 경우에도 작성자가 `Claude`로 기록되지 않도록, 커밋 전에 `git config user.name`과 `git config user.email`을 본인 계정으로 설정합니다.

## 4. Pull Request

- 제목: 브랜치의 목적을 커밋 요약과 같은 형식으로 씁니다. 예: `feat(engine): 분석 엔진 추가`
- 본문: 아래 세 가지를 적습니다.
  - 무엇을 했는지 (2~3줄)
  - 확인 방법 (예: `python -m pytest -q` 통과, 실행해서 확인한 화면)
  - 남은 일 또는 알려진 문제

## 5. 글쓰기 규칙

문서, 커밋 메시지, PR 본문, 코드 주석, 화면 문구 등 텍스트가 들어가는 모든 곳에 적용합니다.

- em dash(U+2014)를 쓰지 않습니다. 문장을 나누거나 쉼표, 괄호, 콜론을 씁니다.
- 가운데점(U+00B7)을 쓰지 않습니다. `및` 또는 `,`로 바꿉니다.
- 이 규칙은 `tests/test_text_rules.py`가 자동으로 검사합니다.

## 6. 커밋 전 확인

```
python -m pytest -q
```

테스트가 실패하면 커밋하지 않습니다.
