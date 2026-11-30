"""체감 시간(피로도)으로 후보 경로 비교 — build_site.py 가 불러서 web/data.js 의 "fatigue" 로 넣음

    py fatigue.py        # 사례·시간대별 결과를 표로 출력

경로마다, 시간대마다 실제 수집 데이터로 아래 재료를 만듦 (가중치는 사이트에서 곱함 → 선호를 바꿔 볼 수 있게)
  차내 시간   구간 실제 소요 시간 중앙값 (같은 시간대, 같은 열차 종류)
  혼잡       crowding.csv (서울교통공사 1~8호선, 30분 단위) 구간 평균 → 가중치. 9호선·코레일 구간은 자료 없음
  대기       공식 시간표에서 이 구간을 가는 열차(급행만/아무 열차)의 간격 h 로 '아무 때나 역에 왔을 때' 평균 대기 = Σh² / (2Σh)
             (실측 궤적은 종착역 출발이나 끊긴 궤적 때문에 열차를 빠뜨려 간격이 부풀어서 시간표를 씀)
  앱 기준     같은 시간표의 차내 시간 중앙값 + 환승 보행 + 평균 대기 → 지도 앱처럼 '가장 빠른 경로'를 고름
  환승 보행   transfer_distance.csv (1.2 m/s 기준 시간)
  지각 위험   대기·차내 시간을 실제 분포에서 뽑아 4000번 모의 → 전체 시간 상위 10% − 중앙값
"""
import csv
import random
import statistics as st
import datetime as dt
from collections import defaultdict
from pathlib import Path

import build_site as b

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "data" / "static"
ALIAS = {"서울": "서울역"}           # 위치 API 역 이름 → 공사 자료 역 이름
LINE_NAME = {f"100{i}": f"{i}호선" for i in range(1, 10)}

# (노선, 승차역, 하차역, 열차: exp=급행만 / any=먼저 오는 열차)
CASES = [
    {"id": "school", "name": "통학 · 동암 → 신촌", "note": "인천에서 대학가로. 급행을 기다릴까, 먼저 오는 걸 탈까, 시청에서 갈아탈까",
     "routes": [
         {"id": "exp", "name": "1호선 급행 → 신도림 → 2호선", "legs": [("1001", "동암", "신도림", "exp"), ("1002", "신도림", "신촌", "any")]},
         {"id": "any", "name": "1호선 먼저 오는 열차 → 신도림 → 2호선", "legs": [("1001", "동암", "신도림", "any"), ("1002", "신도림", "신촌", "any")]},
         {"id": "cityhall", "name": "1호선 → 시청 → 2호선", "legs": [("1001", "동암", "시청", "any"), ("1002", "시청", "신촌", "any")]},
     ]},
    {"id": "office", "name": "출근 · 사당 → 시청", "note": "환승 없이 오래 탈까, 갈아타고 빨리 갈까",
     "routes": [
         {"id": "l2", "name": "2호선 한 번에 (신도림·홍대 경유)", "legs": [("1002", "사당", "시청", "any")]},
         {"id": "l4l1", "name": "4호선 → 서울역 → 1호선", "legs": [("1004", "사당", "서울", "any"), ("1001", "서울", "시청", "any")]},
     ]},
    {"id": "gimpo", "name": "직장 · 김포공항 → 여의도", "note": "9호선 급행·일반, 5호선",
     "routes": [
         {"id": "exp", "name": "9호선 급행만", "legs": [("1009", "김포공항", "여의도", "exp")]},
         {"id": "any", "name": "9호선 먼저 오는 열차", "legs": [("1009", "김포공항", "여의도", "any")]},
         {"id": "l5", "name": "5호선", "legs": [("1005", "김포공항", "여의도", "any")]},
     ]},
    {"id": "concert", "name": "공연 귀가 · 종합운동장 → 고속터미널", "note": "잠실 공연·경기 끝나고",
     "routes": [
         {"id": "exp", "name": "9호선 급행만", "legs": [("1009", "종합운동장", "고속터미널", "exp")]},
         {"id": "any", "name": "9호선 먼저 오는 열차", "legs": [("1009", "종합운동장", "고속터미널", "any")]},
         {"id": "l2l3", "name": "2호선 → 교대 → 3호선", "legs": [("1002", "종합운동장", "교대", "any"), ("1003", "교대", "고속터미널", "any")]},
     ]},
]

