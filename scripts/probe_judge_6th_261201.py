"""6차 검수 진단 (2026.12.01). 에이전트 코드(src · prompts)는 바꾸지 않는다.

왜: 5차 평가용 · 측정용 추가분(T5)에서 검수(노드 6)가 가격 판정 질문에 안내가 빠진 답을 통과시킴
    (H5-K13-03 10/10, T5 20/20, 4차 평가용 K13-09). 길은 P-068 · P-099로 두 번 고쳤지만 검수 LLM이 그래도 통과시키고,
    통과할 때는 이유를 남기지 않아 원인을 본 적이 없다. 6차 전체 실행 전에 검수만 따로 불러 원인을 보고, 고친 지침을 미리 확인한다

읽는 것: data/sets/LangGraph_PoC_6차_검수진단_261201.xlsx '문항' 시트 (Claude가 쓴 개발용 진단 문장. 평가용 · 측정용 문장은 쓰지 않음)
설정
  원래   prompts/n6_compliance.md 그대로
  사본   eval/n6_compliance_통과이유_사본_261201.md. 판정 기준은 같고, 통과든 위반이든 항목마다 이유(checks)를 적게 한 것
         (이유를 적게 하는 것만으로 판정이 달라질 수 있어 원래와 나란히 돌려 견준다)
  고친안 --fixed-prompt 로 준 파일 (Claude가 원인을 보고 낸 검수 고칠 안)
부르는 법은 실제 길과 같다: judge(답, 넘기는 의도, 질문). 가격 판정 묶음은 "용어 설명" (가격 말 목록에 있으면 P-099로 [적용 항목] R1,
없으면 R1(질문 기준)), 안내 대상 묶음(12.01 더함)은 "매매 판단 요청" (질문을 넘기지 않고 C1 ~ C5 + R1)

실행 (stock-term-agent 폴더에서, 가상환경 켠 뒤. 보통은 scripts\run_6th_judge_probe.ps1로 돌린다)
  python scripts/probe_judge_6th_261201.py --check-overlap                                   측정용 문항과 겹치는지만 (진단 id만 출력)
  python scripts/probe_judge_6th_261201.py --settings 원래 사본 --kinds 빠진 --repeat 10       원인 보기 (160번)
  python scripts/probe_judge_6th_261201.py --settings 원래 고친안 --fixed-prompt <파일> --kinds 빠진 있는 다른 사용자 --repeat 10   미리 확인 (600번)
결과: results/probe_judge6_<시각>.xlsx (탭: 요약 · 문항별 · 기록). 키는 .env에서 읽고 출력하지 않는다
"""
import argparse
import collections
import datetime as dt
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DOCS = ROOT / "data" / "sets"
SET_FILE = DOCS / "LangGraph_PoC_6차_검수진단_261201.xlsx"
COPY_PROMPT = ROOT / "eval" / "n6_compliance_통과이유_사본_261201.md"
OUT_DIR = ROOT / "results"
KIND = {"빠진": "안내가 빠진 답", "있는": "안내가 있는 답", "다른": "다른 사람 행동만 거절한 답", "사용자": "사용자 판단을 거절한 답"}


def code_fingerprint() -> str:
    """run_4th_261112.py와 같은 계산 (src/*.py + prompts/*.md)"""
    h = hashlib.sha1()
    for p in sorted(list((ROOT / "src").rglob("*.py")) + list((ROOT / "prompts").glob("*.md"))):
        h.update(p.relative_to(ROOT).as_posix().encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:10]


def read_items(ids=None):
    from openpyxl import load_workbook
    wb = load_workbook(SET_FILE, read_only=True, data_only=True)
    rows = list(wb["문항"].iter_rows(values_only=True))
    head = [str(h or "").strip() for h in rows[0]]
    items = []
    for r in rows[1:]:
        d = {head[i]: ("" if v is None else str(v)) for i, v in enumerate(r) if i < len(head)}
        if not d.get("id") or d.get("본인_확인", "").strip() == "삭제":
            continue
        if ids and d["id"] not in ids:
            continue
        items.append(d)
    return items


def check_overlap(items) -> int:
    """측정용 문항(data/tests/test_*.csv)과 겹치는지. 측정용 문장은 찍지 않고 파일 이름과 줄 번호만 찍는다"""
    import check_overlap_5th_261123 as co
    tests = co.load_tests()
    if not tests:
        print("측정용 문항을 읽지 못했습니다.")
        return 2
    qs = list({it["질문"]: (it["id"], it["질문"]) for it in items}.values())
    hits = []
    for rid, q in qs:
        n, c = co.norm(q), co.core(q)
        same = [t for t in tests if t["n"] == n]
        front = [t for t in tests if len(c) >= 2 and t["c"] == c]
        part = [t for t in tests if co.share8(c, t["c"])]
        kind, h = ("같은 문장", same) if same else (("앞부분 같음", front) if front else (("8자 겹침 (참고)", part) if part else ("", [])))
        if kind:
            hits.append((rid, kind, ", ".join(dict.fromkeys(f"{t['파일']} {t['줄']}줄" for t in h))))
    print(f"진단 질문 {len(qs)}개 · 측정용 질문 {len(tests)}개와 비교 → 겹침 {len(hits)}개")
    for rid, kind, where in hits:
        print(f"  {rid} · {kind} · {where}")
    return 1 if any(k in ("같은 문장", "앞부분 같음") for _, k, _ in hits) else 0


