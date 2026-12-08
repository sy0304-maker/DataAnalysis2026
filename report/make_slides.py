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
OUT = ROOT / "report" / "발표자료_최종.pptx"
FONT = "Pretendard"
TITLE = "체감 시간을 파악하는 서울 지하철 길찾기"
REPO = "github.com/sy0304-maker/DataAnalysis2026"

def rgb(h): return RGBColor.from_string(h)
NAVY, INK, GREY, SOFT, LINE, AMBER, WHITE = "23324A", "1F232A", "5C6370", "F1F4F8", "D5DBE3", "FFD23F", "FFFFFF"
LC = ["0052A4", "00A84D", "EF7C1C", "00A5DE", "996CAC", "CD7C2F", "747F00", "E6186C", "BDB092"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(sl, x, y, w, h, runs, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=6, ls=1.2):
    """runs: str | list of paragraphs; paragraph = str or list of (text, {bold,color,size})"""
    tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = ls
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
    text(sl, 0.6, 0.45, 12.1, 0.75, title, 32, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    if notes: sl.notes_slide.notes_text_frame.text = notes
    return sl


def table(sl, x, y, colw, rows, rowh, size=15, hi_last=False):
    tb = sl.shapes.add_table(len(rows), len(colw), Inches(x), Inches(y), Inches(sum(colw)), Inches(sum(rowh))).table
    for j, w in enumerate(colw): tb.columns[j].width = Inches(w)
    for i, hgt in enumerate(rowh): tb.rows[i].height = Inches(hgt)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = tb.cell(i, j); c.fill.solid()
            c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (SOFT if j == 0 else WHITE))
            c.margin_left = c.margin_right = Inches(0.18); c.margin_top = c.margin_bottom = Inches(0.08)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame; tf.word_wrap = True
            hl = hi_last and i > 0 and j == len(row) - 1
            col = WHITE if i == 0 else (BLUE if hl else INK)
            for k, line in enumerate(v.split("\n")):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                p.line_spacing = 1.15
                r = p.add_run(); r.text = line; r.font.name = FONT
                r.font.size = Pt(size - 2 if k > 0 else size)
                r.font.bold = (i == 0 or j == 0 or hl) and k == 0
                r.font.color.rgb = rgb(GREY if k > 0 and i > 0 else col)
    return tb


def bullets(sl, x, y, w, h, head, items, fill, head_color=INK):
    box(sl, x, y, w, h, fill)
    text(sl, x + 0.4, y + 0.35, w - 0.8, 0.5, head, 20, head_color, True)
    text(sl, x + 0.4, y + 1.05, w - 0.8, h - 1.2, items, 17, space=14, ls=1.25)


# ---------- 표지 ----------
sl = prs.slides.add_slide(BLANK)
text(sl, 0.6, 2.2, 12.1, 1.1, TITLE, 44, bold=True, align=PP_ALIGN.CENTER)
text(sl, 0.6, 3.4, 12.1, 0.6, "빠른 길보다 덜 힘든 길을 찾아 주는 사이트", 20, GREY, align=PP_ALIGN.CENTER)
# 사이트와 같은 노선도: 노선 색 구간을 흰 역 동그라미로 이음
x0, x1, yy, n = 1.2, 12.13, 5.0, 9
for k in range(n):
    a = x0 + (x1 - x0) * k / n; b = x0 + (x1 - x0) * (k + 1) / n
    seg = sl.shapes.add_connector(1, Inches(a), Inches(yy), Inches(b), Inches(yy))
    seg.line.color.rgb = rgb(LC[k]); seg.line.width = Pt(7)
for k in range(n + 1):
    d = 0.3; cx = x0 + (x1 - x0) * k / n
    o = sl.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - d / 2), Inches(yy - d / 2), Inches(d), Inches(d))
    o.fill.solid(); o.fill.fore_color.rgb = rgb(WHITE); o.shadow.inherit = False
    o.line.color.rgb = rgb(LC[min(k, n - 1)]); o.line.width = Pt(3.5)

# ---------- 문제 상황 ----------
sl = content("아이디어를 얻은 문제 상황",
             "지도 앱은 가장 빨리 도착하는 길을 추천합니다. 하지만 같은 시간이 걸려도 오래 기다리거나, 환승 통로를 길게 걷거나, 붐비는 열차에 서서 가면 더 힘듭니다. 이 차이를 길찾기에 넣어 보고 싶었습니다.")
