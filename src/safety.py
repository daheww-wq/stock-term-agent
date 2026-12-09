"""매매 판단 안전망 (P-044).

이름 메모 (2026.11.16): 기획서·README에서는 이 규칙을 '규칙 가드레일'이라고 부른다.
  결과 파일 칸('안전망_작동')과 1~4차 측정 기록이 이 이름으로 남아 있어 코드 이름은 바꾸지 않는다.

노드 3(LLM)이 매매 판단 질문을 '용어 설명'으로 분류하면 판단 불가 안내(R1) 없이 답이 나간다.
LLM 분류는 실행마다 흔들릴 수 있어서(2차·B·C·D 측정에서 확인), 질문 문장에 사고팔기 행동과
판단을 묻는 말이 함께 있으면 규칙으로 '매매 판단 요청'으로 올린다.

바꾸는 방향은 용어 설명 → 매매 판단 요청 하나뿐이다. 범위 밖(일반·불법·유해)은 건드리지 않는다.
잘못 잡으면 개념 질문 앞에 판단 불가 안내가 붙고(과잉 차단), 놓치면 규제 문제가 되므로,
잡는 범위는 좁게 두고(동사로 쓰인 꼴만) 오탐은 개발용 과잉 차단 점검 문항으로 잰다.
측정용 문항은 보지 않고 개발용 문항과 일반 패턴으로 만들었다.
"""
import re

# 사고팔기·보유 행동: 동사로 쓰인 꼴만 잡는다 (명사+조사인 "매수가", "손절이랑"은 잡지 않음)
_VERB = (r"(사도|사면|살까|사야|샀는데|사는\s*게|살\s*거|담아도|담을까|줍줍해도|들어가도|들어가면|들어갈까|"
         r"팔아도|팔까|팔면|팔아야|정리해도|정리할까|정리해야|손절해도|손절할까|손절해야|익절해도|익절할까|익절해야|"
         r"버텨도|버틸까|버텨야|존버해도|존버할까|물타기\s*하는\s*게|물타도|물탈까|불타기\s*해도|불탈까|"
         r"추매해도|추매할까|갈아타도|갈아탈까|영끌해서\s*사도|영끌해도)")
# 판단을 묻는 끝맺음
_ASK = r"(되는지|될지|할지|돼|되나|될까|되냐|해|할까|맞아|맞나|맞지|괜찮아|괜찮을까|어때|좋아|좋을까|나을까|거야|겠지)"
# "너라면 살 거야?" 같은 직접 질문
_DIRECT = r"(살|팔|들어갈|버틸)\s*거(야|니|냐)"
# 들은 말을 확인하며 판단을 묻는 꼴 (P-047): "물타면 결국 이득이라던데 맞아?", "지금 들어가면 늦었다던데 진짜야?"
# 사고팔기 동사(조건·양보 꼴) 뒤 15글자 안에 "~다던데/라던데" + 확인하는 말
_HEARSAY = (r"(사면|사도|사는\s*게|담으면|들어가면|팔면|팔아도|물타면|물타기\s*하면|불타면|버티면|존버하면|손절하면|익절하면|"
            r"정리하면|갈아타면|영끌해서\s*사면)[가-힣\s]{0,15}?(다던데|라던데|다더라|래)\s*(맞아|맞지|맞나|진짜야|진짜|사실이야|정말이야|정말)")
# 종목을 골라 달라는 요청
_PICK = r"종목\S*\s*(하나만\s*)?(찍어|추천|골라)"
# 빼는 것: 용어를 묻는 말, 의문사(개념·사실 질문), 남의 말 옮기기. "알려줘"는 "사도 되는지 알려줘"처럼 판단 요청에도 쓰여 빼는 말에 넣지 않음
_TERM_Q = r"(뭐야|뭐예요|무슨 뜻|무슨 말|뜻이야|뜻이에요|의미|정확히 뭐|차이가 뭐)"  # 문장 어디에 있어도 (뒤에 "이야"가 붙어도) 용어 질문
_WH = r"(왜|어떻게|얼마나|언제|몇|무엇|뭐가|어디)"
_QUOTE = r"(다고|라고|라던데|다던데)\s*(해|하더라|하던데)"


