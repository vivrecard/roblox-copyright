# Roblox 복제율 검사기 (RbxCopyCheck)

원작 게임을 무단 복제한 Roblox 게임을 찾아내는 데스크톱 프로그램입니다 (Windows, macOS).

> 개발 중입니다. 기능이 들어오는 대로 이 문서를 채웁니다.

## 만들려는 것

- 의심되는 게임 파일(`.rbxlx`)을 원작과 비교해 복제율(%)을 계산합니다.
- 이미 공개된 Roblox 게임을 원작의 공개 정보와 대조합니다.
- 결과를 "확인된 사실"과 "추정"으로 나누어 보여 줍니다.
- 직접 확인한 근거를 모아 제보 초안을 만들어 줍니다. 자동 제출은 하지 않습니다.

## 개발 환경

- Python 3.10 이상 (tkinter 포함)
- 선택 의존성: `pip install -r requirements.txt`
- 테스트: `pip install -r requirements-dev.txt` 후 `python -m pytest -q`

## 협업 규칙

브랜치, 커밋 메시지, 글쓰기 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)를 따릅니다.
