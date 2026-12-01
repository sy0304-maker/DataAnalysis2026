"""공연·경기가 있던 밤 vs 없던 밤: 공연장 역을 지나는 열차의 구간 시간 비교

    py events.py      → data/_log/events_check.txt

공연장 역 앞뒤 한 정거장 구간(앞 역 → 공연장 역 → 다음 역)을 지난 시간을 잰다.
관객이 한꺼번에 타면 공연장 역에서 문이 오래 열려 있어 이 시간이 늘어난다.
끝나는 시각 전후(끝나기 10분 전 ~ 50분 뒤)에 지나간 열차만 보고,
같은 시간대·같은 평일/주말이면서 그 역에 행사가 없던 날과 비교한다.
"""
import csv
import datetime as dt
import random
import statistics as st
from collections import defaultdict
from pathlib import Path

import build_site as b
from fatigue import _interp

ROOT = Path(__file__).resolve().parent
EVENTS = ROOT / "data" / "static" / "events.csv"

STATION_LINES = {"종합운동장": ["1002", "1009"], "동대입구": ["1003"], "구일": ["1001"], "올림픽공원": ["1005", "1009"],
                 "광화문": ["1005"], "남부터미널": ["1003"], "한강진": ["1006"]}
DURATION = {"농구": 120, "배구": 150, "콘서트": 150, "클래식": 120, "무용": 120, "마술": 120, "격투기": 240, "행사": 150, "야구": 150}
GUESS_START = "19:30"   # 시작 시각을 못 찾은 저녁 행사는 19:30으로 가정 (표에 '추정' 표시)
MIN_N = 4


def load_events():
    with open(EVENTS, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def weekend(day):
    return dt.date.fromisoformat(day).weekday() >= 5


def crossings(trains, stations, line, name):
    """공연장 역 앞뒤 구간을 지난 기록: {방향: [(운행일, 공연장역 시각 초, 구간 분)]}"""
    sids = sorted(s for s, n in stations.get(line, {}).items() if n == name)
    out = defaultdict(list)
    if not sids:
        return out
    v = sids[0]
    br = b.branch(v)
    same = sorted(s for s in stations[line] if b.branch(s) == br)
    i = same.index(v)
    n = b.LOOP.get(br)
    nb = [(same[i - 1], same[(i + 1) % len(same)])] if n else [(same[i - 1], same[i + 1])] if 0 < i < len(same) - 1 else []
    for a, c in nb:
        for lo, hi in ((a, c), (c, a)):
            label = f"{stations[line][lo]}→{stations[line][hi]}"
            for tr in trains:
                if tr["l"] != line:
                    continue
                pts = b.unwrap([p for p in tr["p"] if b.branch(p[0]) == br])
                for k in ([j * n for j in range(-2, 3)] if n else [0]):
                    lo2, hi2, v2 = lo + k, lo + k + b.step(lo, hi), lo + k + b.step(lo, v)
                    ta, tb, tv = _interp(pts, lo2), _interp(pts, hi2), _interp(pts, v2)
                    if ta is not None and tb is not None and 0 < tb - ta < 900:
                        out[label].append((tr["d"], tv if tv is not None else (ta + tb) / 2, (tb - ta) / 60))
                        break
    return out


def boot_diff(a, c, rng, reps=500):
    """중앙값 차이의 90% 범위 (열차를 다시 뽑아 보기)"""
    ds = sorted(st.median(rng.choices(a, k=len(a))) - st.median(rng.choices(c, k=len(c))) for _ in range(reps))
    return ds[int(reps * .05)], ds[int(reps * .95)]


def build(trains, stations):
    events = load_events()
    rng = random.Random(7)
    by_station = defaultdict(set)   # 역 → 행사 있던 날
    for e in events:
        by_station[e["역"]].add(e["날짜"])
    data_days = {tr["d"] for tr in trains}
    cache = {}
    rows = []
    for e in events:
        day, stn = e["날짜"], e["역"]
        start = e["시작"] or GUESS_START
        h, m = map(int, start.split(":"))
        end = (h * 60 + m + DURATION.get(e["구분"], 150)) * 60
        w0, w1 = end - 600, end + 3000
        row = {"d": day, "t": e["시작"], "guess": not e["시작"], "v": e["장소"], "s": stn, "k": e["구분"], "name": e["이름"],
               "cap": e["규모"], "end": end, "cmp": []}
        if (h < 15 and not weekend(day)) or day not in data_days:   # 평일 낮은 수집 시간대가 아님
            row["why"] = "평일 낮 공연(수집 안 한 시간)" if day in data_days else "이날 수집 데이터 없음"
            rows.append(row)
            continue
        for line in STATION_LINES.get(stn, []):
            key = (line, stn)
            if key not in cache:
                cache[key] = crossings(trains, stations, line, stn)
            for label, recs in cache[key].items():
                inwin = [r for r in recs if w0 <= r[1] <= w1]
                ev = [r[2] for r in inwin if r[0] == day]
                ctl_days = {r[0] for r in inwin if r[0] != day and r[0] not in by_station[stn] and weekend(r[0]) == weekend(day)}
                ctl = [r[2] for r in inwin if r[0] in ctl_days]
                if len(ev) < MIN_N or len(ctl) < MIN_N:
                    continue
                lo, hi = boot_diff(ev, ctl, rng)
                row["cmp"].append({"l": line, "dir": label, "n": len(ev), "ev": round(st.median(ev), 2),
                                   "nc": len(ctl), "dc": len(ctl_days), "ctl": round(st.median(ctl), 2),
                                   "diff": round(st.median(ev) - st.median(ctl), 2), "lo": round(lo, 2), "hi": round(hi, 2)})
        if not row["cmp"]:
            row["why"] = "비교할 열차가 부족함"
        rows.append(row)
    return {"events": rows, "window": [-10, 50], "guess_start": GUESS_START}


if __name__ == "__main__":
    trains, stations, _ = b.build_trajectories()
    res = build(trains, stations)
    lines = []
    for r in res["events"]:
        head = f"{r['d']} {r['t'] or '?'} {r['v']}({r['s']}) {r['name']}"
        if not r["cmp"]:
            lines.append(f"{head}  - {r.get('why')}")
        for c in r["cmp"]:
            lines.append(f"{head}  {c['l']} {c['dir']}: 행사날 {c['ev']}분(n={c['n']}) vs 평소 {c['ctl']}분(n={c['nc']}, {c['dc']}일) "
                         f"차이 {c['diff']:+} [{c['lo']:+}, {c['hi']:+}]")
    out = ROOT / "data" / "_log" / "events_check.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out)
