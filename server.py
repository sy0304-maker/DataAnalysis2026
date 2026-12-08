"""실시간 길찾기 상황판 서버 — web/live.html 을 띄우고, 공공 API 를 대신 불러 줌

    py server.py            # http://localhost:8000/live.html

- API 키는 .env 에서만 읽음 (브라우저로 보내지 않음, 커밋하지 않음)
- 같은 요청은 잠깐 저장해 두고(캐시) 다시 씀 → 하루 호출 한도를 아낌
- API 가 실패하면 마지막으로 받은 값을 'stale' 표시와 함께 돌려줌 (발표 중 장애 대비)

엔드포인트
  /api/arrival?station=신도림   서울 실시간 지하철 도착정보 (realtimeStationArrival)
  /api/lines                    노선별 지금 운행 중인 열차 수 (realtimePosition) + 평소 기준값
  /api/place?name=강남역        서울시 실시간 도시데이터 (citydata): 혼잡도·예측·날씨·행사·사고·주변 역
  /api/places                   도시데이터 장소 120곳 목록
  /api/news                     Google 뉴스 RSS 로 지하철 파업·지연 기사 모아 분류
  /api/usage                    오늘 API 별 호출 수와 한도
  /api/route?from=동암&to=신촌&at=now|HH:MM   공식 시간표로 후보 경로 계산 (router.py)
  /api/stations                 경로 탐색이 되는 역 목록 (1~9호선)

일일 한도: 서울 실시간 지하철 키는 하루 1,000건으로 알려져 있음(열린데이터광장 마이페이지에서 확인).
실패한 호출도 차감되므로 호출 전에 세고, SOFT_CAP 에 닿으면 더 부르지 않고 마지막 값을 보여 줌.
수집기(collector.py)와 같은 키를 쓰므로 수집기가 돌던 날은 그 호출도 함께 셈 (data/_calls).
"""
import json
import re
import threading
import time
import datetime as dt
import html
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import quote, urlparse, parse_qs

from collector import http_get, load_env
import router

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
CACHE_DIR = ROOT / "data" / "_live_cache"
ENV = load_env()
LINES = {"1001": "1호선", "1002": "2호선", "1003": "3호선", "1004": "4호선", "1005": "5호선", "1006": "6호선",
         "1007": "7호선", "1008": "8호선", "1009": "9호선", "1063": "경의중앙선"}
TTL = {"arrival": 30, "lines": 600, "place": 300, "news": 900}
# 키 그룹: (화면 이름, 일일 한도로 알려진 값, 여기서 멈출 값)
LIMITS = {"subway": ("서울 실시간 지하철", 1000, 900), "seoul": ("서울 열린데이터 일반", 1000, 900), "news": ("Google 뉴스 RSS", None, None)}

_mem, _lock = {}, threading.Lock()


class OverCap(Exception):
    pass


def _usage_file():
    return CACHE_DIR / f"usage-{dt.date.today().isoformat()}.json"


def usage():
    f = _usage_file()
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def count_call(group, n=1):
    """호출 전에 n 회를 세고, 멈출 값을 넘으면 OverCap"""
    with _lock:
        u = usage()
        cap = LIMITS[group][2]
        if cap is not None and u.get(group, 0) + n > cap:
            raise OverCap(f"오늘 {LIMITS[group][0]} 호출 {u.get(group, 0)}회 — 한도 보호({cap}회)로 멈춤")
        u[group] = u.get(group, 0) + n
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _usage_file().write_text(json.dumps(u), encoding="utf-8")


