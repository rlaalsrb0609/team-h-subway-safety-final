from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from uuid import uuid4
import os
import re
import pandas as pd
import requests
from fastapi import FastAPI, HTTPException, Query
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
app = FastAPI(title="팀 H 안전요원 배치")
WEEK = timedelta(days=7)

def today():
    return datetime.now(timezone(timedelta(hours=9))).date()

def fetch(day, key):
    records = []
    page = 1
    expected = None
    while True:
        res = requests.get("https://apis.data.go.kr/B553766/psgr/getStnPsgr",
            params=dict(serviceKey=key, pasngYmd=day.strftime("%Y%m%d"), pageNo=page,
                        numOfRows=1000, dataType="JSON"), timeout=30)
        res.raise_for_status()
        payload = res.json()["response"]
        if str(payload["header"]["resultCode"]) != "00":
            raise HTTPException(502, "공공 API 응답 오류. 활용 승인과 조회 날짜를 확인하세요.")
        body = payload["body"]
        total = int(body["totalCount"])
        if expected is None:
            expected = total
        if total != expected:
            raise ValueError("조회 중 건수 변경")
        rows = (body.get("items") or {}).get("item") or []
        if isinstance(rows, dict):
            rows = [rows]
        records.extend(rows)
        if len(records) == total:
            break
        if not rows or len(records) > total:
            raise ValueError("페이지 건수 오류")
        page += 1
    df = pd.DataFrame(records)
    if not df.empty:
        folder = ROOT / "data/raw"
        folder.mkdir(exist_ok=True)
        tmp = folder / (uuid4().hex + ".tmp")
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        tmp.replace(folder / f"ridership_raw_{day:%Y%m%d}.csv")
    return df

def clean(s):
    return s.astype("string").str.replace(r"\([^()]*\)|（[^（）]*）", "", regex=True).str.strip()

def calculate(df, staff):
    f = pd.read_excel(ROOT / "data/facilities.xlsx", sheet_name=1, header=1).dropna(subset=["역명"])
    facilities = f.groupby(clean(f["역명"]))["합계"].sum()
    d = df.loc[df.trnscdUserSeCdNm.eq("우대권")].copy()
    d["역명"] = clean(d.stnNm)
    for line, old, new in [("4호선","당고개","불암산"),("7호선","뚝섬유원지","자양")]:
        d.loc[d.lineNm.eq(line) & d["역명"].eq(old),"역명"] = new
    for c in ["rideNope","gffNope"]:
        d[c] = pd.to_numeric(d[c],errors="coerce")
    valid = d.drop_duplicates().dropna(subset=["역명","pasngHr","lineNm","rideNope","gffNope"])
    valid = valid.copy()
    hours = pd.to_numeric(valid["pasngHr"], errors="raise").astype(int)
    starts = (hours // 6) * 6
    valid["pasngHr"] = starts.map(lambda h: f"{h:02d}–{h+6:02d}시")
    g = valid.groupby(["lineNm","역명","pasngHr"],as_index=False)[["rideNope","gffNope"]].sum()
    g = g.rename(columns={"lineNm":"호선","pasngHr":"근무 구간","rideNope":"승차","gffNope":"하차"})
    g["시설 수"] = g["역명"].map(facilities)
    missing = g["시설 수"].isna()
    audit = {"원본 행":len(df),"우대권 외 제외":len(df)-len(d),"중복·결측 제외":len(d)-len(valid),"정리 후 행":len(valid),"카드 통합 후 행":len(g),"매칭 성공 행":int((~missing).sum()),"매칭 실패 행":int(missing.sum()),"전체 역":g["역명"].nunique(),"성공 역":g.loc[~missing,"역명"].nunique(),"실패 역":g.loc[missing,"역명"].nunique()}
    failed = g.loc[missing,"역명"].value_counts().to_dict()
    g = g.loc[~missing].copy()
    g["승하차 인원"] = g["승차"] + g["하차"]
    n = g["승하차 인원"]
    f = g["시설 수"]
    g["승하차 점수"] = n/n.max() if n.max()>0 else 0
    g["시설 부족 점수"] = (f.max()-f)/(f.max()-f.min()) if f.max()>f.min() else 0.5
    g["우선순위"] = 0.8 * g["승하차 점수"] + 0.2 * g["시설 부족 점수"]
    if not g.empty:
        total = g["우선순위"].sum()
        if total<=0:
            raise HTTPException(422,"점수 합계가 0이어서 배치 비율을 계산할 수 없습니다.")
        share = g["우선순위"]/total
        g["배치 비율(%)"] = 100*share
        if staff is not None:
            quota = staff*share
            assigned = quota.astype(int)
            extra = (quota-assigned).sort_values(ascending=False,kind="stable").head(staff-int(assigned.sum())).index
            assigned.loc[extra] += 1
            g["추천 인원"] = assigned
    return dict(rows=g.sort_values("우선순위",ascending=False).to_dict("records"),audit=audit,failed=failed)

@app.get("/allocation")
def allocation(plan:date, staff:int|None=Query(None,ge=0,le=1000000)):
    if not today()<=plan<=today()+timedelta(days=6):
        raise HTTPException(422,"배치 예정일은 오늘부터 6일 뒤까지 선택하세요.")
    day = plan-WEEK
    key = os.getenv("DATA_GO_KR_API_KEY")
    source = "공공 API" if key else "샘플"
    actual = day if key else date(2026,11,22)
    try:
        df = fetch(day,key) if key else pd.read_csv(ROOT/"data/sample/20261122.csv",dtype=str)
        result = calculate(df,staff) if not df.empty else dict(rows=[],audit={"원본 행":0},failed={})
    except (requests.RequestException,ValueError,KeyError,OSError,AttributeError):
        raise HTTPException(502,"데이터를 읽지 못했습니다. 인증키·네트워크·자료 형식을 확인하세요.") from None
    return dict(plan=str(plan),requested=str(day),actual=str(actual),source=source,**result)

