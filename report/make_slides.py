"""발표 자료 만들기 → report/발표자료.pptx"""
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SC = ROOT / "report" / "screens" / "final"
OUT = ROOT / "report" / "발표자료_수정.pptx"
FONT = "Noto Sans KR"
TITLE = "체감 시간을 파악하는 서울 지하철 길찾기"
REPO = "github.com/sy0304-maker/DataAnalysis2026"

def rgb(h): return RGBColor.from_string(h)
NAVY, INK, GREY, SOFT, LINE, AMBER, WHITE = "23324A", "1F232A", "5C6370", "F1F4F8", "D5DBE3", "FFD23F", "FFFFFF"
LC = ["0052A4", "00A84D", "EF7C1C", "00A5DE", "996CAC", "CD7C2F", "747F00", "E6186C", "BDB092"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(sl, x, y, w, h, runs, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=6):
    """runs: str | list of paragraphs; paragraph = str or list of (text, {bold,color,size})"""
    tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        for seg in (para if isinstance(para, list) else [(para, {})]):
            t, o = seg if isinstance(seg, tuple) else (seg, {})
            r = p.add_run(); r.text = t
            f = r.font; f.name = FONT; f.size = Pt(o.get("size", size)); f.bold = o.get("bold", bold)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def box(sl, x, y, w, h, fill, line=None, radius=True):
    s = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius: s.adjustments[0] = 0.08
    s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    if line: s.line.color.rgb = rgb(line); s.line.width = Pt(1)
    else: s.line.fill.background()
    s.shadow.inherit = False
    return s


def badge(sl, x, y, d, color, label, size=16):
    c = sl.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    c.fill.solid(); c.fill.fore_color.rgb = rgb(color); c.line.fill.background(); c.shadow.inherit = False
    tf = c.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = label; r.font.name = FONT; r.font.size = Pt(size); r.font.bold = True; r.font.color.rgb = rgb(WHITE)
    return c


def pic(sl, name, x, y, w, h, border=True):
    """박스 안에 비율 유지해서 넣기 (가운데 정렬)"""
    iw, ih = Image.open(SC / f"{name}.png").size
    s = min(w / iw, h / ih); pw, ph = iw * s, ih * s
    p = sl.shapes.add_picture(str(SC / f"{name}.png"), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))
    if border: p.line.color.rgb = rgb(LINE); p.line.width = Pt(0.75)
    return p


N = [0]


BLUE, RED, GREEN, TINT = "0052A4", "C62828", "2E7D32", "EAF1FA"


def content(title, notes=""):
    sl = prs.slides.add_slide(BLANK)
    text(sl, 0.6, 0.45, 12.1, 0.75, title, 30, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, 0.6, 7.0, 12.1, 0.3, TITLE, 10, GREY, align=PP_ALIGN.RIGHT)
    if notes: sl.notes_slide.notes_text_frame.text = notes
    return sl


def stripe(sl, y):
    """노선 색 점이 이어진 노선도 줄 (표지)"""
    x0, x1 = 0.6, 12.73
    ln = sl.shapes.add_connector(1, Inches(x0), Inches(y), Inches(x1), Inches(y))
    ln.line.color.rgb = rgb(LINE); ln.line.width = Pt(3)
    for i, c in enumerate(LC):
        d = 0.26; x = x0 + (x1 - x0 - d) * i / 8
        o = sl.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y - d / 2), Inches(d), Inches(d))
        o.fill.solid(); o.fill.fore_color.rgb = rgb(c); o.line.color.rgb = rgb(WHITE); o.line.width = Pt(2); o.shadow.inherit = False


def table(sl, x, y, colw, rows, rowh, size=15, first_bold=True):
    tb = sl.shapes.add_table(len(rows), len(colw), Inches(x), Inches(y), Inches(sum(colw)), Inches(sum(rowh))).table
    for j, w in enumerate(colw): tb.columns[j].width = Inches(w)
    for i, hgt in enumerate(rowh): tb.rows[i].height = Inches(hgt)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = tb.cell(i, j); c.fill.solid()
            c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (SOFT if j == 0 else WHITE))
            c.margin_left = c.margin_right = Inches(0.15); c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame; tf.word_wrap = True
            col = WHITE if i == 0 else (BLUE if (j == len(row) - 1 and len(row) == 3 and i > 0 and first_bold == "last") else INK)
            for k, line in enumerate(v.split("\n")):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                r = p.add_run(); r.text = line; r.font.name = FONT; r.font.size = Pt(size)
                r.font.bold = i == 0 or j == 0 or col == BLUE; r.font.color.rgb = rgb(col)
    return tb


