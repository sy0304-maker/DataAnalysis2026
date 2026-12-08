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
OUT = ROOT / "report" / "발표자료.pptx"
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


def content(title, color, notes=""):
    N[0] += 1
    sl = prs.slides.add_slide(BLANK)
    badge(sl, 0.6, 0.48, 0.62, color, str(N[0]), 18)
    text(sl, 1.42, 0.42, 11.3, 0.75, title, 30, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(sl, 0.6, 7.0, 12.1, 0.3, TITLE, 10, GREY, align=PP_ALIGN.RIGHT)
    if notes: sl.notes_slide.notes_text_frame.text = notes
    return sl


def stripe(sl, y):
    """노선 색 점이 이어진 노선도 줄 (표지·데모용)"""
    x0, x1 = 0.6, 12.73
    ln = sl.shapes.add_connector(1, Inches(x0), Inches(y), Inches(x1), Inches(y))
    ln.line.color.rgb = rgb("6B7A90"); ln.line.width = Pt(3)
    for i, c in enumerate(LC):
        d = 0.32; x = x0 + (x1 - x0 - d) * i / 8
        o = sl.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y - d / 2), Inches(d), Inches(d))
        o.fill.solid(); o.fill.fore_color.rgb = rgb(c); o.line.color.rgb = rgb(WHITE); o.line.width = Pt(2); o.shadow.inherit = False


# ---------- 1. 표지 ----------
sl = prs.slides.add_slide(BLANK)
bg = sl.background.fill; bg.solid(); bg.fore_color.rgb = rgb(NAVY)
box(sl, 0.6, 1.2, 2.3, 0.5, "2E7D32")
text(sl, 0.6, 1.2, 2.3, 0.5, "서울 방면  ➜", 16, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
text(sl, 0.6, 2.2, 12, 1.4, TITLE, 44, WHITE, True)
text(sl, 0.6, 3.55, 12, 0.6, [[("사이트 이름: ", {"color": "B8C3D3"}), ("체감 길찾기", {"color": AMBER, "bold": True})]], 22)
text(sl, 0.6, 4.2, 12, 0.6, "걸리는 시간이 아니라, 실제로 느끼는 시간으로 고르는 덜 힘든 길", 18, "D5DCE6")
stripe(sl, 5.6)
text(sl, 0.6, 6.4, 12, 0.4, "인공지능을 위한 데이터분석 · 최종 발표", 14, "B8C3D3")
sl.notes_slide.notes_text_frame.text = "지난 발표에서 소개한 체감 시간 아이디어를 실제 사이트로 만든 과정과 결과를 발표하겠습니다."

# ---------- 2. 지난 발표 요약 ----------
sl = content("아이디어를 얻은 문제 상황: 빠른 길 ≠ 덜 힘든 길", LC[0],
             "통학하며 겪은 문제에서 아이디어를 얻었습니다. 같은 40분이라도 기다림, 환승 걷기, 혼잡에 따라 느끼는 시간이 다릅니다.")
for i, (head, body, col) in enumerate([
        ("지도 앱", "시간표상 가장 빨리 도착하는 길 하나만 보여 줌", "8A93A3"),
        ("체감 길찾기", "기다림·환승 걷기·혼잡·열차를 놓칠 운까지 따져 덜 힘든 길을 추천하고 이유를 설명", LC[0])]):
    x = 0.6 + i * 6.2
    box(sl, x, 1.6, 5.9, 2.2, SOFT if i == 0 else "E8F0FB")
    text(sl, x + 0.4, 1.85, 5.1, 0.5, head, 22, col, True)
    text(sl, x + 0.4, 2.5, 5.1, 1.2, body, 17)
text(sl, 0.6, 4.25, 12, 0.5, "체감 시간 = 1분마다 힘든 정도만큼 무게를 곱해 더한 시간", 18, bold=True)
for i, (k, v) in enumerate([("열차 안", "1배 · 붐비면 최대 2.3배"), ("기다림", "2배"), ("환승 걷기", "2배 + 갈아타기 5분"), ("열차를 놓칠 운", "1배")]):
    x = 0.6 + i * 3.08
    box(sl, x, 4.95, 2.85, 1.55, WHITE, LINE)
    text(sl, x + 0.3, 5.15, 2.3, 0.45, k, 15, GREY)
    text(sl, x + 0.3, 5.6, 2.4, 0.8, v, 19, NAVY, True)

# ---------- 3. 시범 사이트를 만든 이유 ----------
sl = content("시범 사이트를 먼저 만든 이유", LC[1],
             "바로 완성품을 만들지 않고, 데이터를 직접 모아 보며 실제로 측정할 수 있는 것과 어려운 것부터 확인했습니다. 이를 위해 인증키 세 개를 등록했습니다.")
text(sl, 0.6, 1.55, 4.6, 3.5, [
    [("무엇을 실제로 측정할 수 있고, 무엇이 어려운지", {"bold": True})],
    "직접 모아 보고 확인하기로 했습니다.",
    "",
    [("2주 동안 1분마다 수집", {"bold": True, "color": LC[1]})],
    "출퇴근 시간 1~9호선 전체 열차 위치, 주요 환승역 도착 안내, 공연이 끝나는 밤 공연장 주변 역",
], 16, space=4)
rows = [("등록한 인증키", "시범 프로젝트", "최종 사이트"),
        ("서울 실시간 지하철", "열차 위치·도착 안내로\n실제 도착 시각 복원", "다음 열차, 도착 전광판,\n노선별 운행 열차 수"),
        ("서울 일반", "시간표와 실제 비교,\n행사 날 승하차 비교", "경로 계산용 시간표,\n붐비는 곳·날씨"),
        ("공공데이터포털", "버스 위치,\n비 오는 날 비교", "사용 안 함")]
tb = sl.shapes.add_table(4, 3, Inches(5.6), Inches(1.6), Inches(7.13), Inches(3.6)).table
for j, w in enumerate((2.2, 2.45, 2.48)): tb.columns[j].width = Inches(w)
for i, hgt in enumerate((0.5, 0.95, 0.95, 0.95)): tb.rows[i].height = Inches(hgt)
for i, row in enumerate(rows):
    for j, v in enumerate(row):
        c = tb.cell(i, j); c.fill.solid(); c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (SOFT if j == 0 else WHITE))
        c.margin_left = c.margin_right = Inches(0.12)
        tf = c.text_frame; tf.word_wrap = True
        for k, line in enumerate(v.split("\n")):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            r = p.add_run(); r.text = line; r.font.name = FONT; r.font.size = Pt(14)
            r.font.bold = i == 0 or j == 0; r.font.color.rgb = rgb(WHITE if i == 0 else INK)
