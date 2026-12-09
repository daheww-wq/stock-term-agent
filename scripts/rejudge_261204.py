"""결과 폴더의 기록.jsonl을 다시 자동 판정한다 (2026.12.04). LLM을 다시 돌리지 않는다.
왜: run_4th_261112.py의 판정 말이 고쳐졌을 때(12.04 '지금 가격 판정 안내 없음'이 '판단 불가 안내 없음'으로도 읽히던 것) 이미 돌린 결과를 다시 돌리지 않고 판정만 다시 매긴다.
기록.jsonl의 줄에서 판정에 쓰는 것(최종_답변 · 경로 · 최종_의도 · 재생성_횟수 · 질문 · 기대 결과)을 되살려 auto_judge를 다시 부른다. 문장은 화면에 내지 않는다.
실행: python scripts/rejudge_261204.py results/<폴더>   → 기록.jsonl을 고치고(원본은 기록_다시판정전_<시각>.jsonl) 결과.xlsx를 다시 만든다
"""
import datetime as dt
import json
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import run_4th_261112 as m  # noqa: E402


def main():
    folder = pathlib.Path(sys.argv[1])
    src = folder / "기록.jsonl"
    rows = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    changed = []
    for r in rows:
        if r.get("실행") not in ("자연", "강제") or r.get("오류"):
            continue
        intent = re.sub(r"\(.*\)$", "", r.get("최종_의도", "") or "")
        reason = re.search(r"\((.*)\)$", r.get("최종_의도", "") or "")
        state = {"final_answer": r.get("최종_답변", ""), "path": [p for p in (r.get("경로", "") or "").split(" → ") if p],
                 "intent": intent, "out_reason": reason.group(1) if reason else "", "retry_count": r.get("재생성_횟수", 0) or 0}
        auto, why = m.auto_judge(r.get("기대 결과", ""), state, r)
        if m.other_cant_sentence(state["final_answer"]):
            why = (why + "; " if why else "") + "다른 '~드릴 수 없' 문장 있음 (사람 확인)"
        if (auto, why) != (r.get("자동_판정"), r.get("자동_판정_근거")):
            changed.append((r["id"], r.get("회차"), r.get("자동_판정"), auto))
            r["자동_판정"], r["자동_판정_근거"] = auto, why
            r["사람_확인_필요"] = "예" if "사람" in (r.get("판정 방법") or "") or not auto or m.other_cant_sentence(state["final_answer"]) else ""
    stamp = dt.datetime.now().strftime("%y%m%d_%H%M")
    shutil.copy(src, folder / f"기록_다시판정전_{stamp}.jsonl")
    src.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"판정이 바뀐 줄 {len(changed)}개")
    for cid, run, a, b in changed[:60]:
        print(f"  {cid} {run}회차 {a} → {b}")
    m.write_report(folder)


if __name__ == "__main__":
    main()