# ---------- 표지 ----------
sl = prs.slides.add_slide(BLANK)
text(sl, 0.6, 2.3, 12, 1.2, TITLE, 44, bold=True)
text(sl, 0.6, 3.55, 12, 0.6, "걸리는 시간이 아니라, 실제로 느끼는 시간으로 고르는 덜 힘든 길", 20, GREY)
stripe(sl, 5.2)
sl.notes_slide.notes_text_frame.text = "체감 시간을 계산해 덜 힘든 지하철 길을 추천하는 사이트를 만든 과정과 결과를 발표하겠습니다."

# ---------- 문제 상황: 지도 앱과 비교 ----------
sl = content("아이디어를 얻은 문제 상황",
             "지도 앱은 가장 빨리 도착하는 길을 추천합니다. 하지만 같은 시간이라도 기다림, 환승 걷기, 혼잡에 따라 느끼는 힘듦이 다릅니다. 그래서 체감 시간으로 길을 고르는 사이트를 만들었습니다.")
text(sl, 0.6, 1.35, 12.1, 0.5, [[("빠른 길", {"bold": True}), ("과 ", {}), ("덜 힘든 길", {"bold": True, "color": BLUE}), ("은 다를 수 있습니다", {})]], 20)
table(sl, 0.6, 2.1, (2.6, 4.6, 4.93), [
    ("", "지도 앱", "체감 길찾기"),
    ("길을 고르는 기준", "가장 빨리 도착하는 시각", "덜 힘든 체감 시간"),
    ("기다림 · 환승 걷기", "걸리는 시간을 그대로 더함", "더 힘들게 쳐서 계산 (2배)"),
    ("혼잡", "순위에 반영하지 않음", "붐빌수록 무겁게 (최대 2.3배)"),
    ("열차를 놓칠 때", "시간표상 한 번의 결과", "출발 시각을 바꿔 30번 계산"),
    ("추천 이유", "따로 설명하지 않음", "출처와 함께 문장으로 설명"),
], (0.55, 0.75, 0.75, 0.75, 0.75, 0.75), 16, "last")

# ---------- 체감 시간 계산 방법 ----------
sl = content("체감 시간은 이렇게 계산합니다",
             "1분마다 힘든 정도만큼 무게를 곱해 더합니다. 무게는 교통 연구에서 쓰는 값을 가져왔습니다.")
text(sl, 0.6, 1.35, 12.1, 0.5, "1분마다 힘든 정도만큼 무게를 곱해서 더한 시간", 20, GREY)
items = [("열차 안", "× 1", "붐비면 최대 2.3배"), ("기다림", "× 2", "가만히 서 있는 시간"),
         ("환승 걷기", "× 2", "+ 갈아타기 한 번에 5분"), ("운 나쁜 날", "× 1", "더 걸리는 시간")]
for i, (k, v, d) in enumerate(items):
    x = 0.6 + i * 3.13
    box(sl, x, 2.2, 2.75, 2.1, SOFT)
    text(sl, x + 0.3, 2.4, 2.2, 0.45, k, 17, GREY, True)
    text(sl, x + 0.3, 2.9, 2.2, 0.8, v, 36, BLUE, True)
    text(sl, x + 0.3, 3.75, 2.3, 0.45, d, 14, GREY)
    if i < 3: text(sl, x + 2.75, 2.9, 0.38, 0.8, "+", 30, GREY, True, PP_ALIGN.CENTER)
