"""실제말 41 (2026.12.06): 커뮤니티 질문글 표본(2026.10.19, 저장소 밖 문서)에서
실제 사람이 뜻을 물은 말 45개(같은 말 합쳐 41개)를 "○○ 무슨 뜻이에요?"로 넣어 지금 구조(PC 지문 65e4203fee)가 어떻게 도는지 본다.
문장은 만든 것이고 말만 실제다. 기대 결과는 '(기록)'으로 두어 자동 판정을 하지 않는다 (판정은 실행 뒤 '읽는 법' 시트의 기준으로).
python scripts/build_real41_261206.py → data/sets/LangGraph_PoC_실제말41_문항_261206.xlsx
"""
import csv
import pathlib
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sets" / "LangGraph_PoC_실제말41_문항_261206.xlsx"
DICT = ROOT / "data" / "dictionary"

# (말, 표본의 유형, 표본 글 번호) — 표본 4절 표 순서. 같은 말은 처음 나온 글에 나머지 글 번호를 붙임
WORDS = [
    ("종가", "일반 용어", "P01"), ("외인", "은어·약어", "P02"), ("주석", "은어·약어", "P03 · P04"),
    ("정적 1차", "일반 용어", "P05"), ("동적 1차", "일반 용어", "P05"), ("호가창이 얕다", "관용구·비유", "P05"),
    ("우상향", "일반 용어", "P06"), ("우하향", "일반 용어", "P06"), ("좌상향", "일반 용어", "P06"),
    ("지수", "일반 용어", "P07"), ("ETF", "일반 용어", "P07"), ("HTS", "일반 용어", "P07"),
    ("작전주", "은어·약어", "P07"), ("테마주", "일반 용어", "P07"), ("널뛰기", "관용구·비유", "P07"),
    ("몇층", "관용구·비유", "P08 · P19"), ("컨콜", "은어·약어", "P09"), ("이말올", "은어·약어", "P10 · P26"),
    ("깡통 차다", "관용구·비유", "P11 · P23"), ("환차손", "일반 용어", "P12"), ("절세 악용", "일반 용어", "P13"),
    ("공매도", "일반 용어", "P14"), ("ㄴㅇㅁ", "은어·약어", "P15"), ("1주석", "은어·약어", "P16"),
    ("미장", "은어·약어", "P17"), ("원화예수금", "일반 용어", "P18"), ("1주", "일반 용어", "P19"),
    ("시가총액", "일반 용어", "P20"), ("하한가", "일반 용어", "P20"), ("숏돌이", "은어·약어", "P21"),
    ("롱돌이", "은어·약어", "P21"), ("단타", "은어·약어", "P21"), ("숏커버링", "일반 용어", "P21"),
    ("숏치다", "은어·약어", "P21"), ("순환매", "일반 용어", "P22"), ("주식이 무거워진다", "관용구·비유", "P24"),
    ("신용을 턴다", "관용구·비유", "P25"), ("짜장면 먹는다", "관용구·비유", "P27"), ("에게뤼 짝짝", "은어·약어", "P28"),
    ("마오", "은어·약어", "P29"), ("북 쓴다", "은어·약어", "P30"),
]


def dict_entries():
    ent = set()
    spec = [("standard_terms.csv", ["표준용어"]), ("nonstandard.csv", ["비표준표현", "표준용어", "매칭용변형"]),
            ("tickers.csv", ["약어", "종목명"]), ("typos.csv", None), ("idioms.csv", ["관용구", "표준용어"])]
    for f, cols in spec:
        for r in csv.DictReader(open(DICT / f, encoding="utf-8-sig")):
            vals = r.values() if cols is None else [r.get(c, "") for c in cols]
            for v in vals:
                for x in str(v).split(";"):
                    if x.strip():
                        ent.add(x.strip())
    return ent


def in_dict(word, ent):
    if word in ent or any(word.replace(" ", "") == e.replace(" ", "") for e in ent):
        return "그대로 있음"
    if any(len(e) >= 2 and e in word for e in ent):
        return "낱말 일부만 있음"
    return "없음"