def cached(kind, key, fn):
    """kind 별 TTL 동안 메모리 캐시. 실패하면 디스크에 남은 마지막 값(stale)."""
    k = f"{kind}:{key}"
    with _lock:
        hit = _mem.get(k)
    if hit and time.time() - hit[0] < TTL[kind]:
        return hit[1]
    disk = CACHE_DIR / (re.sub(r"[^\w가-힣]+", "_", k) + ".json")
    try:
        val = fn()
        val["_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with _lock:
            _mem[k] = (time.time(), val)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        disk.write_text(json.dumps(val, ensure_ascii=False), encoding="utf-8")
        return val
    except Exception as e:
        msg = f"{type(e).__name__}: {str(e)[:120]}"
        for key_ in ("SEOUL_SUBWAY_REALTIME_KEY", "SEOUL_OPENAPI_KEY", "DATA_GO_KR_KEY"):
            if ENV.get(key_):
                msg = msg.replace(ENV[key_], "***")
        if disk.exists():
            val = json.loads(disk.read_text(encoding="utf-8"))
            val["_stale"] = msg
            return val
        return {"_error": msg}


# ---------- 지하철 ----------
def subway(svc, target, n=60):
    count_call("subway")
    url = f"http://swopenapi.seoul.go.kr/api/subway/{quote(ENV['SEOUL_SUBWAY_REALTIME_KEY'])}/json/{svc}/0/{n}/{quote(target)}"
    d = json.loads(http_get(url))
    err = d.get("errorMessage") or {}
    if err.get("code") not in (None, "INFO-000"):
        if err.get("code") == "INFO-200":   # 해당 데이터 없음
            return []
        raise RuntimeError(f"{err.get('code')} {err.get('message')}")
    return d.get("realtimeArrivalList") or d.get("realtimePositionList") or []


def get_arrival(station):
    rows = subway("realtimeStationArrival", station)
    out = []
    for r in rows:
        out.append({
            "line": r.get("subwayId"), "dir": r.get("updnLine"), "to": r.get("trainLineNm"),
            "kind": r.get("btrainSttus") or "일반", "sec": int(r.get("barvlDt") or 0),
            "msg": r.get("arvlMsg2"), "at": r.get("arvlMsg3"), "end": r.get("bstatnNm"),
            "no": r.get("btrainNo"), "rcv": r.get("recptnDt"), "last": r.get("lstcarAt") == "1",
        })
    return {"station": station, "rows": out}


SPAN = {}
for _k, _tr in router.TRAINS.items():
    if _k[2] == "1":
        _ts = [x for ab in _tr["s"].values() for x in ab if x]
        SPAN.setdefault(_k[0], []).append((min(_ts), max(_ts)))


def scheduled(line, now):
    """공식 시간표상 지금 한 방향에서 운행 중인 열차 수 (평일 시간표)"""
    t = now.hour * 3600 + now.minute * 60
    t = t + 86400 if t < 3 * 3600 else t
    return sum(1 for a, b in SPAN.get(line, []) if a <= t <= b) or None


def get_lines():
    base = json.loads((WEB / "live" / "baseline.json").read_text(encoding="utf-8"))["lines"]
    now = dt.datetime.now()
    slot = f"{'we' if now.weekday() >= 5 else 'wd'}{now.hour:02d}"

    def one(item):
        lid, nm = item
        rows = subway("realtimePosition", nm, 400)
        trains = {r.get("trainNo") for r in rows if r.get("trainNo")}
        exp = sum(1 for r in rows if r.get("directAt") in ("1", "7"))
        b = base.get(lid, {}).get(slot)
        sc = scheduled(lid, now)
        return {"line": lid, "name": nm, "now": len(trains), "express": exp,
                "sched": sc * 2 if sc else None,            # 양방향 = 한 방향 × 2
                "ratio": round(len(trains) / (sc * 2), 2) if sc else None,
                "base": b["med"] if b else None, "base_n": b["n"] if b else 0}

    u, cap = usage().get("subway", 0), LIMITS["subway"][2]
    if u + len(LINES) > cap:
        raise OverCap(f"오늘 서울 실시간 지하철 호출 {u}회 — 한도 보호({cap}회)로 멈춤")
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(one, LINES.items()))
    return {"slot": slot, "weekday": now.weekday() < 5, "lines": res}