box(sl, 0.6, 4.8, 12.13, 1.75, WHITE, LINE)
text(sl, 0.95, 5.0, 11.5, 1.4, [
    [("운 나쁜 날은 어떻게 알까?  ", {"bold": True}), ("출발 시각을 1분씩 바꿔 공식 시간표대로 30번 가 보고,", {})],
    "가운데 값을 ‘보통’, 10번 중 1번꼴로 걸리는 긴 시간을 ‘운 나쁘면’으로 봅니다.",
    [("선호를 바꾸면 무게 하나만 바뀝니다. ", {"color": GREY}), ("예) 덜 붐비기 → 혼잡 2.5배, 빠르게 → 도착 시각만", {"color": GREY})]], 16, space=6)

# ---------- 시범 사이트를 만든 이유 ----------
sl = content("시범 사이트를 먼저 만든 이유",
             "바로 완성품을 만들지 않고, 데이터를 직접 모아 보며 실제로 측정할 수 있는 것과 어려운 것부터 확인했습니다. 이를 위해 인증키 세 개를 등록했습니다.")
text(sl, 0.6, 1.35, 12.1, 0.5, "무엇을 실제로 측정할 수 있는지 2주 동안 1분마다 데이터를 모아 확인", 20, GREY)
table(sl, 0.6, 2.1, (3.0, 4.5, 4.63), [
    ("등록한 인증키", "시범 프로젝트", "최종 사이트"),
    ("서울 실시간 지하철", "열차 위치·도착 안내로 실제 도착 시각 복원", "다음 열차, 도착 전광판, 운행 열차 수"),
    ("서울 일반", "시간표와 실제 비교, 행사 날 승하차 비교", "경로 계산용 시간표, 붐비는 곳·날씨"),
    ("공공데이터포털", "버스 위치, 비 오는 날 비교", "사용 안 함"),
], (0.55, 0.85, 0.85, 0.85), 16)
text(sl, 0.6, 5.6, 12.1, 0.8, "키마다 부를 수 있는 API가 정해져 있어 서로 바꿔 쓸 수 없고, 서울시 키는 하루 1,000회 호출 한도가 있습니다.", 15, GREY)

# ---------- 시범에서 알게 된 것 ----------
sl = content("시범에서 알게 된 것, 그래서 바꾼 설계",
             "시간표와 실제 도착을 27,639번 비교했고 실제 열차는 가운데 값 기준 1.5분 늦었습니다. 하지만 이 방식으로는 서비스를 만들 수 없다는 게 가장 큰 배움이었습니다.")
for i, (num, lab) in enumerate([("27,639번", "시간표와 실제 도착 비교"), ("+1.5분", "실제 열차가 늦게 온 정도 (가운데 값)"), ("58%", "‘N분 후’ 안내가 1분 안쪽으로 맞은 비율")]):
    x = 0.6 + i * 4.1
    text(sl, x, 1.45, 3.9, 0.9, num, 40, BLUE, True)
    text(sl, x, 2.35, 3.9, 0.8, lab, 15, GREY)
box(sl, 0.6, 3.5, 5.9, 3.1, SOFT)
text(sl, 0.95, 3.75, 5.3, 2.8, [
    [("이 방식의 한계", {"bold": True, "size": 19})],
    "· 실시간 API는 ‘지금’만 알려 줌",
    "· 하루 1,000회 한도로 수집 간격을 못 줄임",
    "· 노트북 절전으로 수집이 끊김",
    "· 사례 4개, 평일 약 1주일뿐"], 16, space=6)
arr = sl.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.62), Inches(4.75), Inches(0.5), Inches(0.6))
arr.fill.solid(); arr.fill.fore_color.rgb = rgb(BLUE); arr.line.fill.background()
box(sl, 7.25, 3.5, 5.48, 3.1, TINT)
text(sl, 7.6, 3.75, 4.9, 2.8, [
    [("최종 사이트의 설계", {"bold": True, "size": 19})],
    "· 공식 시간표 + 실시간 데이터만 사용",
    "· 1~9호선 458개 역, 열차 79,211편",
    "· 출발 시각을 바꿔 30번 계산",
    "· 시범 데이터에는 기대지 않음"], 16, space=6)

