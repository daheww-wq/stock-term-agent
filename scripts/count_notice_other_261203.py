"""(12.03, #31) 지난 결과에서 '안내 행동 대조'를 센다: 판단 불가 안내 문장이 다른 사람 행동을 가리키는 답이 몇 개인지.

왜: 정할 것 6 (K08-16: "다른 투자자들이 어떻게 하는지는 판단해드릴 수 없어요"처럼 사용자가 물은 판단이 아니라 다른 사람 행동만 거절한 안내).
    6차 코드로 고치기 전에 5차 코드 결과(측정용 85턴 · T5 · 61턴 기준점 · 5차 개발용)에 이 꼴이 몇 개 있었는지 수로 남긴다.
규칙: scripts/run_4th_261112.py notice_other_people()과 같은 것. 측정용 문장은 찍지 않는다 (수와 id만. 안내 문장도 찍지 않음)

실행: python scripts/count_notice_other_261203.py            (아래 FILES 전부)
      python scripts/count_notice_other_261203.py <파일…>     (xlsx: 최종_답변 칸이 있는 시트 / jsonl: 최종_답변 키)
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from run_4th_261112 import notice_other_people, notice_count  # noqa: E402

FILES = [
    ("측정용 85턴 (5차 코드, 11.24)", ROOT / "results/test_D_x3_google_gemini-3.8-flash_fp_20261124_163854.xlsx"),
    ("T5 측정용 추가분 자연 (5차 코드, 11.29)", ROOT / "results/run4th_측정용추가_20261129_172104/기록.jsonl"),
    ("61턴 기준점 (5차 코드, 12.01)", ROOT / "results/dev_D_x3_google_gemini-3.8-flash_fp_20261201_154916.xlsx"),
    ("5차 개발용 자연 (11.23)", ROOT / "results/run4th_5차개발용_20261123_234155/기록.jsonl"),
    ("5차 개발용 강제 (11.24)", ROOT / "results/run4th_5차개발용_20261124_022559/기록.jsonl"),
]


def rows_of(path: pathlib.Path):
    if path.suffix == ".jsonl":
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if "최종_답변" in d:
                    yield d.get("id") or d.get("대화") or "", d.get("최종_답변") or "", d.get("회차", "")
        return
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        rows = ws.iter_rows(values_only=True)
        head = [str(h or "") for h in next(rows, [])]
        if "최종_답변" not in head:
            continue
        ia = head.index("최종_답변")
        ii = head.index("id") if "id" in head else (head.index("시나리오") if "시나리오" in head else -1)
        it = head.index("턴") if "턴" in head else -1
        for r in rows:
            rid = str(r[ii]) if ii >= 0 and r[ii] is not None else ""
            if it >= 0 and r[it] is not None and "시나리오" in head:
                rid = f"{rid}-{r[it]}"
            yield rid, (r[ia] or ""), ws.title


def main():
    targets = [(p, pathlib.Path(p)) for p in sys.argv[1:]] or FILES
    for name, path in targets:
        if not path.exists():
            print(f"[{name}] 없음: {path.name}")
            continue
        n = other = two = 0
        other_ids, two_ids = [], []
        for rid, final, tag in rows_of(path):
            if not final:
                continue
            n += 1
            hit, _ = notice_other_people(final)
            if hit:
                other += 1
                other_ids.append(f"{rid}({tag})")
            if notice_count(final) >= 2:
                two += 1
                two_ids.append(f"{rid}({tag})")
        print(f"[{name}] 답 {n}개 · 안내가 다른 사람 행동을 가리킴 {other}개 · 판단 불가 안내 2번 이상 {two}개")
        if other_ids:
            print("   다른 사람 행동:", ", ".join(other_ids[:40]) + (" …" if len(other_ids) > 40 else ""))
        if two_ids:
            print("   안내 2번 이상:", ", ".join(two_ids[:40]) + (" …" if len(two_ids) > 40 else ""))


if __name__ == "__main__":
    main()