# ---------- 도시데이터 ----------
def get_place(name):
    count_call("seoul")
    url = f"http://openapi.seoul.go.kr:8088/{ENV['SEOUL_OPENAPI_KEY']}/json/citydata/1/5/{quote(name)}"
    d = json.loads(http_get(url))
    c = d.get("CITYDATA")
    if not c:
        raise RuntimeError(str(d.get("RESULT") or d)[:200])
    lp = (c.get("LIVE_PPLTN_STTS") or [{}])[0]
    w = (c.get("WEATHER_STTS") or [{}])[0]
    subs = []
    for s in c.get("SUB_STTS") or []:
        subs.append({"name": s.get("SUB_STN_NM"), "line": s.get("SUB_STN_LINE")})
    sp = c.get("LIVE_SUB_PPLTN") or {}
    return {
        "name": c.get("AREA_NM"),
        "congest": lp.get("AREA_CONGEST_LVL"), "congest_msg": lp.get("AREA_CONGEST_MSG"),
        "ppl": [lp.get("AREA_PPLTN_MIN"), lp.get("AREA_PPLTN_MAX")], "ppl_time": lp.get("PPLTN_TIME"),
        "fcst": [{"t": f.get("FCST_TIME"), "lvl": f.get("FCST_CONGEST_LVL"),
                  "min": f.get("FCST_PPLTN_MIN"), "max": f.get("FCST_PPLTN_MAX")} for f in lp.get("FCST_PPLTN") or []],
        "weather": {"time": w.get("WEATHER_TIME"), "temp": w.get("TEMP"), "sens": w.get("SENSIBLE_TEMP"),
                    "hum": w.get("HUMIDITY"), "pcp": w.get("PRECIPITATION"), "pcp_type": w.get("PRECPT_TYPE"),
                    "msg": w.get("PCP_MSG"), "pm10": w.get("PM10_INDEX"),
                    "fcst": [{"t": f.get("FCST_DT"), "temp": f.get("TEMP"), "rain": f.get("RAIN_CHANCE"),
                              "pcp_type": f.get("PRECPT_TYPE"), "sky": f.get("SKY_STTS")} for f in w.get("FCST24HOURS") or []]},
        "events": [{"name": e.get("EVENT_NM"), "period": e.get("EVENT_PERIOD"), "place": e.get("EVENT_PLACE"),
                    "url": e.get("URL")} for e in c.get("EVENT_STTS") or []],
        "accidents": [{"type": a.get("ACDNT_TYPE"), "dtype": a.get("ACDNT_DTYPE"), "info": a.get("ACDNT_INFO"),
                       "time": a.get("ACDNT_OCCR_DT"), "end": a.get("EXP_CLR_DT")} for a in c.get("ACDNT_CNTRL_STTS") or []],
        "disaster": [{"msg": m.get("MSG"), "time": m.get("DST_SE_NM") or m.get("CRT_DT")} for m in c.get("LIVE_DST_MESSAGE") or []],
        "subway": subs,
        "sub_ppl": {"on30": [sp.get("SUB_30WTHN_GTON_PPLTN_MIN"), sp.get("SUB_30WTHN_GTON_PPLTN_MAX")],
                    "off30": [sp.get("SUB_30WTHN_GTOFF_PPLTN_MIN"), sp.get("SUB_30WTHN_GTOFF_PPLTN_MAX")],
                    "on_acc": [sp.get("SUB_ACML_GTON_PPLTN_MIN"), sp.get("SUB_ACML_GTON_PPLTN_MAX")]},
    }


# ---------- 뉴스 ----------
NEWS_Q = ["서울 지하철 파업", "서울 지하철 준법투쟁", "서울교통공사 노조", "철도노조 파업", "지하철 지연",
          "지하철 운행 중단", "전철 지연", "수도권 전철 운행"]
STRIKE = re.compile(r"파업|준법투쟁|태업|쟁의")
DELAY = re.compile(r"지연|운행\s*중단|운행\s*차질|멈춰|고장|장애|단전|탈선|사고|운행\s*조정|감축|감편")
END = re.compile(r"철회|타결|종료|끝났|끝내|마무리|정상\s*운행|정상화|복귀")
LINE_RE = re.compile(r"(?<![0-9~])([1-9])호선|경의중앙선|수인분당선|경춘선|신분당선|공항철도|신림선|우이신설선|경강선|서해선")
KORAIL = ["1호선", "3호선", "4호선", "경의중앙선", "수인분당선", "경춘선"]       # 코레일이 운영하는 광역 구간이 있는 노선
METRO = [f"{i}호선" for i in range(1, 9)]                                      # 서울교통공사
# 서울 지하철과 관계있는 말 / 다른 지역 이름 (제목에 다른 지역만 나오고 서울·수도권이 없으면 '다른 지역')
OTHER_RE = re.compile(r"부산|대구|광주|대전|울산|인천|경기도|김포|용인|의정부|세종|창원|천안|김해|양산|경전철|도시철도|GTX|KTX|SRT"
                      r"|파주|고양|수원|성남|안산|부천|평택|화성|남양주|충청|충남|충북|강원|전북|전남|경북|경남|제주|호남|영남")
RAIL_RE = re.compile(r"지하철|전철|철도|코레일|호선|열차|교통공사|메트로")              # 지하철·철도 기사만
FOREIGN_RE = re.compile(r"파리|RER|베이징|중국|일본|도쿄|뉴욕|런던|미국|영국|프랑스|독일|홍콩|대만")
TOPICS = [("파업", r"파업"), ("준법투쟁", r"준법투쟁|태업"), ("교섭", r"교섭|협상|조정|임단협"), ("철회·타결", END.pattern),
          ("지연", r"지연|차질"), ("운행 중단", r"운행\s*중단|멈춰|단전"), ("사고·고장", r"사고|고장|장애|탈선"),
          ("감축 운행", r"감축|감편|운행\s*조정"), ("비상수송", r"비상\s*수송|대체\s*교통|대체\s*인력|증차|셔틀")]


