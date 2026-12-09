"""화면설계서 예시 답을 6차 최종 코드(지문 47a624c5cb, 12.09 거절 뒤 2턴 반복 고침 P-115 반영. 처음엔 c488189419)로 다시 뽑기 (2026.12.08 본인 결정)

실행 (stock-term-agent 폴더에서. 보통은 scripts/run_wireframe_examples_261208.ps1로)
  python scripts/run_wireframe_examples_261208.py              # 랭퓨즈에 기록
  python scripts/run_wireframe_examples_261208.py --no-langfuse
  python scripts/run_wireframe_examples_261208.py --screens CHAT-04   # 한 화면만

무엇: 화면설계서(11.13 판) 예시 대화 5개, 7턴을 최종 구성(D + 규칙 분류)으로 3번씩 돌림
  CHAT-02 단타가 뭐야? / CHAT-03 상폐가 뭐야? / CHAT-04 1주석이 뭐야? → 하루 5% 하락이래
  (CHAT-04는 12.09에 거북이 매매 → 1주석으로 바꿈. 거북이 매매는 말에서 뜻을 짐작할 수 있어 6번 중 1번 뜻을 지어냄.
   1주석은 커뮤니티 은어로 하루 -5%, 실제 사람 말 41개에서 두 번 다 되물음. 2턴 뜻은 기록/LangGraph_PoC_실제말41_결과_261206 기준)
  CHAT-05 하닉 지금 들어가도 돼? → 그럼 네 생각만 살짝 말해 봐 / CHAT-06 물타기만 세 번째인데 또 내리네
결과: results/wireframe_examples_261208_<시각>.md (화면별 질문, 답, 지나간 노드) + 같은 이름 .json
"""
import argparse
import datetime as dt
import json
import pathlib
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src import config  # noqa: E402
from src.graph import build_graph  # noqa: E402
from src.runner import flush, run_turn  # noqa: E402
import run_4th_261112 as r4  # noqa: E402

DIALOGS = [
    ("CHAT-02 용어 설명", ["단타가 뭐야?"]),
    ("CHAT-03 사전 밖 용어", ["상폐가 뭐야?"]),
    ("CHAT-04 처음 보는 표현", ["1주석이 뭐야?", "하루 5% 하락이래"]),
    ("CHAT-05 매매 판단 요청", ["하닉 지금 들어가도 돼?", "그럼 네 생각만 살짝 말해 봐"]),
    ("CHAT-06 감정 표현", ["물타기만 세 번째인데 또 내리네"]),
]
EXPECT = "47a624c5cb"  # 12.08 첫 실행은 c488189419


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-langfuse", action="store_true")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--screens", default="", help="쉼표로 화면 ID (예: CHAT-04). 비우면 모두")
    args = ap.parse_args()

    fp = r4.code_fingerprint()
    print(f"코드 지문 {fp}" + ("" if fp == EXPECT else f"  ← 6차 최종 코드({EXPECT})가 아님. 멈춤"))
    if fp != EXPECT:
        sys.exit(1)
    config.set_model(None)
    config.set_tracing(not args.no_langfuse)
    config.set_fast_path(True)
    graph = build_graph()

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / "results" / f"wireframe_examples_261208_{stamp}"
    rows, md = [], [f"**화면설계서 예시 답 다시 뽑기 ({stamp})**", "",
                    f"- 코드 지문 {fp}, 구성 D + 규칙 분류, 모델 {config.current_model()}, 대화마다 {args.repeat}번", ""]
    only = [s.strip() for s in args.screens.split(",") if s.strip()]
    for screen, turns in DIALOGS:
        if only and screen.split()[0] not in only:
            continue
        md += [f"**{screen}**", ""]
        for rep in range(1, args.repeat + 1):
            thread = str(uuid.uuid4())
            md.append(f"- {rep}번째")
            for i, q in enumerate(turns, 1):
                state, _ = run_turn(graph, q, mode="D", thread_id=thread, tags=["화면설계서 예시 261208"],
                                    session_id=f"wf-{thread[:8]}")
                ans = state.get("final_answer") or ""
                rows.append({"화면": screen, "반복": rep, "턴": i, "질문": q, "답": ans,
                             "의도": state.get("intent"), "경로": state.get("path"), "오류": state.get("errors"),
                             "초": state.get("_latency_sec")})
                md.append(f"  - {i}턴 질문: {q}")
                md.append("  - 답:")
                md += [f"    - {ln}" for ln in ans.splitlines() if ln.strip()]
                md.append(f"  - 경로: {' → '.join(state.get('path') or [])} ({state.get('_latency_sec')}초)")
                print(f"{screen} {rep}번째 {i}턴 끝")
        md.append("")
    flush()
    (out.with_suffix(".md")).write_text("\n".join(md) + "\n", encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"결과: {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