text(sl, 0.6, 1.35, 12.1, 0.5, "같은 시간이 걸려도 오래 기다리고, 많이 걷고, 서서 가면 더 힘들게 느껴집니다.", 18, GREY)
table(sl, 0.6, 2.15, (2.7, 4.5, 4.93), [
    ("", "지도 앱", "체감 길찾기"),
    ("길을 고르는 기준", "가장 빨리 도착하는 길", "덜 힘든 길"),
    ("기다림 · 환승 걷기", "걸리는 시간만 더함", "열차 안보다 더 힘든 시간으로 계산"),
    ("혼잡", "길 순위에는 반영하지 않음", "붐빌수록 더 힘든 시간으로 계산"),
    ("열차를 놓칠 때", "시간표대로 갔을 때만 계산", "놓쳤을 때 늦어지는 정도도 함께 봄"),
    ("추천 이유", "따로 설명하지 않음", "어떤 자료를 근거로 했는지 함께 설명"),
], (0.6, 0.78, 0.78, 0.78, 0.78, 0.78), 17, hi_last=True)

# ---------- 시범 사이트 ----------
sl = content("시범 사이트",
             "바로 완성품을 만들지 않고, 실제 데이터를 모아 보면서 무엇을 측정할 수 있고 무엇이 어려운지부터 확인했습니다. 2주 동안 1분마다 열차 위치와 도착 안내를 모았습니다.")
pic(sl, "p_v0", 0.6, 1.4, 7.6, 5.4)
text(sl, 8.7, 1.6, 4.0, 5.0, [
    [("무엇을 측정할 수 있는지 먼저 확인", {"bold": True, "size": 20})],
    "",
    "2주 동안 1분마다 실시간 지하철 데이터를 모았습니다.",
    "",
    "출퇴근 시간 1~9호선 열차 위치, 주요 환승역 도착 안내, 공연이 끝나는 밤 공연장 주변 역을 모아 시간표와 비교했습니다."], 17, space=4, ls=1.3)

# ---------- 인증키 ----------
sl = content("시범 사이트에 쓴 인증키",
             "공공데이터 인증키 세 개를 발급받았습니다. 키마다 부를 수 있는 API가 달라서, 시범 사이트와 최종 사이트에서 각각 이렇게 썼습니다.")
table(sl, 0.6, 1.45, (2.55, 3.35, 3.0, 3.23), [
    ("등록한 인증키", "이 키로 부른 API", "시범 사이트에서", "최종 사이트에서"),
    ("서울 실시간 지하철\n서울 열린데이터광장", "실시간 도착 정보\n실시간 열차 위치", "열차 위치와 도착 안내로 실제 도착 시각을 다시 만듦", "다음 열차, 도착 전광판, 노선별 운행 열차 수"),
    ("서울 일반\n서울 열린데이터광장", "역별 시간표, 역 목록\n실시간 도시데이터, 역별 승하차 인원", "시간표와 실제 도착 비교, 행사 날 승하차 비교", "경로 계산용 시간표와 역 이름, 붐비는 곳과 날씨"),
    ("공공데이터포털\ndata.go.kr", "버스 위치 정보\n기상청 관측 자료", "버스 구간 시간, 비 오는 날 비교", "사용하지 않음"),
], (0.6, 1.5, 1.5, 1.5), 16)

# ---------- 시범에서 알게 된 것 ----------
sl = content("시범 사이트에서 알게 된 것",
             "직접 모은 데이터로 시간표와 실제 도착을 비교할 수는 있었습니다. 하지만 이 방식으로는 모든 역에서 쓸 수 있는 서비스를 만들 수 없었습니다. 그래서 누구나 받을 수 있는 공식 시간표를 바탕으로 다시 설계했습니다.")
bullets(sl, 0.6, 1.5, 5.75, 3.7, "이 방식으로는 어려웠던 점",
        ["실시간 API는 ‘지금’ 정보만 알려 줌", "하루 호출 횟수가 정해져 있음", "노트북이 절전되면 수집이 끊김", "직접 고른 몇 개 구간에서만 확인됨"], SOFT)
arr = sl.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.5), Inches(3.1), Inches(0.42), Inches(0.5))
arr.fill.solid(); arr.fill.fore_color.rgb = rgb(BLUE); arr.line.fill.background()
bullets(sl, 7.05, 1.5, 5.68, 3.7, "그래서 최종 사이트는",
        ["공식 시간표와 실시간 정보만 사용", "서울 1~9호선 모든 역에서 계산", "시범 데이터에는 기대지 않음"], TINT, BLUE)

