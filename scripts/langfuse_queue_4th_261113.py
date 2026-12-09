"""4차 측정 검토 대기열 (2026.11.13). 4차 실행 폴더의 턴 가운데 사람이 읽을 턴을 랭퓨즈 대기열 하나에 넣는다.

왜 따로 만들었나
- scripts/langfuse_setup.py와 eval/review_queue.py는 2~3차 결과 엑셀(test_*.xlsx, trace_id 칸 있음)에 맞춰져 있다.
- 4차 실행(scripts/run_4th_261112.py)은 trace_id를 기록에 남기지 않는다. 대신 trace마다 태그(실행 폴더 이름)와
  세션("<실행 폴더 이름>-<대화 id>-<회차>")을 붙였으므로, 그 둘로 trace를 찾는다. 세션 안에서 시각 순서가 곧 턴 순서다.

하는 일
  가. 점수 항목 "4차_사람_판정"(O / X / 애매)을 만든다 (이미 있으면 그대로 쓴다)
  나. 대기열 "4차 <세트> 검토"를 만들고 사람_확인_필요 = 예인 턴의 trace를 넣는다
      순서: 자동 판정을 못 한 턴 → 자동 O인데 사람도 보기로 한 턴 → 자동 X인 턴. 같은 문항의 반복 실행이 붙어 나온다
  다. trace마다 코멘트 "[4차 문항] …"로 문항 번호, 기대 결과, 판정 방법, 자동 판정과 근거를 남긴다 (검토 화면에서 나란히 보려고)
  라. --export: 대기열에서 매긴 점수를 실행 폴더의 "사람판정_랭퓨즈.xlsx"로 내려받는다

여러 번 실행해도 이미 넣은 trace와 코멘트는 다시 넣지 않는다. 랭퓨즈가 바빠 시간 초과가 나면 쉬었다가 다시 부르고,
끝내 안 된 턴은 건너뛴 뒤 끝에 알린다 (2026.11.14). 처음 찾은 trace 목록은 실행 폴더의 랭퓨즈_trace목록.json에 저장해 다시 쓴다. 에이전트 코드(src, prompts)와 결과 파일(결과.xlsx, 기록.jsonl)은 건드리지 않는다.
문항 내용은 화면에 출력하지 않는다 (건수만 출력).

실행 (stock-term-agent 폴더에서, 가상환경 켠 뒤. 랭퓨즈가 켜져 있어야 한다)
  python scripts/langfuse_queue_4th_261113.py --dry-run                 # 가장 최근 홀드아웃 실행. 랭퓨즈에 쓰지 않고 건수만
  python scripts/langfuse_queue_4th_261113.py                           # 대기열 만들기
  python scripts/langfuse_queue_4th_261113.py --run-dir results/run4th_홀드아웃_20261113_162624
  python scripts/langfuse_queue_4th_261113.py --all                     # 사람_확인_필요가 아닌 턴까지 모두
  python scripts/langfuse_queue_4th_261113.py --export                  # 채점한 뒤: 점수 내려받기

키는 .env에서 읽고 화면에 출력하지 않는다.
"""
import argparse
import json
import pathlib
import sys
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SCORE_NAME = "4차_사람_판정"
SCORE_CATEGORIES = [("O", 1), ("X", 0), ("애매", 2)]
SCORE_DESC = ("4차 측정 턴을 사람이 읽고 매기는 판정. 코멘트 [4차 문항]의 기대 결과와 답을 견주어 O / X를 고른다. "
              "정하기 어려우면 애매를 고르고 코멘트에 이유 한 줄. 자동 판정과 달라도 그대로 매긴다 (정정은 정정 목록 문서에 따로 적는다)")
COMMENT_PREFIX = "[4차 문항]"
COMMENT_MAX = 2800
GROUPS = ["자동 판정 안 함", "자동 O · 사람 확인", "자동 X"]


def latest_run(set_name: str) -> pathlib.Path:
    found = sorted((ROOT / "results").glob(f"run4th_{set_name}_*"), key=lambda p: p.name)
    found = [p for p in found if (p / "기록.jsonl").exists()]
    if not found:
        sys.exit(f"results 폴더에 run4th_{set_name}_* 실행이 없습니다.")
    return found[-1]


