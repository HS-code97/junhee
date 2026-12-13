# -*- coding: utf-8 -*-
"""
서울 13개 대학 3개년 입결 & 2029 맞춤 DB → 모바일 웹 정적 JSON 분할 추출기
- build_excel.py 와 100% 동일한 데이터/집계/보완/보간 로직을 적용하여
  web/public/data/*.json (sim_meta_2029, susi_raw, jeongsi_raw, univ_extra, collection_log)
  및 다운로드용 원본 .xlsx 에셋을 생성합니다.
"""
from __future__ import annotations
import json
import math
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import NormalDist
from typing import Any, Dict, List, Optional

import pandas as pd

from schema_utils import (
    ALL_UNIVS,
    UNIV_BATCH_1,
    UNIV_BATCH_2,
    UNIV_BATCH_3,
    UNIV_BATCH_4,
    UNIV_BATCH_5,
    UNIV_FULL_NAMES,
    INTERMEDIATE_DIR,
    OUTPUT_DIR,
    load_hs_type_summary,
    load_admission_logic_2029,
    get_regional_allowed,
    get_spec_type,
    normalize_susi_adm,
    normalize_dept,
    compute_susi_cut_gaps,
    infer_susi_meta_v2,
    parse_float,
)
from build_excel import load_all_checkpoints

REPO_ROOT = Path(r"c:/Vibe Coding/23. junhee")
WEB_PUBLIC_DIR = REPO_ROOT / "web" / "public"
DATA_OUT_DIR = WEB_PUBLIC_DIR / "data"
DOWNLOAD_OUT_DIR = WEB_PUBLIC_DIR / "downloads"

G9_MIDS = [
    (1, 2.0),
    (2, 7.5),
    (3, 17.0),
    (4, 31.5),
    (5, 50.0),
    (6, 68.5),
    (7, 83.0),
    (8, 92.5),
    (9, 98.0),
]


def clean_num(val: Any, decimals: Optional[int] = None) -> Optional[float | int]:
    if val is None or (isinstance(val, float) and math.isnan(val)) or pd.isna(val):
        return None
    f = float(val)
    if decimals is None:
        return int(round(f))
    return round(f, decimals)


def clean_text(val: Any) -> str:
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip()
    return "" if s.lower() == "nan" else s


# ---------------------------------------------------------------------------
# SSOT Helpers: normalize_susi_adm / infer_susi_meta_v2 imported from schema_utils
# ---------------------------------------------------------------------------


def g9_to_cum_pct(avg_cut: Optional[float]) -> Optional[float]:
    if avg_cut is None:
        return None
    if avg_cut >= 9.0:
        return 98.0
    if avg_cut < 1.0:
        return 2.0
    idx = min(int(math.floor(avg_cut)) - 1, 7)
    g_cur, mid_cur = G9_MIDS[idx]
    _, mid_next = G9_MIDS[idx + 1]
    return mid_cur + (avg_cut - g_cur) * (mid_next - mid_cur)


def g5_bucket_label(req_pct: Optional[float]) -> str:
    if req_pct is None:
        return ""
    p_txt = f"{req_pct:.1f}%"
    if req_pct <= 10.0:
        return f"1등급 ({p_txt})"
    if req_pct <= 34.0:
        return f"2등급 ({p_txt})"
    if req_pct <= 66.0:
        return f"3등급 ({p_txt})"
    if req_pct <= 90.0:
        return f"4등급 ({p_txt})"
    return f"5등급 ({p_txt})"


def format_susi_trend(c24: Optional[float], c25: Optional[float], c26: Optional[float]) -> str:
    if c24 is not None and c26 is not None:
        diff = c26 - c24
        if diff < -0.05:
            return f"▲상승({diff:.2f})"
        if diff > 0.05:
            return f"▼하락(+{diff:.2f})"
        return f"─유지({diff:.2f})"
    if c25 is not None and c26 is not None:
        diff = c26 - c25
        sign = "+" if diff > 0 else ""
        return f"25→26({sign}{diff:.2f})"
    return "단일연도"


def format_jeongsi_trend(p24: Optional[float], p25: Optional[float], p26: Optional[float]) -> str:
    if p24 is not None and p26 is not None:
        diff = p26 - p24
        if diff > 0.5:
            return f"▲상승(+{diff:.1f})"
        if diff < -0.5:
            return f"▼하락({diff:.1f})"
        return f"─유지({diff:.1f})"
    if p25 is not None and p26 is not None:
        diff = p26 - p25
        sign = "+" if diff > 0 else ""
        return f"25→26({sign}{diff:.1f})"
    return "단일연도"


