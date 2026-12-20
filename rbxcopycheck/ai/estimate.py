"""AI 답변에서 추정 복제율 줄을 읽고 본문에서 떼어 낸다."""
import re

# 모델은 시킨 형식 대신 '**AI_ESTIMATE:** 85'처럼 꾸며서 답하기도 한다
_LINE_RE = re.compile(r"^[ \t>*_`#-]*AI_ESTIMATE[ \t*_`]*[::][ \t*_`]*(?!<?0[ \t]*~[ \t]*100)<?(?:약[ \t]*)?(\d+)[^\n]*\n?", re.M)


def split_estimate(text):
    """(추정 복제율 0~100 또는 None, 그 줄을 뺀 본문)"""
    text = text or ""
    m = _LINE_RE.search(text)
    if not m:
        return None, text
    return min(100, int(m.group(1))), (text[:m.start()] + text[m.end():]).strip()