# (id, 이름, 주말?, 시작 시, 끝 시)
SLOTS = [
    ("wd_am", "평일 출근 07–09시", False, 7, 9),
    ("wd_mid", "평일 낮 12–14시", False, 12, 14),
    ("wd_pm", "평일 퇴근 17–19시", False, 17, 19),
    ("wd_night", "평일 밤 20–22시", False, 20, 22.5),
    ("we_day", "주말 낮 13–17시", True, 13, 17),
    ("we_eve", "주말 저녁 17–22시", True, 17, 22.5),
]
MIN_RIDES, MIN_GAPS, SIMS, BOOT = 6, 4, 4000, 400


def crowd_weight(pct):
    """혼잡도(%) → 차내 시간 가중치. 34% ≈ 좌석이 다 참, 100% = 정원(서서 가기), 150%↑ = 몸이 닿는 혼잡.
    Wardman & Whelan(2011) 범위(앉아서 약 1.2배, 매우 혼잡하게 서서 약 2.3배)에 맞춘 구간별 직선 — 가정값"""
    if pct is None:
        return 1.0
    pts = [(0, 1.0), (34, 1.0), (100, 1.6), (150, 2.1), (200, 2.3)]
    if pct >= pts[-1][0]:
        return pts[-1][1]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if pct <= x2:
            return y1 + (y2 - y1) * (pct - x1) / (x2 - x1)


def _interp(pts, v):
    for (s1, t1), (s2, t2) in zip(pts, pts[1:]):
        if s1 == v:
            return t1
        if (s1 - v) * (s2 - v) < 0 and t2 - t1 <= b.MAX_BRACKET:
            return t1 + (t2 - t1) * (v - s1) / (s2 - s1)
    return pts[-1][1] if pts and pts[-1][0] == v else None


def leg_records(trains, stations, line, o_name, d_name):
    """이 구간을 실제로 지나간 열차들: [(운행일, 승차역 시각 초, 소요 분, 급행)]"""
    inv = {v: k for k, v in stations.get(line, {}).items()}
    o, d = inv.get(o_name), inv.get(d_name)
    if o is None or d is None or b.branch(o) != b.branch(d):
        return []
    n, delta = b.LOOP.get(b.branch(o)), b.step(o, d)  # 순환선은 짧은 쪽으로
    out = []
    for tr in trains:
        if tr["l"] != line:
            continue
        pts = b.unwrap([p for p in tr["p"] if b.branch(p[0]) == b.branch(o)])
        for ov in ([o + k * n for k in range(-2, 3)] if n else [o]):
            ta, tb = _interp(pts, ov), _interp(pts, ov + delta)
            if ta is not None and tb is not None and tb > ta:
                out.append((tr["d"], ta, (tb - ta) / 60, tr["x"]))
                break
    if out:  # 반대쪽으로 한 바퀴 돈 기록 등 이상값 제거
        med = st.median(r[2] for r in out)
        out = [r for r in out if r[2] <= 2 * med]
    return out


def leg_path(stations, line, o_name, d_name):
    """승차역부터 하차 직전 역까지 역 이름, 방향(상선/하선/내선/외선)"""
    inv = {v: k for k, v in stations[line].items()}
    o, d = inv[o_name], inv[d_name]
    sids = sorted(s for s in stations[line] if b.branch(s) == b.branch(o))
    delta = b.step(o, d)
    i, k = sids.index(o), (1 if delta > 0 else -1)
    names = []
    while sids[i % len(sids)] != d and len(names) < len(sids):
        names.append(stations[line][sids[i % len(sids)]])
        i += k
    if line == "1002":
        way = "외선" if delta > 0 else "내선"
    else:
        way = "하선" if delta > 0 else "상선"
    return names, way