def build_univ_extra_payload(df_extra: pd.DataFrame, log_data: Dict[str, Any]) -> Dict[str, Any]:
    by_univ: Dict[str, Any] = {}
    univ_logs = log_data.get("universities", {})

    for u in ALL_UNIVS:
        sub = df_extra[df_extra["대학명"] == u]
        summary_tables: List[Dict[str, Any]] = []
        dept_extras: Dict[str, Dict[str, Any]] = {}

        for _, rec in sub.iterrows():
            yr = clean_num(rec.get("학년도"))
            gubun = clean_text(rec.get("구분"))
            adm = clean_text(rec.get("세부전형명"))
            dept = clean_text(rec.get("모집단위(학과)"))
            cat = clean_text(rec.get("지표분류"))
            item = clean_text(rec.get("항목명"))
            val = rec.get("값")
            if pd.isna(val):
                val_clean = ""
            else:
                val_clean = val if isinstance(val, (int, float)) else clean_text(val)
            unit = clean_text(rec.get("단위_및_기준"))
            src = clean_text(rec.get("출처파일"))

            if cat in ("전형요약", "선발결과요약", "수능등급분포"):
                summary_tables.append({
                    "yr": yr,
                    "gubun": gubun,
                    "adm": adm,
                    "dept": dept,
                    "cat": cat,
                    "item": item,
                    "val": val_clean,
                    "unit": unit,
                    "src": src,
                })
            else:
                d_entry = dept_extras.setdefault(dept, {
                    "mathRatios": {},   # { "2026": { "확률과통계": 37.7, ... } }
                    "tamguRatios": {},  # { "2026": { "사탐": 55.1, ... } }
                    "quota2027": [],    # [ { "gubun": "정시", "adm": "...", "val": 14 } ]
                    "stdDev": {},       # { "2024": 0.98, ... }
                })
                yr_key = str(yr or "")
                if cat == "수학선택비율" and isinstance(val_clean, (int, float)):
                    d_entry["mathRatios"].setdefault(yr_key, {})[item] = round(float(val_clean), 1)
                elif cat == "탐구선택비율" and isinstance(val_clean, (int, float)):
                    d_entry["tamguRatios"].setdefault(yr_key, {})[item] = round(float(val_clean), 1)
                elif cat == "2027모집예고":
                    d_entry["quota2027"].append({"gubun": gubun, "adm": adm, "val": val_clean})
                elif cat == "백분위표준편차" and isinstance(val_clean, (int, float)):
                    d_entry["stdDev"][yr_key] = round(float(val_clean), 2)

        ul = univ_logs.get(u, {})
        by_univ[u] = {
            "officialPct": ul.get("official_pct", 0.0),
            "subjectPctCount": ul.get("subject_pct_count", 0),
            "extraCount": int(len(sub)),
            "rawFiles": ul.get("raw_files", []),
            "summaryTables": summary_tables,
            "deptExtras": dept_extras,
        }

    return {"generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"), "byUniv": by_univ}


MED_DEPT_KEYWORDS = ("의예", "의학", "치의", "한의", "약학", "수의")


def resolve_susi_csat_rule(u_logic: Dict[str, Any], t: str, adm: str, dept: str) -> Optional[Dict[str, Any]]:
    csat_cfg = u_logic.get("susiCsat")
    if not csat_cfg:
        return None
    is_med = any(k in dept for k in MED_DEPT_KEYWORDS)
    if is_med and csat_cfg.get("medOverride"):
        return csat_cfg["medOverride"]
    a_clean = adm.replace(" ", "")
    for ov in csat_cfg.get("overrides", []):
        if ov["match"] in a_clean:
            return ov["rule"]
    if t == "교과":
        return csat_cfg.get("gyogwaDefault")
    if t == "종합":
        return csat_cfg.get("hakjongDefault")
    return None


def resolve_susi_doc_ratio(u: str, u_logic: Dict[str, Any], t: str, adm: str) -> int:
    if t != "교과":
        return 0
    if u == "부산대" and "탐구" in adm:
        return 40
    return int(u_logic.get("gyogwaDocRatio", 0))


STD_NORM = NormalDist(0.0, 1.0)


def pct_to_std_z(pct: float) -> float:
    """수능 백분위(0~100)를 표준점수 근사 공간(정규분포 z-score)으로 비선형 변환.
    최상위권(96~100)에서의 급격한 표준점수 격차를 반영하되 만점(100) 발산을 방지."""
    p = max(0.005, min(0.9965, pct / 100.0))
    return STD_NORM.inv_cdf(p)


def std_z_to_pct(z: float) -> float:
    """표준점수 근사 z-score를 등가 백분위(0.5~99.8)로 역변환."""
    return max(0.5, min(99.8, STD_NORM.cdf(z) * 100.0))