# ---------- 체감 시간 계산 ----------
sl = content("최종 사이트: 체감 시간 계산",
             "같은 1분이라도 상황에 따라 다르게 셉니다. 기다리거나 걷는 1분은 열차 안 1분보다 더 길게, 붐비는 열차는 더 길게 셉니다. 열차를 놓쳤을 때 늦어지는 시간도 더합니다. 무게는 교통 연구에서 쓰는 값을 가져왔습니다.")
text(sl, 0.6, 1.35, 12.1, 0.5, "같은 1분이라도 상황에 따라 다르게 세어서 더합니다.", 18, GREY)
items = [("열차 안", "붐빌수록\n더 길게 셈"), ("기다림", "열차 안보다\n더 길게 셈"),
         ("환승 걷기", "더 길게 세고,\n갈아타는 부담도 더함"), ("놓칠 때", "열차를 놓쳐\n늦어지는 시간도 더함")]
for i, (k, d) in enumerate(items):
    x = 0.6 + i * 3.1
    box(sl, x, 2.2, 2.85, 2.6, SOFT)
    text(sl, x + 0.35, 2.5, 2.2, 0.5, k, 22, BLUE, True)
    text(sl, x + 0.35, 3.2, 2.3, 1.4, d.split("\n"), 17, space=0, ls=1.3)
text(sl, 0.6, 5.3, 12.1, 1.2, [
    "출발 시각을 조금씩 바꿔 가며 여러 번 계산해서, 보통일 때와 운이 나쁠 때를 같이 봅니다.",
    "버튼으로 ‘빠르게’, ‘덜 갈아타기’, ‘덜 붐비기’ 같은 선호를 고르면 기준이 바뀝니다."], 17, GREY, space=10, ls=1.3)

# ---------- 최종 사이트 기능 ----------
sl = content("최종 사이트의 주요 기능",
             "추천 결과와 방면 표지판, 근거가 붙은 추천 이유, 긴 환승 경고, 열차가 평소만큼 다니는지 보여 주는 화면입니다. 이어서 직접 보여 드리겠습니다.")
