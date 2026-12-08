"""서울 지하철(1~9호선) 경로 탐색 — 공식 시간표로 실제 탈 열차를 따라가며 계산. server.py 의 /api/route 가 씀

    py router.py 동암 신촌 8:20       # 시험 출력

자료 (계산에 쓰는 것은 공식 자료만)
  공식 시간표    서울시 SearchSTNTimeTableByIDService, 평일, 1~9호선 전체 역 (fetch_timetable.py)
                 → 역 사이 시간, 급행 정차역, 실제 열차별 출발·도착 시각
  환승 보행      서울교통공사 환승 거리·소요 시간 (없으면 3분 가정)
  칸 혼잡도      서울교통공사 30분 단위 혼잡도 통계 (1~8호선)
시범 조사 데이터(2026-11-16~24)는 계산에 넣지 않고, 화면에서 근거 설명에만 씀

방법
1. 후보 찾기: 역 사이 시간(공식)으로 다익스트라. 환승 벌점 0·8·20분, 그리고 가장 빠른 길의 노선을 피한 길
   + 급행이 서는 구간이면 '급행만 타기' 후보를 따로 만듦
2. 후보마다 출발 시각을 1분씩 30번 바꿔 '역에 도착 → 다음 열차 → 환승 걷기 → 다음 열차'를 시간표대로 따라감
   → 걸리는 시간 중앙값·상위10%, 평균 대기, 차내 시간, 지금 출발 시 실제 탈 열차
반대 방향 시간표는 받지 않았으므로(호출 한도) 반대 방향은 같은 열차들의 시간 간격을 거꾸로 써서 근사함
"""
import bisect
import csv
import gzip
import heapq
import json
import re
import statistics as st
import sys
import datetime as dt
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "data" / "static"
LINE_ID = {f"0{i}호선": f"100{i}" for i in range(1, 10)}
LNAME = {v: k.lstrip("0") for k, v in LINE_ID.items()}
SAME_STATION = {"이수": "총신대입구"}          # 다른 이름, 같은 환승역
WALK_DEFAULT = 3.0
SAMPLES, STEP = 30, 60                         # 30번, 1분 간격


def fix(n):
    return re.sub(r"\(.*\)$", "", n).strip()


def tsec(s):
    if not s or s == "00:00:00":
        return None
    h, m, x = (int(v) for v in s.split(":"))
    t = h * 3600 + m * 60 + x
    return t + 86400 if t < 3 * 3600 else t


# ---------- 시간표 읽기 ----------
_raw = json.loads(gzip.decompress((STATIC / "timetable_all.json.gz").read_bytes()))
TRAINS = {}                      # (line, 열차번호, 방향, 순번) → {"x": 급행, "dest": 행선지, "s": {역: (도착, 출발)}, "seq": [역…]}
_tmp = defaultdict(list)
for v in _raw.values():
    line = LINE_ID.get(v["line"])
    if not line:
        continue
    nm = fix(v["name"])
    for r in v["rows"]:
        a, d = tsec(r["ARRIVETIME"]), tsec(r["LEFTTIME"])
        t = a or d
        if t is None:
            continue
        _tmp[(line, r["TRAIN_NO"], r["INOUT_TAG"])].append((t, nm, a or d, d or a, r["EXPRESS_YN"] == "D", r["SUBWAYENAME"]))
for (line, no, way), evs in _tmp.items():
    evs.sort()
    runs, cur = [], [evs[0]]
    for e in evs[1:]:
        # 3시간 넘게 비거나, 같은 역을 다시 지나면(2호선 순환선의 다음 바퀴) 새 운행으로 나눔
        if e[0] - cur[-1][0] > 3 * 3600 or any(e[1] == c[1] for c in cur):
            runs.append(cur)
            cur = []
        cur.append(e)
    runs.append(cur)
    for k, run in enumerate(runs):
        stops = {}
        for t, nm, a, d, x, dest in run:
            stops.setdefault(nm, (a, d))
        if len(stops) >= 2:
            TRAINS[(line, no, way, k)] = {"x": any(e[4] for e in run), "dest": run[-1][5], "s": stops,
                                          "seq": [nm for nm in dict.fromkeys(e[1] for e in run)]}
