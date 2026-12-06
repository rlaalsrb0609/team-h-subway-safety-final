from datetime import datetime, timedelta, timezone
import os

import pandas as pd
import requests
import streamlit as st


def distribute(selected, staff):
    result = selected.sort_values(
        ["우선순위", "호선", "역명", "근무 구간"],
        ascending=[False, True, True, True],
    ).reset_index(drop=True)
    weights = result["우선순위"]
    shares = weights / weights.sum()
    quotas = staff * shares
    counts = quotas.astype(int)
    remainder = staff - int(counts.sum())
    winners = (quotas - counts).nlargest(remainder).index
    counts.loc[winners] += 1
    result["배치 비율(%)"] = 100 * shares
    result["추천 인원"] = counts
    return result


st.set_page_config(page_title="지하철 안전요원 배치", layout="wide")
st.title("지하철 안전요원 배치")
today = datetime.now(timezone(timedelta(hours=9))).date()
plan = st.date_input("배치 예정일", today, min_value=today, max_value=today+timedelta(days=6))
st.caption(f"API 조회일  {plan-timedelta(days=7)}")
if st.button("역별 우선순위 조회", type="primary"):
    st.session_state.pop("result", None)
    try:
        with st.spinner("승하차 자료와 시설 현황을 결합하는 중"):
            url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000") + "/allocation"
            response = requests.get(url, params={"plan": str(plan)}, timeout=600)
            if response.ok:
                st.session_state.result = response.json()
                st.session_state.version = st.session_state.get("version", 0) + 1
            else:
                st.error(response.json().get("detail", "조회 오류"))
    except (requests.RequestException, ValueError):
        st.error("API 서버 연결을 확인한 뒤 다시 조회하세요.")

data = st.session_state.get("result")
if not data or data["plan"] != str(plan):
    st.stop()
st.info(f"{data['source']} 자료 · 실제 분석일 {data['actual']}")
with st.expander("건수 검증 및 매칭 실패 역"):
    st.write(data["audit"])
    st.write(data["failed"] or "매칭 실패 역 없음")
frame = pd.DataFrame(data["rows"])
if frame.empty:
    st.info("해당 날짜의 배치 후보가 없습니다.")
    st.stop()
frame = frame.drop(columns=["배치 비율(%)", "추천 인원"], errors="ignore")
st.subheader("근무 구간별 배치 후보 선택")
st.caption("우선순위 = 승하차 점수 × 80% + 시설 부족 점수 × 20%. 환승역은 호선별로 표시합니다.")
slots = sorted(frame["근무 구간"].unique())
chosen = []
for tab, slot in zip(st.tabs(slots), slots):
    with tab:
        rows = frame[frame["근무 구간"].eq(slot)].sort_values(
            ["우선순위", "호선", "역명"], ascending=[False, True, True]
        ).reset_index(drop=True)
        prefix = f"{st.session_state.version}_{slot}"
        limit = st.number_input("이 근무 구간에 배치할 역 수", 1, len(rows),
                                min(30, len(rows)), key="limit_"+prefix)
        apply_top = st.button(f"추천 역 {limit}곳 자동 체크", key="top_"+prefix)
        clear = st.button("이 구간 선택 해제", key="clear_"+prefix)
        preset = "preset_"+prefix
        revision = "rev_"+prefix
        if apply_top or clear:
            st.session_state[preset] = limit if apply_top else 0
            st.session_state[revision] = st.session_state.get(revision, 0) + 1
        rows.insert(0, "선택", rows.index < st.session_state.get(preset, 0))
        counter = st.empty()
        edited = st.data_editor(rows, hide_index=True, disabled=list(rows.columns[1:]),
                                key=f"table_{prefix}_{st.session_state.get(revision, 0)}")
        picked = edited.loc[edited["선택"]].drop(columns="선택")
        chosen.append(picked)
        count = len(picked)
        status = f"현재 선택 {count}곳 / 목표까지 남은 역 {max(limit-count, 0)}곳"
        if count > limit:
            status += f" · 목표보다 {count-limit}곳 더 선택"
        counter.caption(status)
selected = pd.concat(chosen, ignore_index=True)
st.subheader("선택한 곳에 인원 배분")
staff = st.number_input("선택한 모든 근무 구간에 배치할 총인원", 0, 1000000, value=None, step=1)
if selected.empty or staff is None:
    st.info("근무 구간에서 한 곳 이상 체크하고 총인원을 입력하세요.")
elif selected["우선순위"].sum() <= 0:
    st.warning("선택한 곳의 우선순위 합계가 0입니다. 점수가 있는 역을 추가하세요.")
else:
    result = distribute(selected, staff)
    st.write(f"선택한 역·구간 {len(result)}개 · 추천 인원 합계 {result['추천 인원'].sum():,}명")
    top = result.head(10).copy()
    top["배치 대상"] = top["호선"]+" "+top["역명"]+" "+top["근무 구간"]
    st.bar_chart(top, x="배치 대상", y="추천 인원", horizontal=True, sort=False)
    st.dataframe(result, hide_index=True)