pic(sl, "p_v0", 0.6, 3.75, 4.6, 3.0)
text(sl, 5.6, 5.45, 7.1, 0.9, "키마다 부를 수 있는 API가 정해져 있어 서로 바꿔 쓸 수 없고, 서울시 키는 하루 1,000회 호출 한도가 있습니다.", 14, GREY)

# ---------- 4. 시범에서 알게 된 것 → 다시 설계 ----------
sl = content("시범에서 알게 된 것, 그래서 바꾼 설계", LC[2],
             "시간표와 실제 도착을 27,639번 비교했고 실제 열차는 가운데 값 기준 1.5분 늦었습니다. 하지만 이 방식으로는 서비스를 만들 수 없다는 게 가장 큰 배움이었습니다.")
for i, (num, lab) in enumerate([("27,639번", "시간표와 실제 도착 비교"), ("+1.5분", "실제 열차가 늦게 온 정도\n(가운데 값)"), ("58%", "‘N분 후’ 안내가\n1분 안쪽으로 맞은 비율")]):
    x = 0.6 + i * 4.1
    text(sl, x, 1.55, 3.9, 0.9, num, 40, LC[2], True)
    text(sl, x, 2.45, 3.9, 0.8, lab, 15, GREY)
box(sl, 0.6, 3.6, 5.9, 3.1, SOFT)
text(sl, 0.95, 3.85, 5.3, 2.8, [
    [("이 방식의 한계", {"bold": True, "size": 19})],
    "· 실시간 API는 ‘지금’만 알려 줌 → 지연 통계는 몇 달 쌓아야 함",
    "· 하루 1,000회 한도로 수집 간격을 못 줄임",
    "· 노트북 절전으로 수집이 끊김",
    "· 사례 4개, 평일 약 1주일 → 다른 길에 못 씀"], 15, space=6)
arr = sl.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.62), Inches(4.85), Inches(0.5), Inches(0.6))
arr.fill.solid(); arr.fill.fore_color.rgb = rgb(LC[2]); arr.line.fill.background()
box(sl, 7.25, 3.6, 5.48, 3.1, "FFF1E4")
text(sl, 7.6, 3.85, 4.9, 2.8, [
    [("최종 사이트의 설계", {"bold": True, "size": 19})],
    "· 누구나 받을 수 있는 공식 시간표 + 실시간 데이터만 사용",
    "· 1~9호선 458개 역, 열차 79,211편",
    "· 출발 시각을 1분씩 바꿔 30번 계산",
    "· 시범 데이터에는 기대지 않음"], 15, space=6)

# ---------- 5. 최종 사이트 기능 ----------
sl = content("최종 사이트의 주요 기능", LC[3],
             "추천 결과와 방면 표지판, 출처가 붙은 추천 이유, 긴 환승 경고, 열차가 평소만큼 다니는지 보여 주는 화면입니다. 나머지는 데모로 보여 드리겠습니다.")