# ---------- 최종 사이트 기능 ----------
sl = content("최종 사이트의 주요 기능",
             "추천 결과와 방면 표지판, 출처가 붙은 추천 이유, 긴 환승 경고, 열차가 평소만큼 다니는지 보여 주는 화면입니다. 나머지는 데모로 보여 드리겠습니다.")
cells = [("s_card", "추천 결과 · 방면 표지판"), ("s_why", "추천 이유 + 출처"), ("s_walk", "긴 환승 경고"), ("s_lines", "열차가 평소만큼 다니나요?")]
for i, (img, lab) in enumerate(cells):
    x = 0.6 + (i % 2) * 6.2; y = 1.4 + (i // 2) * 2.8
    box(sl, x, y, 5.9, 2.6, SOFT)
    text(sl, x + 0.3, y + 0.15, 5.3, 0.4, lab, 16, bold=True)
    pic(sl, img, x + 0.3, y + 0.6, 5.3, 1.85)

# ---------- 라이브 데모 ----------
sl = content("라이브 데모",
             "링크: /live.html?from=개화&to=신논현&pref=base , pref=fast , ?from=반포&to=신논현 , #lines , #news")
steps = [("개화 → 신논현 · 덜 힘들게", "지도 앱과 다른 길 추천, 추천 이유, 방면 표지판"),
         ("같은 길을 ‘빠르게’로", "선호에 따라 추천이 바뀜"),
         ("반포 → 신논현", "고속터미널 긴 환승 경고"),
         ("열차 운행 · 지하철 소식", "파업 기사는 많지만 실제 운행은 평소 수준")]
for i, (h, d) in enumerate(steps):
    y = 1.6 + i * 1.25
    text(sl, 0.6, y, 0.8, 0.8, str(i + 1), 34, BLUE, True)
    text(sl, 1.4, y + 0.02, 10, 0.5, h, 22, bold=True)
    text(sl, 1.4, y + 0.52, 10, 0.4, d, 16, GREY)

# ---------- AI 오류 ① ----------
sl = content("AI 오류 ①  빼기로 한 시범 데이터가 계속 들어감",
             "계산에도 화면에도 시범 데이터를 쓰지 않기로 했지만, AI는 ‘참고로 보여 주자’로 해석해 화면 곳곳에 넣었습니다. 규칙을 문장으로 분명히 주자 해결됐습니다.")
pic(sl, "p_v1", 0.6, 1.4, 5.6, 5.3)
text(sl, 6.6, 1.5, 6.1, 2.6, [
    [("첫 버전 화면", {"bold": True, "size": 20})],
    "· 추천마다 시범 조사의 평균 지연 숫자",
    "· 근거가 ‘[근거: 체감시간 A=66.7분, B=67.7분]’",
    "· 유료 API가 필요한 ‘Claude에게 설명 요청’ 버튼",
    "· 미리 정한 사례 4개만 선택 가능"], 16, space=6)
box(sl, 6.6, 4.3, 6.13, 2.4, TINT)
text(sl, 6.95, 4.5, 5.5, 2.1, [
    [("규칙으로 바꿔 말하자 해결", {"bold": True, "size": 18, "color": BLUE})],
    "· 화면 어디에도 시범 조사를 언급하지 않는다",
    "· 사이트에서 동작하지 않는 기능은 넣지 않는다",
    "· 유료 API는 쓰지 않는다"], 16, space=6)

# ---------- AI 오류 ② ----------
sl = content("AI 오류 ②  계산이 틀렸던 순간",
             "직접 여러 경로를 찾아보며 이상한 결과를 발견하면 AI가 원인을 추적해 고쳤습니다.")
cards = [("2호선 순환선", "서울역 → 잠실", "80분", "33분", "한 바퀴마다 바뀌는 열차 번호를 잇지 못함 → 바퀴를 이어 붙이고 먼 쪽으로 도는 열차 제외"),
         ("앞뒤가 안 맞는 추천 이유", "‘놓쳐도 덜 늦어요’", "70 vs 67분", "고침", "보통 시간 차이만 비교 → 운 나쁜 날에도 실제로 더 일찍 도착할 때만 표시"),
         ("도착 전광판", "‘[5]번째 전역’ 열차", "약 2분", "역 수대로", "‘전역’ 글자가 있으면 1번째로 덮어씀 → 몇 번째 역인지 읽도록 수정")]
for i, (h, sub, bad, good, why) in enumerate(cards):
    x = 0.6 + i * 4.1
    box(sl, x, 1.45, 3.85, 3.4, SOFT)
    text(sl, x + 0.3, 1.7, 3.3, 0.5, h, 19, bold=True)
    text(sl, x + 0.3, 2.25, 3.3, 0.4, sub, 15, GREY)
    text(sl, x + 0.3, 2.85, 3.3, 0.7, [[(bad, {"color": RED}), ("  →  ", {"color": GREY}), (good, {"color": GREEN})]], 24, bold=True)
    text(sl, x + 0.3, 3.85, 3.3, 1.9, why, 15)

# ---------- 써 보며 고친 기능 ----------
sl = content("직접 써 보며 고친 기능",
             "처음 쓰는 사람의 입장에서 기능을 하나씩 써 보며 고쳤습니다.")
rows = [("빠르게 가고 싶은 사람도 있을 텐데?", "‘빠르게’ 선호 추가, 기준을 버튼 아래 한 줄로"),
        ("‘늦을 가능성’이 무슨 뜻?", "‘운 나쁘면 더 걸리는 시간’ + 계산 예시"),
        ("다른 길은 뭐가 다른데?", "‘5호선 이용 · 김포공항·여의도에서 갈아타기’"),
        ("오래 걷는 환승을 미리 알고 싶음", "3분(약 200m) 이상 환승 경고"),
        ("없는 역을 넣으면 아무 반응이 없음", "없는 역 안내 + 비슷한 역 버튼"),
        ("뉴스가 너무 많음", "서울 관련만 위에, 언론사 표시, 8개씩")]
for i, (q, a) in enumerate(rows):
    y = 1.45 + i * 0.88
    box(sl, 0.6, y, 5.6, 0.72, SOFT)
    text(sl, 0.85, y, 5.2, 0.72, q, 15, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, 6.2, y, 0.7, 0.72, "→", 20, BLUE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    box(sl, 6.9, y, 5.83, 0.72, TINT)
    text(sl, 7.15, y, 5.4, 0.72, a, 15, bold=True, anchor=MSO_ANCHOR.MIDDLE)

# ---------- 검증 · 한계 · 발전 ----------
sl = content("검증, 한계, 발전 가능성",
             "네이버 지도와 24건을 비교해 평균 0.44분 차이였습니다. 한계와 발전 가능성은 보고서에 자세히 적었습니다.")
text(sl, 0.6, 1.45, 3.6, 1.0, "0.44분", 48, BLUE, True)
text(sl, 0.6, 2.5, 3.6, 1.2, ["네이버 지도 탑승 시간과의", "평균 차이 (24건)"], 15, GREY, space=0)
text(sl, 0.6, 3.5, 3.6, 2.8, ["· 24건 중 23건이 1.5분 안쪽", "· 방면 표시를 노선도와 대조", "· 뉴스 42건 분류 직접 확인"], 15, space=6)
for i, (h, items, fill) in enumerate([
        ("한계", ["무게는 가정값, 설문 검증 못 함", "혼잡도는 평균값, 9호선 없음", "반대 방향·주말은 근사", "1~9호선만 지원"], SOFT),
        ("발전 가능성", ["설문으로 무게 다시 맞추기", "위치 수집으로 노선 확장", "칸별 혼잡 안내", "출발 전 먼저 알림"], TINT)]):
    x = 4.55 + i * 4.15
    box(sl, x, 1.45, 3.95, 3.7, fill)
    text(sl, x + 0.3, 1.7, 3.4, 0.5, h, 20, bold=True)
    text(sl, x + 0.3, 2.4, 3.4, 2.6, ["· " + t for t in items], 15, space=10)
text(sl, 4.55, 5.5, 8.1, 0.4, [[("GitHub  ", {"bold": True}), (REPO, {"color": GREY})]], 14)

prs.core_properties.author = ""
prs.core_properties.title = TITLE
prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