def load_crowding():
    out = defaultdict(list)
    f = STATIC / "crowding.csv"
    if f.exists():
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                out[(r["요일"], r["호선"], r["역"], r["상하구분"], r["시작"])].append(float(r["혼잡도_pct"]))
    return out


def leg_crowd(crowd, stations, leg, slot):
    line, o, d, _ = leg
    if line not in LINE_NAME:
        return None
    names, way = leg_path(stations, line, o, d)
    days = ["토요일", "일요일"] if slot[2] else ["평일"]
    halves = [f"{int(h):02d}:{int(round((h % 1) * 60)):02d}" for h in [slot[3] + 0.5 * i for i in range(int((slot[4] - slot[3]) * 2))]]
    vals, hit = [], 0
    for nm in names:
        v = [x for day in days for t in halves for x in crowd.get((day, LINE_NAME[line], ALIAS.get(nm, nm), way, t), [])]
        if v:
            hit += 1
            vals.append(st.mean(v))
    if not names or hit / len(names) < 0.5:   # 역 절반 이상 자료가 있어야 씀 (코레일·9호선 구간은 없음)
        return None
    return round(st.mean(vals), 1)


def load_transfer():
    out = {}
    f = STATIC / "transfer_distance.csv"
    if f.exists():
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                out[(r["호선"], r["환승역"], r["환승노선"])] = int(r["소요_초"]) / 60
    return out


def walk_min(transfer, a_line, station, b_line):
    s = ALIAS.get(station, station)
    a, c = LINE_NAME.get(a_line, a_line), LINE_NAME.get(b_line, b_line)
    return transfer.get((a, s, c)) or transfer.get((c, s, a))


def load_timetable():
    """(노선, 역, 요일 1|2|3) → {열차번호: (시각 초, 급행)}"""
    out = defaultdict(dict)
    f = STATIC / "timetable.csv"
    if f.exists():
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                out[(r["노선"], r["역"], r["요일"])][int(r["열차번호"])] = (int(r["도착_초"]), r["급행"] == "True")
    return out


def planned(tt, leg, slot):
    """시간표상 이 구간 열차: 간격 목록(분), 차내 시간 목록(분)"""
    line, o, d, mode = leg
    o, d = ALIAS.get(o, o), ALIAS.get(d, d)
    gaps, rides = [], []
    for week in (("2", "3") if slot[2] else ("1",)):
        a, c = tt.get((line, o, week), {}), tt.get((line, d, week), {})
        deps = []
        for no, (ta, x) in a.items():
            if no in c and 0 < c[no][0] - ta < 7200 and (mode == "any" or x):
                if slot[3] * 3600 <= ta < slot[4] * 3600:
                    rides.append((c[no][0] - ta) / 60)
                deps.append(ta)
        deps.sort()
        gaps += [(y - x2) / 60 for x2, y in zip(deps, deps[1:]) if slot[3] * 3600 <= x2 < slot[4] * 3600 and y > x2]
    return gaps, rides


def in_slot(day, t, slot):
    wd = dt.date.fromisoformat(day).weekday() >= 5
    return wd == slot[2] and slot[3] * 3600 <= t < slot[4] * 3600