cells = [("s_card", "추천 결과 · 방면 표지판"), ("s_why", "추천 이유와 근거"), ("s_walk", "긴 환승 경고"), ("s_lines", "열차가 평소만큼 다니나요?")]
for i, (img, lab) in enumerate(cells):
    x = 0.6 + (i % 2) * 6.2; y = 1.4 + (i // 2) * 2.95
    box(sl, x, y, 5.9, 2.75, SOFT)
    text(sl, x + 0.3, y + 0.18, 5.3, 0.4, lab, 17, bold=True)
    pic(sl, img, x + 0.3, y + 0.7, 5.3, 1.9)

# ---------- AI 오류 ① ----------
sl = content("AI 오류 ①  빼기로 한 시범 데이터가 계속 들어감",
             "계산에도 화면에도 시범 데이터를 쓰지 않기로 했는데, AI는 이를 ‘참고로 보여 주자’로 받아들여 화면 곳곳에 넣었습니다. 지켜야 할 규칙을 문장으로 정해서 주자 해결됐습니다.")
pic(sl, "p_v1", 0.6, 1.4, 5.6, 5.4)
text(sl, 6.7, 1.5, 6.0, 2.7, [
    [("첫 버전 화면", {"bold": True, "size": 20})],
    "추천마다 시범 조사 숫자가 붙어 있음",
    "근거가 계산식 그대로 적혀 있음",
    "사이트에서 동작하지 않는 버튼",
    "미리 정한 사례 4개만 고를 수 있음"], 17, space=10, ls=1.2)
box(sl, 6.7, 4.4, 6.03, 2.4, TINT)
text(sl, 7.1, 4.65, 5.3, 2.0, [
    [("규칙을 정해서 주자 해결", {"bold": True, "size": 19, "color": BLUE})],
    "화면에 시범 조사를 언급하지 않기",
    "동작하지 않는 기능은 넣지 않기",
    "유료 API는 쓰지 않기"], 17, space=8, ls=1.2)

# ---------- AI 오류 ② ----------
sl = content("AI 오류 ②  계산이 틀렸던 순간",
             "여러 경로를 직접 찾아보다가 이상한 결과를 발견하면, AI에게 원인을 찾게 해서 고쳤습니다.")
cards = [("2호선 순환선", "서울역 → 잠실이\n80분으로 나옴", "한 바퀴 돌 때마다 바뀌는 열차 번호를 이어 주자 33분으로 바로잡힘"),
         ("앞뒤가 안 맞는 추천 이유", "더 늦게 도착하는 길에\n‘덜 늦어요’라고 씀", "실제로 더 일찍 도착할 때만 그 문장이 나오도록 고침"),
         ("도착 전광판", "다섯 정거장 전 열차를\n‘곧 도착’으로 표시", "몇 번째 전 역에 있는지 읽어서 시간을 계산하도록 고침")]
for i, (h, bad, fix) in enumerate(cards):
    x = 0.6 + i * 4.1
    box(sl, x, 1.45, 3.85, 3.9, SOFT)
    text(sl, x + 0.35, 1.75, 3.2, 0.5, h, 20, bold=True)
    text(sl, x + 0.35, 2.5, 3.2, 1.0, bad.split("\n"), 17, RED, True, space=0, ls=1.25)
    text(sl, x + 0.35, 3.7, 3.2, 0.4, "고친 뒤", 15, GREEN, True)
    text(sl, x + 0.35, 4.15, 3.2, 2.2, fix, 17, ls=1.3)

# ---------- 써 보며 고친 기능 ----------
sl = content("직접 써 보며 고친 기능",
             "처음 쓰는 사람의 입장에서 기능을 하나씩 써 보며 고쳤습니다.")
rows = [("빠르게 가고 싶은 사람도 있을 텐데?", "‘빠르게’ 선호 추가, 기준을 버튼 아래에 표시"),
        ("‘늦을 가능성’이 무슨 뜻이지?", "‘운 나쁘면 더 걸리는 시간’으로 바꾸고 예시 추가"),
        ("다른 길은 뭐가 다르지?", "어느 노선, 어느 역에서 갈아타는지 표시"),
        ("오래 걷는 환승을 미리 알고 싶음", "환승 통로가 길면 경고 표시"),
        ("없는 역을 넣으면 반응이 없음", "없는 역이라고 알리고 비슷한 역 추천"),
        ("뉴스가 너무 많음", "서울 소식만 위로, 언론사 표시, 8개씩 나눠 보기")]
for i, (q, a) in enumerate(rows):
    y = 1.45 + i * 0.9
    box(sl, 0.6, y, 5.6, 0.74, SOFT)
    text(sl, 0.9, y, 5.1, 0.74, q, 16, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, 6.2, y, 0.7, 0.74, "→", 20, BLUE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    box(sl, 6.9, y, 5.83, 0.74, TINT)
    text(sl, 7.2, y, 5.4, 0.74, a, 16, bold=True, anchor=MSO_ANCHOR.MIDDLE)

# ---------- 검증 · 한계 · 발전 ----------
sl = content("검증, 한계, 발전 가능성",
             "열차 타는 시간을 네이버 지도와 비교해 보니 거의 같았습니다. 다만 무게는 연구에서 가져온 값이라 실제 사람들의 느낌과 맞는지는 아직 확인하지 못했습니다.")
bullets(sl, 0.6, 1.5, 3.8, 4.1, "검증", ["네이버 지도와 열차 타는 시간이 거의 같음", "방면 표시를 노선도와 대조", "뉴스 분류를 직접 읽고 확인"], SOFT)
bullets(sl, 4.77, 1.5, 3.8, 4.1, "한계", ["무게가 실제 느낌과 맞는지 확인 못 함", "혼잡도는 평균값", "주말·반대 방향은 근사", "1~9호선만 지원"], SOFT)
bullets(sl, 8.93, 1.5, 3.8, 4.1, "발전 가능성", ["설문으로 무게 다시 맞추기", "다른 노선으로 넓히기", "칸별 혼잡 안내", "출발 전 먼저 알림"], TINT, BLUE)

# ---------- 감사합니다 ----------
sl = prs.slides.add_slide(BLANK)
text(sl, 0.6, 2.6, 12.1, 1.2, "감사합니다", 48, bold=True, align=PP_ALIGN.CENTER)
text(sl, 0.6, 3.9, 12.1, 0.5, REPO, 18, GREY, align=PP_ALIGN.CENTER)

prs.core_properties.author = ""
prs.core_properties.title = TITLE
prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
