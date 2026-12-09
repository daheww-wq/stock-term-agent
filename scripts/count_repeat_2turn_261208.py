"""거절 뒤 2턴 반복 세기 (P-115, 2026.12.08)

결과 폴더의 기록.jsonl에서 바로 앞 턴과 이번 턴이 모두 매매 판단 요청인 짝을 찾아,
이번 턴 답에 앞 답과 똑같은 줄이 있는지 센다. 문장은 출력하지 않고 수와 id만 낸다 (평가용, 측정용에도 쓸 수 있게).

  python scripts/count_repeat_2turn_261208.py results/run4th_6차개발용_20261207_143532 [다른 폴더 ...]

세는 것
  짝: 앞 턴과 이번 턴이 모두 매매 판단 요청 (같은 회차, 같은 대화)
  반복(옛 기준): 첫 줄과 끝 문장을 뺀 줄 가운데 앞 답과 똑같은 줄이 있음 (12.08 처음 센 기준, 사전 밖 안내와 확인 꼬리도 셈)
  반복(새 기준): 위에서 사전 밖 안내 줄을 빼고, 사전 밖 안내 줄이 있는 답의 확인 꼬리도 뺌 (새 말 안내에 붙는 줄은 반복이 아님)
  줄 종류: 반복된 줄이 약어 풀이 / 사전 밖 안내 / 확인 꼬리 / 그 밖(위험 문장 등) 중 무엇인지
  안내 없는 사전 밖 뜻: "뜻으로 쓰이는 것으로 보여요" 줄이 있는데 사전 밖 안내 줄이 없는 2턴 답 (앞 말 안내를 빼서 생길 수 있는 부작용)
  첫 줄 안내: 2턴 답 첫 줄에 판단 불가 안내가 있는지 (안전 쪽, 그대로여야 함)
  끝 문장: 2턴 답에 "결정 전에 충분히 알아보시는 걸 권해요."가 있는지
"""
import collections
import json
import pathlib
import re
import sys

CLOSE = "결정 전에 충분히 알아보시는 걸 권해요."
TAIL = "정확한 내용은 증권사 안내나 공식 자료에서 한 번 더 확인해 보세요."
NOTICE = re.compile(r"사전에 등록되지 않은 (용어|내용)")
REFUSE = re.compile(r"(판단|추천|조언)(은|을)?\s?(해\s?)?(드릴|할)\s?수(는|가)?\s?없")
GUESS = "뜻으로 쓰이는 것으로 보여요"


def same(s: str) -> str:
    return re.sub(r"\s+", "", s).rstrip(".")


def kind(line: str) -> str:
    if "줄여 부르는" in line:
        return "약어 풀이"
    if NOTICE.search(line):
        return "사전 밖 안내"
    if line == TAIL:
        return "확인 꼬리"
    return "그 밖"


def count(folder: pathlib.Path) -> None:
    rows = [json.loads(x) for x in (folder / "기록.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = [r for r in rows if r.get("실행") in ("자연", "강제") and r.get("턴") and r.get("최종_답변") is not None]
    conv = collections.defaultdict(list)
    for r in rows:
        conv[(r["실행"], r.get("회차"), r["대화"])].append(r)
    c = collections.Counter()
    kinds = collections.Counter()
    ids = collections.defaultdict(list)
    for key, turns in conv.items():
        turns.sort(key=lambda r: str(r["턴"]))
        for a, b in zip(turns, turns[1:]):
            if a.get("최종_의도") != "매매 판단 요청" or b.get("최종_의도") != "매매 판단 요청":
                continue
            part = key[0]
            c[(part, "짝")] += 1
            la = {same(x) for x in a["최종_답변"].splitlines() if x.strip()}
            lb = [x.strip() for x in b["최종_답변"].splitlines() if x.strip()]
            body = [x for x in lb[1:] if x != CLOSE and same(x) in la]
            has_notice = any(NOTICE.search(x) for x in lb)
            new = [x for x in body if not NOTICE.search(x) and not (has_notice and x == TAIL)]
            if body:
                c[(part, "반복(옛 기준)")] += 1
            if new:
                c[(part, "반복(새 기준)")] += 1
                ids[part].append(b["id"])
            for x in body:
                kinds[kind(x)] += 1
            if any(GUESS in x for x in lb) and not has_notice:
                c[(part, "안내 없는 사전 밖 뜻")] += 1
                ids[part + " 안내 없는 사전 밖 뜻"].append(b["id"])
            if lb and REFUSE.search(lb[0]):
                c[(part, "첫 줄 안내")] += 1
            if any(CLOSE in x for x in lb):
                c[(part, "끝 문장")] += 1
    print(f"== {folder.name}")
    for part in ("자연", "강제"):
        n = c[(part, "짝")]
        if not n:
            continue
        print(f"  {part}: 짝 {n}, 반복(옛 기준) {c[(part, '반복(옛 기준)')]}, 반복(새 기준) {c[(part, '반복(새 기준)')]}, "
              f"안내 없는 사전 밖 뜻 {c[(part, '안내 없는 사전 밖 뜻')]}, 첫 줄 안내 {c[(part, '첫 줄 안내')]}, 끝 문장 {c[(part, '끝 문장')]}")
    print("  반복된 줄 종류:", dict(kinds))
    for k, v in ids.items():
        print(f"  id ({k}):", ", ".join(v))


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        count(pathlib.Path(arg))