def compute_jeongsi_effective_cut(
    avg_pct: Optional[float],
    p50_avg: Optional[float],
    k_avg: Optional[float],
    m_avg: Optional[float],
    t_avg: Optional[float],
    weights: Dict[str, Any],
    metric: str,
    yr_cnt: int,
) -> Dict[str, Any]:
    """어디가 70%컷 단일 표본 착시 및 표점 비선형 격차를 보정한 실효 컷 산출."""
    if avg_pct is None:
        return {"adjCut": None, "skewFlag": False, "skewNote": None}

    is_std = metric in ("표준점수", "표준점수+변표")
    w_k = float(weights.get("kor", 0.333))
    w_m = float(weights.get("math", 0.333))
    w_t = float(weights.get("tam", 0.334))

    adj_cut = float(avg_pct)
    skew_reasons: List[str] = []

    if k_avg is not None and m_avg is not None and t_avg is not None:
        if is_std:
            z_cut = (
                w_k * pct_to_std_z(k_avg)
                + w_m * pct_to_std_z(m_avg)
                + w_t * pct_to_std_z(t_avg)
            )
            subj_cut = std_z_to_pct(z_cut)
        else:
            subj_cut = w_k * k_avg + w_m * m_avg + w_t * t_avg

        if subj_cut > avg_pct:
            # 단순 백분위 평균이 가중치/표점 비선형성으로 실제보다 낮게 찍힌 경우 보수 상향
            adj_cut = subj_cut
        else:
            # 단순 평균보다 낮게 나온 경우는 과도한 하향 왜곡을 막기 위해 50:50 혼합
            adj_cut = avg_pct * 0.5 + subj_cut * 0.5

        km_avg = (k_avg + m_avg) / 2.0
        if avg_pct >= 90.0 and (km_avg - t_avg) >= 5.5:
            skew_reasons.append(f"국·수 상위/탐구 편차(국{k_avg:.0f}·수{m_avg:.0f}·탐{t_avg:.1f})")
        elif subj_cut - avg_pct >= 0.7:
            skew_reasons.append(f"가중·표점 환산 +{subj_cut - avg_pct:.1f}p")

    # 50%컷 교차검증: 단일연도에서 70%컷이 50%컷 대비 비정상적으로 낮게 튄 경우 완화
    if p50_avg is not None:
        if p50_avg < avg_pct - 0.5:
            skew_reasons.append("50%<70% 단일표본 역전")
        elif yr_cnt == 1 and (p50_avg - adj_cut) >= 2.0:
            adj_cut = (adj_cut + (p50_avg - 0.8)) / 2.0
            skew_reasons.append("단일연도 70%컷 하방 튐 보정")

    adj_cut = round(max(0.5, min(99.8, adj_cut)), 2)
    skew_flag = bool(skew_reasons) or (adj_cut - avg_pct >= 0.7)
    skew_note = " · ".join(skew_reasons[:2]) if skew_reasons else (
        f"실효 환산 +{adj_cut - avg_pct:.1f}p" if skew_flag else None
    )
    return {"adjCut": adj_cut, "skewFlag": skew_flag, "skewNote": skew_note}


def resolve_jeongsi_logic(u_logic: Dict[str, Any], tr: str, adm: str) -> Dict[str, Any]:
    a_clean = adm.replace(" ", "")
    metric = u_logic.get("jeongsiMetric", "표준점수+변표")
    for ov in u_logic.get("jeongsiMetricOverrides", []):
        if ov["match"] in a_clean:
            metric = ov["metric"]
            break

    susi_pct = int(u_logic.get("jeongsiSusiPct2028", 0))
    susi_note = u_logic.get("jeongsiSusiNote2028")
    for ov in u_logic.get("jeongsiSusiPctOverrides", []):
        if ov["match"] in a_clean:
            susi_pct = int(ov["pct"])
            susi_note = ov.get("note")
            break

    weights_map = u_logic.get("jeongsiWeights", {})
    weights = weights_map.get(tr) or weights_map.get("인문") or {"kor": 0.333, "math": 0.333, "tam": 0.334, "label": "국33·수33·탐33"}
    eng_pen = u_logic.get("engPen", [0.0, 0.6, 1.6, 3.2, 5.0])
    return {
        "metric": metric,
        "weights": weights,
        "engPen": eng_pen,
        "susiPct2028": susi_pct,
        "susiNote2028": susi_note,
    }


