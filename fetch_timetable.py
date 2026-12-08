"""서울시 지하철 공식 시간표 전체 받기 → data/static/timetable_all.json.gz

    py fetch_timetable.py          # 이미 받은 역은 건너뜀 (중간에 끊겨도 다시 실행하면 이어 받음)

서울 열린데이터광장 일반 인증키
  SearchSTNBySubwayLineInfo     전체 역 목록 (역 코드)            1회
  SearchSTNTimeTableByIDService 역별 시간표 (평일, 한 방향)        역마다 1회
한 방향만 받는 이유: 같은 열차번호의 역별 시각을 이으면 역 사이 시간과 정차역이 나오고,
반대 방향 소요 시간은 거의 같아서 호출 수를 절반으로 줄임 (일일 호출 한도)
"""
import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from collector import http_get, load_env

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "static" / "timetable_all.json.gz"
LIST = ROOT / "data" / "static" / "stations_api.json"
LINES = ["01호선", "02호선", "03호선", "04호선", "05호선", "06호선", "07호선", "08호선", "09호선",
         "경의선", "수인분당선", "신분당선", "공항철도", "경춘선", "우이신설경전철", "신림선"]
KEEP = ("TRAIN_NO", "ARRIVETIME", "LEFTTIME", "SUBWAYENAME", "EXPRESS_YN", "INOUT_TAG", "WEEK_TAG")


def main():
    key = load_env()["SEOUL_OPENAPI_KEY"]
    if not LIST.exists():
        d = json.loads(http_get(f"http://openapi.seoul.go.kr:8088/{key}/json/SearchSTNBySubwayLineInfo/1/1000/%20/%20/%20"))
        LIST.write_text(json.dumps(d["SearchSTNBySubwayLineInfo"]["row"], ensure_ascii=False), encoding="utf-8")
    sts = [s for s in json.loads(LIST.read_text(encoding="utf-8")) if s["LINE_NUM"] in LINES]
    have = json.loads(gzip.decompress(OUT.read_bytes())) if OUT.exists() else {}
    todo = [s for s in sts if s["STATION_CD"] not in have]
    print(f"역 {len(sts)} · 받은 역 {len(have)} · 남은 역 {len(todo)}", flush=True)

    def one(s):
        for attempt in range(3):
            try:
                d = json.loads(http_get(f"http://openapi.seoul.go.kr:8088/{key}/json/SearchSTNTimeTableByIDService/1/1000/{s['STATION_CD']}/1/1/"))
                rows = (d.get("SearchSTNTimeTableByIDService") or {}).get("row") or []
                code = (d.get("SearchSTNTimeTableByIDService") or d.get("RESULT") or {}).get("RESULT", d.get("RESULT", {}))
                return s, [{k: r.get(k) for k in KEEP} for r in rows], code
            except Exception as e:
                err = str(e)[:80]
                time.sleep(1 + attempt)
        return s, None, err

    done = 0
    with ThreadPoolExecutor(4) as ex:
        for s, rows, code in ex.map(one, todo):
            done += 1
            if rows is None:
                print("실패", s["STATION_NM"], s["LINE_NUM"], code, flush=True)
                continue
            have[s["STATION_CD"]] = {"name": s["STATION_NM"], "line": s["LINE_NUM"], "fr": s["FR_CODE"], "rows": rows}
            if done % 50 == 0:
                OUT.write_bytes(gzip.compress(json.dumps(have, ensure_ascii=False).encode()))
                print(f"{done}/{len(todo)}", flush=True)
    OUT.write_bytes(gzip.compress(json.dumps(have, ensure_ascii=False).encode()))
    empty = [v["name"] + "/" + v["line"] for v in have.values() if not v["rows"]]
    print(f"완료: 역 {len(have)} · 시간표 없는 역 {len(empty)} {empty[:20]}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