del _tmp, _raw

# 역별 출발 목록: (line, 역) → [(출발, 열차키)] 시각순
DEPS = defaultdict(list)
for key, tr in TRAINS.items():
    for nm, (a, d) in tr["s"].items():
        DEPS[(key[0], nm)].append((d, key))
for v in DEPS.values():
    v.sort()

# 역 사이 시간(공식): 일반 열차의 연속 정차역 → 중앙값. 다익스트라용 이웃
_seg = defaultdict(list)
for key, tr in TRAINS.items():
    if tr["x"]:
        continue
    seq = tr["seq"]
    for p, q in zip(seq, seq[1:]):
        dtm = (tr["s"][q][0] - tr["s"][p][1]) / 60
        if 0 < dtm < 20:
            _seg[(key[0], p, q)].append(dtm)
ADJ = defaultdict(dict)                         # (line, 역) → {(line, 역): 분}
for (line, p, q), xs in _seg.items():
    m = st.median(xs) + 0.5                     # 정차 시간 약 30초 포함
    for u, v in (((line, p), (line, q)), ((line, q), (line, p))):
        ADJ[u][v] = min(ADJ[u].get(v, 99), m)
BY_NAME = defaultdict(set)
for (line, nm) in list(ADJ):
    BY_NAME[SAME_STATION.get(nm, nm)].add((line, nm))