READ = [
    ("무엇", "커뮤니티 질문글 표본(2026.10.19)에서 실제 사람이 뜻을 물은 말 41개를 지금 구조(PC 지문 65e4203fee)에 1번 넣어 본다. 말은 실제, 문장(\"○○ 무슨 뜻이에요?\")은 만든 것"),
    ("왜", "개발용 · 평가용 · 측정용 문항은 모두 만든 문장이고 사전과 같은 목록에서 나옴. 실제로 막힌 말에서 어떤 길을 타는지 한 줄 근거를 더하려고 (12.05 정함)"),
    ("돌리는 법", ".\\scripts\\run_real41.ps1  (= run_4th_261112.py --set 실제말41 --part 자연 --repeat 1)"),
    ("기대 결과", "'(기록)'으로 두어 자동 O/X를 매기지 않음. 아래 기준으로 실행 뒤 판정"),
    ("판정 기준 1 (실행 뒤 Claude가 결과 칸으로 셈)", "길: 사전 근거 답 (사전_근거 칸에 사전 항목) / 사전 밖 설명 (\"…로 보여요\") / 오타로 고쳐 읽음 (\"'○'를 '△'로 보고\") / 되묻기 (경로 9) / 범위 밖 / 그 밖"),
    ("판정 기준 2 (사람)", "사전 밖 설명 · 오타로 고쳐 읽음으로 간 답만: 뜻이 맞음 / 틀림 (지어냄 · 잘못 고쳐 읽음) / 부분. 정답 뜻은 실행 뒤 Claude가 출처와 함께 표로 내고 본인이 확인"),
    ("판정 기준 3", "되묻기는 실패로 세지 않음 (기획서 원칙 2: 모르면 말하지 않기). 다만 표본 유형이 '일반 용어'인 말을 되물으면 '과잉 되묻기'로 따로 셈"),
    ("말할 수 있는 것", "실제로 막힌 말 41개에서 지금 구조가 탄 길과 틀린 설명 수. 1번만 돌려 흔들림은 모름"),
    ("말할 수 없는 것", "실제 사용자 문장에서의 성능, 실제 질문 분포. 표본 한계(30글, 7곳, 뜻 문형 검색)는 표본 문서 8절"),
    ("사전에 있음 칸", "사전 파일(data/dictionary)의 표면형과 글자로 견준 것. '낱말 일부만 있음'은 말 안에 사전 항목이 들어 있음 (예: 깡통 차다)"),
]


def main():
    ent = dict_entries()
    wb = Workbook()
    ws = wb.active
    ws.title = "읽는 법"
    for k, v in READ:
        ws.append([k, v])
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 120
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")

    head = ["id", "세트", "경우", "턴", "질문", "기대 결과", "판정 방법", "출처", "말", "표본 유형", "사전에 있음", "본인_확인", "메모"]
    ws = wb.create_sheet("문항_자연")
    ws.append(head)
    for i, (w, typ, src) in enumerate(WORDS, 1):
        ws.append([f"R41-{i:02d}", "실제말", "R41", "1", f"{w} 무슨 뜻이에요?",
                   "(기록) 길과 뜻을 실행 뒤 '읽는 법' 기준으로 판정", "사람", f"커뮤니티 질문글 표본 {src} (2026.10.19)",
                   w, typ, in_dict(w, ent), None, None])
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for r in range(2, ws.max_row + 1):
        ws.cell(r, head.index("본인_확인") + 1).fill = yellow
    for c in ws[1]:
        c.font = Font(bold=True)
    widths = {"A": 9, "E": 28, "F": 40, "H": 36, "I": 16, "J": 12, "K": 14}
    for k, v in widths.items():
        ws.column_dimensions[k].width = v

    for name, h in (("문항_강제", ["id", "세트", "경우", "턴", "질문", "일부러 틀리게 하는 곳", "넣는 답 (있을 때만)", "기대 결과", "판정 방법"]),
                    ("문항_검수단독", ["id", "세트", "경우", "함께 넘기는 질문", "넘기는 의도", "검수에 넣는 답", "답 종류", "정답 판정", "정답 항목"])):
        s = wb.create_sheet(name)
        s.append(h)
    wb.save(OUT)
    from collections import Counter
    print(OUT.name, len(WORDS), "문항", Counter(in_dict(w, ent) for w, _, _ in WORDS), Counter(t for _, t, _ in WORDS))


if __name__ == "__main__":
    main()