def build(trains, stations):
    crowd, transfer, tt = load_crowding(), load_transfer(), load_timetable()
    rng = random.Random(2026)
    cache = {}
    out_cases = []
    for case in CASES:
        routes_out = []
        for r in case["routes"]:
            legs_meta = []
            for line, o, d, mode in r["legs"]:
                key = (line, o, d)
                if key not in cache:
                    cache[key] = leg_records(trains, stations, line, o, d)
                legs_meta.append({"l": line, "o": o, "d": d, "m": mode})
            walks = []
            for a, c in zip(r["legs"], r["legs"][1:]):
                walks.append(round(walk_min(transfer, a[0], a[2], c[0]) or 3.0, 1))  # 자료 없으면 3분으로 가정
            slots = {}
            for slot in SLOTS:
                legs, ok = [], True
                for leg in r["legs"]:
                    recs = [x for x in cache[leg[:3]] if leg[3] == "any" or x[3] == 1]
                    rides = [x[2] for x in recs if in_slot(x[0], x[1], slot)]
                    gaps, plan = planned(tt, leg, slot)
                    if len(rides) < MIN_RIDES or len(gaps) < MIN_GAPS:
                        ok = False
                        break
                    c = leg_crowd(crowd, stations, leg, slot) if leg[0] in stations else None
                    cum, acc = [], 0
                    for g in gaps:
                        acc += g
                        cum.append(acc)
                    legs.append({"rides": rides, "gaps": gaps, "cum": cum, "crowd": c, "plan": st.median(plan) if plan else None})
                if not ok:
                    continue
                sims = []
                for _ in range(SIMS):
                    tot = sum(walks)
                    for lg in legs:
                        h = rng.choices(lg["gaps"], cum_weights=lg["cum"])[0]   # 긴 간격일수록 그 사이에 도착할 확률이 큼
                        tot += rng.uniform(0, h) + rng.choice(lg["rides"])
                    sims.append(tot)
                sims.sort()
                ride = [st.median(lg["rides"]) for lg in legs]
                # 차내 시간 중앙값의 표본 오차: 관측 열차를 다시 뽑아(부트스트랩) 합계 중앙값이 90% 확률로 들어가는 범위
                boot = sorted(sum(st.median(rng.choices(lg["rides"], k=len(lg["rides"]))) for lg in legs) for _ in range(BOOT))
                ci = (boot[int(BOOT * 0.95)] - boot[int(BOOT * 0.05)]) / 2
                wait = [sum(g * g for g in lg["gaps"]) / (2 * sum(lg["gaps"])) for lg in legs]
                slots[slot[0]] = {
                    "n": min(len(lg["rides"]) for lg in legs),
                    "ride": [round(x, 1) for x in ride],
                    "crowd": [lg["crowd"] for lg in legs],
                    "cw": [round(crowd_weight(lg["crowd"]), 2) for lg in legs],
                    "wait": [round(x, 1) for x in wait],
                    "hw": [round(st.median(lg["gaps"]), 1) for lg in legs],
                    "plan": [round(lg["plan"], 1) if lg["plan"] else None for lg in legs],   # 시간표(앱) 차내 시간
                    "p50": round(sims[len(sims) // 2], 1),
                    "p90": round(sims[int(len(sims) * 0.9)], 1),
                    "ci": round(ci, 1),   # ± 분, 데이터 양에서 오는 오차
                }
            routes_out.append({"id": r["id"], "name": r["name"], "legs": legs_meta, "walk": walks, "slots": slots})
        out_cases.append({"id": case["id"], "name": case["name"], "note": case["note"], "routes": routes_out})
    return {"slots": [{"id": s[0], "name": s[1]} for s in SLOTS], "cases": out_cases}


if __name__ == "__main__":
    trains, stations, _ = b.build_trajectories()
    res = build(trains, stations)
    lines = []
    for c in res["cases"]:
        lines.append(f"\n## {c['name']}")
        for s in res["slots"]:
            for r in c["routes"]:
                v = r["slots"].get(s["id"])
                if v:
                    lines.append(f"{s['name']:<14} {r['name']:<28} n={v['n']:<4} 차내{v['ride']} 혼잡{v['crowd']}→{v['cw']} "
                                 f"계획{v['plan']} 대기{v['wait']} (간격{v['hw']}) 보행{r['walk']} 중앙{v['p50']} 상위10%{v['p90']} 오차±{v['ci']}")
    out = ROOT / "data" / "_log" / "fatigue_check.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{out} 에 저장")
