---
name: commit-convention
description: 이 저장소의 커밋 메시지, 브랜치 이름, PR 제목과 본문을 CONTRIBUTING.md 규칙에 맞게 작성하고 검사한다. 커밋하기 전, 브랜치를 만들기 전, PR 문구를 쓸 때 사용한다.
---

# commit-convention

커밋, 브랜치, PR 문구를 이 저장소의 규칙에 맞추는 절차입니다. 규칙의 원문은 `CONTRIBUTING.md`입니다.

## 절차

1. **변경 범위 확인**: `git status`와 `git diff --stat`으로 바뀐 파일을 봅니다. 서로 다른 목적의 변경이 섞여 있으면 커밋을 나눕니다.
2. **타입 고르기**: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `ci`, `build` 중 하나.
   - 테스트만 바뀌면 `test`, 동작 코드와 회귀 테스트가 함께 바뀌는 버그 수정은 `fix`.
3. **범위 고르기**: 바뀐 파일이 속한 패키지 폴더 이름(`engine`, `net`, `ui` 등). 여러 폴더에 걸치거나 저장소 전체면 생략.
4. **요약 쓰기**: `<타입>(<범위>): <요약>`
   - 한국어, 명사형 종결(`추가`, `수정`, `제거`, `정리`), 50자 이내, 마침표 없음.
5. **본문 쓰기**: 무엇을 왜 바꿨는지 1~3문장. 버그 수정이면 증상과 원인을 적습니다.
6. **출처 표기**: AI가 작성한 변경이면 본문 끝에 공동 작성자 줄을 넣습니다. 기능 담당은 `Co-Authored-By: Claude <noreply@anthropic.com>`, 디자인 및 검증 담당은 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. 커밋 작성자는 항상 사람 본인의 계정입니다.
7. **검사**: 아래 항목을 모두 통과해야 커밋합니다.

## 검사 항목

- [ ] 요약이 `^(feat|fix|test|docs|refactor|chore|ci|build)(\([a-z]+\))?: .{1,50}$` 형식인가
- [ ] 요약과 본문에 em dash(U+2014)와 가운데점(U+00B7)이 없는가
- [ ] `python -m pytest -q`가 통과하는가 (`tests/test_text_rules.py`가 파일 안의 금지 문자를 검사)
- [ ] 한 커밋에 한 가지 일만 들어 있는가
- [ ] 커밋 작성자가 사람 본인의 계정인가 (`Claude`가 아닌가)

## 브랜치 이름

`<타입>/<주제>` 형식, 영어 소문자와 하이픈. 예: `feat/engine`, `fix/review`, `docs/readme`

## PR 문구

- 제목: 커밋 요약과 같은 형식. 예: `test(engine): 분석 엔진 테스트 추가`
- 본문:

```
## 무엇을 했나
(2~3줄)

## 확인 방법
- python -m pytest -q 통과
- (직접 실행해 본 내용)

## 남은 일
(없으면 "없음")
```

## 하지 않는 것

- 푸시, PR 병합은 하지 않습니다. 사람이 GitHub Desktop과 웹에서 합니다.
- Squash and merge를 권하지 않습니다. 병합은 Create a merge commit입니다.
