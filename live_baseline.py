"""실시간 사이트(web/live.html)가 쓰는 '평소 기준값' 만들기 → web/live/baseline.json

    py live_baseline.py

1. 노선별 평소 운행 열차 수: 시범 수집(2026-11-16~24, 준법투쟁 전)의 열차 위치 스냅샷마다
   노선 위 열차(trainNo) 수를 세고, (노선, 평일/주말, 시) 별 중앙값을 냄.
   → 지금 운행 열차 수와 비교해서 '평소보다 열차가 N% 적다'를 계산 (배차 간격 ≈ 운행 열차 수에 반비례)
2. 사례 경로 체감 시간 재료: fatigue.py 결과 (사례 4개 × 경로 2~3개 × 시간대)
3. 도착 안내 보정: "N번째 전역" 안내 뒤 실제 대기(분), "N분 후" 안내의 실제 오차(분) — 역별, 없으면 전체
"""
import gzip
import json
import statistics as st
import datetime as dt
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "web" / "live"
STRIKE_START = "2026-11-25"   # 철도노조 준법투쟁 전 날짜만 기준값으로 씀


def line_counts():
    snap = defaultdict(set)   # (line, fetched_at) → trainNo
    for f in sorted((ROOT / "data" / "subway_position").glob("*.jsonl.gz")):
        if f.name[:10] >= STRIKE_START:
            continue
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for ln in fh:
                r = json.loads(ln)
                if r.get("trainNo"):
                    snap[(r["subwayId"], r["_fetched_at"][:16])].add(r["trainNo"])
    by = defaultdict(list)
    for (line, t), trains in snap.items():
        d = dt.datetime.fromisoformat(t)
        kind = "we" if d.weekday() >= 5 else "wd"
        by[(line, kind, d.hour)].append(len(trains))
    out = defaultdict(dict)
    for (line, kind, h), xs in sorted(by.items()):
        if len(xs) >= 3:
            out[line][f"{kind}{h:02d}"] = {"med": st.median(xs), "n": len(xs)}
    return out


def site_data():
    s = (ROOT / "web" / "data.js").read_text(encoding="utf-8")
    return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))


def q(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(len(xs) * p))], 1)


def board_calib(D):
    """도착 안내판 보정값. nth: 'k번째 전역' → 실제 대기 중앙값·상위10%, eta: 'N분 후' 안내 오차"""
    nth = defaultdict(list)
    for r in D["nth"]:
        nth[(r["s"], r["k"])].append(r["wait"])
        nth[("*", r["k"])].append(r["wait"])
    eta = defaultdict(list)
    for r in D["eta"]:
        eta[r["s"]].append(r["err"])
        eta["*"].append(r["err"])
    return {
        "nth": {f"{s}|{k}": {"med": q(v, .5), "p90": q(v, .9), "n": len(v)} for (s, k), v in nth.items() if len(v) >= 5},
        "eta": {s: {"med": q(v, .5), "p90": q(v, .9), "ok1": round(sum(abs(x) <= 1 for x in v) / len(v), 2), "n": len(v)}
                for s, v in eta.items() if len(v) >= 20},
    }


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data = {"built": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "period": "2026-11-16 ~ 11-24 (준법투쟁 전)",
            "lines": line_counts()}
    D = site_data()
    data["fatigue"] = D["fatigue"]
    data["board"] = board_calib(D)
    (OUT / "baseline.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for line, v in data["lines"].items():
        print(line, " ".join(f"{k}:{x['med']:g}" for k, x in list(v.items())[:8]), "...")