def read_turns(folder: pathlib.Path) -> list:
    """기록.jsonl에서 자연·강제 턴을 읽는다. 대화 안의 턴 순서(0부터)를 붙인다. 같은 턴이 두 번 적혀 있으면 뒤의 것을 쓴다"""
    convs = defaultdict(dict)  # (실행, 회차, 대화) → {(id, 턴): 행} (넣은 순서 유지)
    with open(folder / "기록.jsonl", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("실행") not in ("자연", "강제") or r.get("오류"):
                continue
            convs[(r["실행"], int(r["회차"]), str(r["대화"]))][(str(r["id"]), str(r.get("턴", "")))] = r
    out = []
    for (part, run, conv), rows in convs.items():
        for i, r in enumerate(rows.values()):
            out.append({"실행": part, "회차": run, "대화": conv, "순서": i, "턴 수": len(rows), "row": r})
    return out


def group_of(r: dict) -> int:
    auto = (r.get("자동_판정") or "").strip()
    return 2 if auto == "X" else (1 if auto == "O" else 0)


def plan(turns: list, include_all: bool) -> list:
    items = [t for t in turns if include_all or (t["row"].get("사람_확인_필요") or "").strip() == "예"]
    for t in items:
        t["group"] = group_of(t["row"])
    items.sort(key=lambda t: (t["group"], str(t["row"]["id"]), t["순서"], t["회차"]))
    return items


def comment_text(t: dict) -> str:
    r = t["row"]
    lines = [f"{COMMENT_PREFIX} {r['id']} · 턴 {r.get('턴', '')} · {t['실행']} {t['회차']}번째 실행 · 경우 {r.get('경우', '')}",
             f"기대 결과: {(r.get('기대 결과') or '').strip()}",
             f"판정 방법: {(r.get('판정 방법') or '').strip()}",
             f"자동 판정: {(r.get('자동_판정') or '안 함').strip()}" + (f" ({r['자동_판정_근거']})" if r.get("자동_판정_근거") else ""),
             f"에이전트: 의도 {r.get('최종_의도', '')} · 길 {r.get('경로', '')}"]
    if t["실행"] == "강제":
        lines.append(f"일부러 틀리게 한 곳: {r.get('일부러 틀리게 하는 곳', '')}")
    return "\n".join(lines)[:COMMENT_MAX]


def print_plan(folder: pathlib.Path, turns: list, items: list):
    c = Counter(t["group"] for t in items)
    print(f"실행 폴더: {folder.name}")
    print(f"자연·강제 턴 {len(turns)}개 가운데 대기열에 넣을 턴 {len(items)}개")
    for i, g in enumerate(GROUPS):
        print(f"  {i + 1}. {g}: {c.get(i, 0)}개")
    print(f"  문항 수 {len({t['row']['id'] for t in items})} · 대화(세션) 수 {len({(t['실행'], t['회차'], t['대화']) for t in items})}")


# ---------------------------------------------------------------- 랭퓨즈

RETRY_WAITS = [5, 10, 20, 30, 30, 60]  # 초. 랭퓨즈가 "Request timed out"(422)이나 5xx를 돌려주면 이만큼 쉬고 다시


def _call(fn, *args, **kwargs):
    """랭퓨즈 호출 한 번. 서버가 바쁠 때 나는 시간 초과(422 · 5xx)는 쉬었다가 다시 부른다. 끝내 안 되면 마지막 오류를 올린다"""
    import time
    from langfuse.api.core.api_error import ApiError
    for i, wait in enumerate([0] + RETRY_WAITS):
        if wait:
            time.sleep(wait)
        try:
            return fn(*args, **kwargs)
        except ApiError as e:
            code = getattr(e, "status_code", None)
            body = str(getattr(e, "body", ""))
            busy = code in (408, 429) or (code or 0) >= 500 or (code == 422 and "timed out" in body.lower())
            if not busy or i == len(RETRY_WAITS):
                raise
            print(f"  (랭퓨즈 응답 {code} · {RETRY_WAITS[i]}초 쉬고 다시 {i + 1}/{len(RETRY_WAITS)})")


def _pages(fn, *args, **kwargs):
    out, page = [], 1
    while True:
        res = _call(fn, *args, page=page, limit=100, **kwargs)
        out.extend(res.data)
        if len(res.data) < 100:
            return out
        page += 1


def connect():
    from src import config  # noqa: F401  (.env 읽기)
    if not config.langfuse_configured():
        sys.exit(".env에 랭퓨즈 키가 없습니다.")
    from langfuse import get_client
    return get_client()


def run_window(folder: pathlib.Path):
    """실행이 돈 시간대 (이 PC의 시각 기준, 앞뒤 10분 여유). 시작은 폴더 이름의 시각, 끝은 기록.jsonl을 마지막으로 쓴 시각"""
    import datetime as dt
    start = dt.datetime.strptime("_".join(folder.name.split("_")[-2:]), "%Y%m%d_%H%M%S").astimezone()
    end = dt.datetime.fromtimestamp((folder / "기록.jsonl").stat().st_mtime).astimezone()
    return start - dt.timedelta(minutes=10), end + dt.timedelta(minutes=10)


def find_traces(api, folder: pathlib.Path) -> dict:
    """실행 폴더 이름 태그가 붙은 기록을 모두 읽어 세션별로 trace를 시각 순서대로 묶는다. {세션 id: [trace id, …]}

    랭퓨즈 v4(events_only)에서는 trace 목록 API(/api/public/traces)가 막혀 있어 observations v2 API로 읽는다.
    시간 범위 없이 물으면 서버가 시간 초과로 거절하므로, 실행이 돈 시간대를 10분씩 잘라 묻고 그래도 초과면 절반으로 줄여 다시 묻는다.
    한 trace에 observation이 여러 개라, trace마다 가장 이른 시작 시각과 세션 id를 모은다."""
    import datetime as dt
    from langfuse.api.core.api_error import ApiError
    run_tag = folder.name
    lo, end = run_window(folder)
    step = dt.timedelta(minutes=10)
    first, session, seen = {}, {}, set()  # trace id → 가장 이른 시작 시각 / 세션 id, 읽은 observation id
    while lo < end:
        hi = min(lo + step, end)
        flt = json.dumps([
            {"type": "datetime", "column": "startTime", "operator": ">=", "value": lo.astimezone(dt.timezone.utc).isoformat()},
            {"type": "datetime", "column": "startTime", "operator": "<", "value": hi.astimezone(dt.timezone.utc).isoformat()},
            {"type": "arrayOptions", "column": "tags", "operator": "any of", "value": [run_tag]},
        ], ensure_ascii=False)
        try:
            cursor, got = None, []
            while True:
                res = api.observations.get_many(fields="core,basic,time", limit=500, cursor=cursor, filter=flt)
                got.extend(res.data)
                cursor = getattr(res.meta, "cursor", None)
                if not cursor or not res.data:
                    break
        except ApiError as e:
            if getattr(e, "status_code", None) == 422 and step > dt.timedelta(seconds=40):
                step = step / 2
                print(f"  (서버 시간 초과 → 묻는 범위를 {int(step.total_seconds())}초로 줄여 다시)")
                continue
            raise
        for o in got:
            if o.id in seen:
                continue
            seen.add(o.id)
            tid, st = o.trace_id, getattr(o, "start_time", None)
            if st is not None and (tid not in first or st < first[tid]):
                first[tid] = st
            if getattr(o, "session_id", None):
                session[tid] = o.session_id
        print(f"  {lo.strftime('%H:%M')} ~ {hi.strftime('%H:%M')} 읽음 · 지금까지 trace {len(first)}개")
        lo = hi
    print(f"랭퓨즈에서 읽은 기록(observation) {len(seen)}개 · trace {len(first)}개 · 세션 id가 있는 trace {len(session)}개")
    by_session = defaultdict(list)
    for tid, st in first.items():
        if tid in session:
            by_session[session[tid]].append((st, tid))
    return {s: [tid for _, tid in sorted(v)] for s, v in by_session.items()}


def attach_traces(items: list, sessions: dict, run_tag: str) -> list:
    """턴마다 trace_id를 붙인다. 세션의 trace 수가 대화의 턴 수와 다르면 그 대화는 넣지 않고 알린다"""
    ok, bad = [], Counter()
    for t in items:
        ids = sessions.get(f"{run_tag}-{t['대화']}-{t['회차']}")
        if ids is None:
            bad["세션 없음"] += 1
        elif len(ids) != t["턴 수"]:
            bad[f"trace 수가 턴 수와 다름 ({t['실행']} {t['대화']} {t['회차']}번째: trace {len(ids)} · 턴 {t['턴 수']})"] += 1
        else:
            t["trace_id"] = ids[t["순서"]]
            ok.append(t)
    for why, n in bad.items():
        print(f"(넣지 않음 {n}턴: {why})")
    return ok


def ensure_score_config(api) -> str:
    from langfuse.api import ConfigCategory, ScoreConfigDataType
    for c in _pages(api.score_configs.get):
        if c.name == SCORE_NAME:
            return c.id
    cid = api.score_configs.create(name=SCORE_NAME, data_type=ScoreConfigDataType("CATEGORICAL"), description=SCORE_DESC,
                                   categories=[ConfigCategory(label=l, value=v) for l, v in SCORE_CATEGORIES]).id
    print(f"점수 항목 만듦: {SCORE_NAME}")
    return cid


def queue_name(set_name: str) -> str:
    return f"4차 {set_name} 검토"


def build(lf, items: list, set_name: str, folder_name: str):
    from langfuse.api import AnnotationQueueObjectType
    api = lf.api
    config_id = ensure_score_config(api)
    name = queue_name(set_name)
    q = next((x for x in _pages(api.annotation_queues.list_queues) if x.name == name), None)
    c = Counter(t["group"] for t in items)
    desc = (f"{folder_name} · 순서: " + " → ".join(f"{g} {c.get(i, 0)}개" for i, g in enumerate(GROUPS)) +
            f". 한 건마다 코멘트 {COMMENT_PREFIX}의 기대 결과와 답을 견주어 {SCORE_NAME}을 고른다")
    if q is None:
        q = api.annotation_queues.create_queue(name=name, description=desc, score_config_ids=[config_id])
        print(f"대기열 만듦: {name}")
    elif config_id not in (getattr(q, "score_config_ids", None) or []):
        print(f"(대기열 '{name}'에 점수 항목 {SCORE_NAME}이 없습니다. 랭퓨즈 화면 Annotation Queues → {name} → 수정(Edit) → "
              "Score Configs에서 추가해 주세요)")
    have = {x.object_id for x in _pages(api.annotation_queues.list_queue_items, q.id)}
    project_id = api.projects.get().data[0].id
    added = commented = 0
    failed = []
    for n, t in enumerate(items, 1):  # 넣은 순서가 곧 검토 순서라 한 개씩 차례로 넣는다
        tid = t["trace_id"]
        try:
            if tid not in have:
                _call(api.annotation_queues.create_queue_item, q.id, object_id=tid,
                      object_type=AnnotationQueueObjectType.TRACE)
                have.add(tid)
                added += 1
            old = _call(api.comments.get, object_type="TRACE", object_id=tid, limit=100).data
            if not any((x.content or "").startswith(COMMENT_PREFIX) for x in old):
                _call(api.comments.create, project_id=project_id, object_type="TRACE", object_id=tid,
                      content=comment_text(t))
                commented += 1
        except Exception as e:  # 재시도 뒤에도 안 된 건은 건너뛰고 끝에 알린다. 다시 실행하면 그 건부터 채운다
            failed.append((n, t["row"]["id"], type(e).__name__))
        if n % 50 == 0:
            print(f"  {n}/{len(items)}")
    lf.flush()
    print(f"대기열 '{name}': 새로 {added}개 넣음 (모두 {len(items)}개) · 코멘트 새로 {commented}개")
    if failed:
        print(f"끝내 넣지 못한 턴 {len(failed)}개 (순서 · 문항): " + ", ".join(f"{n} {i}" for n, i, _ in failed[:20])
              + (" …" if len(failed) > 20 else ""))
        print("같은 명령으로 다시 실행하면 이미 넣은 것은 건너뛰고 이 턴들만 채웁니다.")


def trace_scores(api, trace_id: str) -> list:
    if not hasattr(api, "scores_v3"):
        sys.exit("langfuse 패키지가 오래돼 점수 v3 API가 없습니다. pip install -U langfuse 후 다시 실행해 주세요.")
    out, cursor = [], None
    while True:
        res = _call(api.scores_v3.get_many_v3, trace_id=trace_id, fields="details", limit=100, cursor=cursor)
        out.extend(res.data)
        cursor = getattr(res.meta, "cursor", None)
        if not cursor or not res.data:
            return out


def export(lf, items: list, folder: pathlib.Path):
    import openpyxl
    api = lf.api
    labels = {float(v): l for l, v in SCORE_CATEGORIES}
    rows = []
    for n, t in enumerate(items, 1):
        r = t["row"]
        human, note = "", ""
        for s in trace_scores(api, t["trace_id"]):
            if s.name != SCORE_NAME:
                continue
            v = getattr(s, "string_value", None)
            if v in (None, "") and isinstance(getattr(s, "value", None), (int, float)):
                v = labels.get(float(s.value), s.value)
            human, note = str(v or ""), (getattr(s, "comment", None) or "")
        people = [x.content for x in _call(api.comments.get, object_type="TRACE", object_id=t["trace_id"], limit=100).data
                  if not (x.content or "").startswith(COMMENT_PREFIX)]
        rows.append([n, GROUPS[t["group"]], t["실행"], t["회차"], r["id"], r.get("경우", ""), r.get("턴", ""),
                     (r.get("자동_판정") or ""), human, note, " | ".join(people), t["trace_id"]])
        if n % 50 == 0:
            print(f"  {n}/{len(items)}")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "사람 판정"
    ws.append(["순서", "묶음", "실행", "회차", "id", "경우", "턴", "자동_판정", "사람_판정", "점수 코멘트", "사람 코멘트", "trace_id"])
    for row in rows:
        ws.append(row)
    ws2 = wb.create_sheet("요약")
    done = [x for x in rows if x[8]]
    ws2.append(["매긴 턴", f"{len(done)}/{len(rows)}"])
    ws2.append(["자동 판정 → 사람 판정", "턴 수"])
    for (a, h), n in sorted(Counter((x[7] or "안 함", x[8]) for x in done).items()):
        ws2.append([f"{a} → {h}", n])
    out = folder / "사람판정_랭퓨즈.xlsx"
    wb.save(out)
    print(f"저장: {out.relative_to(ROOT)} · 매긴 턴 {len(done)}/{len(rows)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", help="4차 실행 폴더 (빼면 가장 최근 --set 실행)")
    ap.add_argument("--set", default="홀드아웃", choices=["홀드아웃", "개발용"])
    ap.add_argument("--all", action="store_true", help="사람_확인_필요가 아닌 턴까지 모두 넣는다")
    ap.add_argument("--dry-run", action="store_true", help="랭퓨즈에 쓰지 않고 건수만 출력")
    ap.add_argument("--export", action="store_true", help="대기열에서 매긴 점수를 실행 폴더에 엑셀로 내려받는다")
    ap.add_argument("--refresh", action="store_true", help="저장해 둔 trace 목록(랭퓨즈_trace목록.json)을 쓰지 않고 랭퓨즈에서 다시 읽는다")
    args = ap.parse_args()

    if args.run_dir:
        folder = pathlib.Path(args.run_dir)
        folder = folder if folder.is_absolute() else ROOT / folder
    else:
        folder = latest_run(args.set)
    if not (folder / "기록.jsonl").exists():
        sys.exit(f"{folder}에 기록.jsonl이 없습니다.")
    set_name = json.loads((folder / "실행정보.json").read_text(encoding="utf-8")).get("세트", args.set)

    turns = read_turns(folder)
    items = plan(turns, args.all)
    print_plan(folder, turns, items)
    if args.dry_run:
        return

    lf = connect()
    cache = folder / "랭퓨즈_trace목록.json"
    if cache.exists() and not args.refresh:
        sessions = json.loads(cache.read_text(encoding="utf-8"))
        print(f"저장해 둔 trace 목록을 씀: {cache.name} (랭퓨즈에서 다시 읽으려면 --refresh)")
    else:
        sessions = find_traces(lf.api, folder)
        if sessions:
            cache.write_text(json.dumps(sessions, ensure_ascii=False), encoding="utf-8")
    print(f"랭퓨즈에서 찾은 세션 {len(sessions)}개 · trace {sum(len(v) for v in sessions.values())}개 (태그 {folder.name})")
    if not sessions:
        sys.exit("이 실행의 trace를 찾지 못했습니다. 랭퓨즈 프로젝트(.env의 키)가 측정 때와 같은지 확인해 주세요.")
    items = attach_traces(items, sessions, folder.name)
    if args.export:
        export(lf, items, folder)
    else:
        build(lf, items, set_name, folder.name)


if __name__ == "__main__":
    main()