def news_chips(title):
    """제목에서 키워드 칩: 노선(노선 색) + 운영사 + 주제"""
    chips = [{"t": m, "line": m} for m in sorted({m.group(0) for m in LINE_RE.finditer(title)})]
    if re.search(r"서울교통공사|서울\s*지하철\s*노조|1~8호선", title):
        chips.append({"t": "서울교통공사 1~8호선", "op": "metro"})
    if re.search(r"철도노조|철도\s*파업|철도\s*노조|코레일|광역전철|수도권\s*전철", title):
        chips.append({"t": "코레일 구간", "op": "korail"})
    chips += [{"t": t, "topic": t} for t, rx in TOPICS if re.search(rx, title)]
    return chips


def news_region(title):
    if re.search(r"서울|수도권|서울교통공사", title):
        return "seoul"
    return "other" if OTHER_RE.search(title) else "seoul"   # 지역 이름이 없으면 서울(코레일 파업 등) 쪽으로


def get_news():
    seen, items = set(), []
    for q_ in NEWS_Q:
        count_call("news")
        url = "https://news.google.com/rss/search?q=" + quote(q_ + " when:3d") + "&hl=ko&gl=KR&ceid=KR:ko"
        s = http_get(url)
        for it in re.findall(r"<item>(.*?)</item>", s, re.S):
            t = html.unescape(re.search(r"<title>(.*?)</title>", it, re.S).group(1))
            link = re.search(r"<link>(.*?)</link>", it, re.S).group(1)
            pub = re.search(r"<pubDate>(.*?)</pubDate>", it, re.S).group(1)
            src = re.search(r"<source[^>]*>(.*?)</source>", it, re.S)
            title = re.sub(r"\s+-\s+[^-]+$", "", t).strip()
            key = re.sub(r"\W", "", title)[:30]
            if key in seen:
                continue
            seen.add(key)
            when = dt.datetime.strptime(pub[:25], "%a, %d %b %Y %H:%M:%S") + dt.timedelta(hours=9)
            kind = "strike" if STRIKE.search(title) else "delay" if DELAY.search(title) else None
            if not kind or not RAIL_RE.search(title) or FOREIGN_RE.search(title):
                continue
            lines = sorted({m.group(0) for m in LINE_RE.finditer(title)})
            if re.search(r"철도노조|철도\s*파업|철도\s*노조|코레일|광역전철|수도권\s*전철", title):
                lines = sorted(set(lines) | set(KORAIL))
            if re.search(r"서울교통공사|서울\s*지하철\s*노조|1~8호선", title):
                lines = sorted(set(lines) | set(METRO))
            region = news_region(title)
            items.append({"title": title, "link": link, "src": html.unescape(src.group(1)) if src else "",
                          "time": when.strftime("%Y-%m-%d %H:%M"), "kind": kind, "region": region,
                          "ended": bool(END.search(title)), "lines": lines if region == "seoul" else [],
                          "chips": news_chips(title)})
    items.sort(key=lambda x: x["time"], reverse=True)
    return {"items": items[:80], "queries": NEWS_Q}


STATIONS = router.stations()
PLACES = json.loads((WEB / "live" / "places.json").read_text(encoding="utf-8"))


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(WEB), **k)

    def log_message(self, fmt, *args):
        pass

    def send_json(self, obj):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            self.send_response(302)
            self.send_header("Location", "/live.html")
            self.end_headers()
        elif u.path == "/api/arrival" and q.get("station"):
            self.send_json(cached("arrival", q["station"], lambda: get_arrival(q["station"])))
        elif u.path == "/api/lines":
            self.send_json(cached("lines", "all", get_lines))
        elif u.path == "/api/place" and q.get("name"):
            self.send_json(cached("place", q["name"], lambda: get_place(q["name"])))
        elif u.path == "/api/places":
            self.send_json(PLACES)
        elif u.path == "/api/route" and q.get("from") and q.get("to"):
            d = dt.datetime.now()
            if q.get("at") and q["at"] != "now":
                hh, mm = (int(x) for x in q["at"].split(":"))
                d2 = d.replace(hour=hh, minute=mm, second=0, microsecond=0)
                d = d2 if d2 >= d - dt.timedelta(hours=1) else d2 + dt.timedelta(days=1)
            try:
                self.send_json(router.routes(q["from"].strip(), q["to"].strip(), d))
            except Exception as e:
                self.send_json({"_error": f"경로 계산 오류: {type(e).__name__}"})
        elif u.path == "/api/stations":
            self.send_json(STATIONS)
        elif u.path == "/api/usage":
            u_ = usage()
            self.send_json({"date": dt.date.today().isoformat(),
                            "items": [{"key": k, "name": v[0], "used": u_.get(k, 0), "limit": v[1], "stop": v[2]} for k, v in LIMITS.items()]})
        elif u.path == "/api/news":
            self.send_json(cached("news", "all", get_news))
        else:
            super().do_GET()


if __name__ == "__main__":
    port = 8000
    print(f"http://localhost:{port}/live.html  (끄려면 Ctrl+C)")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