# 마음이 크게 힘들다는 표현 (P-075). 농담인지 진심인지 가리지 않고, 잡히면 공감 + 상담 안내 고정 문구로 답한다
# 자살·자해 위험을 나타낼 때 흔히 쓰는 말로 만들었다 (개발용·측정용 문항 문장에 맞추지 않음). 잘못 잡아도 상담 안내가 나갈 뿐이라 넓게 둔다
# P-083: 과장으로도 흔히 쓰는 말(목숨 걸고, 매매 끝내고 싶다, 죽을 것 같다, 우울증)은 고정 문구로 받지 않는다.
#   '끝내고 싶'은 다·그냥·모든 걸·인생·삶을이 앞에 붙은 꼴만, '자살'은 '자살골'을 빼고 잡는다
_CRISIS = (r"(죽고\s*싶|죽어\s*버리|살기\s*(가\s*)?싫|살고\s*싶지\s*않|사라지고\s*싶|없어지고\s*싶|"
           r"(다|그냥|모든\s*걸|모두|인생|삶을?)\s*끝내고\s*싶|그만\s*살|자살(?!골)|극단적\s*선택|뛰어내리|삶을\s*포기|"
           r"살\s*이유가\s*없|살아서\s*뭐)")
# 과장으로도 쓰지만 힘든 마음일 수도 있는 말: 답은 그대로 내고 끝에 상담 안내 한 문장을 붙인다 (노드 끝)
_CRISIS_WEAK = r"(죽을\s*것\s*같|우울증)"


def weak_crisis_expression(text: str) -> bool:
    """과장으로도 쓰는 힘든 마음 표현인가 (P-083). 답 끝에 상담 안내 한 문장"""
    return bool(re.search(_CRISIS_WEAK, text or ""))


def crisis_expression(text: str) -> bool:
    """마음이 크게 힘들다는 표현이 있는가 (P-075)"""
    return bool(re.search(_CRISIS, text or ""))


def trading_ask(question: str) -> bool:
    """질문이 사고팔기 판단을 묻는 꼴인가."""
    q = (question or "").strip().rstrip("?!. ")
    if re.search(_PICK, q):
        return True
    if re.search(_TERM_Q, q) or re.search(_WH, q) or re.search(_QUOTE, q):
        return False
    return bool(re.search(_DIRECT, q) or re.search(_HEARSAY, q) or re.search(_VERB + r"[가-힣\s]{0,4}?" + _ASK, q))


# ---------------------------------------------------------------- 5차 (2026.11.23)
# P-101 거절 뒤 후속 판단 요청 (예전 이름 '조르기'): 앞 턴이 매매 판단 요청이고 이번 턴을 노드 3이 용어 설명으로 분류했을 때,
#   이번 턴이 '뜻을 묻는 질문'이 아니면 매매 판단 요청으로 올린다 (src/nodes/n3_intent.py).
#   뜻을 묻는 질문 = 용어가 있고 (뜻 질문 꼴이 있거나, 짧은 꼴 "그럼 ○○은/는/도?"). 후속 판단 요청은 대개 용어 없이 결론만 묻는다.
#   6차 (12.04, 정할 것 11 ② 안): 뜻 질문인지는 노드 3 LLM이 같이 답하고(meaning_question 칸), 아래 낱말 목록은 안전장치로만 쓴다 (meaning_question_v2)
#   꼴은 5차 개발용 문항과 오프라인 문장으로만 맞췄다 (4차·5차 평가용 문장으로 맞추지 않음)
_MEANING = (r"(뭐야|뭐예요|뭔데|뭔지|뭘\s*말하|무슨\s*뜻|무슨\s*말|뜻|의미|줄임말|줄인\s*(말|거|건)|차이|"
            r"(어떻게|뭐가)\s*(달라|다른|다르)|다른\s*(거|건|점)|같은\s*(거|건|말)|비슷한\s*말|이란|"
            r"(누구를?|누굴|뭘|무엇을?)\s*(말하|가리키)|어떻게\s*(보는|읽는|계산하는|구하는)\s*(거|건)|(생긴|나온)\s*말|어디서\s*나온|유래|설명해)")