# 환승 보행
WALK = {}
WALK_M = {}                                     # 환승 통로 거리(m). 자료 없는 환승역은 없음
with open(STATIC / "transfer_distance.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        a, b = r["호선"], r["환승노선"]
        a = "100" + a[0] if a[0].isdigit() and a.endswith("호선") else None
        b = "100" + b[0] if b[0].isdigit() and b.endswith("호선") else None
        if a and b:
            nm = SAME_STATION.get(fix(r["환승역"]), fix(r["환승역"]))
            WALK[(nm, a, b)] = WALK[(nm, b, a)] = round(int(r["소요_초"]) / 60, 1)
            WALK_M[(nm, a, b)] = WALK_M[(nm, b, a)] = int(r["거리_m"])

# 칸 혼잡도 (요일 첫 글자, 노선, 역, 방향, 시) → 평균 %
CROWD = defaultdict(list)
with open(STATIC / "crowding.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        nm = {"서울역": "서울역"}.get(r["역"], fix(r["역"]))
        CROWD[(r["요일"][0], "100" + r["호선"][0], nm, r["상하구분"], int(r["시작"][:2]))].append(float(r["혼잡도_pct"]))
CROWD = {k: sum(v) / len(v) for k, v in CROWD.items()}


def crowd_weight(pct):
    """혼잡도(%) → 차내 시간 가중치. 34%≈좌석이 다 참, 100%=정원, 150%↑=몸이 닿음. Wardman & Whelan(2011) 범위에 맞춘 가정값"""
    if pct is None:
        return 1.0
    pts = [(0, 1.0), (34, 1.0), (100, 1.6), (150, 2.1), (200, 2.3)]
    if pct >= 200:
        return 2.3
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if pct <= x2:
            return y1 + (y2 - y1) * (pct - x1) / (x2 - x1)


def walk_min(nm, a, b):
    return WALK.get((SAME_STATION.get(nm, nm), a, b), WALK_DEFAULT)


# ---------- 다익스트라 ----------
def dijkstra(orig, dest, P=0.0, heavy=None):
    heavy = heavy or {}
    dist, prev, pq = {}, {}, []
    for n in BY_NAME.get(orig, ()):
        dist[n] = 3.0
        heapq.heappush(pq, (3.0, n))
    targets = BY_NAME.get(dest, set())
    while pq:
        c, u = heapq.heappop(pq)
        if c > dist.get(u, 1e9):
            continue
        if u in targets:
            path = [u]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return path[::-1]
        steps = [(v, t * heavy.get(v[0], 1.0)) for v, t in ADJ[u].items()]
        key = SAME_STATION.get(u[1], u[1])
        for v in BY_NAME[key]:
            if v[0] != u[0]:
                steps.append((v, walk_min(key, u[0], v[0]) + 3.0 + P))
        for v, t in steps:
            if c + t < dist.get(v, 1e9):
                dist[v], prev[v] = c + t, u
                heapq.heappush(pq, (c + t, v))
    return None


def legs_of(path):
    legs, cur = [], [path[0]]
    for n in path[1:]:
        if n[0] != cur[-1][0]:
            legs.append(cur)
            cur = [n]
        else:
            cur.append(n)
    legs.append(cur)
    return [{"l": lg[0][0], "o": lg[0][1], "d": lg[-1][1], "via": [n[1] for n in lg]} for lg in legs if len(lg) > 1]


# ---------- 시간표 따라가기 ----------
def expected_min(line, via):
    """역 사이 공식 시간(중앙값)으로 본 예상 탑승 시간(분)"""
    return sum(ADJ[(line, a)].get((line, b), 3.0) for a, b in zip(via, via[1:]))


# 2호선 순환선: 시간표가 한 바퀴(성수 → … → 뚝섬)마다 열차 번호가 바뀜 → 끝역 다음은 첫 역에서 출발하는 다음 바퀴로 이어 봄
LOOP_NEXT = {}
for _k, _tr in TRAINS.items():
    if _k[0] == "1002" and len(_tr["seq"]) >= 40:
        LOOP_NEXT[_tr["seq"][-1]] = _tr["seq"][0]


def _forward(line, o, d, t, express_only, ok):
    """t 이후 o 에서 정방향(받은 방향)으로 d 까지 → (출발, 도착, 열차키)"""
    deps = DEPS.get((line, o), [])
    i = bisect.bisect_left(deps, (t, ("",)))
    for dep, key in deps[i:i + 400]:
        tr = TRAINS[key]
        if express_only and not tr["x"]:
            continue
        s = tr["s"]
        if d in s and s[d][0] > dep:
            if ok(s[d][0] - dep):
                return dep, s[d][0], key
            continue
        end = tr["seq"][-1]
        if line == "1002" and end in LOOP_NEXT and d not in tr["seq"][tr["seq"].index(o):]:
            first, t_end = LOOP_NEXT[end], s[end][0]
            nd = DEPS.get((line, first), [])
            j = bisect.bisect_left(nd, (t_end, ("",)))
            for dep2, key2 in nd[j:j + 5]:
                s2 = TRAINS[key2]["s"]
                if TRAINS[key2]["seq"][0] == first and d in s2 and dep2 - t_end <= 15 * 60:
                    if ok(s2[d][0] - dep):
                        return dep, s2[d][0], key
                    break
    return None


def expected_min(line, via):
    """역 사이 공식 시간(중앙값)으로 본 예상 탑승 시간(분)"""
    return sum(ADJ[(line, a)].get((line, b), 3.0) for a, b in zip(via, via[1:]))


def next_train(line, o, d, t, express_only=False, max_sec=None):
    """t 이후 o 에서 타서 d 에 가는 첫 열차 → (출발, 도착, 열차키, 반대방향 근사 여부)
    max_sec: 이보다 오래 걸리는 열차는 버림 (순환선에서 한 바퀴 돌아오는 열차를 잘못 잡지 않게)"""
    ok = (lambda x: 0 < x <= max_sec) if max_sec else (lambda x: x > 0)
    f = _forward(line, o, d, t, express_only, ok)
    f = f + (False,) if f else None
    # 반대 방향(시간표를 받지 않은 방향): o 의 열차 출발 간격을 쓰고, 걸리는 시간은 d→o 정방향 시간을 거꾸로 씀
    deps = DEPS.get((line, o), [])
    i = bisect.bisect_left(deps, (t, ("",)))
    for dep, key in deps[i:i + 400]:
        if express_only and not TRAINS[key]["x"]:
            continue
        back = _forward(line, d, o, dep - (max_sec or 3600), express_only, ok)
        if back:
            r = (dep, dep + (back[1] - back[0]), key, True)
            # 정방향 열차를 찾았으면 그대로 (시간표를 받은 방향이 더 정확). 2호선은 순환선이라 더 일찍 도착하는 쪽
            if not f or (line == "1002" and r[1] < f[1]):
                return r
        break
    return f


def follow(legs, walks, t0, exp_flags):
    t, plan, wait = t0, [], 0
    for i, lg in enumerate(legs):
        if i:
            t += walks[i - 1] * 60
        ex = expected_min(lg["l"], lg["via"])
        lim = (ex * 1.15 + 3 if lg["l"] == "1002" else ex * 1.4 + 6) * 60    # 2호선은 반대쪽으로 도는 열차를 막으려고 더 엄격하게
        nt = next_train(lg["l"], lg["o"], lg["d"], t, exp_flags[i], lim)
        if not nt:
            return None
        dep, arr, key, rev = nt
        wait += dep - t
        plan.append({"dep": dep, "arr": arr, "x": TRAINS[key]["x"], "dest": TRAINS[key]["dest"], "rev": rev, "wait": dep - t})
        t = arr
    return {"total": (t - t0) / 60, "wait": wait / 60, "plan": plan}


def hhmm(s):
    s = int(s) % 86400
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}"


def week_char(d):
    return "평" if d.weekday() < 5 else "토" if d.weekday() == 5 else "일"


def evaluate(legs, exp_flags, d):
    walks = [walk_min(legs[i]["o"], legs[i - 1]["l"], legs[i]["l"]) for i in range(1, len(legs))]
    t0 = d.hour * 3600 + d.minute * 60
    if t0 < 3 * 3600:
        t0 += 86400
    sims = [follow(legs, walks, t0 + k * STEP, exp_flags) for k in range(SAMPLES)]
    ok = [s for s in sims if s]
    if len(ok) < SAMPLES // 2:
        return None
    tot = sorted(s["total"] for s in ok)
    first = ok[0]
    out_legs = []
    for i, lg in enumerate(legs):
        rides = [(s["plan"][i]["arr"] - s["plan"][i]["dep"]) / 60 for s in ok]
        waits = [s["plan"][i]["wait"] / 60 for s in ok]
        p = first["plan"][i]
        forward = not p["rev"]
        way = ("내선" if forward else "외선") if lg["l"] == "1002" else ("상선" if forward else "하선")
        cs = [CROWD.get((week_char(d), lg["l"], nm, way, d.hour)) for nm in lg["via"][:-1]]
        cs = [c for c in cs if c is not None]
        crowd = round(sum(cs) / len(cs)) if cs else None
        out_legs.append({**lg, "next": lg["via"][1], "n": len(lg["via"]) - 1, "exp": exp_flags[i],
                         "ride": round(st.median(rides), 1), "wait": round(st.mean(waits), 1),
                         "crowd": crowd, "crowd_max": round(max(cs)) if cs else None, "cw": round(crowd_weight(crowd), 2),
                         "dep": hhmm(p["dep"]), "arr": hhmm(p["arr"]), "train_x": p["x"], "dest": p["dest"], "approx": p["rev"]})
    walk_m = [WALK_M.get((SAME_STATION.get(legs[i]["o"], legs[i]["o"]), legs[i - 1]["l"], legs[i]["l"])) for i in range(1, len(legs))]
    return {"legs": out_legs, "walk": walks, "walk_m": walk_m,
            "ride": round(sum(l["ride"] for l in out_legs), 1),
            "wait": round(st.mean(s["wait"] for s in ok), 1),
            "p50": round(tot[len(tot) // 2], 1), "p90": round(tot[int(len(tot) * .9)], 1), "min": round(tot[0], 1),
            "now_total": round(first["total"], 1), "now_arr": hhmm(first["plan"][-1]["arr"]), "now_dep": hhmm(first["plan"][0]["dep"]),
            "samples": len(ok)}


def has_express(lg):
    deps = DEPS.get((lg["l"], lg["o"]), [])
    return any(TRAINS[k]["x"] and lg["d"] in TRAINS[k]["s"] for _, k in deps)


def route_name(legs):
    s = LNAME[legs[0]["l"]] + (" 급행" if legs[0].get("exp") else "")
    for lg in legs[1:]:
        s += f" → {lg['o']} → {LNAME[lg['l']]}" + (" 급행" if lg.get("exp") else "")
    return s


def routes(orig, dest, d):
    orig, dest = SAME_STATION.get(orig, orig), SAME_STATION.get(dest, dest)
    if orig not in BY_NAME or dest not in BY_NAME:
        return {"_error": "1~9호선 역 이름에서 찾지 못했어요"}
    if orig == dest:
        return {"_error": "출발역과 도착역이 같아요"}
    found, seen = [], set()

    def add(path, why):
        if not path:
            return
        legs = legs_of(path)
        if not legs:
            return
        variants = [[False] * len(legs)]
        flags = [has_express(lg) for lg in legs]
        if any(flags):
            variants.append(flags)
        for v in variants:
            key = tuple((lg["l"], lg["o"], lg["d"], x) for lg, x in zip(legs, v))
            if key in seen:
                continue
            seen.add(key)
            ev = evaluate(legs, v, d)
            if ev:
                ev.update({"why": why + (" · 급행만 타기" if any(v) else ""), "xfer": len(legs) - 1})
                ev["name"] = route_name(ev["legs"])
                found.append(ev)

    fast = dijkstra(orig, dest)
    add(fast, "가장 빠른 길")
    add(dijkstra(orig, dest, 8), "덜 갈아타는 길")
    add(dijkstra(orig, dest, 25), "가장 덜 갈아타는 길")
    if fast:
        add(dijkstra(orig, dest, 3, {n[0]: 1.6 for n in fast}), "다른 노선으로 가는 길")
    if not found:
        return {"_error": "이 시각에 갈 수 있는 열차를 찾지 못했어요 (막차 이후일 수 있어요)"}
    best = min(r["p50"] for r in found)
    found = [r for r in found if r["p50"] <= best * 1.4 + 8]
    app = min(found, key=lambda r: r["now_total"])
    for r in found:
        r["app"] = r is app
    return {"from": orig, "to": dest, "when": d.strftime("%Y-%m-%d %H:%M"), "weekday": d.weekday() < 5, "routes": found}


def stations():
    out = defaultdict(set)
    for (line, nm) in ADJ:
        out[nm].add(line)
    return [{"name": n, "lines": sorted(ls)} for n, ls in sorted(out.items())]


if __name__ == "__main__":
    o, t = sys.argv[1], sys.argv[2]
    hh, mm = (sys.argv[3] if len(sys.argv) > 3 else "8:00").split(":")
    res = routes(o, t, dt.datetime(2026, 12, 8, int(hh), int(mm)))
    for r in res.get("routes", []):
        print(f"{r['name']:<34} 보통 {r['p50']}분(최소 {r['min']}, 상위10% {r['p90']}) 차내 {r['ride']} 대기 {r['wait']} 보행 {r['walk']} {'[앱]' if r['app'] else ''} | {r['why']}")
        for l in r["legs"]:
            print(f"     {LNAME[l['l']]}{' 급행' if l['exp'] else ''} {l['o']}→{l['d']} {l['n']}역 {l['ride']}분 대기{l['wait']} 혼잡{l['crowd']} | 지금: {l['dep']}→{l['arr']} {l['dest']}행{' 급행' if l['train_x'] else ''}{' (반대방향 근사)' if l['approx'] else ''}")
    if "_error" in res:
        print(res)