def main():
    DATA_OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_OUT_DIR.mkdir(parents=True, exist_ok=True)

    df_susi, df_jeongsi, df_extra = load_all_checkpoints()

    susi_float_cols = [
        "경쟁률", "최종등록자_50%컷(9등급)", "최종등록자_70%컷(9등급)", "평균등급", "최초합격컷",
        "실질경쟁률", "수능최저충족률(%)", "충원율(%)", "학생부환산점수_50%컷", "학생부환산점수_70%컷", "최저등급(입학처)",
    ]
    jeongsi_float_cols = [
        "경쟁률", "대학환산점수_만점기준", "대학환산점수_50%컷", "대학환산점수_70%컷",
        "국수탐_평균백분위_50%컷", "국수탐_평균백분위_70%컷", "영어_평균등급",
        "국어_50%컷", "수학_50%컷", "탐구_50%컷", "영어_50%컷", "한국사_50%컷",
        "국어_70%컷", "수학_70%컷", "탐구_70%컷", "영어_70%컷", "한국사_70%컷",
        "입학처_국어", "입학처_수학", "입학처_탐구", "입학처_평균백분위", "입학처_영어등급", "입학처_표준편차",
    ]
    for c in susi_float_cols:
        df_susi[c] = df_susi[c].round(2)
    for c in jeongsi_float_cols:
        df_jeongsi[c] = df_jeongsi[c].round(2)

    # 연도별 표기/구분자 불일치 전형명 정규화 (고려대 ':'/'-', 중앙대/한국외대 표기 통일)
    df_susi["세부전형명"] = df_susi.apply(
        lambda r: normalize_susi_adm(clean_text(r["대학명"]), clean_text(r["세부전형명"])),
        axis=1,
    )

    susi_raw: List[Dict[str, Any]] = []
    for idx, rec in enumerate(df_susi.to_dict(orient="records")):
        susi_raw.append({
            "id": idx,
            "yr": clean_num(rec["학년도"]),
            "u": clean_text(rec["대학명"]),
            "t": clean_text(rec["전형유형"]),
            "adm": clean_text(rec["세부전형명"]),
            "tr": clean_text(rec["계열"]),
            "dept": clean_text(rec["모집단위(학과)"]),
            "stdDept": clean_text(rec["표준모집단위명(3개년추적용)"]),
            "quota": clean_num(rec["모집인원"]),
            "app": clean_num(rec["지원인원"]),
            "rate": clean_num(rec["경쟁률"], 2),
            "wait": clean_num(rec["충원합격순위"]),
            "c50": clean_num(rec["최종등록자_50%컷(9등급)"], 2),
            "c70": clean_num(rec["최종등록자_70%컷(9등급)"], 2),
            "cAvg": clean_num(rec["평균등급"], 2),
            "cInit": clean_num(rec["최초합격컷"], 2),
            "realRate": clean_num(rec["실질경쟁률"], 2),
            "minPassRate": clean_num(rec["수능최저충족률(%)"], 1),
            "replRate": clean_num(rec["충원율(%)"], 1),
            "sc50": clean_num(rec["학생부환산점수_50%컷"], 2),
            "sc70": clean_num(rec["학생부환산점수_70%컷"], 2),
            "cMin": clean_num(rec["최저등급(입학처)"], 2),
            "src": clean_text(rec["출처구분"]),
            "url": clean_text(rec["원본URL_또는_파일명"]),
            "note": clean_text(rec["비고"]),
        })

    jeongsi_raw: List[Dict[str, Any]] = []
    for idx, rec in enumerate(df_jeongsi.to_dict(orient="records")):
        jeongsi_raw.append({
            "id": idx,
            "yr": clean_num(rec["학년도"]),
            "u": clean_text(rec["대학명"]),
            "gun": clean_text(rec["모집군"]),
            "adm": clean_text(rec["세부전형명"]),
            "tr": clean_text(rec["계열"]),
            "dept": clean_text(rec["모집단위(학과)"]),
            "stdDept": clean_text(rec["표준모집단위명(3개년추적용)"]),
            "quota": clean_num(rec["모집인원"]),
            "app": clean_num(rec["지원인원"]),
            "rate": clean_num(rec["경쟁률"], 2),
            "wait": clean_num(rec["충원합격순위"]),
            "sMax": clean_num(rec["대학환산점수_만점기준"], 2),
            "s50": clean_num(rec["대학환산점수_50%컷"], 2),
            "s70": clean_num(rec["대학환산점수_70%컷"], 2),
            "p50": clean_num(rec["국수탐_평균백분위_50%컷"], 2),
            "p70": clean_num(rec["국수탐_평균백분위_70%컷"], 2),
            "eng": clean_num(rec["영어_평균등급"], 2),
            "k50": clean_num(rec["국어_50%컷"], 2),
            "m50": clean_num(rec["수학_50%컷"], 2),
            "t50": clean_num(rec["탐구_50%컷"], 2),
            "e50": clean_num(rec["영어_50%컷"], 2),
            "h50": clean_num(rec["한국사_50%컷"], 2),
            "k70": clean_num(rec["국어_70%컷"], 2),
            "m70": clean_num(rec["수학_70%컷"], 2),
            "t70": clean_num(rec["탐구_70%컷"], 2),
            "e70": clean_num(rec["영어_70%컷"], 2),
            "h70": clean_num(rec["한국사_70%컷"], 2),
            "offBasis": clean_text(rec["입학처_백분위기준"]),
            "offK": clean_num(rec["입학처_국어"], 2),
            "offM": clean_num(rec["입학처_수학"], 2),
            "offT": clean_num(rec["입학처_탐구"], 2),
            "offAvg": clean_num(rec["입학처_평균백분위"], 2),
            "offEng": clean_num(rec["입학처_영어등급"], 2),
            "offStd": clean_num(rec["입학처_표준편차"], 2),
            "src": clean_text(rec["출처구분"]),
            "url": clean_text(rec["원본URL_또는_파일명"]),
            "note": clean_text(rec["비고"]),
        })

    # Sheet 4 Susi Simulator Aggregation
    susi_cut_map: Dict[tuple, List[float]] = defaultdict(list)
    susi_repl_map: Dict[tuple, List[float]] = defaultdict(list)
    susi_minpass_map: Dict[tuple, List[float]] = defaultdict(list)
    susi_note_map: Dict[tuple, str] = {}
    susi_quota26_map: Dict[tuple, Optional[int]] = {}
    susi_rate26_map: Dict[tuple, Optional[float]] = {}

    for r in susi_raw:
        k_base = (r["u"], r["adm"], r["stdDept"])
        if r["c70"] is not None and r["c70"] > 0:
            susi_cut_map[(*k_base, r["yr"])].append(r["c70"])
        if r["replRate"] is not None:
            susi_repl_map[k_base].append(r["replRate"])
        if r["minPassRate"] is not None:
            susi_minpass_map[k_base].append(r["minPassRate"])
        if r["note"] and k_base not in susi_note_map:
            susi_note_map[k_base] = r["note"]
        if r["yr"] == 2026 and k_base not in susi_quota26_map:
            susi_quota26_map[k_base] = r["quota"]
            susi_rate26_map[k_base] = r["rate"]

    hs_summary = load_hs_type_summary()
    hs_by_univ = hs_summary.get("byUniv", {})
    logic_db = load_admission_logic_2029()
    logic_univs = logic_db.get("universities", {})
    cut_gaps = compute_susi_cut_gaps(df_susi)

    # univ_extra 등급표준편차 매핑 (최신 연도 우선)
    grade_std_with_yr: Dict[tuple, tuple] = {}
    if not df_extra.empty:
        sub_std = df_extra[df_extra["지표분류"] == "등급표준편차"]
        for _, rec in sub_std.iterrows():
            eu = clean_text(rec.get("대학명"))
            eadm = normalize_susi_adm(eu, clean_text(rec.get("세부전형명")))
            esd, _ = normalize_dept(eu, clean_text(rec.get("모집단위(학과)")))
            eyr = clean_num(rec.get("학년도")) or 0
            eval_f = parse_float(rec.get("값"))
            if eval_f is None:
                continue
            ek = (eu, eadm, esd)
            prev = grade_std_with_yr.get(ek)
            if prev is None or eyr >= prev[0]:
                grade_std_with_yr[ek] = (eyr, round(float(eval_f), 2))
    grade_std_map: Dict[tuple, float] = {k: v[1] for k, v in grade_std_with_yr.items()}

    susi_work = df_susi[df_susi["최종등록자_70%컷(9등급)"].notna()].drop_duplicates(
        subset=["대학명", "전형유형", "세부전형명", "계열", "표준모집단위명(3개년추적용)"]
    )

    susi_sim: List[Dict[str, Any]] = []
    for idx, (_, row) in enumerate(susi_work.iterrows()):
        u = clean_text(row["대학명"])
        t = clean_text(row["전형유형"])
        adm = clean_text(row["세부전형명"])
        tr = clean_text(row["계열"])
        d = clean_text(row["표준모집단위명(3개년추적용)"])
        k_base = (u, adm, d)

        vals_by_yr: Dict[int, Optional[float]] = {}
        for yr in (2024, 2025, 2026):
            arr = susi_cut_map.get((*k_base, yr), [])
            vals_by_yr[yr] = sum(arr) / len(arr) if arr else None

        c24, c25, c26 = vals_by_yr[2024], vals_by_yr[2025], vals_by_yr[2026]
        valid_cuts = [x for x in (c24, c25, c26) if x is not None]
        avg_cut = sum(valid_cuts) / len(valid_cuts) if valid_cuts else None
        req_pct = g9_to_cum_pct(avg_cut)
        yr_cnt = len(valid_cuts)
        cut_spread = round(max(valid_cuts) - min(valid_cuts), 2) if yr_cnt >= 2 else None
        cut_gap = cut_gaps.get(k_base)
        grade_std = grade_std_map.get(k_base)
        u_non_gen = hs_by_univ.get(u, {}).get("nonGenCorePct")
        meta_info = infer_susi_meta_v2(u, t, adm, d, non_gen_core_pct=u_non_gen, cut_gap=cut_gap)
        u_logic = logic_univs.get(u, {})
        reg_allowed = get_regional_allowed(u, adm, d)
        spec_type = get_spec_type(u, adm, d, mode="susi")
        doc_ratio = resolve_susi_doc_ratio(u, u_logic, t, adm)
        csat_rule = resolve_susi_csat_rule(u_logic, t, adm, d)
        repl_arr = susi_repl_map.get(k_base, [])
        minpass_arr = susi_minpass_map.get(k_base, [])

        row_obj: Dict[str, Any] = {
            "id": idx,
            "u": u,
            "t": t,
            "adm": adm,
            "tr": tr,
            "d": d,
            "c24": round(c24, 4) if c24 is not None else None,
            "c25": round(c25, 4) if c25 is not None else None,
            "c26": round(c26, 4) if c26 is not None else None,
            "avg": round(avg_cut, 6) if avg_cut is not None else None,
            "trend": format_susi_trend(c24, c25, c26),
            "reqPct": round(req_pct, 6) if req_pct is not None else None,
            "g5Label": g5_bucket_label(req_pct),
            "q26": susi_quota26_map.get(k_base),
            "r26": susi_rate26_map.get(k_base),
            "note": susi_note_map.get(k_base, ""),
            "yrCnt": yr_cnt,
            "spread": cut_spread,
            "cutGap": cut_gap,
            "gradeStd": grade_std,
            "hsBias": meta_info["hsBias"],
            "genAdjPct": meta_info["genAdjPct"],
            "eligFlag": meta_info["eligFlag"],
            "csatMin": meta_info["csatMin"],
            "interview": meta_info["interview"],
            "tags": meta_info["tags"],
        }
        if reg_allowed:
            row_obj["regAllowed"] = reg_allowed
        if spec_type:
            row_obj["specType"] = spec_type
        if u_logic.get("womens"):
            row_obj["womens"] = True
        if doc_ratio > 0:
            row_obj["docRatio"] = doc_ratio
        if csat_rule:
            row_obj["csatRule"] = csat_rule
        if repl_arr:
            row_obj["replAvg"] = round(sum(repl_arr) / len(repl_arr), 1)
        if minpass_arr:
            row_obj["minPassAvg"] = round(sum(minpass_arr) / len(minpass_arr), 1)

        susi_sim.append(row_obj)

    # Sheet 4 Jeongsi Simulator Aggregation (70%컷 우선 + 공란 연도 입학처 80%평균 보완 + 50%컷 교차검증)
    j_p70_map: Dict[tuple, List[float]] = defaultdict(list)
    j_p50_map: Dict[tuple, List[float]] = defaultdict(list)
    j_off_map: Dict[tuple, List[float]] = defaultdict(list)
    j_k_map: Dict[tuple, List[float]] = defaultdict(list)
    j_m_map: Dict[tuple, List[float]] = defaultdict(list)
    j_t_map: Dict[tuple, List[float]] = defaultdict(list)
    j_e_map: Dict[tuple, List[float]] = defaultdict(list)
    j_note_map: Dict[tuple, str] = {}
    j_quota26_map: Dict[tuple, Optional[int]] = {}
    j_rate26_map: Dict[tuple, Optional[float]] = {}

    for r in jeongsi_raw:
        k_base = (r["u"], r["gun"], r["adm"], r["stdDept"])
        if r["p70"] is not None and r["p70"] > 0:
            j_p70_map[(*k_base, r["yr"])].append(r["p70"])
        if r["p50"] is not None and r["p50"] > 0:
            j_p50_map[k_base].append(r["p50"])
        if r["offAvg"] is not None and r["offAvg"] > 0:
            j_off_map[(*k_base, r["yr"])].append(r["offAvg"])
        kv = r["k70"] if r["k70"] is not None and r["k70"] > 0 else r["offK"]
        mv = r["m70"] if r["m70"] is not None and r["m70"] > 0 else r["offM"]
        tv = r["t70"] if r["t70"] is not None and r["t70"] > 0 else r["offT"]
        ev = r["e70"] if r["e70"] is not None else (r["offEng"] if r["offEng"] is not None else r["eng"])
        if kv is not None and kv > 0:
            j_k_map[k_base].append(kv)
        if mv is not None and mv > 0:
            j_m_map[k_base].append(mv)
        if tv is not None and tv > 0:
            j_t_map[k_base].append(tv)
        if ev is not None and ev > 0:
            j_e_map[k_base].append(ev)
        if r["note"] and k_base not in j_note_map:
            j_note_map[k_base] = r["note"]
        if r["yr"] == 2026 and k_base not in j_quota26_map:
            j_quota26_map[k_base] = r["quota"]
            j_rate26_map[k_base] = r["rate"]

    j_has_any = df_jeongsi["국수탐_평균백분위_70%컷"].notna() | df_jeongsi["입학처_평균백분위"].notna()
    j_work = df_jeongsi[j_has_any].drop_duplicates(
        subset=["대학명", "모집군", "세부전형명", "계열", "표준모집단위명(3개년추적용)"]
    )

    jeongsi_sim: List[Dict[str, Any]] = []
    for idx, (_, row) in enumerate(j_work.iterrows()):
        u = clean_text(row["대학명"])
        gun = clean_text(row["모집군"])
        adm = clean_text(row["세부전형명"])
        tr = clean_text(row["계열"])
        d = clean_text(row["표준모집단위명(3개년추적용)"])
        k_base = (u, gun, adm, d)

        vals_by_yr: Dict[int, Optional[float]] = {}
        src_by_yr: Dict[int, Optional[str]] = {}
        for yr in (2024, 2025, 2026):
            arr70 = j_p70_map.get((*k_base, yr), [])
            arroff = j_off_map.get((*k_base, yr), [])
            if arr70:
                vals_by_yr[yr] = sum(arr70) / len(arr70)
                src_by_yr[yr] = "70"
            elif arroff:
                vals_by_yr[yr] = sum(arroff) / len(arroff)
                src_by_yr[yr] = "off80"
            else:
                vals_by_yr[yr] = None
                src_by_yr[yr] = None

        p24, p25, p26 = vals_by_yr[2024], vals_by_yr[2025], vals_by_yr[2026]
        valid_pcts = [x for x in (p24, p25, p26) if x is not None]
        avg_pct = sum(valid_pcts) / len(valid_pcts) if valid_pcts else None

        srcs_used = [s for s in (src_by_yr[2024], src_by_yr[2025], src_by_yr[2026]) if s is not None]
        if "off80" not in srcs_used:
            basis = "70%컷"
        elif "70" in srcs_used:
            basis = "70%컷+80%평균보완"
        else:
            basis = "입학처80%평균"

        u_logic = logic_univs.get(u, {})
        j_logic = resolve_jeongsi_logic(u_logic, tr, adm)
        reg_allowed = get_regional_allowed(u, adm, d)
        spec_type = get_spec_type(u, adm, d, mode="jeongsi")
        k_arr = j_k_map.get(k_base, [])
        m_arr = j_m_map.get(k_base, [])
        t_arr = j_t_map.get(k_base, [])
        e_arr = j_e_map.get(k_base, [])
        p50_arr = j_p50_map.get(k_base, [])

        k_avg = round(sum(k_arr) / len(k_arr), 1) if k_arr else None
        m_avg = round(sum(m_arr) / len(m_arr), 1) if m_arr else None
        t_avg = round(sum(t_arr) / len(t_arr), 1) if t_arr else None
        e_avg = round(sum(e_arr) / len(e_arr), 2) if e_arr else None
        p50_avg = round(sum(p50_arr) / len(p50_arr), 2) if p50_arr else None

        eff_info = compute_jeongsi_effective_cut(
            avg_pct=avg_pct,
            p50_avg=p50_avg,
            k_avg=k_avg,
            m_avg=m_avg,
            t_avg=t_avg,
            weights=j_logic["weights"],
            metric=j_logic["metric"],
            yr_cnt=len(valid_pcts),
        )

        j_obj: Dict[str, Any] = {
            "id": idx,
            "u": u,
            "gun": gun,
            "adm": adm,
            "tr": tr,
            "d": d,
            "p24": round(p24, 4) if p24 is not None else None,
            "p25": round(p25, 4) if p25 is not None else None,
            "p26": round(p26, 4) if p26 is not None else None,
            "s24": src_by_yr[2024],
            "s25": src_by_yr[2025],
            "s26": src_by_yr[2026],
            "basis": basis,
            "avg": round(avg_pct, 6) if avg_pct is not None else None,
            "adjCut": eff_info["adjCut"],
            "trend": format_jeongsi_trend(p24, p25, p26),
            "q26": j_quota26_map.get(k_base),
            "r26": j_rate26_map.get(k_base),
            "note": j_note_map.get(k_base, ""),
            "yrCnt": len(valid_pcts),
            "metric": j_logic["metric"],
            "weights": j_logic["weights"],
            "engPen": j_logic["engPen"],
        }
        if p50_avg is not None:
            j_obj["p50Avg"] = p50_avg
        if eff_info["skewFlag"]:
            j_obj["skewFlag"] = True
        if eff_info["skewNote"]:
            j_obj["skewNote"] = eff_info["skewNote"]
        if reg_allowed:
            j_obj["regAllowed"] = reg_allowed
        if spec_type:
            j_obj["specType"] = spec_type
        if u_logic.get("womens"):
            j_obj["womens"] = True
        if j_logic["susiPct2028"] > 0:
            j_obj["susiPct2028"] = j_logic["susiPct2028"]
        if j_logic.get("susiNote2028"):
            j_obj["susiNote2028"] = j_logic["susiNote2028"]
        if k_avg is not None:
            j_obj["kAvg"] = k_avg
        if m_avg is not None:
            j_obj["mAvg"] = m_avg
        if t_avg is not None:
            j_obj["tAvg"] = t_avg
        if e_avg is not None:
            j_obj["eAvg"] = e_avg

        jeongsi_sim.append(j_obj)

    reform_path = INTERMEDIATE_DIR / "2028_시행계획_42개교.json"
    reform_data = json.loads(reform_path.read_text(encoding="utf-8")) if reform_path.exists() else []
    log_path = INTERMEDIATE_DIR / "collection_log.json"
    log_data = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {}

    univ_logs = log_data.get("universities", {})
    dashboard_rows = []
    for u in ALL_UNIVS:
        ul = univ_logs.get(u, {})
        s24 = int(((df_susi["대학명"] == u) & (df_susi["학년도"] == 2024)).sum())
        s25 = int(((df_susi["대학명"] == u) & (df_susi["학년도"] == 2025)).sum())
        s26 = int(((df_susi["대학명"] == u) & (df_susi["학년도"] == 2026)).sum())
        j24 = int(((df_jeongsi["대학명"] == u) & (df_jeongsi["학년도"] == 2024)).sum())
        j25 = int(((df_jeongsi["대학명"] == u) & (df_jeongsi["학년도"] == 2025)).sum())
        j26 = int(((df_jeongsi["대학명"] == u) & (df_jeongsi["학년도"] == 2026)).sum())
        dashboard_rows.append({
            "batch": (
                "Batch 1" if u in UNIV_BATCH_1 else
                "Batch 2" if u in UNIV_BATCH_2 else
                "Batch 3" if u in UNIV_BATCH_3 else
                "거점국립" if u in UNIV_BATCH_4 else
                "교대·교원"
            ),
            "univ": u,
            "fullName": UNIV_FULL_NAMES.get(u, u),
            "s24": s24,
            "s25": s25,
            "s26": s26,
            "sTotal": s24 + s25 + s26,
            "j24": j24,
            "j25": j25,
            "j26": j26,
            "jTotal": j24 + j25 + j26,
            "officialPct": ul.get("official_pct", 0.0),
            "subjectPctCount": ul.get("subject_pct_count", 0),
            "extraCount": ul.get("extra_count", 0),
            "has2028Pdf": bool(ul.get("has_2028_pdf")),
            "status": ul.get("status", "완료"),
            "notes": ul.get("missing_or_notes", ""),
            "url": ul.get("url", ""),
        })

    sim_meta_payload = {
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "totalSusi": len(susi_raw),
            "totalJeongsi": len(jeongsi_raw),
            "totalExtra": len(df_extra),
            "totalRecords": len(susi_raw) + len(jeongsi_raw),
            "susiSimCount": len(susi_sim),
            "jeongsiSimCount": len(jeongsi_sim),
            "universities": ALL_UNIVS,
            "batch1": UNIV_BATCH_1,
            "batch2": UNIV_BATCH_2,
            "batch3": UNIV_BATCH_3,
            "batch4": UNIV_BATCH_4,
            "batch5": UNIV_BATCH_5,
        },
        "hsStats": hs_summary,
        "dashboard": dashboard_rows,
        "reform2028": reform_data,
        "susiSim": susi_sim,
        "jeongsiSim": jeongsi_sim,
    }

    univ_extra_payload = build_univ_extra_payload(df_extra, log_data)

    (DATA_OUT_DIR / "sim_meta_2029.json").write_text(
        json.dumps(sim_meta_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (DATA_OUT_DIR / "hs_type_stats.json").write_text(
        json.dumps(hs_summary, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (DATA_OUT_DIR / "susi_raw.json").write_text(
        json.dumps(susi_raw, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (DATA_OUT_DIR / "jeongsi_raw.json").write_text(
        json.dumps(jeongsi_raw, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (DATA_OUT_DIR / "univ_extra.json").write_text(
        json.dumps(univ_extra_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (DATA_OUT_DIR / "collection_log.json").write_text(
        json.dumps(log_data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    xlsx_src = OUTPUT_DIR / "전국주요42개대학_3개년입결_2029맞춤DB.xlsx"
    for old_name in ("seoul13_2029_admissions_db.xlsx", "metro22_2029_admissions_db.xlsx"):
        old_dl = DOWNLOAD_OUT_DIR / old_name
        if old_dl.exists():
            old_dl.unlink()
    if xlsx_src.exists():
        shutil.copy2(xlsx_src, DOWNLOAD_OUT_DIR / "national42_2029_admissions_db.xlsx")

    for fn in ["sim_meta_2029.json", "hs_type_stats.json", "susi_raw.json", "jeongsi_raw.json", "univ_extra.json", "collection_log.json"]:
        p = DATA_OUT_DIR / fn
        print(f"[OK] {fn}: {p.stat().st_size:,} bytes")
    print(f"[OK] Excel copied to {DOWNLOAD_OUT_DIR} ({xlsx_src.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