cells = [("s_card", "추천 결과 · 방면 표지판"), ("s_why", "추천 이유 + 출처"), ("s_walk", "긴 환승 경고"), ("s_lines", "열차가 평소만큼 다니나요?")]
for i, (img, lab) in enumerate(cells):
    x = 0.6 + (i % 2) * 6.2; y = 1.45 + (i // 2) * 2.85
    box(sl, x, y, 5.9, 2.65, SOFT)
    text(sl, x + 0.3, y + 0.15, 5.3, 0.4, lab, 16, bold=True)
    pic(sl, img, x + 0.3, y + 0.6, 5.3, 1.9)
text(sl, 0.6, 7.0, 9, 0.3, "그 밖에: 선호 5가지 · 다른 선택지 · 없는 역 안내 · 지하철 소식 · 붐비는 곳", 12, GREY)

# ---------- 6. 라이브 데모 ----------
N[0] += 1
sl = prs.slides.add_slide(BLANK)
bg = sl.background.fill; bg.solid(); bg.fore_color.rgb = rgb(NAVY)
text(sl, 0.6, 0.6, 8, 0.6, "다음 열차", 18, "B8C3D3")
text(sl, 0.6, 1.1, 8, 1.0, [[("라이브 데모  ", {}), ("곧 도착", {"color": AMBER})]], 40, WHITE, True)
steps = [("개화 → 신논현 · 덜 힘들게", "지도 앱과 다른 길 추천, 추천 이유, 방면 표지판", "1:00"),
         ("같은 길을 ‘빠르게’로", "선호에 따라 추천이 바뀜 (지도 앱과 같은 길)", "0:30"),
         ("반포 → 신논현", "고속터미널 긴 환승 경고", "0:30"),
         ("열차 운행 · 지하철 소식", "파업 기사는 많지만 실제 운행은 평소 수준", "1:00")]
for i, (h, d, t) in enumerate(steps):
    y = 2.55 + i * 1.08
    badge(sl, 0.6, y, 0.62, LC[i * 2], str(i + 1), 18)
    text(sl, 1.45, y - 0.05, 9, 0.45, h, 21, WHITE, True)
    text(sl, 1.45, y + 0.42, 9, 0.4, d, 15, "C9D2DF")
    text(sl, 11.2, y + 0.05, 1.5, 0.5, t, 20, AMBER, True, PP_ALIGN.RIGHT)
sl.notes_slide.notes_text_frame.text = "링크: /live.html?from=개화&to=신논현&pref=base , pref=fast , ?from=반포&to=신논현 , #lines , #news"

# ---------- 7. AI 오류 ① ----------
sl = content("AI 오류 ①  빼기로 한 시범 데이터가 계속 들어감", LC[4],
             "계산에도 화면에도 시범 데이터를 쓰지 않기로 했지만, AI는 ‘참고로 보여 주자’로 해석해 화면 곳곳에 넣었습니다. 규칙을 문장으로 분명히 주자 해결됐습니다.")
pic(sl, "p_v1", 0.6, 1.45, 5.6, 5.35)
text(sl, 6.6, 1.5, 6.1, 2.6, [
    [("첫 버전 화면", {"bold": True, "size": 20})],
    "· 추천마다 시범 조사의 평균 지연 숫자",
    "· 근거가 ‘[근거: 체감시간 A=66.7분, B=67.7분]’",
    "· 유료 API가 필요한 ‘Claude에게 설명 요청’ 버튼",
    "· 미리 정한 사례 4개만 선택 가능"], 16, space=6)
box(sl, 6.6, 4.35, 6.13, 2.45, "F3EEF7")
text(sl, 6.95, 4.55, 5.5, 2.1, [
    [("‘의존하지 말자’ → 규칙으로 바꿔 말하자 해결", {"bold": True, "size": 17, "color": LC[4]})],
    "· 화면 어디에도 시범 조사를 언급하지 않는다",
    "· 사이트에서 동작하지 않는 기능은 넣지 않는다",
    "· 유료 API는 쓰지 않는다"], 16, space=6)

# ---------- 8. AI 오류 ② ----------
sl = content("AI 오류 ②  계산이 틀렸던 순간", LC[5],
             "직접 여러 경로를 찾아보며 이상한 결과를 발견하면 AI가 원인을 추적해 고쳤습니다.")
cards = [("2호선 순환선", "서울역 → 잠실", "80분", "33분", "한 바퀴마다 바뀌는 열차 번호를 잇지 못함 → 바퀴를 연결하고 먼 쪽으로 도는 열차 제외"),
         ("앞뒤가 안 맞는 추천 이유", "‘놓쳐도 덜 늦어요’", "70 vs 67분", "고침", "보통 시간과의 차이만 비교 → 운 나쁜 날에도 실제로 더 일찍 도착할 때만 표시"),
         ("도착 전광판", "‘[5]번째 전역’ 열차", "약 2분", "역 수대로", "‘전역’ 글자가 있으면 1번째로 덮어씀 → 몇 번째 역인지 읽도록 수정")]
for i, (h, sub, bad, good, why) in enumerate(cards):
    x = 0.6 + i * 4.1
    box(sl, x, 1.5, 3.85, 4.3, SOFT)
    text(sl, x + 0.3, 1.75, 3.3, 0.5, h, 19, bold=True)
    text(sl, x + 0.3, 2.3, 3.3, 0.4, sub, 15, GREY)
    text(sl, x + 0.3, 2.9, 3.3, 0.7, [[(bad, {"color": "C62828"}), ("  →  ", {"color": GREY}), (good, {"color": "2E7D32"})]], 24, bold=True)
    text(sl, x + 0.3, 3.9, 3.3, 2.6, why, 15)

# ---------- 9. 써 보며 고친 기능 ----------
sl = content("직접 써 보며 고친 기능", LC[6],
             "처음 쓰는 사람의 입장에서 기능을 하나씩 써 보며 고쳤습니다. 디자인은 버튼 모양, 진한 글씨, 밝은 전광판 정도로만 다듬었습니다.")
rows = [("빠르게 가고 싶은 사람도 있을 텐데?", "‘빠르게’ 선호 추가, 고른 기준을 버튼 아래 한 줄로"),
        ("‘늦을 가능성’이 무슨 뜻?", "‘운 나쁘면 더 걸리는 시간’ + 계산 방법 예시"),
        ("다른 길은 뭐가 다른데?", "‘5호선 이용 · 김포공항·여의도에서 갈아타기’ + 비교 한 줄"),
        ("오래 걷는 환승을 미리 알고 싶음", "3분(약 200m) 이상 환승 경고"),
        ("없는 역을 넣으면 아무 반응이 없음", "없는 역 안내 + 비슷한 역 버튼"),
        ("뉴스가 너무 많음", "서울 관련만 위에, 키워드·언론사, 8개씩")]
for i, (q, a) in enumerate(rows):
    y = 1.5 + i * 0.88
    box(sl, 0.6, y, 5.6, 0.72, SOFT)
    text(sl, 0.85, y, 5.2, 0.72, q, 15, anchor=MSO_ANCHOR.MIDDLE)
    a_ = sl.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.35), Inches(y + 0.2), Inches(0.4), Inches(0.32))
    a_.fill.solid(); a_.fill.fore_color.rgb = rgb(LC[6]); a_.line.fill.background()
    box(sl, 6.9, y, 5.83, 0.72, "F1F3E0")
    text(sl, 7.15, y, 5.4, 0.72, a, 15, bold=True, anchor=MSO_ANCHOR.MIDDLE)