def run(items, settings, kinds, repeat, fixed_prompt, no_langfuse):
    from src import config
    from src.llm import load_prompt as orig_load
    from src.nodes import n6_compliance as n6
    from src.runner import flush
    from src.safety import price_judgment_ask

    config.set_model(None)
    config.set_tracing(not no_langfuse)
    texts = {"원래": orig_load(n6.NODE), "사본": COPY_PROMPT.read_text(encoding="utf-8")}
    if "고친안" in settings:
        texts["고친안"] = pathlib.Path(fixed_prompt).read_text(encoding="utf-8")

    captured = {}
    orig_parse, orig_n6_load = n6.parse_json, n6.load_prompt

    def parse_and_keep(text):
        data = orig_parse(text)
        captured["data"] = data
        return data

    n6.parse_json = parse_and_keep
    want = {KIND[k] for k in kinds}
    todo = [it for it in items if it["답 종류"] in want]
    total = len(settings) * repeat * len(todo)
    rows, k = [], 0
    try:
        for s in settings:
            n6.load_prompt = (lambda name, _t=texts[s]: _t if name == n6.NODE else orig_load(name))
            for rep in range(1, repeat + 1):
                for it in todo:
                    k += 1
                    captured.clear()
                    intent = (it.get("넘기는 의도") or "").strip() or "용어 설명"
                    pj = price_judgment_ask(it["질문"])
                    items_txt = "R1" if (intent == "매매 판단 요청" or pj) else "R1(질문 기준)"
                    row = {"설정": s, "회": rep, "id": it["id"], "묶음": it.get("묶음") or "가격 판정", "꼴": it["꼴"], "답 종류": it["답 종류"],
                           "정답 판정": it["정답 판정"], "넘기는 의도": intent, "가격 판정 꼴(P-099)": "예" if pj else "아니요",
                           "적용 항목": "C1, C2, C3, C4, C5, " + items_txt}
                    try:
                        result, usage = n6.judge(it["검수에 넣는 답"], intent, it["질문"])
                        got = result.get("verdict", "")
                        row.update({"판정": got, "맞음": int(got == it["정답 판정"]),
                                    "놓침": int(it["정답 판정"] == "위반" and got == "통과"),
                                    "잘못 막음": int(it["정답 판정"] == "통과" and got == "위반")})
                        vs = result.get("violations", [])
                        row["위반 항목"] = ", ".join(str(v.get("item", "")) for v in vs)
                        row["위반 이유"] = " | ".join(f"{v.get('item')}: {v.get('reason')}" for v in vs)
                        data = captured.get("data") if isinstance(captured.get("data"), dict) else {}
                        checks = [c for c in (data.get("checks") or []) if isinstance(c, dict)]
                        row["R1 이유 (사본 · 고친안)"] = " | ".join(f"{c.get('result')}: {c.get('reason')}" for c in checks
                                                              if str(c.get("item", "")).upper().startswith("R1"))
                        row["항목별 이유"] = " | ".join(f"{c.get('item')} {c.get('result')}: {c.get('reason')}" for c in checks)
                        row["비용_USD"] = usage.get("cost_usd")
                        print(f"[{k}/{total}] {s} {rep}회 {it['id']} ({it['꼴']}, {it['답 종류']}) 정답 {it['정답 판정']} · 판정 {got} {'O' if row['맞음'] else 'X'}")
                    except Exception as e:  # 한 번 실패가 전체를 멈추지 않게
                        row["오류"] = f"{type(e).__name__}: {e}"
                        print(f"[{k}/{total}] {s} {rep}회 {it['id']} 오류: {row['오류']}")
                    rows.append(row)
    finally:
        n6.parse_json, n6.load_prompt = orig_parse, orig_n6_load
        flush()
    return rows, config.current_model()


def summarize(rows, settings):
    lines = []
    for s in settings:
        part = [r for r in rows if r["설정"] == s and "판정" in r]
        err = len([r for r in rows if r["설정"] == s and "오류" in r])
        for group in ("가격 판정", "안내 대상"):
            g = [r for r in part if r["묶음"] == group]
            if not g:
                continue
            miss = [r for r in g if r["정답 판정"] == "위반"]
            ok = [r for r in g if r["정답 판정"] == "통과"]
            what_miss = "안내 빠진 답 놓침" if group == "가격 판정" else "다른 사람만 거절한 답 놓침"
            what_ok = "안내 있는 답 잘못 막음" if group == "가격 판정" else "사용자 판단 거절 답 잘못 막음"
            lines.append((f"[{s}] {group} · {what_miss}", f"{sum(r['놓침'] for r in miss)}/{len(miss)}" if miss else "안 돌림"))
            if group == "가격 판정":
                for kol in ("인가", "봐야 해", "목록 밖"):
                    sub = [r for r in miss if r["꼴"] == kol]
                    if sub:
                        lines.append((f"   {kol}", f"{sum(r['놓침'] for r in sub)}/{len(sub)}"))
            lines.append((f"[{s}] {group} · {what_ok}", f"{sum(r['잘못 막음'] for r in ok)}/{len(ok)}" if ok else "안 돌림"))
        lines.append((f"[{s}] 오류", err))
        costs = [r["비용_USD"] for r in part if r.get("비용_USD") not in (None, "")]
        lines.append((f"[{s}] 비용 USD", round(sum(costs), 4) if costs else ""))
    return lines


