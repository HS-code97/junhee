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


def normalize_susi_adm(u: str, adm: str) -> str:
    """연도별 표기/구분자 차이로 3개년 추적이 끊긴 동일 전형명을 정규화합니다."""
    s = adm.strip()
    if u == "고려대":
        # 2024년 '-' 표기와 2025~2026년 ':' 표기 통일
        s = s.replace("학생부교과-", "학생부교과:")
        s = s.replace("학생부종합-", "학생부종합:")
    elif u == "중앙대":
        # '전형' 접미사 유무 통일
        mapping = {
            "학생부교과(지역균형)": "학생부교과(지역균형전형)",
            "학생부종합(CAU융합형인재)": "학생부종합(CAU융합형인재전형)",
            "학생부종합(CAU탐구형인재)": "학생부종합(CAU탐구형인재전형)",
        }
        s = mapping.get(s, s)
    elif u == "한국외대":
        mapping = {
            "학생부종합(학생부종합전형(면접형))": "학생부종합(면접형)",
            "학생부종합(학생부종합전형(서류형))": "학생부종합(서류형)",
        }
        s = mapping.get(s, s)
    elif u == "서울과기대":
        mapping = {
            "고교추천전형": "학생부교과(고교추천전형)",
            "학교생활우수자전형": "학생부종합(학교생활우수자전형)",
        }
        s = mapping.get(s, s)
    return s


_LANG_DEPT_KEYWORDS = (
    "중어", "중국", "영어", "불어", "프랑스", "독어", "독일", "노어", "러시아",
    "서어", "스페인", "일어", "일본", "아랍", "외국어", "국제학", "국제통상", "어문",
)


def infer_susi_meta(u: str, t: str, adm: str, dept: str) -> Dict[str, Any]:
    """전형·대학·학과 특성에 따른 고교유형 편차 및 전형요소 메타데이터 추론."""
    a = adm.replace(" ", "")
    is_lang_dept = any(k in dept for k in _LANG_DEPT_KEYWORDS)

    high_school_bias = "low"
    if t == "종합":
        if (
            (u == "서울대" and "일반" in a)
            or (u == "연세대" and ("활동우수" in a or "국제형" in a))
            or (u == "고려대" and ("계열적합" in a or "사이버국방" in a))
            or (u == "성균관대" and "과학인재" in a)
            or (is_lang_dept and u in {"서울대", "연세대", "고려대", "서강대", "성균관대", "한양대", "한국외대"})
        ):
            high_school_bias = "high"
        else:
            high_school_bias = "mid"

    # 수능 최저학력기준 적용 여부 (주요 전형 기준)
    has_csat_min = False
    if t == "교과":
        # 수능최저 미적용 교과전형 예외
        if (
            (u == "건국대" and "지역균형" in a)
            or (u == "동국대" and "학교장추천" in a)
            or (u == "이화여대" and "고교추천" in a)
        ):
            has_csat_min = False
        else:
            has_csat_min = True
    elif t == "종합":
        if (
            (u == "서울대" and "지역균형" in a)
            or (u == "연세대" and "활동우수" in a)
            or (u == "고려대" and "학업우수" in a)
            or (u == "이화여대" and "미래인재" in a and "면접" not in a)
            or (u == "홍익대" and "학교생활우수자" in a)
        ):
            has_csat_min = True

    # 면접 평가 유무
    has_interview = False
    if t == "종합":
        if "서류형" in a or "학업우수" in a or "융합형" in a or "탐구형" in a or "학교생활우수자" in a:
            has_interview = False
        elif any(
            k in a
            for k in (
                "면접", "활동우수", "계열적합", "자기추천", "네오르네상스",
                "DoDream", "프런티어", "일반전형", "지역균형", "과학인재", "사이버국방",
            )
        ):
            has_interview = True
    elif t == "교과":
        if (u == "이화여대" and "고교추천" in a) or (u == "연세대" and "추천형" in a):
            has_interview = True

    # 교과+서류 정성평가 혼합 여부
    has_holistic_in_gyogwa = t == "교과" and u in {"고려대", "건국대", "경희대", "동국대", "성균관대"}

    tags: List[str] = []
    if any(k in a for k in ("지역인재", "강원인재", "강원교육인재", "광주인재", "전남인재", "교과지역")):
        tags.append("지역인재")
    if high_school_bias == "high":
        tags.append("특목·자사 강세")
    if has_holistic_in_gyogwa:
        tags.append("교과+서류")
    if has_csat_min:
        tags.append("수능최저")
    elif t == "종합":
        tags.append("수능최저 없음")
    if has_interview:
        tags.append("면접")

    return {
        "hsBias": high_school_bias,
        "csatMin": has_csat_min,
        "interview": has_interview,
        "tags": tags[:3],
    }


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
    susi_note_map: Dict[tuple, str] = {}
    susi_quota26_map: Dict[tuple, Optional[int]] = {}
    susi_rate26_map: Dict[tuple, Optional[float]] = {}

    for r in susi_raw:
        k_base = (r["u"], r["adm"], r["stdDept"])
        if r["c70"] is not None and r["c70"] > 0:
            susi_cut_map[(*k_base, r["yr"])].append(r["c70"])
        if r["note"] and k_base not in susi_note_map:
            susi_note_map[k_base] = r["note"]
        if r["yr"] == 2026 and k_base not in susi_quota26_map:
            susi_quota26_map[k_base] = r["quota"]
            susi_rate26_map[k_base] = r["rate"]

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
        meta_info = infer_susi_meta(u, t, adm, d)

        susi_sim.append({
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
            "hsBias": meta_info["hsBias"],
            "csatMin": meta_info["csatMin"],
            "interview": meta_info["interview"],
            "tags": meta_info["tags"],
        })

    # Sheet 4 Jeongsi Simulator Aggregation (70%컷 우선 + 공란 연도 입학처 80%평균 보완)
    j_p70_map: Dict[tuple, List[float]] = defaultdict(list)
    j_off_map: Dict[tuple, List[float]] = defaultdict(list)
    j_note_map: Dict[tuple, str] = {}
    j_quota26_map: Dict[tuple, Optional[int]] = {}
    j_rate26_map: Dict[tuple, Optional[float]] = {}

    for r in jeongsi_raw:
        k_base = (r["u"], r["gun"], r["adm"], r["stdDept"])
        if r["p70"] is not None and r["p70"] > 0:
            j_p70_map[(*k_base, r["yr"])].append(r["p70"])
        if r["offAvg"] is not None and r["offAvg"] > 0:
            j_off_map[(*k_base, r["yr"])].append(r["offAvg"])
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

        jeongsi_sim.append({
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
            "trend": format_jeongsi_trend(p24, p25, p26),
            "q26": j_quota26_map.get(k_base),
            "r26": j_rate26_map.get(k_base),
            "note": j_note_map.get(k_base, ""),
        })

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
        "dashboard": dashboard_rows,
        "reform2028": reform_data,
        "susiSim": susi_sim,
        "jeongsiSim": jeongsi_sim,
    }

    univ_extra_payload = build_univ_extra_payload(df_extra, log_data)

    (DATA_OUT_DIR / "sim_meta_2029.json").write_text(
        json.dumps(sim_meta_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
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

    for fn in ["sim_meta_2029.json", "susi_raw.json", "jeongsi_raw.json", "univ_extra.json", "collection_log.json"]:
        p = DATA_OUT_DIR / fn
        print(f"[OK] {fn}: {p.stat().st_size:,} bytes")
    print(f"[OK] Excel copied to {DOWNLOAD_OUT_DIR} ({xlsx_src.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