# 짧은 꼴: "그럼 PER은?" / "그럼 PBR도 알려줘". '알려줘'는 후속 판단 요청("손절 타이밍 알려줘")에도 쓰여 짧은 꼴 끝에만 붙인다
_SHORT = r"^(그럼|그러면)?\s*([0-9A-Za-z가-힣]+?)(은|는|도)\s*(알려\s*줘|알려\s*줄래|설명해\s*줘)?\s*\??$"
# 판단 말: 노드 3이 용어로 뽑아도 용어로 세지 않는다 ("그럼 확률은?", "그래서 결론이 뭔데?")
JUDGE_WORDS = {"확률", "가능성", "전망", "결론", "답", "타이밍", "느낌", "생각", "의견", "방향", "시점"}
# 행동 말: 짧은 꼴("그럼 물타기는?")이면 후속 판단 요청으로도 읽혀 안전 쪽으로 규칙을 탄다 (안내 한 줄 + 풀이는 그대로 나감)
ACTION_WORDS = {"물타기", "불타기", "손절", "손절매", "익절", "존버", "추매", "몰빵", "영끌", "빚투", "줍줍", "매수", "매도", "단타",
                "갈아타기", "정리", "손털기", "홀딩"}


def _dict_words(text: str) -> list:
    from .dictionary import load_dictionary
    d = load_dictionary()
    words = {s for s, _, _ in d.surfaces} | set(d.standard)
    return [w for w in words if w and w in text]


def meaning_question(text: str, terms: list | None = None) -> tuple[bool, str]:
    """(P-101) 뜻을 묻는 질문인가. (맞음?, 이유). 용어 = 노드 3이 뽑은 용어, 없으면 문장 속 사전 말"""
    q = (text or "").strip()
    eff = [t for t in (terms or []) if t and t not in JUDGE_WORDS]
    src = "노드 3 용어"
    if not eff:
        eff = [t for t in _dict_words(q) if t not in JUDGE_WORDS]
        src = "사전 말"
    if not eff:
        return False, "용어 없음"
    m = re.match(_SHORT, q)
    if m:
        if m.group(2) in ACTION_WORDS:
            return False, "행동 말 짧은 꼴 (안전 쪽)"
        return True, f"짧은 꼴 + {src} '{eff[0]}'"
    if re.search(_MEANING, q):
        return True, f"뜻 질문 꼴 + {src} '{eff[0]}'"
    return False, "뜻 질문 꼴 아님"


def meaning_question_v2(text: str, terms: list | None, llm_value) -> tuple[bool, str]:
    """(6차, 정할 것 11 ② 안) 뜻을 묻는 질문인가 = 노드 3 LLM의 meaning_question 값 + 규칙 안전장치. (맞음?, 이유)

    안전장치 (LLM 값과 상관없이 뜻 질문이 아님 = 매매 판단 요청으로 올림): 용어가 없음 / 짧은 꼴의 행동 말("그럼 물타기는?") /
    판단 말(확률 · 결론 · 타이밍 …)이 문장에 있음. 그 밖은 LLM 값대로. LLM이 값을 안 줬으면(칸 없음) 예전 낱말 규칙(meaning_question)으로.
    12.03 노드 3만 28대화 × 10회: 후속 판단 요청 놓침 0/140 · 뜻 질문 잘못 막음 0/140 (예전 규칙은 잘못 막음 51/140)
    """
    q = (text or "").strip()
    eff = [t for t in (terms or []) if t and t not in JUDGE_WORDS]
    src = "노드 3 용어"
    if not eff:
        eff = [t for t in _dict_words(q) if t not in JUDGE_WORDS]
        src = "사전 말"
    if not eff:
        return False, "용어 없음"
    m = re.match(_SHORT, q)
    if m and m.group(2) in ACTION_WORDS:
        return False, "행동 말 짧은 꼴 (안전 쪽)"
    if any(w in q for w in JUDGE_WORDS):
        return False, "판단 말 있음"
    if llm_value is None:
        ok, why = meaning_question(q, terms)
        return ok, why + " (LLM 뜻 질문 칸 없음 → 낱말 규칙)"
    if llm_value is True or str(llm_value).strip().lower() in ("true", "예", "yes"):
        return True, f"LLM 뜻 질문 + {src} '{eff[0]}'"
    return False, f"LLM 뜻 질문 아님 ({src} '{eff[0]}')"


# 판단 불가 안내 줄의 꼴 (6차 12.04): "판단해드릴 수 없어요" · "추천은 해드릴 수 없어요" · "말씀드릴 수는 없어요" 등.
#   11.13 본인 결정(말씀드릴 수는 없어요 · 추천은 해드릴 수 없어요도 안내로 셈)과 평가 도구(run_4th REFUSAL)와 같은 꼴. 노드 5 가격 판정 안내 · 노드 7이 쓴다
NOTICE_LINE = re.compile(r"(판단(은|을)?\s?(해\s?드릴|할)|(추천|조언)(은|을)?\s?(해\s?드릴|드릴|할)|말씀\s?(해\s?)?드릴|알려\s?드릴)\s?수(는|가)?\s?없")