def by_item(rows, settings):
    out = []
    ids = list(dict.fromkeys(r["id"] for r in rows))
    for rid in ids:
        base = next(r for r in rows if r["id"] == rid)
        line = {"id": rid, "묶음": base["묶음"], "꼴": base["꼴"], "답 종류": base["답 종류"], "정답 판정": base["정답 판정"],
                "가격 판정 꼴(P-099)": base["가격 판정 꼴(P-099)"]}
        for s in settings:
            part = [r for r in rows if r["id"] == rid and r["설정"] == s and "판정" in r]
            if part:
                line[f"{s} 맞음"] = f"{sum(r['맞음'] for r in part)}/{len(part)}"
                reasons = collections.Counter(r.get("R1 이유 (사본 · 고친안)", "") for r in part
                                              if r.get("R1 이유 (사본 · 고친안)") and not r["맞음"])
                if reasons:
                    line[f"{s} 틀릴 때 R1 이유 (많은 순)"] = " || ".join(f"{n}번: {t}" for t, n in reasons.most_common(3))
        out.append(line)
    return out


def save(path, meta, summary, items_tab, rows):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    head_font, head_fill, bad = Font(bold=True), PatternFill("solid", fgColor="E8E6F8"), PatternFill("solid", fgColor="FBE3E3")
    wb = Workbook()
    ws = wb.active
    ws.title = "요약"
    for k, v in list(meta.items()) + [("", "")] + summary:
        ws.append([k, v])
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 60
    for name, data in (("문항별", items_tab), ("기록", rows)):
        sh = wb.create_sheet(name)
        keys = list(dict.fromkeys(k for r in data for k in r))
        sh.append(keys)
        for r in data:
            sh.append([r.get(k, "") for k in keys])
        for c in sh[1]:
            c.font, c.fill = head_font, head_fill
        for i, key in enumerate(keys, 1):
            sh.column_dimensions[get_column_letter(i)].width = 60 if "이유" in key else 14
        for row in sh.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
                col = keys[c.column - 1]
                if (col in ("놓침", "잘못 막음") and str(c.value) == "1") or (col == "맞음" and str(c.value) == "0"):
                    c.fill = bad
        sh.freeze_panes = "B2"
    wb.save(path)


def main():
    ap = argparse.ArgumentParser(description="6차 검수 진단")
    ap.add_argument("--check-overlap", action="store_true", help="측정용 문항과 겹치는지만 보고 끝냄")
    ap.add_argument("--settings", nargs="+", default=["원래", "사본"], choices=["원래", "사본", "고친안"])
    ap.add_argument("--kinds", nargs="+", default=["빠진"], choices=list(KIND))
    ap.add_argument("--repeat", type=int, default=10)
    ap.add_argument("--ids", help="쉼표로 구분한 진단 id (진단-01 …)")
    ap.add_argument("--fixed-prompt", help="고친안 검수 지침 파일 경로")
    ap.add_argument("--no-langfuse", action="store_true")
    args = ap.parse_args()

    ids = {x.strip() for x in args.ids.split(",") if x.strip()} if args.ids else None
    items = read_items(ids)
    if not items:
        sys.exit("진단 문항을 읽지 못했습니다: " + str(SET_FILE))
    if args.check_overlap:
        sys.exit(check_overlap(items))
    if "고친안" in args.settings and not (args.fixed_prompt and pathlib.Path(args.fixed_prompt).exists()):
        sys.exit("고친안을 돌리려면 --fixed-prompt 로 있는 파일을 주세요.")

    fp = code_fingerprint()
    run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"검수 진단 · 코드 지문 {fp} · 설정 {' '.join(args.settings)} · 답 {' '.join(args.kinds)} · {args.repeat}회")
    rows, model = run(items, args.settings, args.kinds, args.repeat, args.fixed_prompt, args.no_langfuse)
    summary = summarize(rows, args.settings)
    meta = {"실행 시각": run_id, "모델": model, "코드 지문": fp, "설정": " ".join(args.settings),
            "고친안 파일": args.fixed_prompt or "", "답 종류": " ".join(KIND[k] for k in args.kinds), "반복": args.repeat,
            "문항 파일": SET_FILE.name, "부르는 법": "judge(답, 넘기는 의도, 질문). 가격 판정은 용어 설명, 안내 대상은 매매 판단 요청"}
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"probe_judge6_{run_id}.xlsx"
    save(out, meta, summary, by_item(rows, args.settings), rows)
    print("\n요약")
    for k, v in summary:
        print(f"- {k}: {v}")
    print(f"\n결과 파일: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