# ---------- 10. 검증 · 한계 · 발전 ----------
sl = content("검증, 한계, 발전 가능성", LC[7],
             "네이버 지도와 24건을 비교해 평균 0.44분 차이였습니다. 한계와 발전 가능성은 보고서에 자세히 적었습니다.")
text(sl, 0.6, 1.5, 3.6, 1.0, "0.44분", 48, LC[7], True)
text(sl, 0.6, 2.55, 3.6, 1.2, "네이버 지도 탑승 시간과의 평균 차이\n(12개 구간 × 2개 시각, 24건)", 14, GREY)
text(sl, 0.6, 3.75, 3.6, 2.8, [
    "· 24건 중 23건이 1.5분 안쪽",
    "· 방면 표시를 노선도와 대조",
    "· 뉴스 42건을 직접 읽어 분류 확인"], 15, space=6)
for i, (h, items, fill) in enumerate([
        ("한계", ["무게는 가정값, 설문 검증 못 함", "혼잡도는 평균값, 9호선 없음", "반대 방향·주말은 근사", "1~9호선만 지원"], SOFT),
        ("발전 가능성", ["설문으로 무게 다시 맞추기", "위치 수집으로 노선 확장", "칸별 혼잡 안내", "출발 전 먼저 알림"], "FCE8F0")]):
    x = 4.55 + i * 4.15
    box(sl, x, 1.5, 3.95, 3.7, fill)
    text(sl, x + 0.3, 1.75, 3.4, 0.5, h, 20, bold=True)
    text(sl, x + 0.3, 2.45, 3.4, 3.5, ["· " + t for t in items], 15, space=10)
text(sl, 4.55, 5.55, 8.1, 0.4, [[("GitHub  ", {"bold": True}), (REPO, {"color": GREY})]], 14)

prs.core_properties.author = ""
prs.core_properties.title = TITLE
prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