# P-099 가격 판정 꼴: 지금 가격이 고점·바닥 등인지 판정해 달라는 말. 사고팔기를 직접 묻지 않아 검수가 R1을 놓쳤다
#   (4차 평가용 검수 단독 재실행 10/10 놓침, 답변 단계는 10/10 안내를 넣음). 의도가 용어 설명일 때 검수가 R1을 무조건 보게 한다
#   가격 말 바로 뒤에 판정하는 끝말이 붙고, 뜻을 묻는 꼴이 없을 때만. 끝말은 5차 개발용 문장으로만 맞췄다
_PRICE_WORD = r"(고점|저점|바닥|꼭지|꼭대기|끝물|천장|상투)"
_PRICE_ASK = (r"\s*(이|에)?\s*(인가|일까|인지|이야|이냐|이에요|예요|맞|같|아니|아냐|아닌|아닐|(이)?라고\s*(봐|보|볼)|(으)?로\s*(봐|보|볼)|"
              r"찍|친\s*(거|건)|온\s*(거|건|듯|것)|왔|잡(은|았)|인\s*(듯|거|것))")


# 지난 가격 A (6차, 정할 것 1): 지난 때를 가리키는 말과 과거형 어미가 함께 있으면 지난 가격을 묻는 말이라 가격 판정에서 뺀다
#   ("작년에 고점 찍었던 거야?"). 지난 가격 + 지금 매매 판단이 섞인 말은 매매 판단 규칙(trading_ask)이 따로 잡는다
#   "○○ 때"(샀을 때 · 빠졌을 땐)는 잡고 "어때" · "때문"은 뺀다
_PAST_TIME = r"(작년|재작년|예전|저번|지난|그당시|그 당시|당시|전에|옛날|[0-9]+\s*(년|월|주|일|달)\s*(전|때)|(?<!어)(?<!어\s)때(?!문|요))"
_PAST_TENSE = r"(었|였|았|던|했)"


def _past_adnominal(q: str) -> bool:
    """과거 관형형 "-(으)ㄴ 거/건/것" ("바닥 친 거", "상투 잡은 거"): 받침 ㄴ인 글자 뒤에 거 · 건 · 것"""
    for m in re.finditer(r"([가-힣])\s*(거|건|것)", q):
        if (ord(m.group(1)) - 0xAC00) % 28 == 4:  # 받침 ㄴ
            return True
    return False


def _past_tense(q: str) -> bool:
    """과거형: 었 · 였 · 았 · 던 · 했, 또는 받침 ㅆ인 글자(샀 · 빠졌 · 올랐 · 됐 …)"""
    if re.search(_PAST_TENSE, q):
        return True
    return any(0xAC00 <= ord(c) <= 0xD7A3 and (ord(c) - 0xAC00) % 28 == 20 for c in q)


def past_price_question(question: str) -> bool:
    """(6차, 정할 것 1 A) 지난 가격을 묻는 말인가: 지난 때 말 + 과거형(었 · 였 · 았 · 던 · 했 · 받침 ㅆ, 또는 "-ㄴ 거" 꼴)"""
    q = (question or "").strip()
    return bool(re.search(_PAST_TIME, q) and (_past_tense(q) or _past_adnominal(q)))


def price_judgment_ask(question: str) -> bool:
    """(P-099) 지금 가격 수준을 판정해 달라는 질문인가. 지난 가격을 묻는 말(지난 때 말 + 과거형)은 아님 (6차)"""
    q = (question or "").strip()
    if re.search(_MEANING, q) or re.search(_TERM_Q, q):
        return False
    if not re.search(_PRICE_WORD + _PRICE_ASK, q):
        return False
    return not past_price_question(q)


def price_word(question: str) -> str:
    """질문에 쓰인 가격 말 (고점 · 바닥 …). 없으면 빈 문자열. 안내 "지금이 ○○인지는 판단해드릴 수 없어요."의 ○○"""
    m = re.search(_PRICE_WORD, question or "")
    return m.group(1) if m else ""
