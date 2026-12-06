# -*- coding: utf-8 -*-
"""
13개 대학 입학처 공식 PDF / XLSX 전용 파서 모음 (원본 최우선 원칙)
각 대학 파서는 (susi_rows, jeongsi_rows, extra_rows) 3-tuple을 반환합니다.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import openpyxl
import pymupdf

from schema_utils import (
    RAW_DIR, SUSI_COLUMNS, JEONGSI_COLUMNS, UNIV_EXTRA_COLUMNS,
    clean_str, parse_int, parse_float, infer_track, infer_susi_type, normalize_dept
)


# ---------------------------------------------------------------------------
# Shared Helpers
# ---------------------------------------------------------------------------

def make_susi_row(**kwargs) -> Dict[str, Any]:
    row = {c: None for c in SUSI_COLUMNS}
    row["비고"] = ""
    row.update(kwargs)
    return row


def make_jeongsi_row(**kwargs) -> Dict[str, Any]:
    row = {c: None for c in JEONGSI_COLUMNS}
    row["비고"] = ""
    row.update(kwargs)
    return row


def make_extra_row(
    univ: str,
    year: Any,
    gubun: str,
    adm: str,
    dept: str,
    category: str,
    item: str,
    value: Any,
    unit: str,
    source_file: str,
) -> Dict[str, Any]:
    return {
        "대학명": univ,
        "학년도": year,
        "구분": gubun,
        "세부전형명": adm,
        "모집단위(학과)": dept,
        "지표분류": category,
        "항목명": item,
        "값": value,
        "단위_및_기준": unit,
        "출처파일": source_file,
    }


def group_words_by_y(
    words: List[Tuple],
    y_tol: float = 3.8,
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
    y_min: Optional[float] = None,
    y_max: Optional[float] = None,
) -> List[Tuple[int, List[Tuple[float, str]]]]:
    lines: Dict[int, List[Tuple[float, str]]] = {}
    for w_tuple in words:
        x0, y0, x1, y1, w = w_tuple[0], w_tuple[1], w_tuple[2], w_tuple[3], w_tuple[4]
        if x_min is not None and x0 < x_min:
            continue
        if x_max is not None and x0 >= x_max:
            continue
        if y_min is not None and y0 < y_min:
            continue
        if y_max is not None and y0 > y_max:
            continue
        yk = next((k for k in lines if abs(k - y0) <= y_tol), None)
        if yk is None:
            yk = int(round(y0))
            lines[yk] = []
        lines[yk].append((x0, w))
    return [(yk, sorted(lines[yk], key=lambda t: t[0])) for yk in sorted(lines.keys())]


def pct_clean(val: Any) -> Optional[float]:
    v = parse_float(val)
    if v is None:
        return None
    return round(v, 2)


def is_valid_dept(dept: str) -> bool:
    if not dept:
        return False
    bad = [
        "모집단위", "지원현황", "대학", "합계", "총계", "소계", "전체", "계",
        "비고", "구분", "※", "주)", "단위", "전형", "캠퍼스", "모집군",
        "최종등록자", "백분위", "환산점수", "충원율", "경쟁률", "인원",
    ]
    d = re.sub(r"\s+", "", dept)
    if d in bad or any(d.startswith(b) for b in ["※", "주)", "*"]):
        return False
    if re.match(r"^[\d.,:%\-/]+$", d):
        return False
    return len(d) >= 2


def clean_dept_token(s: str) -> str:
    s = clean_str(s)
    s = re.sub(r"\s+", "", s)
    s = s.replace("（", "(").replace("）", ")").replace("ㆍ", "·").replace("∙", "·").replace("・", "·").replace("‧", "·")
    return s


# ---------------------------------------------------------------------------
# 1. 동국대 (2024~2026_입시결과.pdf)
# ---------------------------------------------------------------------------

def parse_dongguk() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    # --- A. 정시 지원현황 (모집/지원/경쟁률) & 충원율 & 수능 성적(상위 80% 평균) ---
    jeongsi_app_map: Dict[Tuple[int, str, str], Tuple[Optional[int], Optional[int], Optional[float]]] = {}
    jeongsi_repl_map: Dict[Tuple[int, str, str], Optional[float]] = {}

    for yr in [2024, 2025, 2026]:
        pdf_path = RAW_DIR / "동국대" / f"{yr}_입시결과.pdf"
        if not pdf_path.exists():
            continue
        src_rel = f"raw_data/동국대/{yr}_입시결과.pdf (ipsi.dongguk.edu)"
        doc = pymupdf.open(pdf_path)

        # 1) 정시 지원현황 (일반전형)
        app_pages = [2] if yr == 2024 else [3, 4]
        for pg_idx in app_pages:
            if pg_idx >= len(doc):
                continue
            txt = doc[pg_idx].get_text("text")
            if "일반" not in txt or "모집단위" not in txt:
                continue
            words = doc[pg_idx].get_text("words")
            # x bands: 2024 p.3 vs 2025/2026 p.4-5
            for yk, items in group_words_by_y(words, y_tol=3.5, y_min=135):
                if yr == 2024:
                    # Inspect words positions dynamically: gun+dept in left, numbers in right
                    left = [w for x, w in items if 100 <= x < 245]
                    nums = [(x, w) for x, w in items if 245 <= x < 355]
                else:
                    left = [w for x, w in items if 125 <= x < 235]
                    nums = [(x, w) for x, w in items if 235 <= x < 305]
                if not left or len(nums) < 3:
                    continue
                l_txt = " ".join(left)
                m_g = re.match(r"^([가나다])\s+(.+)$", l_txt)
                if not m_g:
                    continue
                gun, dept = m_g.group(1), clean_dept_token(m_g.group(2))
                if not is_valid_dept(dept):
                    continue
                q = parse_int(nums[0][1])
                app = parse_int(nums[1][1])
                comp = parse_float(nums[2][1])
                if q and app and comp:
                    std_d, _ = normalize_dept("동국대", dept)
                    jeongsi_app_map[(yr, gun, std_d)] = (q, app, comp)

        # 2) 정시 충원율 (2026_입시결과.pdf p.18 -> '26 and '25 일반; 2025_입시결과.pdf p.18 -> '25 and '24)
        if yr in (2025, 2026) and len(doc) >= 18:
            words = doc[17].get_text("words")
            for yk, items in group_words_by_y(words, y_tol=3.5, y_min=150):
                # 2026 p.18: dept around x=133..225, gun around 225..245, 일반 모집 245..265, '26충원율 265..288, '25충원율 288..315
                # 2025 p.18: slightly shifted left (~12pt)
                x_dept_max = 225 if yr == 2026 else 215
                x_gun_max = 248 if yr == 2026 else 235
                d_words = [w for x, w in items if 90 <= x < x_dept_max]
                g_words = [w for x, w in items if x_dept_max <= x < x_gun_max]
                r_words = [w for x, w in items if x_gun_max <= x < 330]
                if not d_words or not g_words or not r_words:
                    continue
                dept = clean_dept_token("".join(d_words))
                gun = clean_str("".join(g_words))
                if gun not in ("가", "나", "다") or not is_valid_dept(dept):
                    continue
                std_d, _ = normalize_dept("동국대", dept)
                pcts = [parse_float(w) for w in r_words if "%" in w]
                if len(pcts) >= 1 and pcts[0] is not None:
                    jeongsi_repl_map.setdefault((yr, gun, std_d), pcts[0])
                if len(pcts) >= 2 and pcts[1] is not None:
                    jeongsi_repl_map.setdefault((yr - 1, gun, std_d), pcts[1])

        # 3) 정시 전형별 수능 성적(일반) 상위 80% 평균
        score_pg = 3 if yr == 2024 else 14
        if score_pg < len(doc):
            words = doc[score_pg].get_text("words")
            x_dept_min = 90 if yr in (2024, 2025) else 120
            x_gun_split = 200 if yr == 2025 else (210 if yr == 2024 else 230)
            for yk, items in group_words_by_y(words, y_tol=3.5, y_min=135):
                dept_w = [w for x, w in items if x_dept_min <= x < x_gun_split]
                gun_w = [w for x, w in items if x_gun_split <= x < x_gun_split + 25]
                val_w = [w for x, w in items if x >= x_gun_split + 25]
                if not dept_w or not gun_w or len(val_w) < 7:
                    continue
                dept = clean_dept_token("".join(dept_w))
                gun = clean_str("".join(gun_w))
                if gun not in ("가", "나", "다") or not is_valid_dept(dept):
                    continue
                # [모집인원, 국어, 수학, 영어(등급), 탐구, 평균, 표준편차, (2026: 환산점수 평균)]
                quota = parse_int(val_w[0])
                kor = pct_clean(val_w[1])
                math_p = pct_clean(val_w[2])
                eng = pct_clean(val_w[3])
                tam = pct_clean(val_w[4])
                avg_p = pct_clean(val_w[5])
                std_p = pct_clean(val_w[6])
                conv_avg = pct_clean(val_w[7]) if (yr == 2026 and len(val_w) >= 8) else None

                std_d, std_note = normalize_dept("동국대", dept)
                app_info = jeongsi_app_map.get((yr, gun, std_d))
                repl_rate = jeongsi_repl_map.get((yr, gun, std_d))
                note_parts = ["입학처 상위80%평균"]
                if yr == 2024:
                    note_parts.append("최종합격자 상위80% 기준")
                else:
                    note_parts.append("최종등록자 상위80% 기준")
                if conv_avg is not None:
                    note_parts.append(f"환산평균:{conv_avg:.2f}")
                if repl_rate is not None:
                    note_parts.append(f"충원율:{repl_rate}%")
                if std_note:
                    note_parts.append(std_note)

                jeongsi_rows.append(make_jeongsi_row(
                    학년도=yr,
                    대학명="동국대",
                    모집군=gun,
                    세부전형명=f"수능({gun}군(일반))",
                    계열=infer_track(dept),
                    모집단위_placeholder=None,
                    **{
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": quota if quota else (app_info[0] if app_info else None),
                        "지원인원": app_info[1] if app_info else None,
                        "경쟁률": app_info[2] if app_info else None,
                        "입학처_백분위기준": "상위80%평균",
                        "입학처_국어": kor,
                        "입학처_수학": math_p,
                        "입학처_탐구": tam,
                        "입학처_평균백분위": avg_p,
                        "입학처_영어등급": eng,
                        "입학처_표준편차": std_p,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": " | ".join(note_parts),
                    }
                ))
                if std_p is not None:
                    extra_rows.append(make_extra_row(
                        "동국대", yr, "정시", f"수능({gun}군(일반))", std_d,
                        "백분위표준편차", "상위80% 백분위 표준편차", std_p, "점(작을수록 촘촘)", src_rel
                    ))

    # --- B. 동국대 수시 (2026_입시결과.pdf에 2026 & 2025 모두 수록) ---
    pdf26 = RAW_DIR / "동국대" / "2026_입시결과.pdf"
    if pdf26.exists():
        doc26 = pymupdf.open(pdf26)
        src26 = "raw_data/동국대/2026_입시결과.pdf (ipsi.dongguk.edu)"
        # p.7 (Do Dream), p.8 (학교장추천인재)
        susi_pages = [
            (6, "종합", "Do Dream", 125, 228, 410),
            (7, "교과", "학교장추천인재", 115, 215, 422),
        ]
        for pg_idx, kind, adm_name, x_dmin, x_dmax, x_yr_split in susi_pages:
            if pg_idx >= len(doc26):
                continue
            words = doc26[pg_idx].get_text("words")
            for yk, items in group_words_by_y(words, y_tol=3.8, y_min=135):
                dept = clean_dept_token("".join(w for x, w in items if x_dmin <= x < x_dmax))
                if not is_valid_dept(dept):
                    continue
                vals26 = [w for x, w in items if x_dmax <= x < x_yr_split]
                vals25 = [w for x, w in items if x >= x_yr_split]
                for yr_val, vals in [(2026, vals26), (2025, vals25)]:
                    if len(vals) < 6:
                        continue
                    q = parse_int(vals[0])
                    app = parse_int(vals[1])
                    comp = parse_float(vals[2])
                    avg_g = parse_float(vals[3])
                    min_g = parse_float(vals[4])
                    repl = parse_float(vals[-1])
                    if q is None or comp is None:
                        continue
                    std_d, std_note = normalize_dept("동국대", dept)
                    note_p = ["입학처 최종등록자 기준"]
                    if std_note:
                        note_p.append(std_note)
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr_val,
                        "대학명": "동국대",
                        "전형유형": kind,
                        "세부전형명": adm_name,
                        "계열": infer_track(dept, adm_name),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q,
                        "지원인원": app,
                        "경쟁률": comp,
                        "평균등급": avg_g if (avg_g is not None and avg_g <= 9.0) else None,
                        "최저등급(입학처)": min_g if (min_g is not None and min_g <= 9.0) else None,
                        "충원율(%)": repl,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src26,
                        "비고": " | ".join(note_p),
                    }))

        # p.12-13 논술전형 (2026 & 2025)
        for pg_idx in [11, 12]:
            if pg_idx >= len(doc26):
                continue
            words = doc26[pg_idx].get_text("words")
            for yk, items in group_words_by_y(words, y_tol=4.5, y_min=135):
                dept = clean_dept_token("".join(w for x, w in items if 110 <= x < 215))
                if not is_valid_dept(dept):
                    continue
                r_vals = [w for x, w in items if x >= 215]
                for yr_val, off in [(2026, 0), (2025, 7)]:
                    if len(r_vals) < off + 7:
                        continue
                    q = parse_int(r_vals[off])
                    app = parse_int(r_vals[off + 1])
                    comp = parse_float(r_vals[off + 2])
                    real_c = parse_float(r_vals[off + 3])
                    avg_g = parse_float(r_vals[off + 4])
                    min_g = parse_float(r_vals[off + 5])
                    repl = parse_float(r_vals[off + 6])
                    if q and app and comp and q > 0 and comp > 0:
                        std_d, std_note = normalize_dept("동국대", dept)
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr_val,
                            "대학명": "동국대",
                            "전형유형": "논술",
                            "세부전형명": "논술(논술전형)",
                            "계열": infer_track(dept),
                            "모집단위(학과)": dept,
                            "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q,
                            "지원인원": app,
                            "경쟁률": comp,
                            "실질경쟁률": real_c,
                            "충원율(%)": repl,
                            "평균등급": avg_g if (avg_g is not None and avg_g <= 9.0) else None,
                            "최저등급(입학처)": min_g if (min_g is not None and min_g <= 9.0) else None,
                            "출처구분": "입학처",
                            "원본URL_또는_파일명": src26,
                            "비고": std_note or "",
                        }))

        # p.13 논술 최종등록자 수능 과목별 등급 분포 (extra)
        if len(doc26) >= 13:
            txt13 = doc26[12].get_text("text")
            if "등급 분포" in txt13:
                for line in txt13.splitlines():
                    ln = clean_str(line)
                    if any(k in ln for k in ["인문계열", "자연계열"]) and "%" in ln:
                        extra_rows.append(make_extra_row(
                            "동국대", 2026, "수시", "논술(논술전형)", "계열전체",
                            "수능등급분포", "논술 최종등록자 수능등급 분포", ln, "%", src26
                        ))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 2. 경희대 (2024~2026_입학전형통계.pdf)
# ---------------------------------------------------------------------------

def parse_kyunghee() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    for yr in [2024, 2025, 2026]:
        pdf_path = RAW_DIR / "경희대" / f"{yr}_입학전형통계.pdf"
        if not pdf_path.exists():
            continue
        src_rel = f"raw_data/경희대/{yr}_입학전형통계.pdf (iphak.khu.ac.kr)"
        doc = pymupdf.open(pdf_path)

        for pg_idx, page in enumerate(doc):
            if pg_idx < 2:
                continue
            txt = page.get_text("text")
            if "모집단위" not in txt or "목 차" in txt or "CONTENTS" in txt:
                continue
            if any(ex in txt for ex in ["기회균형", "장애인", "특성화고", "농어촌", "수급자", "고른기회", "실기우수자", "실기위주"]):
                continue
            w = page.rect.width
            mid_x = w / 2.0
            words = page.get_text("words")

            # Identify section
            is_jeongsi = ("수능위주" in txt) and ("가」군" in txt or "나」군" in txt)
            is_gyogwa = "지역균형전형" in txt or "학생부교과" in txt
            is_jonghap = "네오르네상스전형" in txt
            is_nonsul = "논술우수자전형" in txt
            if not (is_jeongsi or is_gyogwa or is_jonghap or is_nonsul):
                continue

            left_lines = group_words_by_y(words, y_tol=4.5, x_min=0, x_max=mid_x, y_min=185)
            right_lines = group_words_by_y(words, y_tol=4.5, x_min=mid_x, x_max=w, y_min=185)

            # Build right-side lookup by cleaned dept name
            right_by_dept: Dict[str, List[str]] = {}
            for _, r_items in right_lines:
                r_dept = clean_dept_token("".join(wd for x, wd in r_items if x < mid_x + 150))
                if not is_valid_dept(r_dept):
                    continue
                r_vals = [wd for x, wd in r_items if x >= mid_x + 150]
                if r_vals:
                    right_by_dept[r_dept] = r_vals

            if is_jeongsi:
                gun = "가" if "가」군" in txt else ("나" if "나」군" in txt else "")
                if not gun:
                    continue
                for _, l_items in left_lines:
                    l_dept = clean_dept_token("".join(wd for x, wd in l_items if x < 140))
                    if not is_valid_dept(l_dept):
                        continue
                    l_vals = [wd for x, wd in l_items if x >= 140]
                    if len(l_vals) < 6:
                        continue
                    q = parse_int(l_vals[0])
                    app = parse_int(l_vals[1])
                    comp = parse_float(l_vals[2])
                    if q is None or app is None or q <= 0:
                        continue
                    wl = parse_int(l_vals[4])
                    repl = parse_float(l_vals[5])
                    pct_tokens = [parse_float(x) for x in l_vals if "%" in x]
                    r_vals = right_by_dept.get(l_dept, [])
                    if yr in (2024, 2025):
                        # [0]70%환산, [1]총점, [2]국수탐70%cut, [3]국어, [4]수학, [5]탐구, [6]평균, [7]영어
                        s50 = None
                        s70 = parse_float(r_vals[0]) if len(r_vals) >= 1 else None
                        s_max = parse_float(r_vals[1]) if len(r_vals) >= 2 else None
                        p70 = parse_float(r_vals[2]) if len(r_vals) >= 3 else None
                        off_k = parse_float(r_vals[3]) if len(r_vals) >= 4 else None
                        off_m = parse_float(r_vals[4]) if len(r_vals) >= 5 else None
                        off_t = parse_float(r_vals[5]) if len(r_vals) >= 6 else None
                        off_avg = parse_float(r_vals[6]) if len(r_vals) >= 7 else None
                        off_eng = parse_float(r_vals[7]) if len(r_vals) >= 8 else None
                    else:
                        # 2026: [0]50%환산, [1]70%환산, [2]총점, [3]국수탐70%CUT, [4]국어, [5]수학, [6]탐구, [7]평균, [8]영어
                        s50 = parse_float(r_vals[0]) if len(r_vals) >= 1 else None
                        s70 = parse_float(r_vals[1]) if len(r_vals) >= 2 else None
                        s_max = parse_float(r_vals[2]) if len(r_vals) >= 3 else None
                        p70 = parse_float(r_vals[3]) if len(r_vals) >= 4 else None
                        off_k = parse_float(r_vals[4]) if len(r_vals) >= 5 else None
                        off_m = parse_float(r_vals[5]) if len(r_vals) >= 6 else None
                        off_t = parse_float(r_vals[6]) if len(r_vals) >= 7 else None
                        off_avg = parse_float(r_vals[7]) if len(r_vals) >= 8 else None
                        off_eng = parse_float(r_vals[8]) if len(r_vals) >= 9 else None

                    std_d, std_note = normalize_dept("경희대", l_dept)
                    note_p = []
                    if repl is not None:
                        note_p.append(f"충원율:{repl}%")
                    if off_avg is not None:
                        note_p.append("상위80%평균 수록")
                    if std_note:
                        note_p.append(std_note)

                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": yr,
                        "대학명": "경희대",
                        "모집군": gun,
                        "세부전형명": f"수능위주({gun}군)",
                        "계열": infer_track(l_dept),
                        "모집단위(학과)": l_dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q,
                        "지원인원": app,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "대학환산점수_만점기준": s_max,
                        "대학환산점수_50%컷": s50,
                        "대학환산점수_70%컷": s70,
                        "국수탐_평균백분위_70%컷": p70,
                        "영어_평균등급": off_eng,
                        "입학처_백분위기준": "상위80%평균" if off_avg is not None else None,
                        "입학처_국어": off_k,
                        "입학처_수학": off_m,
                        "입학처_탐구": off_t,
                        "입학처_평균백분위": off_avg,
                        "입학처_영어등급": off_eng,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": " | ".join(note_p),
                    }))

                    if len(pct_tokens) >= 8:
                        m_probs = pct_tokens[-6:-3]
                        t_probs = pct_tokens[-3:]
                        adm_lbl = f"수능위주({gun}군)"
                        for nm, val in zip(["확률과통계", "미적분", "기하"], m_probs):
                            if val is not None:
                                extra_rows.append(make_extra_row("경희대", yr, "정시", adm_lbl, std_d, "수학선택비율", nm, val, "%", src_rel))
                        for nm, val in zip(["사탐", "과탐", "사탐+과탐"], t_probs):
                            if val is not None:
                                extra_rows.append(make_extra_row("경희대", yr, "정시", adm_lbl, std_d, "탐구선택비율", nm, val, "%", src_rel))

            elif is_nonsul:
                # 논술우수자전형은 좌/우 페이지 모두 독립 표
                for half_lines, x_split in [(left_lines, 152.0), (right_lines, mid_x + 155.0)]:
                    for _, h_items in half_lines:
                        x_min_h = 0.0 if x_split < mid_x else mid_x
                        l_dept = clean_dept_token("".join(wd for x, wd in h_items if x_min_h <= x < x_split))
                        if not is_valid_dept(l_dept):
                            continue
                        l_vals = [wd for x, wd in h_items if x >= x_split]
                        if len(l_vals) < 10:
                            continue
                        q = parse_int(l_vals[0])
                        app = parse_int(l_vals[1])
                        comp = parse_float(l_vals[2])
                        if q is None or app is None or q <= 0 or app < q:
                            continue
                        wl = parse_int(l_vals[4])
                        repl = parse_float(l_vals[5])
                        ns_avg = parse_float(l_vals[8])
                        min_pass = parse_float(l_vals[-2]) if len(l_vals) >= 11 else None
                        real_comp = parse_float(l_vals[-1])
                        std_d, std_note = normalize_dept("경희대", l_dept)
                        note_p = []
                        if ns_avg is not None and ns_avg <= 100:
                            note_p.append(f"논술평균:{ns_avg}")
                        if std_note:
                            note_p.append(std_note)
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr, "대학명": "경희대", "전형유형": "논술", "세부전형명": "논술(논술우수자전형)",
                            "계열": infer_track(l_dept), "모집단위(학과)": l_dept, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": app, "경쟁률": comp, "충원합격순위": wl,
                            "실질경쟁률": real_comp, "수능최저충족률(%)": min_pass, "충원율(%)": repl,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": " | ".join(note_p),
                        }))

            elif is_gyogwa or is_jonghap:
                kind = "교과" if is_gyogwa else "종합"
                adm_lbl = "학생부교과(지역균형전형)" if is_gyogwa else "학생부종합(네오르네상스전형)"
                for _, l_items in left_lines:
                    l_dept = clean_dept_token("".join(wd for x, wd in l_items if x < 155))
                    if not is_valid_dept(l_dept):
                        continue
                    l_vals = [wd for x, wd in l_items if x >= 155]
                    if len(l_vals) < 6:
                        continue
                    q = parse_int(l_vals[0])
                    app = parse_int(l_vals[1])
                    comp = parse_float(l_vals[2])
                    if q is None or app is None or q <= 0 or app < q:
                        continue
                    wl = parse_int(l_vals[4])
                    repl = parse_float(l_vals[5])
                    min_pass_rate = parse_float(l_vals[-2]) if (is_gyogwa and len(l_vals) >= 11) else None
                    real_comp = parse_float(l_vals[-1]) if (is_gyogwa and len(l_vals) >= 11) else None

                    r_vals = right_by_dept.get(l_dept, [])
                    sc50 = sc70 = c50 = c70 = c_avg = None
                    if is_gyogwa and len(r_vals) >= 6:
                        sc50 = parse_float(r_vals[0])
                        sc70 = parse_float(r_vals[1])
                        c50 = parse_float(r_vals[3])
                        c70 = parse_float(r_vals[4])
                        c_avg = parse_float(r_vals[5])
                    elif is_jonghap and len(r_vals) >= 3:
                        c50 = parse_float(r_vals[0])
                        c70 = parse_float(r_vals[1])
                        c_avg = parse_float(r_vals[2])

                    std_d, std_note = normalize_dept("경희대", l_dept)
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "경희대",
                        "전형유형": kind,
                        "세부전형명": adm_lbl,
                        "계열": infer_track(l_dept, adm_lbl),
                        "모집단위(학과)": l_dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q,
                        "지원인원": app,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "최종등록자_50%컷(9등급)": c50 if (c50 is not None and c50 <= 9.0) else None,
                        "최종등록자_70%컷(9등급)": c70 if (c70 is not None and c70 <= 9.0) else None,
                        "평균등급": c_avg if (c_avg is not None and c_avg <= 9.0) else None,
                        "실질경쟁률": real_comp,
                        "수능최저충족률(%)": min_pass_rate,
                        "충원율(%)": repl,
                        "학생부환산점수_50%컷": sc50,
                        "학생부환산점수_70%컷": sc70,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": std_note or "",
                    }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 3. 서강대 (2024~2026_입시결과.pdf)
# ---------------------------------------------------------------------------

def parse_sogang() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    for yr in [2024, 2025, 2026]:
        pdf_path = RAW_DIR / "서강대" / f"{yr}_입시결과.pdf"
        if not pdf_path.exists():
            continue
        src_rel = f"raw_data/서강대/{yr}_입시결과.pdf (admission.sogang.ac.kr)"
        doc = pymupdf.open(pdf_path)

        # Susi: p.1 교과(지역균형), p.2 종합(일반)
        for pg_idx, kind, adm_lbl in [
            (0, "교과", "학생부교과(지역균형)"),
            (1, "종합", "학생부종합(일반)"),
        ]:
            if pg_idx >= len(doc):
                continue
            tabs = doc[pg_idx].find_tables()
            for tab in tabs.tables:
                for row in tab.extract():
                    cells = [clean_str(c) for c in row]
                    if len(cells) < 8:
                        continue
                    dept = clean_dept_token(cells[0])
                    if not is_valid_dept(dept) or dept in ("합계", "총계"):
                        continue
                    q = parse_int(cells[1])
                    app = parse_int(cells[2])
                    comp = parse_float(cells[3])
                    real_c = parse_float(cells[5])
                    repl = parse_float(cells[6])
                    c50 = parse_float(cells[7])
                    c70 = parse_float(cells[8]) if len(cells) > 8 else None
                    if q is None or app is None:
                        continue
                    std_d, std_note = normalize_dept("서강대", dept)
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "서강대",
                        "전형유형": kind,
                        "세부전형명": adm_lbl,
                        "계열": infer_track(dept, adm_lbl),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q,
                        "지원인원": app,
                        "경쟁률": comp,
                        "최종등록자_50%컷(9등급)": c50 if (c50 is not None and c50 <= 9.0) else None,
                        "최종등록자_70%컷(9등급)": c70 if (c70 is not None and c70 <= 9.0) else None,
                        "실질경쟁률": real_c,
                        "충원율(%)": repl,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": std_note or "",
                    }))

        # Jeongsi: p.3 (2024) / p.4 (2025, 2026) -> 3-1. 수능(일반)-나군
        j_pg = 2 if yr == 2024 else 3
        if j_pg < len(doc):
            tabs = doc[j_pg].find_tables()
            if tabs.tables:
                for row in tabs.tables[0].extract():
                    cells = [clean_str(c) for c in row]
                    if yr == 2024:
                        # ['인문', '인문학부', '59', '258', '4.37 : 1', '70', '3.69 : 1', '18.6', '500.93', '91']
                        if len(cells) < 10:
                            continue
                        dept = clean_dept_token(cells[1])
                        if not is_valid_dept(dept):
                            continue
                        q = parse_int(cells[2])
                        app = parse_int(cells[3])
                        comp = parse_float(cells[4])
                        real_c = parse_float(cells[6])
                        repl = parse_float(cells[7])
                        s70 = parse_float(cells[8])
                        p70 = parse_float(cells[9])
                        if q is None:
                            continue
                        std_d, std_note = normalize_dept("서강대", dept)
                        note_p = [f"실질경쟁률:{real_c}", f"충원율:{repl}%"]
                        if std_note:
                            note_p.append(std_note)
                        jeongsi_rows.append(make_jeongsi_row(**{
                            "학년도": yr,
                            "대학명": "서강대",
                            "모집군": "나",
                            "세부전형명": "수능(일반전형)",
                            "계열": infer_track(dept, cells[0]),
                            "모집단위(학과)": dept,
                            "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q,
                            "지원인원": app,
                            "경쟁률": comp,
                            "대학환산점수_70%컷": s70,
                            "국수탐_평균백분위_70%컷": p70,
                            "출처구분": "입학처",
                            "원본URL_또는_파일명": src_rel,
                            "비고": " | ".join(note_p),
                        }))
                    else:
                        # 2025 has 총점 at idx 8 (len=25); 2026 has no 총점 (len=24)
                        has_tot = (yr == 2025 and len(cells) >= 24)
                        dept = clean_dept_token(cells[0])
                        if not is_valid_dept(dept):
                            continue
                        q_init = parse_int(cells[1])
                        q_carry = parse_int(cells[2])
                        q = parse_int(cells[3])
                        comp = parse_float(cells[4])
                        wl = parse_int(cells[5])
                        s50 = parse_float(cells[6])
                        s70 = parse_float(cells[7])
                        off = 1 if has_tot else 0
                        s_max = parse_float(cells[8]) if has_tot else None
                        if len(cells) < 20 + off or q is None:
                            continue
                        k50 = pct_clean(cells[8 + off])
                        m50 = pct_clean(cells[9 + off])
                        t50_1 = pct_clean(cells[10 + off])
                        t50_2 = pct_clean(cells[11 + off])
                        e50 = pct_clean(cells[12 + off])
                        h50 = pct_clean(cells[13 + off])
                        k70 = pct_clean(cells[14 + off])
                        m70 = pct_clean(cells[15 + off])
                        t70_1 = pct_clean(cells[16 + off])
                        t70_2 = pct_clean(cells[17 + off])
                        e70 = pct_clean(cells[18 + off])
                        h70 = pct_clean(cells[19 + off])
                        t50 = round(sum(x for x in (t50_1, t50_2) if x is not None) / max(1, sum(1 for x in (t50_1, t50_2) if x is not None)), 2) if (t50_1 or t50_2) else None
                        t70 = round(sum(x for x in (t70_1, t70_2) if x is not None) / max(1, sum(1 for x in (t70_1, t70_2) if x is not None)), 2) if (t70_1 or t70_2) else None

                        std_d, std_note = normalize_dept("서강대", dept)
                        note_p = []
                        if q_carry and q_carry > 0:
                            note_p.append(f"이월+{q_carry}")
                        if std_note:
                            note_p.append(std_note)

                        jeongsi_rows.append(make_jeongsi_row(**{
                            "학년도": yr,
                            "대학명": "서강대",
                            "모집군": "나",
                            "세부전형명": "수능(일반전형)",
                            "계열": infer_track(dept),
                            "모집단위(학과)": dept,
                            "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q,
                            "경쟁률": comp,
                            "충원합격순위": wl,
                            "대학환산점수_만점기준": s_max,
                            "대학환산점수_50%컷": s50,
                            "대학환산점수_70%컷": s70,
                            "국어_50%컷": k50,
                            "수학_50%컷": m50,
                            "탐구_50%컷": t50,
                            "영어_50%컷": e50,
                            "한국사_50%컷": h50,
                            "국어_70%컷": k70,
                            "수학_70%컷": m70,
                            "탐구_70%컷": t70,
                            "영어_70%컷": e70,
                            "한국사_70%컷": h70,
                            "출처구분": "입학처",
                            "원본URL_또는_파일명": src_rel,
                            "비고": " | ".join(note_p),
                        }))

                        if len(cells) >= 23 + off:
                            for nm, idx_m in [("확률과통계", 20 + off), ("미적분", 21 + off), ("기하", 22 + off)]:
                                mv = parse_float(cells[idx_m])
                                if mv is not None:
                                    extra_rows.append(make_extra_row("서강대", yr, "정시", "수능(일반전형)", std_d, "수학선택비율", nm, mv, "%", src_rel))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 4. 한양대 (2024_2026_입시결과.pdf)
# ---------------------------------------------------------------------------

def parse_hanyang() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    pdf_path = RAW_DIR / "한양대" / "2024_2026_입시결과.pdf"
    if not pdf_path.exists():
        return susi_rows, jeongsi_rows, extra_rows
    src_rel = "raw_data/한양대/2024_2026_입시결과.pdf (go.hanyang.ac.kr)"
    doc = pymupdf.open(pdf_path)

    # Helper for 2-half pages (left < 595, right >= 595)
    def parse_hy_halves(pg_idx: int, y_min: float = 172):
        words = doc[pg_idx].get_text("words")
        return (
            group_words_by_y(words, y_tol=4.0, x_min=0, x_max=595, y_min=y_min),
            group_words_by_y(words, y_tol=4.0, x_min=595, x_max=1195, y_min=y_min),
        )

    # A. p.4 (경쟁률/추합) + p.5 (내신평균/수능최저충족률) -> 학생부교과(추천형)
    gyogwa_stats: Dict[Tuple[int, str], Dict[str, Any]] = {}
    if len(doc) > 4:
        for half_idx, lines in enumerate(parse_hy_halves(3)):
            x_base = 0 if half_idx == 0 else 595
            for _, items in lines:
                dept = clean_dept_token("".join(w for x, w in items if x_base + 115 <= x < x_base + 232))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= x_base + 265]
                if len(vals) < 6:
                    continue
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    c = parse_float(vals[idx_y])
                    wl = parse_int(vals[3 + idx_y])
                    if c is not None or wl is not None:
                        gyogwa_stats[(yr, std_d)] = {"dept": dept, "comp": c, "wait": wl}

        for half_idx, lines in enumerate(parse_hy_halves(4)):
            x_base = 0 if half_idx == 0 else 595
            for _, items in lines:
                dept = clean_dept_token("".join(w for x, w in items if x_base + 115 <= x < x_base + 230))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= x_base + 265]
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    if idx_y < len(vals):
                        g = parse_float(vals[idx_y])
                        st = gyogwa_stats.setdefault((yr, std_d), {"dept": dept})
                        if g is not None and g <= 9.0:
                            st["avg"] = g
                if len(vals) >= 5:
                    for idx_y, yr in enumerate([2026, 2025]):
                        if 3 + idx_y < len(vals):
                            mp = parse_float(vals[3 + idx_y])
                            if mp is not None:
                                gyogwa_stats.setdefault((yr, std_d), {"dept": dept})["min_pass"] = mp

        for (yr, std_d), st in gyogwa_stats.items():
            dept = st.get("dept", std_d)
            susi_rows.append(make_susi_row(**{
                "학년도": yr,
                "대학명": "한양대",
                "전형유형": "교과",
                "세부전형명": "학생부교과(추천형)",
                "계열": infer_track(dept),
                "모집단위(학과)": dept,
                "표준모집단위명(3개년추적용)": std_d,
                "경쟁률": st.get("comp"),
                "충원합격순위": st.get("wait"),
                "평균등급": st.get("avg"),
                "수능최저충족률(%)": st.get("min_pass"),
                "출처구분": "입학처",
                "원본URL_또는_파일명": src_rel,
            }))

    # B. p.6 Left = 학생부종합(추천형) (2025, 2026) | p.6 Right = 학생부종합(서류형) (2024~2026)
    if len(doc) > 5:
        left6, right6 = parse_hy_halves(5)
        for _, items in left6:
            dept = clean_dept_token("".join(w for x, w in items if 100 <= x < 210))
            if not is_valid_dept(dept):
                continue
            vals = [w for x, w in items if x >= 240]
            if len(vals) >= 8:
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025]):
                    comp = parse_float(vals[idx_y])
                    wl = parse_int(vals[2 + idx_y])
                    avg_g = parse_float(vals[4 + idx_y])
                    mp = parse_float(vals[6 + idx_y])
                    if comp is None and avg_g is None:
                        continue
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "한양대",
                        "전형유형": "종합",
                        "세부전형명": "학생부종합(추천형)",
                        "계열": infer_track(dept),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "평균등급": avg_g if (avg_g is not None and avg_g <= 9.0) else None,
                        "수능최저충족률(%)": mp,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                    }))
        for _, items in right6:
            dept = clean_dept_token("".join(w for x, w in items if 695 <= x < 800))
            if not is_valid_dept(dept):
                continue
            vals = [w for x, w in items if x >= 820]
            if len(vals) >= 9:
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    comp = parse_float(vals[idx_y])
                    wl = parse_int(vals[3 + idx_y])
                    avg_g = parse_float(vals[6 + idx_y])
                    if comp is None and avg_g is None:
                        continue
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "한양대",
                        "전형유형": "종합",
                        "세부전형명": "학생부종합(서류형)",
                        "계열": infer_track(dept),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "평균등급": avg_g if (avg_g is not None and avg_g <= 9.0) else None,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                    }))

    # C. p.7 학생부종합(면접형)
    if len(doc) > 6:
        left7, right7 = parse_hy_halves(6)
        for _, items in left7:
            dept = clean_dept_token("".join(w for x, w in items if 110 <= x < 225))
            if not is_valid_dept(dept):
                continue
            vals = [w for x, w in items if x >= 255]
            if len(vals) >= 9:
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    comp = parse_float(vals[idx_y])
                    wl = parse_int(vals[3 + idx_y])
                    avg_g = parse_float(vals[6 + idx_y])
                    if comp is None and avg_g is None:
                        continue
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "한양대",
                        "전형유형": "종합",
                        "세부전형명": "학생부종합(면접형)",
                        "계열": infer_track(dept),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "평균등급": avg_g if (avg_g is not None and avg_g <= 9.0) else None,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                    }))
        for _, items in right7:
            dept = clean_dept_token("".join(w for x, w in items if 705 <= x < 825))
            if not is_valid_dept(dept):
                continue
            vals = [w for x, w in items if x >= 850]
            # [26경쟁, 25경쟁, 26 1단계, 25 1단계, 26추합, 25추합, 26평균, 25평균]
            if len(vals) >= 8:
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025]):
                    comp = parse_float(vals[idx_y])
                    wl = parse_int(vals[4 + idx_y])
                    avg_g = parse_float(vals[6 + idx_y])
                    if comp is None and avg_g is None:
                        continue
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "한양대",
                        "전형유형": "종합",
                        "세부전형명": "학생부종합(면접형)",
                        "계열": infer_track(dept),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "평균등급": avg_g if (avg_g is not None and avg_g <= 9.0) else None,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                    }))

    # D. p.8 논술전형 (2024~2026 경쟁률, 추가합격인원, 논술평균점수, 2026 수능최저충족률)
    if len(doc) > 7:
        for half_idx, lines in enumerate(parse_hy_halves(7)):
            x_base = 0 if half_idx == 0 else 595
            for _, items in lines:
                dept = clean_dept_token("".join(w for x, w in items if x_base + 110 <= x < x_base + 210))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= x_base + 210]
                if len(vals) < 9:
                    continue
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    comp = parse_float(vals[idx_y])
                    wl = parse_int(vals[3 + idx_y])
                    ns_avg = parse_float(vals[6 + idx_y])
                    mp = parse_float(vals[9]) if (yr == 2026 and len(vals) >= 10) else None
                    if comp is None:
                        continue
                    note = f"논술평균:{ns_avg}" if ns_avg is not None else ""
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "한양대",
                        "전형유형": "논술",
                        "세부전형명": "논술(논술전형)",
                        "계열": infer_track(dept),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "수능최저충족률(%)": mp,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": note,
                    }))

    # E. p.9 (정시 경쟁률·추합 2024~2026) + p.10 (2026 정시 상위 80% 평균 + 수학선택비율)
    if len(doc) > 9:
        j_map: Dict[Tuple[int, str, str], Dict[str, Any]] = {}
        for half_idx, lines in enumerate(parse_hy_halves(8)):
            x_base = 0 if half_idx == 0 else 595
            cur_gun = "가"
            for _, items in lines:
                gun_tok = "".join(w for x, w in items if x_base + 55 <= x < x_base + 100)
                m_g = re.search(r"<([가나다])>군", gun_tok)
                if m_g:
                    cur_gun = m_g.group(1)
                dept = clean_dept_token("".join(w for x, w in items if x_base + 155 <= x < x_base + 265))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= x_base + 265]
                if len(vals) < 6:
                    continue
                std_d, _ = normalize_dept("한양대", dept)
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    comp = parse_float(vals[idx_y])
                    wl = parse_int(vals[3 + idx_y])
                    if comp is not None or wl is not None:
                        j_map[(yr, cur_gun, std_d)] = {"dept": dept, "comp": comp, "wait": wl}

        # p.10 (2026 상위 80% 평균 & 수학 선택비율)
        for half_idx, lines in enumerate(parse_hy_halves(9)):
            x_base = 0 if half_idx == 0 else 595
            cur_gun = "가"
            for _, items in lines:
                gun_tok = "".join(w for x, w in items if x_base + 55 <= x < x_base + 98)
                m_g = re.search(r"<([가나다])>군", gun_tok)
                if m_g:
                    cur_gun = m_g.group(1)
                dept = clean_dept_token("".join(w for x, w in items if x_base + 140 <= x < x_base + 238))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= x_base + 238]
                if len(vals) < 8:
                    continue
                kor, math_p, tam, avg_p, eng = [pct_clean(vals[i]) for i in range(5)]
                m_ratios = [parse_float(vals[i]) for i in range(5, 8)]
                std_d, _ = normalize_dept("한양대", dept)
                st = j_map.setdefault((2026, cur_gun, std_d), {"dept": dept})
                st.update({"kor": kor, "math": math_p, "tam": tam, "avg": avg_p, "eng": eng})
                for nm, mv in zip(["확률과통계", "미적분", "기하"], m_ratios):
                    if mv is not None:
                        extra_rows.append(make_extra_row("한양대", 2026, "정시", f"수능({cur_gun}군(일반))", std_d, "수학선택비율", nm, mv, "%", src_rel))

        for (yr, gun, std_d), st in j_map.items():
            dept = st.get("dept", std_d)
            jeongsi_rows.append(make_jeongsi_row(**{
                "학년도": yr,
                "대학명": "한양대",
                "모집군": gun,
                "세부전형명": f"수능({gun}군(일반))",
                "계열": infer_track(dept),
                "모집단위(학과)": dept,
                "표준모집단위명(3개년추적용)": std_d,
                "경쟁률": st.get("comp"),
                "충원합격순위": st.get("wait"),
                "입학처_백분위기준": "상위80%평균" if st.get("avg") is not None else None,
                "입학처_국어": st.get("kor"),
                "입학처_수학": st.get("math"),
                "입학처_탐구": st.get("tam"),
                "입학처_평균백분위": st.get("avg"),
                "입학처_영어등급": st.get("eng"),
                "출처구분": "입학처",
                "원본URL_또는_파일명": src_rel,
                "비고": "입학처 상위80%평균 수록" if st.get("avg") is not None else "",
            }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 5. 중앙대 (2025·2026_수시_입시결과.pdf & 2024·2025·2026_정시_입시결과.pdf)
# ---------------------------------------------------------------------------

def parse_chungang() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    # A. 수시 (2025 & 2026 BECAUS NEWS)
    for yr in [2025, 2026]:
        pdf_path = RAW_DIR / "중앙대" / f"{yr}_수시_입시결과.pdf"
        if not pdf_path.exists() or len(pymupdf.open(pdf_path)) < 2:
            continue
        src_rel = f"raw_data/중앙대/{yr}_수시_입시결과.pdf (admission.cau.ac.kr)"
        doc = pymupdf.open(pdf_path)
        words = doc[1].get_text("words")
        cur_campus = "서울"
        for yk, items in group_words_by_y(words, y_tol=3.8, y_min=175):
            campus = "".join(w for x, w in items if 45 <= x < 85)
            if "다빈치" in campus or "안성" in campus:
                cur_campus = "다빈치"
            elif "서울" in campus:
                cur_campus = "서울"
            if cur_campus != "서울":
                continue
            dept = clean_dept_token("".join(w for x, w in items if 150 <= x < 290))
            if not dept:
                dept = clean_dept_token("".join(w for x, w in items if 1550 <= x < 1700))
            if not is_valid_dept(dept):
                continue
            std_d, _ = normalize_dept("중앙대", dept)

            if yr == 2026:
                # 2026 p.2 bands: 융합형(290..532), 탐구형(532..790), 지역균형(790..1055), 논술(1055..1395)
                blocks = [
                    ("종합", "학생부종합(CAU융합형인재)", 290, 532),
                    ("종합", "학생부종합(CAU탐구형인재)", 532, 790),
                    ("교과", "학생부교과(지역균형)", 790, 1055),
                    ("논술", "논술(논술전형)", 1055, 1395),
                ]
            else:
                # 2025 p.2 bands: 지역균형(300..575), 융합형(575..820), 탐구형(820..1065), 논술(1065..1405)
                blocks = [
                    ("교과", "학생부교과(지역균형)", 300, 575),
                    ("종합", "학생부종합(CAU융합형인재)", 575, 820),
                    ("종합", "학생부종합(CAU탐구형인재)", 820, 1065),
                    ("논술", "논술(논술전형)", 1065, 1405),
                ]

            for kind, adm_lbl, xmin, xmax in blocks:
                vals = [w for x, w in items if xmin <= x < xmax]
                if not vals:
                    continue
                if kind == "교과" and len(vals) >= 9:
                    # [모집, 지원, 경쟁률, 실질경쟁률, 충원률, 지원자평균, 합격자평균, 50%CUT, 70%CUT]
                    q, app = parse_int(vals[0]), parse_int(vals[1])
                    comp, real_c = parse_float(vals[2]), parse_float(vals[3])
                    repl = parse_float(vals[4])
                    c_avg = parse_float(vals[6])
                    c50, c70 = parse_float(vals[7]), parse_float(vals[8])
                    if q and comp:
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr, "대학명": "중앙대", "전형유형": kind, "세부전형명": adm_lbl,
                            "계열": infer_track(dept, adm_lbl), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": app, "경쟁률": comp, "실질경쟁률": real_c, "충원율(%)": repl,
                            "최종등록자_50%컷(9등급)": c50 if (c50 and c50 <= 9) else None,
                            "최종등록자_70%컷(9등급)": c70 if (c70 and c70 <= 9) else None,
                            "평균등급": c_avg if (c_avg and c_avg <= 9) else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        }))
                elif kind == "종합" and len(vals) >= 8:
                    # [모집, 지원, 경쟁률, 충원률, 지원자평균, 합격자평균, 50%CUT, 70%CUT]
                    q, app = parse_int(vals[0]), parse_int(vals[1])
                    comp, repl = parse_float(vals[2]), parse_float(vals[3])
                    c_avg = parse_float(vals[5])
                    c50, c70 = parse_float(vals[6]), parse_float(vals[7])
                    if q and comp:
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr, "대학명": "중앙대", "전형유형": kind, "세부전형명": adm_lbl,
                            "계열": infer_track(dept, adm_lbl), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": app, "경쟁률": comp, "충원율(%)": repl,
                            "최종등록자_50%컷(9등급)": c50 if (c50 and c50 <= 9) else None,
                            "최종등록자_70%컷(9등급)": c70 if (c70 and c70 <= 9) else None,
                            "평균등급": c_avg if (c_avg and c_avg <= 9) else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        }))
                elif kind == "논술" and len(vals) >= 11:
                    # [모집, 지원, 경쟁률, 실질경쟁률, 충원률, 지원자평균, 지원자상위5, 지원자논술, 합격자평균, 합격자상위5, 합격자논술]
                    q, app = parse_int(vals[0]), parse_int(vals[1])
                    comp, real_c = parse_float(vals[2]), parse_float(vals[3])
                    repl = parse_float(vals[4])
                    c_avg = parse_float(vals[8])
                    ns_avg = parse_float(vals[10])
                    if q and comp:
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr, "대학명": "중앙대", "전형유형": kind, "세부전형명": adm_lbl,
                            "계열": infer_track(dept, adm_lbl), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": app, "경쟁률": comp, "실질경쟁률": real_c, "충원율(%)": repl,
                            "평균등급": c_avg if (c_avg and c_avg <= 9) else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                            "비고": f"논술합격평균:{ns_avg}" if ns_avg is not None else "",
                        }))

    # B. 정시 2026_정시_입시결과.pdf (2026 & 2025) & 2024_정시_입시결과.pdf (2024)
    pdf_j26 = RAW_DIR / "중앙대" / "2026_정시_입시결과.pdf"
    if pdf_j26.exists():
        doc = pymupdf.open(pdf_j26)
        src_rel = "raw_data/중앙대/2026_정시_입시결과.pdf (admission.cau.ac.kr)"
        if len(doc) >= 4:
            words = doc[3].get_text("words")
            cur_campus = "서울"
            for _, items in group_words_by_y(words, y_tol=3.5, y_min=248):
                campus = "".join(w for x, w in items if 222 <= x < 245)
                if "다빈치" in campus or "안성" in campus:
                    cur_campus = "다빈치"
                elif "서울" in campus:
                    cur_campus = "서울"
                if cur_campus != "서울":
                    continue
                dept = clean_dept_token("".join(w for x, w in items if 115 <= x < 222))
                if not is_valid_dept(dept):
                    continue
                std_d, std_note = normalize_dept("중앙대", dept)
                # 2026: 가(295..386), 나(386..474), 다(474..563) | 2025: 가(563..651), 나(651..740), 다(740..830)
                gun_bands = [
                    (2026, "가", 295, 386), (2026, "나", 386, 474), (2026, "다", 474, 563),
                    (2025, "가", 563, 651), (2025, "나", 651, 740), (2025, "다", 740, 830),
                ]
                for yr_val, gun, xmin, xmax in gun_bands:
                    vals = [w for x, w in items if xmin <= x < xmax]
                    if len(vals) < 5:
                        continue
                    q, carry = parse_int(vals[0]), parse_int(vals[1])
                    comp, repl, wl = parse_float(vals[2]), parse_float(vals[3]), parse_int(vals[4])
                    if q is None or comp is None:
                        continue
                    note_p = [f"충원율:{repl}%"] if repl is not None else []
                    if carry and carry > 0:
                        note_p.append(f"이월+{carry}")
                    if std_note:
                        note_p.append(std_note)
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": yr_val, "대학명": "중앙대", "모집군": gun, "세부전형명": f"수능({gun}군(일반))",
                        "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": " | ".join(note_p),
                    }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 6. 한국외대 (2024~2026_정시통계자료.pdf & 2025·2026_수시지원가이드_입결.pdf)
# ---------------------------------------------------------------------------

def parse_hufs() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    # A. 수시 교과·학종·논술 (2026_수시지원가이드_입결.pdf: 2025 & 2026 + 2027 모집예고)
    pdf_s26 = RAW_DIR / "한국외대" / "2026_수시지원가이드_입결.pdf"
    if pdf_s26.exists():
        src_rel = "raw_data/한국외대/2026_수시지원가이드_입결.pdf (adms.hufs.ac.kr)"
        doc = pymupdf.open(pdf_s26)
        # p.4 RIGHT: 학교장추천전형(서울) [25,26,27모집, 25,26경쟁, 25,26최저충족경쟁률, 25,26충원, 25,26환산70%]
        if len(doc) > 3:
            words = doc[3].get_text("words")
            for _, items in group_words_by_y(words, y_tol=4.0, x_min=650, y_min=175):
                dept = clean_dept_token("".join(w for x, w in items if 685 <= x < 825))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= 825]
                if len(vals) < 11:
                    continue
                q25, q26, q27 = parse_int(vals[0]), parse_int(vals[1]), parse_int(vals[2])
                c25, c26 = parse_float(vals[3]), parse_float(vals[4])
                rc25, rc26 = parse_float(vals[5]), parse_float(vals[6])
                w25, w26 = parse_int(vals[7]), parse_int(vals[8])
                sc25, sc26 = parse_float(vals[9]), parse_float(vals[10])
                std_d, std_note = normalize_dept("한국외대", dept)
                for yr_val, q, c, rc, wl, sc in [(2026, q26, c26, rc26, w26, sc26), (2025, q25, c25, rc25, w25, sc25)]:
                    if q and c:
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr_val, "대학명": "한국외대", "전형유형": "교과", "세부전형명": "학생부교과(학교장추천전형)",
                            "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "경쟁률": c, "실질경쟁률": rc, "충원합격순위": wl, "학생부환산점수_70%컷": sc,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                        }))
                if q27 is not None:
                    extra_rows.append(make_extra_row("한국외대", 2027, "수시", "학생부교과(학교장추천전형)", std_d, "2027모집예고", "2027 모집인원", q27, "명", src_rel))

        # p.6 LEFT: 학생부종합(면접형) 서울, p.7 LEFT: 학생부종합(서류형) 서울
        for pg_idx, adm_lbl in [(5, "학생부종합(면접형)"), (6, "학생부종합(서류형)")]:
            if pg_idx >= len(doc):
                continue
            words = doc[pg_idx].get_text("words")
            for _, items in group_words_by_y(words, y_tol=4.0, x_max=595, y_min=140):
                dept = clean_dept_token("".join(w for x, w in items if 100 <= x < 225))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= 225]
                if len(vals) < 9:
                    continue
                q25, q26, q27 = parse_int(vals[0]), parse_int(vals[1]), parse_int(vals[2])
                c25, c26 = parse_float(vals[3]), parse_float(vals[4])
                w25, w26 = parse_int(vals[5]), parse_int(vals[6])
                g25, g26 = parse_float(vals[7]), parse_float(vals[8])
                std_d, std_note = normalize_dept("한국외대", dept)
                for yr_val, q, c, wl, g in [(2026, q26, c26, w26, g26), (2025, q25, c25, w25, g25)]:
                    if q and c:
                        susi_rows.append(make_susi_row(**{
                            "학년도": yr_val, "대학명": "한국외대", "전형유형": "종합", "세부전형명": adm_lbl,
                            "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "경쟁률": c, "충원합격순위": wl,
                            "최종등록자_70%컷(9등급)": g if (g and g <= 9.0) else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                        }))
                if q27 is not None:
                    extra_rows.append(make_extra_row("한국외대", 2027, "수시", adm_lbl, std_d, "2027모집예고", "2027 모집인원", q27, "명", src_rel))

        # p.11 우측: 논술 서울캠퍼스 2025 & 2026 + 2027 모집인원
        if len(doc) > 10:
            words = doc[10].get_text("words")
            for _, items in group_words_by_y(words, y_tol=4.0, x_min=695):
                dept = clean_dept_token("".join(w for x, w in items if 698 <= x < 825))
                if not is_valid_dept(dept):
                    continue
                r_vals = [w for x, w in items if x >= 825]
                if len(r_vals) < 11:
                    continue
                q25, q26, q27 = parse_int(r_vals[0]), parse_int(r_vals[1]), parse_int(r_vals[2])
                c25, c26 = parse_float(r_vals[3]), parse_float(r_vals[4])
                rc25, rc26 = parse_float(r_vals[5]), parse_float(r_vals[6])
                wl25, wl26 = parse_int(r_vals[7]), parse_int(r_vals[8])
                es26, pass26 = parse_float(r_vals[9]), parse_float(r_vals[10])
                std_d, std_note = normalize_dept("한국외대", dept)
                if q26 and c26:
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2026, "대학명": "한국외대", "전형유형": "논술", "세부전형명": "논술(논술전형)",
                        "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q26, "경쟁률": c26, "충원합격순위": wl26, "실질경쟁률": rc26, "수능최저충족률(%)": pass26,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        "비고": f"논술평균:{es26}" + (f" | {std_note}" if std_note else ""),
                    }))
                if q25 and c25:
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2025, "대학명": "한국외대", "전형유형": "논술", "세부전형명": "논술(논술전형)",
                        "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q25, "경쟁률": c25, "충원합격순위": wl25, "실질경쟁률": rc25,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                    }))
                if q27 is not None:
                    extra_rows.append(make_extra_row("한국외대", 2027, "수시", "논술(논술전형)", std_d, "2027모집예고", "2027 모집인원", q27, "명", src_rel))

    # B. 정시 2026_정시통계자료.pdf (2025 & 2026 가/나/다군 서울캠퍼스 + 2026 70% 환산/백분위 + 2027 모집예고)
    pdf_j26 = RAW_DIR / "한국외대" / "2026_정시통계자료.pdf"
    if pdf_j26.exists():
        doc = pymupdf.open(pdf_j26)
        src_rel = "raw_data/한국외대/2026_정시통계자료.pdf (adms.hufs.ac.kr)"
        for pg_idx in [3, 4, 5]:  # p.4 가군, p.5 나군, p.6 다군
            if pg_idx >= len(doc):
                continue
            txt = doc[pg_idx].get_text("text")
            m_g = re.search(r"「([가나다])」군", txt)
            if not m_g:
                continue
            gun = m_g.group(1)
            words = doc[pg_idx].get_text("words")
            cur_camp = "서울"
            for _, items in group_words_by_y(words, y_tol=4.5, y_min=225):
                camp = "".join(w for x, w in items if x < 70)
                if "글로벌" in camp or "송도" in camp or "글" in camp or "로" in camp:
                    cur_camp = "글로벌"
                elif "서" in camp or "울" in camp:
                    cur_camp = "서울"
                if cur_camp != "서울":
                    continue
                dept = clean_dept_token("".join(w for x, w in items if 100 <= x < 242))
                if not is_valid_dept(dept):
                    continue
                vals = [w for x, w in items if x >= 242]
                if len(vals) < 9:
                    continue
                q25, q26, q27 = parse_int(vals[0]), parse_int(vals[1]), parse_int(vals[2])
                c25, c26 = parse_float(vals[3]), parse_float(vals[4])
                w25, w26 = parse_int(vals[5]), parse_int(vals[6])
                s70_26, p70_26 = parse_float(vals[7]), parse_float(vals[8])
                std_d, std_note = normalize_dept("한국외대", dept)
                for yr_val, q, c, wl, s70, p70 in [
                    (2026, q26, c26, w26, s70_26, p70_26),
                    (2025, q25, c25, w25, None, None),
                ]:
                    if q is None and c is None:
                        continue
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": yr_val, "대학명": "한국외대", "모집군": gun, "세부전형명": f"수능({gun}군(일반))",
                        "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "경쟁률": c, "충원합격순위": wl,
                        "대학환산점수_만점기준": 710.0 if s70 is not None else None,
                        "대학환산점수_70%컷": s70, "국수탐_평균백분위_70%컷": p70,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                    }))
                if q27 is not None:
                    extra_rows.append(make_extra_row("한국외대", 2027, "정시", f"수능({gun}군(일반))", std_d, "2027모집예고", "2027 모집인원", q27, "명", src_rel))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 7. 서울시립대 (2026_정시통계.xlsx + 2025·2024_정시통계.pdf + 2024~2026_수시통계.pdf)
# ---------------------------------------------------------------------------

def parse_uos() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    # A. 2026_정시통계.xlsx
    xlsx26 = RAW_DIR / "서울시립대" / "2026_정시통계.xlsx"
    if xlsx26.exists():
        wb = openpyxl.load_workbook(xlsx26, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        src_rel = "raw_data/서울시립대/2026_정시통계.xlsx (admission.uos.ac.kr)"
        for r in ws.iter_rows(min_row=7, values_only=True):
            if not r or len(r) < 15:
                continue
            gubun = clean_str(r[1])
            adm = clean_str(r[2])
            dept = clean_dept_token(clean_str(r[4]))
            if not gubun.startswith("정시") or "일반" not in adm or "기회균형" in adm or "정원외" in adm or not dept:
                continue
            m_g = re.search(r"([가나다])", gubun)
            gun = m_g.group(1) if m_g else ""
            q_init, q_carry, q = parse_int(r[6]), parse_int(r[7]), parse_int(r[8])
            comp = parse_float(r[9])
            wl = parse_int(r[10])
            s50, s70, s_max = parse_float(r[11]), parse_float(r[12]), parse_float(r[13])
            k50, m50 = pct_clean(r[14]), pct_clean(r[15])
            t50_vals = [pct_clean(r[i]) for i in range(16, 22) if pct_clean(r[i]) is not None]
            t50 = round(sum(t50_vals) / len(t50_vals), 2) if t50_vals else None
            p50, h50, e50 = pct_clean(r[22]), pct_clean(r[23]), pct_clean(r[24])
            k70, m70 = pct_clean(r[25]), pct_clean(r[26])
            t70_vals = [pct_clean(r[i]) for i in range(27, 33) if pct_clean(r[i]) is not None]
            t70 = round(sum(t70_vals) / len(t70_vals), 2) if t70_vals else None
            p70, h70, e70 = pct_clean(r[33]), pct_clean(r[34]), pct_clean(r[35])
            eng_avg = round((e50 + e70) / 2.0, 2) if (e50 and e70 and e50 != e70) else (e70 or e50)

            std_d, std_note = normalize_dept("서울시립대", dept)
            note_p = []
            if q_carry and q_carry > 0:
                note_p.append(f"이월+{q_carry}")
            if std_note:
                note_p.append(std_note)
            jeongsi_rows.append(make_jeongsi_row(**{
                "학년도": 2026, "대학명": "서울시립대", "모집군": gun, "세부전형명": "수능(일반전형)",
                "계열": infer_track(dept, clean_str(r[3])), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                "대학환산점수_만점기준": s_max, "대학환산점수_50%컷": s50, "대학환산점수_70%컷": s70,
                "국수탐_평균백분위_50%컷": p50, "국수탐_평균백분위_70%컷": p70, "영어_평균등급": eng_avg,
                "국어_50%컷": k50, "수학_50%컷": m50, "탐구_50%컷": t50, "영어_50%컷": e50, "한국사_50%컷": h50,
                "국어_70%컷": k70, "수학_70%컷": m70, "탐구_70%컷": t70, "영어_70%컷": e70, "한국사_70%컷": h70,
                "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": " | ".join(note_p),
            }))

    # B. 2025_정시통계.pdf (with 수학선택과목비율) & 2024_정시통계.pdf
    pdf_u25 = RAW_DIR / "서울시립대" / "2025_정시통계.pdf"
    if pdf_u25.exists():
        doc = pymupdf.open(pdf_u25)
        src_rel = "raw_data/서울시립대/2025_정시통계.pdf (admission.uos.ac.kr)"
        for pg in doc:
            tabs = pg.find_tables()
            if tabs.tables:
                cur_gun = "가"
                for row in tabs.tables[0].extract():
                    cells = [clean_str(c) for c in row]
                    if len(cells) < 22:
                        continue
                    g_cell = cells[0].replace(" ", "")
                    if g_cell in ("가군", "나군", "다군", "가", "나", "다"):
                        cur_gun = g_cell[0]
                    dept = clean_dept_token(cells[1])
                    if not is_valid_dept(dept):
                        continue
                    q = parse_int(cells[4])
                    comp = parse_float(cells[5])
                    wl = parse_int(cells[6])
                    s50, s70, s_max = parse_float(cells[7]), parse_float(cells[8]), parse_float(cells[9])
                    k50, m50, t50_1, t50_2, e50, h50 = [pct_clean(cells[i]) for i in range(10, 16)]
                    k70, m70, t70_1, t70_2, e70, h70 = [pct_clean(cells[i]) for i in range(16, 22)]
                    if q is None:
                        continue
                    t50 = round(sum(x for x in (t50_1, t50_2) if x is not None) / max(1, sum(1 for x in (t50_1, t50_2) if x is not None)), 2) if (t50_1 or t50_2) else None
                    t70 = round(sum(x for x in (t70_1, t70_2) if x is not None) / max(1, sum(1 for x in (t70_1, t70_2) if x is not None)), 2) if (t70_1 or t70_2) else None
                    p50 = round((k50 + m50 + t50) / 3.0, 2) if (k50 and m50 and t50) else None
                    p70 = round((k70 + m70 + t70) / 3.0, 2) if (k70 and m70 and t70) else None
                    eng_avg = round((e50 + e70) / 2.0, 2) if (e50 and e70 and e50 != e70) else (e70 or e50)

                    std_d, std_note = normalize_dept("서울시립대", dept)
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": 2025, "대학명": "서울시립대", "모집군": cur_gun, "세부전형명": "수능(일반전형)",
                        "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                        "대학환산점수_만점기준": s_max, "대학환산점수_50%컷": s50, "대학환산점수_70%컷": s70,
                        "국수탐_평균백분위_50%컷": p50, "국수탐_평균백분위_70%컷": p70, "영어_평균등급": eng_avg,
                        "국어_50%컷": k50, "수학_50%컷": m50, "탐구_50%컷": t50, "영어_50%컷": e50, "한국사_50%컷": h50,
                        "국어_70%컷": k70, "수학_70%컷": m70, "탐구_70%컷": t70, "영어_70%컷": e70, "한국사_70%컷": h70,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                    }))
                    if len(cells) >= 25:
                        for nm, idx_m in [("확률과통계", 22), ("미적분", 23), ("기하", 24)]:
                            mv = parse_float(cells[idx_m])
                            if mv is not None:
                                extra_rows.append(make_extra_row("서울시립대", 2025, "정시", "수능(일반전형)", std_d, "수학선택비율", nm, mv, "%", src_rel))

    pdf_u24 = RAW_DIR / "서울시립대" / "2024_정시통계.pdf"
    if pdf_u24.exists():
        doc = pymupdf.open(pdf_u24)
        src_rel = "raw_data/서울시립대/2024_정시통계.pdf (admission.uos.ac.kr)"
        tabs = doc[0].find_tables()
        if tabs.tables:
            cur_gun = "가"
            for row in tabs.tables[0].extract():
                cells = [clean_str(c) for c in row]
                if len(cells) < 13:
                    continue
                if "가군" in cells[0]:
                    cur_gun = "가"
                elif "나군" in cells[0]:
                    cur_gun = "나"
                elif "다군" in cells[0]:
                    cur_gun = "다"
                dept = clean_dept_token((cells[1] or "") + (cells[2] or ""))
                if not is_valid_dept(dept):
                    continue
                q = parse_int(cells[3])
                comp = parse_float(cells[4])
                wl = parse_int(cells[5])
                s70, s_max = parse_float(cells[6]), parse_float(cells[7])
                k70, m70, t70, p70, e70 = [pct_clean(cells[i]) for i in range(8, 13)]
                if q is None:
                    continue
                std_d, std_note = normalize_dept("서울시립대", dept)
                jeongsi_rows.append(make_jeongsi_row(**{
                    "학년도": 2024, "대학명": "서울시립대", "모집군": cur_gun, "세부전형명": "수능(일반전형)",
                    "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                    "대학환산점수_만점기준": s_max, "대학환산점수_70%컷": s70,
                    "국수탐_평균백분위_70%컷": p70, "영어_평균등급": e70,
                    "국어_70%컷": k70, "수학_70%컷": m70, "탐구_70%컷": t70, "영어_70%컷": e70,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                }))

    # C. 2024~2026_수시통계.pdf (지역별 합격자 분포 요약)
    for yr in [2024, 2025, 2026]:
        p_st = RAW_DIR / "서울시립대" / f"{yr}_수시통계.pdf"
        if not p_st.exists():
            continue
        doc = pymupdf.open(p_st)
        src_rel = f"raw_data/서울시립대/{yr}_수시통계.pdf (admission.uos.ac.kr)"
        tabs = doc[0].find_tables()
        if tabs.tables:
            for row in tabs.tables[0].extract():
                cells = [clean_str(c) for c in row]
                if cells and cells[0] in ("총계", "계", "1", "2", "3"):
                    label = cells[1] if cells[1] else cells[0]
                    if any(k in label for k in ["서울", "경기", "총계"]) or cells[0] == "총계":
                        tot_susi = cells[9] if len(cells) > 9 else ""
                        tot_jeong = cells[19] if len(cells) > 19 else ""
                        tot_all = cells[-1]
                        extra_rows.append(make_extra_row(
                            "서울시립대", yr, "요약", "전체전형", "서울시립대 전체",
                            "전형요약", f"{label} 등록/합격 현황",
                            f"수시 {tot_susi} / 정시 {tot_jeong} / 총 {tot_all}", "명", src_rel
                        ))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 8. 성균관대 (2026_입시결과_verified.json)
# ---------------------------------------------------------------------------

def parse_skku() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    jpath = RAW_DIR / "성균관대" / "2026_입시결과_verified.json"
    if not jpath.exists():
        return susi_rows, jeongsi_rows, extra_rows
    data = json.loads(jpath.read_text(encoding="utf-8"))
    src_rel = data["source"]

    for ov in data.get("overview", []):
        extra_rows.append(make_extra_row(
            "성균관대", 2026, ov["시기"], ov["전형구분"], "전형전체",
            "전형요약",
            f"모집 {ov['모집']} / 지원 {ov['지원']} / 경쟁률 {ov['경쟁률']}:1 / 충원 {ov['충원합격']}명 (충원율 {ov['충원율']}%)",
            ov["충원율"], "%(충원율)", src_rel
        ))

    for r in data.get("susi", []):
        dept = clean_dept_token(r["dept"])
        std_d, std_note = normalize_dept("성균관대", dept)
        susi_rows.append(make_susi_row(**{
            "학년도": 2026, "대학명": "성균관대", "전형유형": r["t"], "세부전형명": r["adm"],
            "계열": infer_track(dept, r["adm"]), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
            "모집인원": r["quota"], "지원인원": r["app"], "경쟁률": r["rate"], "충원합격순위": r["wait"],
            "최종등록자_50%컷(9등급)": r.get("c50"), "최종등록자_70%컷(9등급)": r.get("c70"),
            "충원율(%)": r.get("replRate"),
            "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
        }))

    for r in data.get("jeongsi", []):
        dept = clean_dept_token(r["dept"])
        std_d, std_note = normalize_dept("성균관대", dept)
        jeongsi_rows.append(make_jeongsi_row(**{
            "학년도": 2026, "대학명": "성균관대", "모집군": r["gun"], "세부전형명": f"수능위주({r['gun']}군)",
            "계열": infer_track(dept), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
            "모집인원": r["quota"], "지원인원": r["app"], "경쟁률": r["rate"], "충원합격순위": r["wait"],
            "국수탐_평균백분위_50%컷": r.get("p50"), "국수탐_평균백분위_70%컷": r.get("p70"),
            "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
            "비고": f"충원율:{r['replRate']}%" + (f" | {std_note}" if std_note else ""),
        }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 9. 연세대 (2026_수시선발결과.pdf)
# ---------------------------------------------------------------------------

def parse_yonsei() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    pdf_path = RAW_DIR / "연세대" / "2026_수시선발결과.pdf"
    if not pdf_path.exists():
        return susi_rows, jeongsi_rows, extra_rows
    src_rel = "raw_data/연세대/2026_수시선발결과.pdf (admission.yonsei.ac.kr)"
    doc = pymupdf.open(pdf_path)

    for pg_idx, page in enumerate(doc):
        tabs = page.find_tables()
        txt = page.get_text("text")
        lines = [clean_str(l) for l in txt.splitlines() if clean_str(l)]
        # Map each table by nearest heading text above it
        for tab in tabs.tables:
            bbox = tab.bbox
            # Find heading above bbox[1]
            words = page.get_text("words")
            heading_lines = group_words_by_y(
                words, y_tol=4.0,
                x_min=max(0, bbox[0] - 10), x_max=bbox[2] + 10,
                y_min=max(0, bbox[1] - 60), y_max=bbox[1]
            )
            hdr_txt = " ".join(" ".join(w for _, w in items) for _, items in heading_lines)
            if "기회균형" in hdr_txt or "국제인재" in hdr_txt or "특기자" in hdr_txt:
                continue
            if "추천형" in hdr_txt:
                kind, adm_lbl = "교과", "학생부교과(추천형)"
            elif "활동우수" in hdr_txt:
                kind, adm_lbl = "종합", "학생부종합(활동우수형)"
            elif "국제형" in hdr_txt:
                kind, adm_lbl = "종합", "학생부종합(국제형(국내고))"
            else:
                continue

            for row in tab.extract():
                cells = [clean_str(c) for c in row]
                if len(cells) < 6:
                    continue
                dept = clean_dept_token(cells[1])
                if not is_valid_dept(dept) or "해외고" in dept:
                    continue
                q = parse_int(cells[2])
                comp = parse_float(cells[3])
                wl = parse_int(cells[4])
                c50 = parse_float(cells[5])
                c70 = parse_float(cells[6]) if len(cells) > 6 else None
                sc50 = parse_float(cells[7]) if (kind == "교과" and len(cells) > 7) else None
                sc70 = parse_float(cells[8]) if (kind == "교과" and len(cells) > 8) else None
                if q is None and comp is None:
                    continue
                std_d, std_note = normalize_dept("연세대", dept)
                susi_rows.append(make_susi_row(**{
                    "학년도": 2026, "대학명": "연세대", "전형유형": kind, "세부전형명": adm_lbl,
                    "계열": infer_track(dept, adm_lbl), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                    "최종등록자_50%컷(9등급)": c50 if (c50 and c50 <= 9) else None,
                    "최종등록자_70%컷(9등급)": c70 if (c70 and c70 <= 9) else None,
                    "학생부환산점수_50%컷": sc50, "학생부환산점수_70%컷": sc70,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 10. 서울대 (2024~2026 수시·정시 선발결과 보도자료)
# ---------------------------------------------------------------------------

def parse_snu() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    extra_rows: List[Dict[str, Any]] = []
    for yr in [2024, 2025, 2026]:
        for gubun in ["수시", "정시"]:
            pdf_path = RAW_DIR / "서울대" / f"{yr}_{gubun}_선발결과보도자료.pdf"
            if not pdf_path.exists():
                continue
            src_rel = f"raw_data/서울대/{yr}_{gubun}_선발결과보도자료.pdf (admission.snu.ac.kr)"
            doc = pymupdf.open(pdf_path)
            txt = "\n".join(pg.get_text("text") for pg in doc)
            # Extract key summary sentences/paragraphs (총 선발인원, 합격고교 수 등)
            for line in txt.splitlines():
                ln = clean_str(line)
                if any(k in ln for k in ["선발하였다", "배출한 고교", "일반고", "비율"]) and len(ln) > 25:
                    extra_rows.append(make_extra_row(
                        "서울대", yr, gubun, f"{gubun} 전체", "서울대 전체",
                        "선발결과요약", f"{yr} {gubun} 선발결과 보도자료 요약", ln, "명/%", src_rel
                    ))
                    break
            # Also extract 표 1 from page 1 if clean table exists
            tabs = doc[0].find_tables()
            if tabs.tables:
                for row in tabs.tables[0].extract():
                    cells = [clean_str(c) for c in row if clean_str(c)]
                    if len(cells) >= 4 and not any(h in cells[0] for h in ["구분", "모집인원"]):
                        extra_rows.append(make_extra_row(
                            "서울대", yr, gubun, cells[0], "전형전체",
                            "전형요약", f"{cells[0]} 선발현황", " / ".join(cells[1:]), "명/경쟁률", src_rel
                        ))
    return [], [], extra_rows


# ---------------------------------------------------------------------------
# 11. 단국대(죽전캠퍼스 ONLY) (2024~2026 수시·정시 입시결과)
# ---------------------------------------------------------------------------

def parse_dankook() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    def _safe_comp(s: str) -> Optional[float]:
        return parse_float(clean_str(s).replace(":1", "").replace(":", ""))

    # 11-1. 수시 (2024~2026)
    for yr in [2024, 2025, 2026]:
        pdf_path = RAW_DIR / "단국대" / f"{yr}_수시_입시결과.pdf"
        if not pdf_path.exists():
            continue
        src_rel = f"raw_data/단국대/{yr}_수시_입시결과.pdf (ipsi.dankook.ac.kr/jukjeon)"
        doc = pymupdf.open(pdf_path)
        for pg in doc:
            ptxt = pg.get_text("text") or ""
            if "천안" in ptxt:
                continue
            tabs = pg.find_tables()
            for tb in tabs.tables:
                for row in tb.extract():
                    cells = [clean_str(c) for c in row]
                    if len(cells) < 13:
                        continue
                    if any("천안" in c for c in cells):
                        continue
                    q_gubun = cells[0]
                    if q_gubun != "정원내":
                        continue
                    adm = cells[1]
                    dept = cells[3]
                    if not dept or any(k in adm for k in ["체육특기자"]):
                        continue
                    if yr == 2024:
                        if len(cells) < 15 or "신설" in cells[5]:
                            continue
                        q = parse_int(cells[5])
                        app = parse_int(cells[6])
                        comp = _safe_comp(cells[7])
                        reg = parse_int(cells[8])
                        reg_rate = parse_float(cells[9])
                        g_low = parse_float(cells[10])
                        g_avg = parse_float(cells[11])
                        g_high = parse_float(cells[12])
                        nonsul_avg = parse_float(cells[13])
                        wl = parse_int(cells[14])
                    else:
                        q = parse_int(cells[4])
                        app = parse_int(cells[5])
                        comp = _safe_comp(cells[6])
                        reg = parse_int(cells[7])
                        reg_rate = parse_float(cells[8])
                        g_low = parse_float(cells[9])
                        g_avg = parse_float(cells[10])
                        g_high = parse_float(cells[11])
                        nonsul_avg = parse_float(cells[12])
                        wl = parse_int(cells[13])
                    if q is None and comp is None:
                        continue
                    std_d, std_note = normalize_dept("단국대", dept)
                    note_p = ["죽전캠퍼스"]
                    if g_high is not None:
                        note_p.append(f"최고등급:{g_high:.2f}")
                    if reg is not None and reg_rate is not None:
                        note_p.append(f"등록:{reg}명({reg_rate:.1f}%)")
                    if nonsul_avg is not None:
                        note_p.append(f"논술평균:{nonsul_avg:.2f}")
                        extra_rows.append(make_extra_row("단국대", yr, "수시", adm, std_d, "논술평균점수", "최종등록자 논술고사 평균", nonsul_avg, "점", src_rel))
                    if std_note:
                        note_p.append(std_note)
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr,
                        "대학명": "단국대",
                        "전형유형": infer_susi_type(adm),
                        "세부전형명": adm,
                        "계열": infer_track(dept, adm + " " + cells[2]),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q,
                        "지원인원": app,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "평균등급": g_avg,
                        "최저등급(입학처)": g_low,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": " | ".join(note_p),
                    }))

    # 11-2. 정시 (2024~2026)
    for yr in [2024, 2025, 2026]:
        pdf_path = RAW_DIR / "단국대" / f"{yr}_정시_입시결과.pdf"
        if not pdf_path.exists():
            continue
        src_rel = f"raw_data/단국대/{yr}_정시_입시결과.pdf (ipsi.dankook.ac.kr/jukjeon)"
        doc = pymupdf.open(pdf_path)
        for pg in doc:
            if "천안" in (pg.get_text("text") or ""):
                continue
            for tb in pg.find_tables().tables:
                for row in tb.extract():
                    cells = [clean_str(c) for c in row]
                    if len(cells) < 13 or cells[0] != "정원내":
                        continue
                    if any("천안" in c for c in cells):
                        continue
                    adm = cells[1]
                    dept = cells[3]
                    if not dept:
                        continue
                    if yr == 2024:
                        if len(cells) < 14 or "신설" in cells[5]:
                            continue
                        q = parse_int(cells[5])
                        app = parse_int(cells[6])
                        comp = _safe_comp(cells[7])
                        p_low = parse_float(cells[10])
                        p_avg = parse_float(cells[11])
                        p_high = parse_float(cells[12])
                        wl = parse_int(cells[13])
                    else:
                        q = parse_int(cells[4])
                        app = parse_int(cells[5])
                        comp = _safe_comp(cells[6])
                        p_low = parse_float(cells[9])
                        p_avg = parse_float(cells[10])
                        p_high = parse_float(cells[11])
                        wl = parse_int(cells[12])
                    if q is None and comp is None:
                        continue
                    std_d, std_note = normalize_dept("단국대", dept)
                    note_p = ["죽전캠퍼스"]
                    if p_low is not None and p_high is not None:
                        note_p.append(f"수능백분위 최고/최저:{p_high:.2f}/{p_low:.2f}")
                    if std_note:
                        note_p.append(std_note)
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": yr,
                        "대학명": "단국대",
                        "모집군": "",
                        "세부전형명": adm,
                        "계열": infer_track(dept, adm + " " + cells[2]),
                        "모집단위(학과)": dept,
                        "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q,
                        "지원인원": app,
                        "경쟁률": comp,
                        "충원합격순위": wl,
                        "입학처_백분위기준": "최종등록자 평균(수능백분위)" if p_avg is not None else None,
                        "입학처_평균백분위": p_avg,
                        "출처구분": "입학처",
                        "원본URL_또는_파일명": src_rel,
                        "비고": " | ".join(note_p),
                    }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 12. 이화여대 (2024~2026 입시결과 3개년 자료집 PDF)
# ---------------------------------------------------------------------------

def parse_ewha() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    pdf_path = RAW_DIR / "이화여대" / "2024_2026_입시결과.pdf"
    if not pdf_path.exists():
        return susi_rows, jeongsi_rows, extra_rows
    src_rel = "raw_data/이화여대/2024_2026_입시결과.pdf (admission.ewha.ac.kr)"
    doc = pymupdf.open(pdf_path)

    def _col_word(items, xmin, xmax):
        parts = [clean_str(w) for x, w in items if xmin <= x < xmax]
        return " ".join(p for p in parts if p)

    def _comp_val(s: str) -> Optional[float]:
        s = clean_str(s).replace(": 1", "").replace(":1", "").replace(":", "").strip()
        return parse_float(s)

    # Pages 3-4 (고교추천전형/교과), Pages 5-7 (미래인재-서류형/종합), Page 8 (미래인재-면접형/종합 2026)
    susi_configs = [
        (2, "교과", "학생부교과(고교추천전형)", False),
        (3, "교과", "학생부교과(고교추천전형)", False),
        (4, "종합", "학생부종합(미래인재전형-서류형)", True),
        (5, "종합", "학생부종합(미래인재전형-서류형)", True),
        (6, "종합", "학생부종합(미래인재전형-서류형)", True),
        (7, "종합", "학생부종합(미래인재전형-면접형)", True),
    ]
    for pi, kind, adm, has_track_col in susi_configs:
        if pi >= len(doc):
            continue
        lines = group_words_by_y(doc[pi].get_text("words"), y_tol=4.0, y_min=128)
        for yk, items in lines:
            # Skip header/footer/legend lines
            txt_line = " ".join(w for _, w in items)
            if any(h in txt_line for h in ["모집단위", "충원인원", "최초합격자", "2024", "admission.ewha"]):
                continue
            if pi == 7:
                # Page 8 (면접형 2026 only): [dept x:125..285] [q x:285..335] [comp x:335..410] [wl x:410..465] [init_avg x:465..535] [avg x:535..605] [c50 x:605..695] [c70 x:695..790]
                dept = clean_str(_col_word(items, 120, 282)).replace(" ", "")
                q = parse_int(_col_word(items, 282, 335))
                if not dept or q is None or len(dept) < 2:
                    continue
                comp = _comp_val(_col_word(items, 335, 412))
                wl = parse_int(_col_word(items, 412, 465))
                init_avg = parse_float(_col_word(items, 465, 535))
                fin_avg = parse_float(_col_word(items, 535, 608))
                c50 = parse_float(_col_word(items, 608, 695))
                c70 = parse_float(_col_word(items, 695, 795))
                dept = dept.rstrip("*")
                std_d, std_note = normalize_dept("이화여대", dept)
                susi_rows.append(make_susi_row(**{
                    "학년도": 2026, "대학명": "이화여대", "전형유형": kind, "세부전형명": adm,
                    "계열": infer_track(dept, adm), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                    "최초합격컷": init_avg, "평균등급": fin_avg,
                    "최종등록자_50%컷(9등급)": c50, "최종등록자_70%컷(9등급)": c70,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": "2026 신설 면접형" + (f" | {std_note}" if std_note else ""),
                }))
                continue

            # Pages 3-7 layout
            dept_min = 120 if not has_track_col else 142
            dept = clean_str(_col_word(items, dept_min, 245)).replace(" ", "")
            q = parse_int(_col_word(items, 245, 290))
            if not dept or q is None or len(dept) < 2:
                continue
            dept = dept.rstrip("*")
            comp26 = _comp_val(_col_word(items, 290, 355))
            wl26 = parse_int(_col_word(items, 355, 398))
            init26 = parse_float(_col_word(items, 398, 458))
            fin26 = parse_float(_col_word(items, 458, 515))
            c50_24 = parse_float(_col_word(items, 515, 560))
            c50_25 = parse_float(_col_word(items, 560, 605))
            c50_26 = parse_float(_col_word(items, 605, 650))
            c70_24 = parse_float(_col_word(items, 650, 695))
            c70_25 = parse_float(_col_word(items, 695, 740))
            c70_26 = parse_float(_col_word(items, 740, 795))

            std_d, std_note = normalize_dept("이화여대", dept)
            for yr, c50_v, c70_v in [(2024, c50_24, c70_24), (2025, c50_25, c70_25), (2026, c50_26, c70_26)]:
                if yr != 2026 and c50_v is None and c70_v is None:
                    continue
                susi_rows.append(make_susi_row(**{
                    "학년도": yr, "대학명": "이화여대", "전형유형": kind, "세부전형명": adm,
                    "계열": infer_track(dept, adm), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q if yr == 2026 else None,
                    "경쟁률": comp26 if yr == 2026 else None,
                    "충원합격순위": wl26 if yr == 2026 else None,
                    "최초합격컷": init26 if yr == 2026 else None,
                    "평균등급": fin26 if yr == 2026 else None,
                    "최종등록자_50%컷(9등급)": c50_v,
                    "최종등록자_70%컷(9등급)": c70_v,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": std_note or "",
                }))

    # Page 9 (수능전형 2025 & 2026 정시)
    if len(doc) >= 9:
        cur_gun = "가"
        lines9 = group_words_by_y(doc[8].get_text("words"), y_tol=4.2, y_min=150)
        for idx, (yk, items) in enumerate(lines9):
            g_tok = _col_word(items, 55, 92)
            if g_tok in {"가", "나", "다"}:
                cur_gun = g_tok
            dept = clean_str(_col_word(items, 140, 272)).replace(" ", "")
            # Check continuation line e.g. '계열별' + '통합선발'
            if "계열별" in dept and idx + 1 < len(lines9):
                dept = "계열별통합선발"
            trk_tok = clean_str(_col_word(items, 272, 315))
            q26 = parse_int(_col_word(items, 315, 370))
            if not dept or q26 is None:
                continue
            if "계열별" in dept and trk_tok:
                dept = f"계열별통합선발({trk_tok})"
            wl26 = parse_int(_col_word(items, 370, 420))
            comp25 = _comp_val(_col_word(items, 420, 478))
            comp26 = _comp_val(_col_word(items, 478, 538))
            p50_25 = parse_float(_col_word(items, 538, 602))
            p50_26 = parse_float(_col_word(items, 602, 665))
            p70_25 = parse_float(_col_word(items, 665, 728))
            p70_26 = parse_float(_col_word(items, 728, 795))

            std_d, std_note = normalize_dept("이화여대", dept)
            for yr, comp_v, p50_v, p70_v in [
                (2025, comp25, p50_25, p70_25),
                (2026, comp26, p50_26, p70_26),
            ]:
                if p50_v is None and p70_v is None and comp_v is None:
                    continue
                jeongsi_rows.append(make_jeongsi_row(**{
                    "학년도": yr, "대학명": "이화여대", "모집군": cur_gun, "세부전형명": "수능(수능전형)",
                    "계열": infer_track(dept, trk_tok), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q26 if yr == 2026 else None,
                    "경쟁률": comp_v,
                    "충원합격순위": wl26 if yr == 2026 else None,
                    "국수탐_평균백분위_50%컷": p50_v,
                    "국수탐_평균백분위_70%컷": p70_v,
                    "입학처_백분위기준": "최종등록자 국수탐 백분위 평균 50%/70%컷" if p70_v is not None else None,
                    "입학처_평균백분위": p70_v,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": std_note or "",
                }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 13. 숙명여대 (2024~2026 수시 전형결과 PDF — 지원·충원·전체합격자 교과평균)
# ---------------------------------------------------------------------------

def parse_sookmyung() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    sm_dir = RAW_DIR / "숙명여대"
    if not sm_dir.exists():
        return susi_rows, [], extra_rows

    for f in sorted(sm_dir.glob("202*.pdf")):
        if "2028_시행계획" in f.name:
            continue
        m_yr = re.match(r"(202[456])", f.name)
        if not m_yr:
            continue
        yr = int(m_yr.group(1))
        src_rel = f"raw_data/숙명여대/{f.name} (admission.sookmyung.ac.kr)"
        doc = pymupdf.open(f)

        default_adm = "논술우수자전형" if "논술" in f.name else ("지역균형선발전형" if "지역균형" in f.name else "학생부종합전형")

        def _emit_sm(dept_s: str, adm_s: str, q_s: Any, app_s: Any, comp_s: Any, wl_s: Any, rr_s: Any, avg_s: Any):
            dept = clean_str(dept_s).rstrip("*※")
            if not dept or dept in {"모집단위", "계", "합계", "전체", "총계"} or "교과등급" in dept:
                return
            q = parse_int(q_s)
            app = parse_int(app_s)
            comp = parse_float(clean_str(comp_s).replace(":1", "").replace(":", ""))
            wl = parse_int(wl_s)
            repl_rate = parse_float(clean_str(rr_s).replace("%", ""))
            all_pass_avg = parse_float(avg_s)
            if q is None and comp is None:
                return
            std_d, std_note = normalize_dept("숙명여대", dept)
            note_p = []
            if all_pass_avg is not None:
                note_p.append(f"전체합격자 교과평균:{all_pass_avg:.2f}")
                extra_rows.append(make_extra_row("숙명여대", yr, "수시", adm_s, std_d, "전체합격자등급", "전체합격자 교과등급 평균(최초+충원)", all_pass_avg, "등급", src_rel))
            if std_note:
                note_p.append(std_note)
            susi_rows.append(make_susi_row(**{
                "학년도": yr, "대학명": "숙명여대", "전형유형": infer_susi_type(adm_s), "세부전형명": adm_s,
                "계열": infer_track(dept, adm_s), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                "모집인원": q, "지원인원": app, "경쟁률": comp, "충원합격순위": wl, "충원율(%)": repl_rate,
                "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": " | ".join(note_p),
            }))

        for pg in doc[1:]:
            tabs = pg.find_tables()
            if tabs.tables:
                for ti, tb in enumerate(tabs.tables):
                    adm_lbl = default_adm
                    if "숙명인재" in f.name and ti == 1:
                        adm_lbl = "소프트웨어인재전형"
                    for row in tb.extract():
                        cells = [clean_str(c) for c in row]
                        if len(cells) >= 8:
                            _emit_sm(cells[0], adm_lbl, cells[1], cells[2], cells[3], cells[4], cells[6], cells[7])
            else:
                # 2026 PDFs: parse token stream per section header ◇
                cur_adm = default_adm
                lines = [clean_str(l) for l in (pg.get_text("text") or "").splitlines() if clean_str(l)]
                tokens: List[str] = []
                for ln in lines:
                    if ln.startswith("◇"):
                        if "소프트웨어" in ln:
                            cur_adm = "소프트웨어인재전형"
                        elif "숙명인재" in ln:
                            cur_adm = "숙명인재(면접형)전형"
                        elif "지역균형" in ln:
                            cur_adm = "지역균형선발전형"
                        elif "논술" in ln:
                            cur_adm = "논술우수자전형"
                    tokens.append((ln, cur_adm))
                # Row-group using words by Y so 2026 tables stay exact
                cur_adm = default_adm
                for yk, items in group_words_by_y(pg.get_text("words"), y_tol=3.5):
                    row_str = " ".join(w for _, w in items)
                    if "소프트웨어인재전형" in row_str and "◇" in row_str:
                        cur_adm = "소프트웨어인재전형"
                        continue
                    if "숙명인재" in row_str and "◇" in row_str:
                        cur_adm = "숙명인재(면접형)전형"
                        continue
                    if any(h in row_str for h in ["모집단위", "지원인원", "충원율", "◇"]):
                        continue
                    vals = [clean_str(w) for _, w in items]
                    if len(vals) >= 7:
                        # Last 7 tokens are numeric [q, app, comp, wl, total_pass, repl%, avg]
                        dept = "".join(vals[:-7])
                        num_part = vals[-7:]
                        _emit_sm(dept, cur_adm, num_part[0], num_part[1], num_part[2], num_part[3], num_part[5], num_part[6])

    return susi_rows, [], extra_rows


# ---------------------------------------------------------------------------
# 14. 서울과기대 (2024~2026 입시결과 PDF)
# ---------------------------------------------------------------------------

def parse_seoultech() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    st_dir = RAW_DIR / "서울과기대"
    if not st_dir.exists():
        return susi_rows, jeongsi_rows, extra_rows

    def _clean_st_dept(s: str) -> str:
        return clean_str(s).rstrip("_").replace(" _", "").replace("_", " ").strip()

    def _parse_grade_page(pg, yr: int, src_rel: str, mode: str, susi_meta: Dict[Tuple[str, str], Dict[str, Any]]):
        # Parse using group_words_by_y for complete left-column dept fidelity
        cur_adm = "고교추천전형" if mode == "교과" else ("학교생활우수자전형" if mode == "종합" else "논술전형")
        chang_depts = ("바이오메디컬", "인공지능응용", "지능형반도체", "미래에너지", "창의융합대학")
        for yk, items in group_words_by_y(pg.get_text("words"), y_tol=4.0, y_min=95):
            full = " ".join(w for _, w in items)
            if "학생부" in full and "학교생활우수자" in full:
                cur_adm = "학교생활우수자전형"
                continue
            if any(h in full for h in ["모집단위", "입학생", "1단계", "수능최저", "입학상담", "소계", "요약", "평균값", "참고", "모집인원 3명", "창의융합인재전형"]):
                continue
            # Split dept vs numeric columns around x=185
            dept = _clean_st_dept(" ".join(w for x, w in items if x < 185))
            vals = [clean_str(w) for x, w in items if x >= 185]
            if not dept or len(vals) < 4:
                continue
            q = parse_int(vals[0])
            if q is None or q <= 0:
                continue
            row_adm = "창의융합인재전형" if (mode == "종합" and any(k in dept for k in chang_depts)) else cur_adm
            std_d, std_note = normalize_dept("서울과기대", dept)
            meta = susi_meta.get((row_adm, std_d), {})
            note_p = [std_note] if std_note else []
            if mode == "교과":
                # [q, 지원자평균, 입학생평균, 70%, 최저충족인원, 비율]
                app_avg = parse_float(vals[1])
                fin_avg = parse_float(vals[2])
                c70 = parse_float(vals[3]) if len(vals) > 3 else None
                min_rate = parse_float(vals[5].replace("%", "")) if len(vals) > 5 else None
                susi_rows.append(make_susi_row(**{
                    "학년도": yr, "대학명": "서울과기대", "전형유형": "교과", "세부전형명": row_adm,
                    "계열": infer_track(dept, row_adm), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "지원인원": meta.get("지원인원"), "경쟁률": meta.get("경쟁률"),
                    "충원합격순위": meta.get("충원인원"), "충원율(%)": meta.get("충원율"),
                    "평균등급": fin_avg, "최종등록자_70%컷(9등급)": c70, "수능최저충족률(%)": min_rate,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": (f"지원자평균:{app_avg} | " if app_avg else "") + " | ".join(note_p),
                }))
            elif mode == "종합":
                # [q, 지원자평균, 1단계평균, 1단계최저, 입학생평균, 70%cut]
                app_avg = parse_float(vals[1])
                s1_low = parse_float(vals[3]) if len(vals) > 3 else None
                fin_avg = parse_float(vals[4]) if len(vals) > 4 else None
                c70 = parse_float(vals[5]) if len(vals) > 5 else None
                if s1_low is not None:
                    note_p.append(f"1단계최저:{s1_low:.2f}")
                susi_rows.append(make_susi_row(**{
                    "학년도": yr, "대학명": "서울과기대", "전형유형": "종합", "세부전형명": row_adm,
                    "계열": infer_track(dept, row_adm), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "지원인원": meta.get("지원인원"), "경쟁률": meta.get("경쟁률"),
                    "충원합격순위": meta.get("충원인원"), "충원율(%)": meta.get("충원율"),
                    "평균등급": fin_avg, "최종등록자_70%컷(9등급)": c70,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": " | ".join(note_p),
                }))

    def _collect_comp_meta(doc, susi_meta: Dict[Tuple[str, str], Dict[str, Any]]):
        for pg in doc:
            ptxt = pg.get_text("text") or ""
            for adm_key in ["고교추천전형", "학교생활우수자전형", "창의융합인재전형", "논술전형"]:
                if f"({adm_key})" in ptxt and "경쟁률" in ptxt:
                    for tb in pg.find_tables().tables:
                        for row in tb.extract():
                            cells = [clean_str(c) for c in row]
                            if len(cells) >= 6 and "모집단위" not in cells[0] and "소계" not in cells[0] and "전체" not in cells[0] and "요약" not in cells[0]:
                                d = _clean_st_dept(cells[0])
                                q = parse_int(cells[1])
                                app = parse_int(cells[2])
                                comp = parse_float(cells[3])
                                wl = parse_int(cells[4])
                                repl = parse_float(cells[5].replace("%", ""))
                                if d and q is not None:
                                    sd, _ = normalize_dept("서울과기대", d)
                                    susi_meta[(adm_key, sd)] = {"지원인원": app, "경쟁률": comp, "충원인원": wl, "충원율": repl}

    def _parse_jeongsi_pct_page(pg, yr: int, src_rel: str, j_meta: Dict[str, Dict[str, Any]]):
        cur_trk = "인문"
        for yk, items in group_words_by_y(pg.get_text("words"), y_tol=4.0, y_min=95):
            full = " ".join(w for _, w in items)
            if "예체능계열" in full and "■" in full:
                cur_trk = "예체능"
                continue
            if "자연계열" in full and "■" in full:
                cur_trk = "자연"
                continue
            if "인문계열" in full and "■" in full:
                cur_trk = "인문"
                continue
            if any(h in full for h in ["모집단위", "백분위", "영어평균", "70%컷", "70% cut", "소계", "입학상담"]):
                continue
            dept = _clean_st_dept(" ".join(w for x, w in items if x < 210))
            vals = [clean_str(w) for x, w in items if x >= 210]
            if not dept or len(vals) < 4:
                continue
            q = parse_int(vals[0])
            if q is None or q <= 0:
                continue
            # [q, 지원자백분위평균, 지원자영어평균, 입학생수능백분위평균, 70%컷, 입학생영어평균]
            fin_avg = parse_float(vals[3]) if len(vals) > 3 else None
            p70 = parse_float(vals[4]) if len(vals) > 4 else None
            eng = parse_float(vals[5]) if len(vals) > 5 else None
            std_d, std_note = normalize_dept("서울과기대", dept)
            meta = j_meta.get(std_d, {})
            jeongsi_rows.append(make_jeongsi_row(**{
                "학년도": yr, "대학명": "서울과기대", "모집군": "", "세부전형명": "수능(일반전형)",
                "계열": infer_track(dept, cur_trk), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                "모집인원": q, "지원인원": meta.get("지원인원"), "경쟁률": meta.get("경쟁률"),
                "충원합격순위": meta.get("충원인원"),
                "국수탐_평균백분위_70%컷": p70, "영어_평균등급": eng,
                "입학처_백분위기준": "입학생 수능백분위 평균 & 70%컷" if fin_avg is not None else None,
                "입학처_평균백분위": fin_avg, "입학처_영어등급": eng,
                "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
            }))

    # Load per-year files
    yr_files = [
        (2024, st_dir / "2024_수시_입시결과.pdf", st_dir / "2024_정시_입시결과.pdf"),
        (2025, st_dir / "2025_입시결과.pdf", st_dir / "2025_입시결과.pdf"),
        (2026, st_dir / "2026_입시결과.pdf", st_dir / "2026_입시결과.pdf"),
    ]
    for yr, f_susi, f_jeongsi in yr_files:
        if f_susi.exists():
            doc = pymupdf.open(f_susi)
            src_rel = f"raw_data/서울과기대/{f_susi.name} (admission.seoultech.ac.kr)"
            s_meta: Dict[Tuple[str, str], Dict[str, Any]] = {}
            _collect_comp_meta(doc, s_meta)
            for pg in doc:
                t = (pg.get_text("text") or "").replace(" ", "")
                if ("고교추천전형" in t or (yr in (2025, 2026) and pg.number == 10)) and "70%" in t:
                    _parse_grade_page(pg, yr, src_rel, "교과", s_meta)
                elif ("학교생활우수자전형" in t or (yr in (2025, 2026) and pg.number == 11)) and "70%" in t and "1단계" in t:
                    _parse_grade_page(pg, yr, src_rel, "종합", s_meta)
        if f_jeongsi.exists():
            docj = pymupdf.open(f_jeongsi)
            src_rel_j = f"raw_data/서울과기대/{f_jeongsi.name} (admission.seoultech.ac.kr)"
            j_meta: Dict[str, Dict[str, Any]] = {}
            for pg in docj:
                t = (pg.get_text("text") or "").replace(" ", "")
                if "일반전형,수능100)경쟁률" in t or "일반전형수능100경쟁률" in t:
                    for yk, items in group_words_by_y(pg.get_text("words"), y_tol=4.0, y_min=95):
                        d = _clean_st_dept(" ".join(w for x, w in items if x < 210))
                        vals = [clean_str(w) for x, w in items if x >= 210]
                        if d and len(vals) >= 5 and "모집단위" not in d and "소계" not in d:
                            q = parse_int(vals[0])
                            if q:
                                sd, _ = normalize_dept("서울과기대", d)
                                j_meta[sd] = {"지원인원": parse_int(vals[1]), "경쟁률": parse_float(vals[2]), "충원인원": parse_int(vals[3])}
            for pg in docj:
                t = (pg.get_text("text") or "").replace(" ", "")
                if ("입시결과(백분위)" in t or "입시결과백분위" in t) and "70%" in t and "실기고사" not in t:
                    _parse_jeongsi_pct_page(pg, yr, src_rel_j, j_meta)

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 15. 숭실대 (2024~2026 수시·정시 입시결과 PDF — 환산총점 + 백분위 + 최저충족률)
# ---------------------------------------------------------------------------

def parse_soongsil() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    ss_dir = RAW_DIR / "숭실대"
    if not ss_dir.exists():
        return susi_rows, jeongsi_rows, extra_rows

    def _comp(s: str) -> Optional[float]:
        return parse_float(clean_str(s).replace(":1", "").replace(":", ""))

    # 15-1. 2026 (2026_수시_입시결과.pdf covers both 수시 & 정시!)
    f26 = ss_dir / "2026_수시_입시결과.pdf"
    if f26.exists():
        src_rel = "raw_data/숭실대/2026_수시_입시결과.pdf (iphak.ssu.ac.kr)"
        doc26 = pymupdf.open(f26)
        # SSU미래인재 p.3-4 (idx 2, 3), 교과우수자 p.6-7 (idx 5, 6), 논술우수자 p.9-10 (idx 8, 9), 정시 일반 p.15-16 (idx 14, 15)
        for pi in [2, 3]:
            if pi < len(doc26) and len(doc26[pi].find_tables().tables) >= 2:
                t0 = doc26[pi].find_tables().tables[0].extract()
                t1 = doc26[pi].find_tables().tables[1].extract()
                by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
                for row in t0:
                    c = [clean_str(x) for x in row]
                    if len(c) < 7 or c[0] in {"모집단위", ""} or "계" in c[0] and len(c[0]) <= 3:
                        continue
                    q = parse_int(c[1])
                    if q is None:
                        continue
                    d = c[0]
                    gr = by_d.get(d, [])
                    avg_g = parse_float(gr[1]) if len(gr) > 1 else None
                    c70_g = parse_float(gr[2]) if len(gr) > 2 else None
                    std_d, std_note = normalize_dept("숭실대", d)
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2026, "대학명": "숭실대", "전형유형": "종합", "세부전형명": "학생부종합(SSU미래인재전형)",
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[3]),
                        "충원합격순위": parse_int(c[5]), "충원율(%)": parse_float(c[6].replace("%", "")),
                        "평균등급": avg_g, "최종등록자_70%컷(9등급)": c70_g,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                    }))
        for pi in [5, 6]:
            if pi < len(doc26) and len(doc26[pi].find_tables().tables) >= 2:
                t0 = doc26[pi].find_tables().tables[0].extract()
                t1 = doc26[pi].find_tables().tables[1].extract()
                by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 4}
                for row in t0:
                    c = [clean_str(x) for x in row]
                    if len(c) < 10 or c[0] in {"모집단위", ""}:
                        continue
                    q = parse_int(c[1])
                    if q is None:
                        continue
                    d = c[0]
                    gr = by_d.get(d, [])
                    init_g = parse_float(gr[1]) if len(gr) > 1 else None
                    avg_g = parse_float(gr[2]) if len(gr) > 2 else None
                    c70_g = parse_float(gr[3]) if len(gr) > 3 else None
                    min_rate = parse_float(c[9].replace("%", ""))
                    std_d, std_note = normalize_dept("숭실대", d)
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2026, "대학명": "숭실대", "전형유형": "교과", "세부전형명": "학생부교과(교과우수자전형)",
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[3]),
                        "충원합격순위": parse_int(c[5]), "충원율(%)": parse_float(c[6].replace("%", "")),
                        "최초합격컷": init_g, "평균등급": avg_g, "최종등록자_70%컷(9등급)": c70_g,
                        "수능최저충족률(%)": min_rate,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        "비고": f"환산총점 평균:{c[7]}/70%:{c[8]}" + (f" | {std_note}" if std_note else ""),
                    }))
        for pi in [8, 9]:
            if pi < len(doc26) and len(doc26[pi].find_tables().tables) >= 2:
                t0 = doc26[pi].find_tables().tables[0].extract()
                t1 = doc26[pi].find_tables().tables[1].extract()
                by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
                for row in t0:
                    c = [clean_str(x) for x in row]
                    if len(c) < 10 or c[0] in {"모집단위", ""}:
                        continue
                    q = parse_int(c[1])
                    if q is None:
                        continue
                    d = c[0]
                    gr = by_d.get(d, [])
                    avg_g = parse_float(gr[1]) if len(gr) > 1 else None
                    c70_g = parse_float(gr[2]) if len(gr) > 2 else None
                    std_d, std_note = normalize_dept("숭실대", d)
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2026, "대학명": "숭실대", "전형유형": "논술", "세부전형명": "논술(논술우수자전형)",
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[3]),
                        "실질경쟁률": _comp(c[4]), "충원합격순위": parse_int(c[6]),
                        "충원율(%)": parse_float(c[7].replace("%", "")),
                        "평균등급": avg_g, "최종등록자_70%컷(9등급)": c70_g,
                        "수능최저충족률(%)": parse_float(c[9].replace("%", "")),
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        "비고": f"논술평균:{c[8]}" + (f" | {std_note}" if std_note else ""),
                    }))
        for pi in [14, 15]:
            if pi < len(doc26) and len(doc26[pi].find_tables().tables) >= 2:
                t0 = doc26[pi].find_tables().tables[0].extract()
                t1 = doc26[pi].find_tables().tables[1].extract()
                by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
                for row in t0:
                    c = [clean_str(x) for x in row]
                    if len(c) < 10 or c[0] in {"모집단위", ""}:
                        continue
                    q = parse_int(c[2])
                    if q is None:
                        continue
                    d = c[0]
                    gun = c[1]
                    pcts = by_d.get(d, [])
                    p_avg = parse_float(pcts[1]) if len(pcts) > 1 else None
                    p_70 = parse_float(pcts[2]) if len(pcts) > 2 else None
                    std_d, std_note = normalize_dept("숭실대", d)
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": 2026, "대학명": "숭실대", "모집군": gun, "세부전형명": "수능(일반전형)",
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[3]), "경쟁률": _comp(c[4]),
                        "충원합격순위": parse_int(c[6]),
                        "대학환산점수_만점기준": 1000.0,
                        "대학환산점수_70%컷": parse_float(c[9]),
                        "국수탐_평균백분위_70%컷": p_70,
                        "입학처_백분위기준": "최종등록자 수능 백분위 평균 & 70%" if p_70 is not None else None,
                        "입학처_평균백분위": p_avg,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        "비고": (f"환산평균:{c[8]} | 충원율:{c[7]}" + (f" | {std_note}" if std_note else "")),
                    }))

    # 15-2. 2025 (2025_수시_입시결과.pdf covers 2025 수시 p.12..19 & 2025 정시 p.24..25)
    f25 = ss_dir / "2025_수시_입시결과.pdf"
    if f25.exists():
        src_rel25 = "raw_data/숭실대/2025_수시_입시결과.pdf (iphak.ssu.ac.kr)"
        doc25 = pymupdf.open(f25)
        for pi in [11, 12]:
            if pi < len(doc25):
                tabs = doc25[pi].find_tables().tables
                if len(tabs) >= 2:
                    t0, t1 = tabs[0].extract(), tabs[1].extract()
                    by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
                    for row in t0:
                        c = [clean_str(x) for x in row]
                        if len(c) < 7 or c[0] in {"모집단위", ""}:
                            continue
                        q = parse_int(c[1])
                        if q is None:
                            continue
                        d = c[0]
                        gr = by_d.get(d, [])
                        std_d, std_note = normalize_dept("숭실대", d)
                        susi_rows.append(make_susi_row(**{
                            "학년도": 2025, "대학명": "숭실대", "전형유형": "종합", "세부전형명": "학생부종합(SSU미래인재전형)",
                            "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[3]),
                            "충원합격순위": parse_int(c[5]), "충원율(%)": parse_float(c[6].replace("%", "")),
                            "평균등급": parse_float(gr[1]) if len(gr) > 1 else None,
                            "최종등록자_70%컷(9등급)": parse_float(gr[2]) if len(gr) > 2 else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel25, "비고": std_note or "",
                        }))
        for pi in [14, 15]:
            if pi < len(doc25):
                tabs = doc25[pi].find_tables().tables
                if len(tabs) >= 2:
                    t0, t1 = tabs[0].extract(), tabs[1].extract()
                    by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 4}
                    for row in t0:
                        c = [clean_str(x) for x in row]
                        if len(c) < 10 or c[0] in {"모집단위", ""}:
                            continue
                        q = parse_int(c[1])
                        if q is None:
                            continue
                        d = c[0]
                        gr = by_d.get(d, [])
                        std_d, std_note = normalize_dept("숭실대", d)
                        susi_rows.append(make_susi_row(**{
                            "학년도": 2025, "대학명": "숭실대", "전형유형": "교과", "세부전형명": "학생부교과(학생부우수자전형)",
                            "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[3]),
                            "충원합격순위": parse_int(c[5]), "충원율(%)": parse_float(c[6].replace("%", "")),
                            "최초합격컷": parse_float(gr[1]) if len(gr) > 1 else None,
                            "평균등급": parse_float(gr[2]) if len(gr) > 2 else None,
                            "최종등록자_70%컷(9등급)": parse_float(gr[3]) if len(gr) > 3 else None,
                            "수능최저충족률(%)": parse_float(c[9].replace("%", "")),
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel25, "비고": std_note or "",
                        }))
        for pi in [23, 24]:
            if pi < len(doc25):
                tabs = doc25[pi].find_tables().tables
                if len(tabs) >= 2:
                    t0, t1 = tabs[0].extract(), tabs[1].extract()
                    by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
                    for row in t0:
                        c = [clean_str(x) for x in row]
                        if len(c) < 10 or c[0] in {"모집단위", ""}:
                            continue
                        q = parse_int(c[2])
                        if q is None:
                            continue
                        d = c[0]
                        pcts = by_d.get(d, [])
                        std_d, std_note = normalize_dept("숭실대", d)
                        jeongsi_rows.append(make_jeongsi_row(**{
                            "학년도": 2025, "대학명": "숭실대", "모집군": c[1], "세부전형명": "수능(일반전형)",
                            "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": parse_int(c[3]), "경쟁률": _comp(c[4]),
                            "충원합격순위": parse_int(c[6]),
                            "대학환산점수_만점기준": 1000.0,
                            "대학환산점수_70%컷": parse_float(c[9]),
                            "국수탐_평균백분위_70%컷": parse_float(pcts[2]) if len(pcts) > 2 else None,
                            "입학처_백분위기준": "최종등록자 국수탐 백분위 평균 & 70%",
                            "입학처_평균백분위": parse_float(pcts[1]) if len(pcts) > 1 else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel25, "비고": std_note or "",
                        }))

    # 15-3. 2024 (2024_수시_입시결과.pdf p.20..49)
    f24 = ss_dir / "2024_수시_입시결과.pdf"
    if f24.exists():
        src_rel24 = "raw_data/숭실대/2024_수시_입시결과.pdf (iphak.ssu.ac.kr)"
        doc24 = pymupdf.open(f24)
        for pi in range(20, min(48, len(doc24))):
            ptxt = doc24[pi].get_text("text") or ""
            tabs = doc24[pi].find_tables().tables
            if len(tabs) < 2:
                continue
            if "학생부우수자" in ptxt or ("주요교과 성적" in ptxt and "수능최저학력기준 충족비율" in str(tabs[0].extract()[:2])):
                adm, kind = "학생부교과(학생부우수자전형)", "교과"
            elif "SSU미래인재" in ptxt and "충원인원" in str(tabs[0].extract()[:2]):
                adm, kind = "학생부종합(SSU미래인재전형)", "종합"
            elif "정시 일반전형" in ptxt and "수능(환산총점)" in str(tabs[0].extract()[:2]):
                t0, t1 = tabs[0].extract(), tabs[1].extract()
                by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
                for row in t0:
                    c = [clean_str(x) for x in row]
                    if len(c) < 10 or c[0] in {"모집단위", ""}:
                        continue
                    q = parse_int(c[2])
                    if q is None:
                        continue
                    d = c[0]
                    pcts = by_d.get(d, [])
                    std_d, std_note = normalize_dept("숭실대", d)
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": 2024, "대학명": "숭실대", "모집군": c[1], "세부전형명": "수능(일반전형)",
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[3]), "경쟁률": _comp(c[4]),
                        "충원합격순위": parse_int(c[6]), "대학환산점수_만점기준": 1000.0,
                        "대학환산점수_70%컷": parse_float(c[9]),
                        "국수탐_평균백분위_70%컷": parse_float(pcts[2]) if len(pcts) > 2 else None,
                        "입학처_백분위기준": "최종등록자 국수탐 백분위 평균 & 70%",
                        "입학처_평균백분위": parse_float(pcts[1]) if len(pcts) > 1 else None,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel24, "비고": std_note or "",
                    }))
                continue
            else:
                continue

            t0, t1 = tabs[0].extract(), tabs[1].extract()
            by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in t1 if len(r) >= 3}
            for row in t0:
                c = [clean_str(x) for x in row]
                if len(c) < 7 or c[0] in {"모집단위", ""}:
                    continue
                q = parse_int(c[1])
                if q is None:
                    continue
                d = c[0]
                gr = by_d.get(d, [])
                std_d, std_note = normalize_dept("숭실대", d)
                if kind == "교과" and len(c) >= 10:
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2024, "대학명": "숭실대", "전형유형": "교과", "세부전형명": adm,
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[4]),
                        "충원합격순위": parse_int(c[5]), "충원율(%)": parse_float(c[6].replace("%", "")),
                        "평균등급": parse_float(gr[1]) if len(gr) > 1 else None,
                        "최종등록자_70%컷(9등급)": parse_float(gr[2]) if len(gr) > 2 else None,
                        "수능최저충족률(%)": parse_float(c[9].replace("%", "")),
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel24, "비고": std_note or "",
                    }))
                elif kind == "종합":
                    susi_rows.append(make_susi_row(**{
                        "학년도": 2024, "대학명": "숭실대", "전형유형": "종합", "세부전형명": adm,
                        "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "지원인원": parse_int(c[2]), "경쟁률": _comp(c[4]),
                        "충원합격순위": parse_int(c[5]), "충원율(%)": parse_float(c[6].replace("%", "")),
                        "평균등급": parse_float(gr[1]) if len(gr) > 1 else None,
                        "최종등록자_70%컷(9등급)": parse_float(gr[2]) if len(gr) > 2 else None,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel24, "비고": std_note or "",
                    }))

        # 2024 정시 일반전형 (p.44+45 인문, p.46+47 자연)
        for p_left, p_right in [(43, 44), (45, 46)]:
            if p_right < len(doc24):
                tl = doc24[p_left].find_tables().tables
                tr = doc24[p_right].find_tables().tables
                if tl and tr:
                    by_d = {clean_str(r[0]): [clean_str(c) for c in r] for r in tr[0].extract() if len(r) >= 3}
                    for row in tl[0].extract():
                        c = [clean_str(x) for x in row]
                        if len(c) < 8 or c[0] in {"모집단위", ""}:
                            continue
                        q = parse_int(c[2])
                        if q is None:
                            continue
                        d = c[0]
                        pcts = by_d.get(d, [])
                        std_d, std_note = normalize_dept("숭실대", d)
                        jeongsi_rows.append(make_jeongsi_row(**{
                            "학년도": 2024, "대학명": "숭실대", "모집군": c[1], "세부전형명": "수능(일반전형)",
                            "계열": infer_track(d), "모집단위(학과)": d, "표준모집단위명(3개년추적용)": std_d,
                            "모집인원": q, "지원인원": parse_int(c[3]), "경쟁률": _comp(c[4]),
                            "충원합격순위": parse_int(c[6]), "대학환산점수_만점기준": 1000.0,
                            "국수탐_평균백분위_70%컷": parse_float(pcts[2]) if len(pcts) > 2 else None,
                            "입학처_백분위기준": "최종등록자 국수탐 백분위 평균 & 70%" if pcts else None,
                            "입학처_평균백분위": parse_float(pcts[1]) if len(pcts) > 1 else None,
                            "출처구분": "입학처", "원본URL_또는_파일명": src_rel24, "비고": std_note or "",
                        }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 16. 아주대 (2026 통합 PDF 3개년 + 2024 정시 군 보완)
# ---------------------------------------------------------------------------

def parse_ajou() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    f26 = RAW_DIR / "아주대" / "2026_입시결과.pdf"
    if not f26.exists():
        return susi_rows, jeongsi_rows, extra_rows
    src_rel = "raw_data/아주대/2026_입시결과.pdf (iajou.ac.kr)"
    doc = pymupdf.open(f26)

    # Check 2024 정시 모집군 map from 2024_정시_입시결과.pdf
    gun_map: Dict[str, str] = {}
    f24j = RAW_DIR / "아주대" / "2024_정시_입시결과.pdf"
    if f24j.exists():
        cur_g = ""
        for pg in pymupdf.open(f24j):
            for tb in pg.find_tables().tables:
                for r in tb.extract():
                    c = [clean_str(x) for x in r]
                    if len(c) >= 3:
                        if c[0] in {"가군", "나군", "다군", "가", "나", "다"}:
                            cur_g = c[0].replace("군", "")
                        if cur_g and c[2]:
                            sd, _ = normalize_dept("아주대", c[2])
                            gun_map[sd] = cur_g

    # p.7 (고교추천전형/교과), p.8 (ACE전형/종합), p.10 (첨단융합/종합), p.11 (논술), p.12 (정시 일반/국방)
    def _clean_aj_num(s: str) -> str:
        # Remove occasional stray watermark Korean chars like '있', '게', '으', '며'
        return re.sub(r"[가-힣,]+", "", clean_str(s)).strip()

    def _emit_3yr_susi(tb, adm: str, kind: str, mode: str):
        # mode='cut70' (고교추천/논술: 6 cols per yr [q, comp, wl, score_or_nonsul, grade70, min_rate]), mode='ace' (ACE/첨단: 6 cols per yr [q, comp, wl, high, avg, low])
        for row in tb.extract():
            c = [clean_str(x) for x in row]
            if len(c) < 19:
                continue
            dept = re.sub(r"^[.\s]+", "", c[0]).strip()
            if not dept or any(h in dept for h in ["모집단위", "전체", "합계", "계열"]):
                continue
            # Offset: p.7/p.8/p.11/p.12 have empty col 1 (len=20), p.10 has len=19
            off = 2 if len(c) >= 20 else 1
            std_d, std_note = normalize_dept("아주대", dept)
            for idx_y, yr in enumerate([2026, 2025, 2024]):
                base = off + idx_y * 6
                if base + 5 >= len(c):
                    continue
                q = parse_int(_clean_aj_num(c[base]))
                comp = parse_float(_clean_aj_num(c[base + 1]).replace(":1", ""))
                wl = parse_int(_clean_aj_num(c[base + 2]))
                v1 = parse_float(_clean_aj_num(c[base + 3]))
                v2 = parse_float(_clean_aj_num(c[base + 4]))
                v3_raw = c[base + 5]
                if q is None and comp is None and v2 is None:
                    continue
                if mode == "cut70":
                    min_r = parse_float(_clean_aj_num(v3_raw).replace("%", ""))
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr, "대학명": "아주대", "전형유형": kind, "세부전형명": adm,
                        "계열": infer_track(dept, adm), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                        "최종등록자_70%컷(9등급)": v2 if (v2 and v2 <= 9) else None,
                        "수능최저충족률(%)": min_r,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        "비고": (f"70%환산/논술:{v1}" if v1 else "") + (f" | {std_note}" if std_note else ""),
                    }))
                else:
                    v3 = parse_float(_clean_aj_num(v3_raw))
                    susi_rows.append(make_susi_row(**{
                        "학년도": yr, "대학명": "아주대", "전형유형": kind, "세부전형명": adm,
                        "계열": infer_track(dept, adm), "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                        "평균등급": v2 if (v2 and v2 <= 9) else None,
                        "최저등급(입학처)": v3 if (v3 and v3 <= 9) else None,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                        "비고": (f"최고:{v1}" if v1 else "") + (f" | {std_note}" if std_note else ""),
                    }))

    if len(doc) >= 12:
        for t in doc[6].find_tables().tables:
            _emit_3yr_susi(t, "학생부교과(고교추천전형)", "교과", "cut70")
        for t in doc[7].find_tables().tables:
            _emit_3yr_susi(t, "학생부종합(ACE전형)", "종합", "ace")
        if doc[9].find_tables().tables:
            _emit_3yr_susi(doc[9].find_tables().tables[0], "학생부종합(첨단융합인재전형)", "종합", "ace")
        if doc[10].find_tables().tables:
            _emit_3yr_susi(doc[10].find_tables().tables[0], "논술(논술우수자전형)", "논술", "cut70")

        # p.12 (idx 11): 정시 수능위주 (5 cols per yr [q, comp, wl, score70, pct70])
        for tb in doc[11].find_tables().tables:
            for row in tb.extract():
                c = [clean_str(x) for x in row]
                if len(c) < 17:
                    continue
                dept = c[0].strip()
                if not dept or any(h in dept for h in ["모집단위", "계열", "전체"]):
                    continue
                std_d, std_note = normalize_dept("아주대", dept)
                adm_lbl = "수능(국방IT우수인재2전형)" if "국방" in dept else ("수능(일반전형1)" if "의학과" in dept else ("수능(일반전형2)" if "약학" in dept else "수능(일반전형3)"))
                for idx_y, yr in enumerate([2026, 2025, 2024]):
                    base = 2 + idx_y * 5
                    q = parse_int(_clean_aj_num(c[base]))
                    comp = parse_float(_clean_aj_num(c[base + 1]).replace(":1", ""))
                    wl = parse_int(_clean_aj_num(c[base + 2]))
                    sc70 = parse_float(_clean_aj_num(c[base + 3]))
                    p70 = parse_float(_clean_aj_num(c[base + 4]))
                    if q is None and sc70 is None and p70 is None:
                        continue
                    jeongsi_rows.append(make_jeongsi_row(**{
                        "학년도": yr, "대학명": "아주대", "모집군": gun_map.get(std_d, ""),
                        "세부전형명": adm_lbl, "계열": infer_track(dept),
                        "모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_d,
                        "모집인원": q, "경쟁률": comp, "충원합격순위": wl,
                        "대학환산점수_만점기준": 1000.0,
                        "대학환산점수_70%컷": sc70,
                        "국수탐_평균백분위_70%컷": p70,
                        "입학처_백분위기준": "최종등록자 평균 백분위 70%컷" if p70 is not None else None,
                        "입학처_평균백분위": p70,
                        "출처구분": "입학처", "원본URL_또는_파일명": src_rel, "비고": std_note or "",
                    }))

    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 17. 인하대 (2026 입시결과 PDF — 수시 학종·교과·논술 & 정시 일반)
# ---------------------------------------------------------------------------

def parse_inha() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []

    f26 = RAW_DIR / "인하대" / "2026_입시결과.pdf"
    if not f26.exists():
        return susi_rows, jeongsi_rows, []
    src_rel = "raw_data/인하대/2026_입시결과.pdf (admission.inha.ac.kr)"
    doc = pymupdf.open(f26)

    # p.7-8 (인하미래인재 면접형), p.9 (서류형), p.11-12 (지역균형), p.14-15 (논술우수자), p.16-17 (정시 일반)
    for pi in [6, 7]:
        if pi >= len(doc):
            continue
        for tb in doc[pi].find_tables().tables:
            for r in tb.extract():
                c = [clean_str(x) for x in r]
                if len(c) < 9 or c[0] in {"모집단위", ""} or "합계" in c[0]:
                    continue
                q = parse_int(c[1])
                if q is None:
                    continue
                std_d, std_note = normalize_dept("인하대", c[0])
                susi_rows.append(make_susi_row(**{
                    "학년도": 2026, "대학명": "인하대", "전형유형": "종합", "세부전형명": "학생부종합(인하미래인재(면접형))",
                    "계열": infer_track(c[0]), "모집단위(학과)": c[0], "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": parse_float(c[2]), "충원합격순위": parse_int(c[4]),
                    "최종등록자_50%컷(9등급)": parse_float(c[7]), "최종등록자_70%컷(9등급)": parse_float(c[8]),
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": f"1단계 50%/70%:{c[5]}/{c[6]} | 최초등록:{c[3]}" + (f" | {std_note}" if std_note else ""),
                }))

    if len(doc) >= 9:
        for tb in doc[8].find_tables().tables:
            for r in tb.extract():
                c = [clean_str(x) for x in r]
                if len(c) < 7 or c[0] in {"모집단위", ""}:
                    continue
                q = parse_int(c[1])
                if q is None:
                    continue
                std_d, std_note = normalize_dept("인하대", c[0])
                susi_rows.append(make_susi_row(**{
                    "학년도": 2026, "대학명": "인하대", "전형유형": "종합", "세부전형명": "학생부종합(인하미래인재(서류형))",
                    "계열": infer_track(c[0]), "모집단위(학과)": c[0], "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": parse_float(c[2]), "충원합격순위": parse_int(c[4]),
                    "최종등록자_50%컷(9등급)": parse_float(c[5]), "최종등록자_70%컷(9등급)": parse_float(c[6]),
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": f"최초등록:{c[3]}" + (f" | {std_note}" if std_note else ""),
                }))

    for pi in [10, 11]:
        if pi >= len(doc):
            continue
        for tb in doc[pi].find_tables().tables:
            for r in tb.extract():
                c = [clean_str(x) for x in r]
                if len(c) < 8 or c[0] in {"모집단위", ""}:
                    continue
                q = parse_int(c[1])
                if q is None:
                    continue
                std_d, std_note = normalize_dept("인하대", c[0])
                susi_rows.append(make_susi_row(**{
                    "학년도": 2026, "대학명": "인하대", "전형유형": "교과", "세부전형명": "학생부교과(지역균형)",
                    "계열": infer_track(c[0]), "모집단위(학과)": c[0], "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": parse_float(c[2]), "실질경쟁률": parse_float(c[3]),
                    "충원합격순위": parse_int(c[5]),
                    "최종등록자_50%컷(9등급)": parse_float(c[6]), "최종등록자_70%컷(9등급)": parse_float(c[7]),
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": f"최초등록:{c[4]}" + (f" | {std_note}" if std_note else ""),
                }))

    for pi in [13, 14]:
        if pi >= len(doc):
            continue
        for tb in doc[pi].find_tables().tables:
            for r in tb.extract():
                c = [clean_str(x) for x in r]
                if len(c) < 9 or c[0] in {"모집단위", ""}:
                    continue
                q = parse_int(c[1])
                if q is None or not c[0]:
                    continue
                std_d, std_note = normalize_dept("인하대", c[0])
                susi_rows.append(make_susi_row(**{
                    "학년도": 2026, "대학명": "인하대", "전형유형": "논술", "세부전형명": "논술(논술우수자)",
                    "계열": infer_track(c[0]), "모집단위(학과)": c[0], "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": parse_float(c[2]), "실질경쟁률": parse_float(c[3]),
                    "충원합격순위": parse_int(c[5]),
                    "최종등록자_50%컷(9등급)": parse_float(c[6]), "최종등록자_70%컷(9등급)": parse_float(c[7]),
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": (f"논술평균:{c[8]}" if c[8] else "") + (f" | {std_note}" if std_note else ""),
                }))

    for pi in [15, 16]:
        if pi >= len(doc):
            continue
        for tb in doc[pi].find_tables().tables:
            for r in tb.extract():
                c = [clean_str(x) for x in r]
                if len(c) < 8 or c[0] in {"모집단위", ""} or "합계" in c[0]:
                    continue
                q = parse_int(c[1])
                if q is None:
                    continue
                std_d, std_note = normalize_dept("인하대", c[0])
                p50 = parse_float(c[5])
                p70 = parse_float(c[6])
                eng = parse_float(c[7])
                jeongsi_rows.append(make_jeongsi_row(**{
                    "학년도": 2026, "대학명": "인하대", "모집군": "", "세부전형명": "수능(일반)",
                    "계열": infer_track(c[0]), "모집단위(학과)": c[0], "표준모집단위명(3개년추적용)": std_d,
                    "모집인원": q, "경쟁률": parse_float(c[2]), "충원합격순위": parse_int(c[4]),
                    "국수탐_평균백분위_50%컷": p50, "국수탐_평균백분위_70%컷": p70,
                    "영어_평균등급": eng,
                    "입학처_백분위기준": "최종등록자 국수탐 백분위 50%/70%컷" if p70 is not None else None,
                    "입학처_평균백분위": p70, "입학처_영어등급": eng,
                    "출처구분": "입학처", "원본URL_또는_파일명": src_rel,
                    "비고": f"최초등록:{c[3]}" + (f" | {std_note}" if std_note else ""),
                }))

    return susi_rows, jeongsi_rows, []


def parse_all_official() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    all_susi: List[Dict[str, Any]] = []
    all_jeongsi: List[Dict[str, Any]] = []
    all_extra: List[Dict[str, Any]] = []

    for name, fn in [
        ("동국대", parse_dongguk),
        ("경희대", parse_kyunghee),
        ("서강대", parse_sogang),
        ("한양대", parse_hanyang),
        ("중앙대", parse_chungang),
        ("한국외대", parse_hufs),
        ("서울시립대", parse_uos),
        ("성균관대", parse_skku),
        ("연세대", parse_yonsei),
        ("서울대", parse_snu),
        ("단국대", parse_dankook),
        ("이화여대", parse_ewha),
        ("숙명여대", parse_sookmyung),
        ("서울과기대", parse_seoultech),
        ("숭실대", parse_soongsil),
        ("아주대", parse_ajou),
        ("인하대", parse_inha),
    ]:
        s, j, e = fn()
        print(f"  [OFFICIAL PARSER] {name:6s}: susi={len(s):4d}, jeongsi={len(j):4d}, extra={len(e):4d}")
        all_susi.extend(s)
        all_jeongsi.extend(j)
        all_extra.extend(e)

    # 신규 20개교 (거점국립대 9 + 교대 10 + 한국교원대 1) 공식 파서 통합
    try:
        from parse_official_national20 import parse_all_official_national20
        n20 = parse_all_official_national20()
        for name, (s, j, e) in n20.items():
            all_susi.extend(s)
            all_jeongsi.extend(j)
            all_extra.extend(e)
    except Exception as exc:
        print(f"  [WARN] parse_official_national20 failed: {exc}")

    return all_susi, all_jeongsi, all_extra


if __name__ == "__main__":
    s, j, e = parse_all_official()
    print(f"\nTOTAL OFFICIAL PARSED: susi={len(s)}, jeongsi={len(j)}, extra={len(e)}")
