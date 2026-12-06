# -*- coding: utf-8 -*-
"""
신규 20개교(거점국립대 9 + 교대 10 + 한국교원대 1) 입학처 공식 PDF / XLSX 전용 파서 모음 (원본 최우선 원칙)
각 대학 파서는 (susi_rows, jeongsi_rows, extra_rows) 3-tuple을 반환합니다.
"""
from __future__ import annotations
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import openpyxl
import pymupdf

from schema_utils import (
    RAW_DIR, clean_str, parse_int, parse_float, infer_track, infer_susi_type, normalize_dept
)
from parse_official_pdfs import make_susi_row, make_jeongsi_row, make_extra_row, is_valid_dept
from parse_adiga import is_excluded_admission, is_branch_dept


def _zero_none(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, (int, float)) and v == 0:
        return None
    return v


# ---------------------------------------------------------------------------
# 1. 경북대 (2025·2026 통합 공식 XLSX — 교과/학종/논술AAT/정시 전 시트)
# ---------------------------------------------------------------------------
def parse_knu_official() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    univ = "경북대"
    u_dir = RAW_DIR / univ
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    target_files = [
        (2025, u_dir / "official_2025_jeongsi.xlsx"),
        (2026, u_dir / "official_2026_jeongsi.xlsx"),
    ]
    susi_sheet_map = {
        "1.학생부교과(교과우수)": ("교과", "학생부교과(교과우수자전형)"),
        "2.학생부교과(교과지역)": ("교과", "학생부교과(지역인재전형)"),
        "4.논술(AAT)": ("논술", "논술(AAT)전형"),
        "5.학생부종합(일반학생)": ("종합", "학생부종합(일반학생전형)"),
        "6.학생부종합(지역인재)": ("종합", "학생부종합(지역인재전형)"),
        "9.학생부종합(SW특별)": ("종합", "학생부종합(SW특별전형)"),
    }

    for yr, fpath in target_files:
        if not fpath.exists():
            continue
        wb = openpyxl.load_workbook(fpath, read_only=True, data_only=True)
        for sn in wb.sheetnames:
            sn_clean = sn.strip()
            # 수시 시트
            matched_susi = None
            for k, val in susi_sheet_map.items():
                if sn_clean == k or sn_clean.startswith(k[:8]):
                    matched_susi = val
                    break
            if matched_susi:
                kind, adm_name = matched_susi
                ws = wb[sn]
                rows = list(ws.iter_rows(values_only=True))
                # Find header row containing '모집인원'
                hdr_idx = None
                for ri, r in enumerate(rows[:10]):
                    if any(clean_str(c) == "모집인원" for c in r):
                        hdr_idx = ri
                        break
                if hdr_idx is None:
                    continue
                hdr_top = [clean_str(c) for c in rows[hdr_idx - 1]] if hdr_idx > 0 else []
                hdr = [clean_str(c) for c in rows[hdr_idx]]
                # Identify column indices dynamically
                def find_col(toks, start=0):
                    for idx in range(start, len(hdr)):
                        if any(t in hdr[idx] for t in toks):
                            return idx
                    return None

                c_quota = find_col(["모집인원"])
                c_apply = find_col(["지원인원"])
                c_rate = find_col(["경쟁률"])
                c_wait = find_col(["추합최종번호", "충원"])
                c_min_pass = find_col(["인원수"])
                c_real_rate = find_col(["실질경쟁률"])
                # Grade section: find first '평균', '0.5', '0.7' after c_rate
                grade_start = (c_real_rate or c_rate or 4) + 1
                c_avg = find_col(["평균"], grade_start)
                c_std = find_col(["표준편차"], grade_start)
                c_cut50 = find_col(["0.5", "50%"], grade_start)
                c_cut70 = find_col(["0.7", "70%"], grade_start)

                cur_col = ""
                for r in rows[hdr_idx + 1:]:
                    if not r or len(r) < 6:
                        continue
                    col_txt = clean_str(r[0]) if r[0] is not None else ""
                    if col_txt:
                        cur_col = col_txt
                    dept = clean_str(r[1]) if r[1] is not None else ""
                    if not dept or not is_valid_dept(dept) or dept in {"합계", "총계", "계", "소계"}:
                        continue
                    if is_branch_dept(univ, f"{cur_col} {dept}"):
                        continue
                    quota = _zero_none(parse_int(r[c_quota])) if c_quota is not None and c_quota < len(r) else None
                    apply_n = _zero_none(parse_int(r[c_apply])) if c_apply is not None and c_apply < len(r) else None
                    rate = _zero_none(parse_float(r[c_rate])) if c_rate is not None and c_rate < len(r) else None
                    wait = parse_int(r[c_wait]) if c_wait is not None and c_wait < len(r) else None
                    real_rate = _zero_none(parse_float(r[c_real_rate])) if c_real_rate is not None and c_real_rate < len(r) else None
                    min_pass = parse_int(r[c_min_pass]) if c_min_pass is not None and c_min_pass < len(r) else None
                    min_pct = round(min_pass / apply_n * 100, 1) if (min_pass is not None and apply_n and apply_n > 0) else None
                    avg_g = _zero_none(parse_float(r[c_avg])) if c_avg is not None and c_avg < len(r) else None
                    cut50 = _zero_none(parse_float(r[c_cut50])) if c_cut50 is not None and c_cut50 < len(r) else None
                    cut70 = _zero_none(parse_float(r[c_cut70])) if c_cut70 is not None and c_cut70 < len(r) else None
                    # Guard against score values (>9.0) leaking into grade columns (e.g. 논술)
                    if avg_g is not None and avg_g > 9.0:
                        avg_g = None
                    if cut50 is not None and cut50 > 9.0:
                        cut50 = None
                    if cut70 is not None and cut70 > 9.0:
                        cut70 = None
                    std_g = _zero_none(parse_float(r[c_std])) if c_std is not None and c_std < len(r) else None

                    std_dept, d_note = normalize_dept(univ, dept)
                    track = infer_track(dept, cur_col)
                    susi_rows.append(make_susi_row(
                        학년도=yr, 대학명=univ, 전형유형=kind, 세부전형명=adm_name, 계열=track,
                        **{"모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_dept},
                        모집인원=quota, 지원인원=apply_n, 경쟁률=rate, 충원합격순위=wait,
                        **{
                            "최종등록자_50%컷(9등급)": cut50,
                            "최종등록자_70%컷(9등급)": cut70,
                            "평균등급": avg_g,
                            "실질경쟁률": real_rate,
                            "수능최저충족률(%)": min_pct,
                            "충원율(%)": round(wait / quota * 100, 1) if (wait is not None and quota and quota > 0) else None,
                            "출처구분": "입학처 공식",
                            "원본URL_또는_파일명": f"raw_data/{univ}/{fpath.name}#{sn_clean}",
                            "비고": d_note,
                        }
                    ))
                    if std_g is not None and std_g < 5.0:
                        extra_rows.append(make_extra_row(
                            univ, yr, "수시", adm_name, dept, "등급표준편차", "최종등록자 학생부등급 표준편차", std_g, "등급", fpath.name
                        ))
                continue

            # 정시 시트
            if "정시" in sn_clean:
                ws = wb[sn]
                rows = list(ws.iter_rows(values_only=True))
                hdr_idx = None
                for ri, r in enumerate(rows[:10]):
                    if any(clean_str(c) == "모집인원" for c in r):
                        hdr_idx = ri
                        break
                if hdr_idx is None:
                    continue
                hdr_top = [clean_str(c) for c in rows[hdr_idx - 1]] if hdr_idx > 0 else []
                hdr = [clean_str(c) for c in rows[hdr_idx]]
                # Detect column positions (2025 vs 2026 differ slightly in 군/모집단위 order)
                c_gun = 1 if (len(hdr_top) > 1 and "군" in hdr_top[1]) else 2
                c_dept = 2 if c_gun == 1 else 1
                c_quota = next((i for i, h in enumerate(hdr) if "모집인원" in h), 3)
                c_apply = next((i for i, h in enumerate(hdr) if "지원인원" in h), 4)
                c_rate = next((i for i, h in enumerate(hdr) if "경쟁률" in h), 5)
                c_wait = next((i for i, h in enumerate(hdr) if "추합최종" in h or "합격자 기준" in h), 7)
                # Find score 만점 and 백분위 평균 section
                manjeom_cols = [i for i, h in enumerate(hdr) if h == "만점"]
                c_sc_max = manjeom_cols[0] if manjeom_cols else None
                c_sc_50 = next((i for i in range((c_sc_max or 10), len(hdr)) if hdr[i] in ("0.5", "50%")), None)
                c_sc_70 = next((i for i in range((c_sc_max or 10), len(hdr)) if hdr[i] in ("0.7", "70%")), None)
                # Find 백분위 평균 section (look in hdr_top for '백분위 평균' or second '만점' -> 300)
                c_pct_start = next((i for i, h in enumerate(hdr_top) if "백분위" in h and "평균" in h), None)
                if c_pct_start is None and len(manjeom_cols) >= 2:
                    # 백분위 합 (만점 300) -> divide by 3
                    c_pct_sum_start = manjeom_cols[1]
                else:
                    c_pct_sum_start = None

                cur_col = ""
                for r in rows[hdr_idx + 1:]:
                    if not r or len(r) < 10:
                        continue
                    col_txt = clean_str(r[0]) if r[0] is not None else ""
                    if col_txt:
                        cur_col = col_txt
                    dept = clean_str(r[c_dept]) if c_dept < len(r) and r[c_dept] is not None else ""
                    gun = clean_str(r[c_gun]) if c_gun < len(r) and r[c_gun] is not None else "-"
                    if not dept or not is_valid_dept(dept) or dept in {"합계", "총계", "계"}:
                        continue
                    if is_branch_dept(univ, f"{cur_col} {dept}"):
                        continue
                    quota = _zero_none(parse_int(r[c_quota]))
                    apply_n = _zero_none(parse_int(r[c_apply]))
                    rate = _zero_none(parse_float(r[c_rate]))
                    wait = parse_int(r[c_wait]) if c_wait < len(r) else None
                    sc_max = _zero_none(parse_float(r[c_sc_max])) if c_sc_max is not None and c_sc_max < len(r) else None
                    sc50 = _zero_none(parse_float(r[c_sc_50])) if c_sc_50 is not None and c_sc_50 < len(r) else None
                    sc70 = _zero_none(parse_float(r[c_sc_70])) if c_sc_70 is not None and c_sc_70 < len(r) else None

                    pct50 = pct70 = pct_avg = None
                    if c_pct_start is not None:
                        p_avg_c = next((i for i in range(c_pct_start, min(c_pct_start + 8, len(hdr))) if hdr[i] == "평균"), None)
                        p50_c = next((i for i in range(c_pct_start, min(c_pct_start + 8, len(hdr))) if hdr[i] in ("0.5", "50%")), None)
                        p70_c = next((i for i in range(c_pct_start, min(c_pct_start + 8, len(hdr))) if hdr[i] in ("0.7", "70%")), None)
                        if p_avg_c is not None:
                            pct_avg = _zero_none(parse_float(r[p_avg_c]))
                        if p50_c is not None:
                            pct50 = _zero_none(parse_float(r[p50_c]))
                        if p70_c is not None:
                            pct70 = _zero_none(parse_float(r[p70_c]))
                    elif c_pct_sum_start is not None:
                        p_max_val = _zero_none(parse_float(r[c_pct_sum_start])) or 300.0
                        div = 3.0 if p_max_val >= 250 else (2.0 if p_max_val >= 150 else 1.0)
                        p_avg_c = next((i for i in range(c_pct_sum_start, min(c_pct_sum_start + 7, len(hdr))) if hdr[i] == "평균"), None)
                        p50_c = next((i for i in range(c_pct_sum_start, min(c_pct_sum_start + 7, len(hdr))) if hdr[i] in ("0.5", "50%")), None)
                        p70_c = next((i for i in range(c_pct_sum_start, min(c_pct_sum_start + 7, len(hdr))) if hdr[i] in ("0.7", "70%")), None)
                        if p_avg_c is not None and parse_float(r[p_avg_c]):
                            pct_avg = round(parse_float(r[p_avg_c]) / div, 2)
                        if p50_c is not None and parse_float(r[p50_c]):
                            pct50 = round(parse_float(r[p50_c]) / div, 2)
                        if p70_c is not None and parse_float(r[p70_c]):
                            pct70 = round(parse_float(r[p70_c]) / div, 2)
                    # Sanity check percentile range
                    for attr_val in (pct50, pct70, pct_avg):
                        pass
                    if pct50 is not None and not (10 <= pct50 <= 100):
                        pct50 = None
                    if pct70 is not None and not (10 <= pct70 <= 100):
                        pct70 = None
                    if pct_avg is not None and not (10 <= pct_avg <= 100):
                        pct_avg = None

                    adm_j = "수능(지역인재전형)" if "지역인재" in dept else "수능(일반학생전형)"
                    std_dept, d_note = normalize_dept(univ, dept)
                    track = infer_track(dept, cur_col)
                    jeongsi_rows.append(make_jeongsi_row(
                        학년도=yr, 대학명=univ, 모집군=gun if gun else "-", 세부전형명=adm_j, 계열=track,
                        **{"모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_dept},
                        모집인원=quota, 지원인원=apply_n, 경쟁률=rate, 충원합격순위=wait,
                        **{
                            "대학환산점수_만점기준": sc_max,
                            "대학환산점수_50%컷": sc50,
                            "대학환산점수_70%컷": sc70,
                            "국수탐_평균백분위_50%컷": pct50,
                            "국수탐_평균백분위_70%컷": pct70,
                            "입학처_백분위기준": "입학처 최종등록자 평균" if pct_avg is not None else None,
                            "입학처_평균백분위": pct_avg,
                            "출처구분": "입학처 공식",
                            "원본URL_또는_파일명": f"raw_data/{univ}/{fpath.name}#{sn_clean}",
                            "비고": d_note,
                        }
                    ))
        wb.close()
    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 2. 전북대 (2024~2026 수시 교과/학종 공식 XLSX)
# ---------------------------------------------------------------------------
def parse_jbnu_official() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    univ = "전북대"
    u_dir = RAW_DIR / univ
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    susi_files = [
        (2026, u_dir / "official_2026_susi_gyogwa.xlsx", "교과"),
        (2026, u_dir / "official_2026_susi_hakjong.xlsx", "종합"),
        (2025, u_dir / "official_2025_susi.xlsx", ""),
        (2024, u_dir / "official_2024_susi_gyogwa.xlsx", "교과"),
        (2024, u_dir / "official_2024_susi_hakjong.xlsx", "종합"),
    ]
    for yr, fpath, default_kind in susi_files:
        if not fpath.exists():
            continue
        wb = openpyxl.load_workbook(fpath, read_only=True, data_only=True)
        for sn in wb.sheetnames:
            if "실기" in sn or "정시" in sn:
                continue
            kind = "종합" if ("종합" in sn or default_kind == "종합") else "교과"
            ws = wb[sn]
            rows = list(ws.iter_rows(values_only=True))
            # Find subheader row with '50% cut' and '70% cut'
            hdr_idx = None
            for ri, r in enumerate(rows[:20]):
                if any("50%" in clean_str(c) for c in r) and any("70%" in clean_str(c) for c in r):
                    hdr_idx = ri
                    break
            if hdr_idx is None:
                continue
            hdr = [clean_str(c) for c in rows[hdr_idx]]
            # Find first '50% cut' and '70% cut' (최종등록자 진로선택 미포함/기본 기준)
            c50 = next((i for i, h in enumerate(hdr) if "50%" in h), None)
            c70 = next((i for i, h in enumerate(hdr) if "70%" in h), None)
            # Final registered avg is 2 cols before c50 (평균, 표준편차, 50% cut, 70% cut)
            c_avg = (c50 - 2) if (c50 is not None and c50 >= 2 and "평균" in hdr[c50 - 2]) else None
            c_std = (c50 - 1) if (c50 is not None and c50 >= 1 and "표준편차" in hdr[c50 - 1]) else None

            for r in rows[hdr_idx + 1:]:
                if not r or len(r) < 10:
                    continue
                adm_raw = clean_str(r[0])
                col_txt = clean_str(r[1])
                dept = clean_str(r[2])
                if not adm_raw or not dept or not is_valid_dept(dept) or dept in {"합계", "소계", "계"}:
                    continue
                if is_excluded_admission(univ, adm_raw):
                    continue
                quota = _zero_none(parse_int(r[3]))
                apply_n = _zero_none(parse_int(r[4]))
                rate = _zero_none(parse_float(r[6]))
                wait = parse_int(r[7])
                avg_g = _zero_none(parse_float(r[c_avg])) if c_avg is not None and c_avg < len(r) else None
                std_g = _zero_none(parse_float(r[c_std])) if c_std is not None and c_std < len(r) else None
                cut50 = _zero_none(parse_float(r[c50])) if c50 is not None and c50 < len(r) else None
                cut70 = _zero_none(parse_float(r[c70])) if c70 is not None and c70 < len(r) else None
                if cut50 is not None and cut50 > 9.0:
                    cut50 = None
                if cut70 is not None and cut70 > 9.0:
                    cut70 = None
                if avg_g is not None and avg_g > 9.0:
                    avg_g = None

                adm_full = f"학생부{kind}({adm_raw})" if not adm_raw.startswith("학생부") else adm_raw
                std_dept, d_note = normalize_dept(univ, dept)
                track = infer_track(dept, col_txt)
                susi_rows.append(make_susi_row(
                    학년도=yr, 대학명=univ, 전형유형=kind, 세부전형명=adm_full, 계열=track,
                    **{"모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_dept},
                    모집인원=quota, 지원인원=apply_n, 경쟁률=rate, 충원합격순위=wait,
                    **{
                        "최종등록자_50%컷(9등급)": cut50,
                        "최종등록자_70%컷(9등급)": cut70,
                        "평균등급": avg_g,
                        "충원율(%)": round(wait / quota * 100, 1) if (wait is not None and quota and quota > 0) else None,
                        "출처구분": "입학처 공식",
                        "원본URL_또는_파일명": f"raw_data/{univ}/{fpath.name}#{sn}",
                        "비고": d_note,
                    }
                ))
                if std_g is not None and std_g < 5.0:
                    extra_rows.append(make_extra_row(
                        univ, yr, "수시", adm_full, dept, "등급표준편차", "최종등록자 학생부등급 표준편차", std_g, "등급", fpath.name
                    ))
        wb.close()
    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 3. 춘천교대 (2024~2026 공식 PDF — 어디가 미제출, 1순위 입학처 공식 단독 구축!)
# ---------------------------------------------------------------------------
def parse_cnue_official() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    univ = "춘천교대"
    u_dir = RAW_DIR / univ
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    for yr in (2024, 2025, 2026):
        fpath = u_dir / f"official_{yr}_susi.pdf"
        if not fpath.exists():
            continue
        doc = pymupdf.open(fpath)
        full_text = "\n".join(pg.get_text("text") for pg in doc)
        lines = [clean_str(ln) for ln in full_text.splitlines() if clean_str(ln)]

        # Parse 수시: 교직적·인성인재, 강원교육인재
        for adm_key, adm_std in [
            ("교직적", "학생부종합(교직적·인성인재)"),
            ("강원교육인재", "학생부종합(강원교육인재)"),
        ]:
            # 1) 경쟁률 / 등록통계 블록에서 모집인원, 지원인원, 경쟁률, 예비번호, 충원율 추출
            quota = apply_n = wait = None
            rate = real_rate = min_pct = wait_pct = avg_g = first_avg = min_g = None

            # Find all occurrences of adm_key in lines
            idxs = [i for i, ln in enumerate(lines) if adm_key in ln]
            # First occurrence: 경쟁률 table
            for occ_idx, li in enumerate(idxs):
                window = lines[li + 1 : li + 12]
                nums = [parse_float(x) for x in window]
                # Check if inside 학생부 등급 section (look back 20 lines for '학생부' & '등급')
                prev_ctx = " ".join(lines[max(0, li - 20) : li])
                if "학생부" in prev_ctx and "등급" in prev_ctx and "서류평가" not in prev_ctx[-25:]:
                    # 최고, 평균, 최저 (최초합격 3개, 최종등록 3개)
                    g_vals = [parse_float(x) for x in window[:6] if parse_float(x) is not None and 1.0 <= parse_float(x) <= 9.0]
                    if len(g_vals) >= 6:
                        first_avg = g_vals[1]
                        avg_g = g_vals[4]
                        min_g = g_vals[5]
                    elif len(g_vals) >= 3:
                        avg_g = g_vals[1]
                        min_g = g_vals[2]
                elif "최저학력기준" in prev_ctx and "충족현황" in prev_ctx:
                    # 모집, 지원, 기준, 충족(%), 실질경쟁률
                    for w in window[:7]:
                        m_pct = re.search(r"\((\d+(?:\.\d+)?)%\)", w)
                        if m_pct and min_pct is None:
                            min_pct = float(m_pct.group(1))
                    # Last float in window before next admission
                    for w in window[:7]:
                        if re.fullmatch(r"\d+\.\d+", w):
                            real_rate = float(w)
                elif "등록" in prev_ctx and "예비번호" in prev_ctx:
                    # 모집, 지원, 경쟁률, 등록, 등록률, 예비번호(%), 정시이월
                    if quota is None and len(window) >= 3:
                        quota = parse_int(window[0])
                        apply_n = parse_int(window[1])
                        rate = parse_float(window[2])
                    for w in window[:8]:
                        m_w = re.match(r"(\d+)\((\d+(?:\.\d+)?)%\)", w)
                        if m_w:
                            wait = int(m_w.group(1))
                            wait_pct = float(m_w.group(2))
                elif occ_idx == 0 and quota is None:
                    # 경쟁률 표 (2026: 모집, 지원, 경쟁률 | 2025: 모집, 남, 여, 계, 2025경쟁률)
                    ints = [parse_int(x) for x in window[:5] if parse_int(x) is not None]
                    flts = [parse_float(x) for x in window[:6] if re.fullmatch(r"\d+\.\d+", x)]
                    if len(ints) >= 2:
                        quota = ints[0]
                        apply_n = ints[3] if len(ints) >= 4 and ints[1] + ints[2] == ints[3] else ints[1]
                    if flts:
                        rate = flts[0]

            if quota is not None or avg_g is not None:
                susi_rows.append(make_susi_row(
                    학년도=yr, 대학명=univ, 전형유형="종합", 세부전형명=adm_std, 계열="인문",
                    **{"모집단위(학과)": "초등교육과", "표준모집단위명(3개년추적용)": "초등교육과"},
                    모집인원=quota, 지원인원=apply_n, 경쟁률=rate, 충원합격순위=wait,
                    **{
                        "최종등록자_70%컷(9등급)": avg_g,  # 입학처 공식 최종등록자 평균등급 기준
                        "평균등급": avg_g,
                        "최초합격컷": first_avg,
                        "실질경쟁률": real_rate,
                        "수능최저충족률(%)": min_pct,
                        "충원율(%)": wait_pct,
                        "최저등급(입학처)": min_g,
                        "출처구분": "입학처 공식",
                        "원본URL_또는_파일명": f"raw_data/{univ}/{fpath.name}",
                        "비고": "입학처 공식 최종등록자 평균등급 기준(70%컷 미제공)" if avg_g is not None else "",
                    }
                ))

        # Parse 정시: 일반학생
        j_quota = j_apply = j_wait = None
        j_rate = j_sc_avg = j_sc_min = j_grade_avg = None
        j_idxs = [i for i, ln in enumerate(lines) if ln == "일반학생"]
        for li in j_idxs:
            prev_ctx = " ".join(lines[max(0, li - 18) : li])
            window = lines[li + 1 : li + 10]
            if "표준점수" in prev_ctx or "백분위" in prev_ctx:
                vals = [parse_float(x) for x in window[:6] if parse_float(x) is not None and parse_float(x) > 50]
                if len(vals) >= 6:
                    j_sc_avg = vals[4]
                    j_sc_min = vals[5]
            elif "등급" in prev_ctx and "정시" not in prev_ctx[-10:]:
                vals = [parse_float(x) for x in window[:6] if parse_float(x) is not None and 1.0 <= parse_float(x) <= 9.0]
                if len(vals) >= 5:
                    j_grade_avg = vals[4]
            elif "예비번호" in prev_ctx:
                if j_quota is None and len(window) >= 3:
                    j_quota = parse_int(window[0])
                    j_apply = parse_int(window[1])
                    j_rate = parse_float(window[2])
                for w in window[:7]:
                    m_w = re.match(r"(\d+)\(", w)
                    if m_w:
                        j_wait = int(m_w.group(1))
            elif "경쟁률" in prev_ctx and j_quota is None:
                ints = [parse_int(x) for x in window[:5] if parse_int(x) is not None]
                flts = [parse_float(x) for x in window[:6] if re.fullmatch(r"\d+\.\d+", x)]
                if len(ints) >= 2:
                    j_quota = ints[0]
                    j_apply = ints[3] if len(ints) >= 4 and ints[1] + ints[2] == ints[3] else ints[1]
                if flts:
                    j_rate = flts[0]

        if j_quota is not None or j_sc_avg is not None:
            # Convert average CSAT grade to approximate percentile for simulator fallback if percentile not directly listed
            # 1등급(98), 2등급(92.5), 3등급(83), 4등급(68.5)
            approx_pct = None
            if j_grade_avg is not None:
                g_pts = [(1.0, 98.0), (2.0, 92.5), (3.0, 83.0), (4.0, 68.5), (5.0, 50.0)]
                for k_i in range(len(g_pts) - 1):
                    g0, p0 = g_pts[k_i]
                    g1, p1 = g_pts[k_i + 1]
                    if g0 <= j_grade_avg <= g1:
                        approx_pct = round(p0 + (j_grade_avg - g0) * (p1 - p0), 2)
                        break
            jeongsi_rows.append(make_jeongsi_row(
                학년도=yr, 대학명=univ, 모집군="나군", 세부전형명="수능(일반학생)", 계열="인문",
                **{"모집단위(학과)": "초등교육과", "표준모집단위명(3개년추적용)": "초등교육과"},
                모집인원=j_quota, 지원인원=j_apply, 경쟁률=j_rate, 충원합격순위=j_wait,
                **{
                    "대학환산점수_50%컷": j_sc_avg,
                    "대학환산점수_70%컷": j_sc_min,
                    "입학처_백분위기준": "입학처 수능평균등급 환산참고" if approx_pct is not None else None,
                    "입학처_평균백분위": approx_pct,
                    "출처구분": "입학처 공식",
                    "원본URL_또는_파일명": f"raw_data/{univ}/{fpath.name}",
                    "비고": f"입학처 최종등록자 수능평균등급 {j_grade_avg}등급 (표준점수 평균 {j_sc_avg})" if j_grade_avg else "",
                }
            ))
    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 4. 진주교대 (2024~2026 수시·정시 공식 PDF — 어디가 미제출, 1순위 입학처 공식 단독 구축!)
# ---------------------------------------------------------------------------
def parse_cue_official() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    univ = "진주교대"
    u_dir = RAW_DIR / univ
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    for yr in (2024, 2025, 2026):
        # 수시 PDF
        sp = u_dir / f"official_{yr}_susi.pdf"
        if sp.exists():
            doc = pymupdf.open(sp)
            full_text = "\n".join(pg.get_text("text") for pg in doc)
            lines = [clean_str(ln) for ln in full_text.splitlines() if clean_str(ln)]
            for key_tok, adm_std in [
                ("21세기형", "학생부종합(21세기형 교직 적성자)"),
                ("지역인재", "학생부종합(지역인재)"),
            ]:
                quota = apply_n = wait = None
                rate = avg_g = min_g = sc_avg = None
                for li, ln in enumerate(lines):
                    if key_tok not in ln:
                        continue
                    prev_ctx = " ".join(lines[max(0, li - 15) : li])
                    win = lines[li + 1 : li + 15]
                    if "모집인원" in prev_ctx and "지원인원" in prev_ctx and quota is None:
                        nums = [parse_float(x) for x in win[:7]]
                        # 2026: 모집, 지원, 경쟁률, 1단계, 최초, 추가, 최종 | 2024/2025: 모집, 지원, 경쟁률, 최초, 추가, 최종
                        if len(nums) >= 6 and nums[0] and nums[1]:
                            quota = int(nums[0])
                            apply_n = int(nums[1])
                            rate = nums[2]
                            # 2026 has 1단계 column (nums[3] > nums[0])
                            wait = int(nums[5]) if (nums[3] is not None and nums[3] > nums[0] and nums[5] is not None) else (int(nums[4]) if nums[4] is not None else None)
                    elif "최종등록자" in prev_ctx or ("Ⅳ." in prev_ctx):
                        toks = []
                        for w in win[:10]:
                            if "학생부종합" in w or "※" in w or "✽" in w or "특별전형" in w or "정원 외" in w:
                                break
                            toks.extend(re.findall(r"\d+(?:\.\d+)?", w))
                        fvals = [float(t) for t in toks]
                        if len(fvals) >= 7:
                            # Last 3 numbers are 내신 최고, 평균, 최저
                            g_cand = fvals[-3:]
                            if all(1.0 <= g <= 8.5 for g in g_cand):
                                avg_g = g_cand[1]
                                min_g = g_cand[2]
                            if len(fvals) >= 6 and fvals[-5] > 100:
                                sc_avg = round(fvals[-5], 2)
                if quota is not None or avg_g is not None:
                    susi_rows.append(make_susi_row(
                        학년도=yr, 대학명=univ, 전형유형="종합", 세부전형명=adm_std, 계열="인문",
                        **{"모집단위(학과)": "초등교육과", "표준모집단위명(3개년추적용)": "초등교육과"},
                        모집인원=quota, 지원인원=apply_n, 경쟁률=rate, 충원합격순위=wait,
                        **{
                            "최종등록자_70%컷(9등급)": avg_g,
                            "평균등급": avg_g,
                            "최저등급(입학처)": min_g,
                            "학생부환산점수_50%컷": sc_avg,
                            "충원율(%)": round(wait / quota * 100, 1) if (wait is not None and quota and quota > 0) else None,
                            "출처구분": "입학처 공식",
                            "원본URL_또는_파일명": f"raw_data/{univ}/{sp.name}",
                            "비고": "입학처 공식 최종등록자 평균등급 기준(70%컷 미제공)" if avg_g is not None else "",
                        }
                    ))

        # 정시 PDF
        jp = u_dir / f"official_{yr}_jeongsi.pdf"
        if jp.exists():
            doc = pymupdf.open(jp)
            full_text = "\n".join(pg.get_text("text") for pg in doc)
            lines = [clean_str(ln) for ln in full_text.splitlines() if clean_str(ln)]
            j_quota = j_apply = j_wait = None
            j_rate = j_sc_avg = j_sc_min = j_grade_avg = None
            for li, ln in enumerate(lines):
                if "일반학생" not in ln:
                    continue
                prev_ctx = " ".join(lines[max(0, li - 15) : li])
                win = lines[li + 1 : li + 12]
                if "모집인원" in prev_ctx and j_quota is None:
                    # 2026: 당초, 변경, 지원, 경쟁률, 최초, 추가, 최종 | 2024/2025: 모집(최종), (당초), 지원, 경쟁률, 최초, 추가, 최종
                    clean_win = [w.strip("()") for w in win[:9]]
                    nums = [parse_float(x) for x in clean_win]
                    if len(nums) >= 6 and nums[0] and nums[2]:
                        # If win[1] had parentheses like '(140)', nums[0] is final quota; else nums[1] is final quota
                        j_quota = int(nums[0]) if win[1].startswith("(") else int(nums[1])
                        j_apply = int(nums[2])
                        j_rate = nums[3]
                        j_wait = int(nums[5]) if nums[5] is not None else None
                elif "최종등록자" in prev_ctx:
                    toks = []
                    for w in win[:14]:
                        if "※" in w or "✽" in w or "수능(" in w or "특별" in w:
                            break
                        toks.extend(re.findall(r"\d+(?:\.\d+)?", w))
                    fvals = [float(t) for t in toks]
                    if len(fvals) >= 7:
                        # Last 3 are 수능등급 최고, 평균, 최저; preceding 3 are 전형총점 최고, 평균, 최저
                        if all(1.0 <= g <= 9.0 for g in fvals[-3:]):
                            j_grade_avg = fvals[-2]
                        if len(fvals) >= 6 and fvals[-5] > 100:
                            j_sc_avg = fvals[-5]
                            j_sc_min = fvals[-4]
            if j_quota is not None or j_sc_avg is not None:
                approx_pct = None
                if j_grade_avg is not None:
                    g_pts = [(1.0, 98.0), (2.0, 92.5), (3.0, 83.0), (4.0, 68.5), (5.0, 50.0)]
                    for k_i in range(len(g_pts) - 1):
                        g0, p0 = g_pts[k_i]
                        g1, p1 = g_pts[k_i + 1]
                        if g0 <= j_grade_avg <= g1:
                            approx_pct = round(p0 + (j_grade_avg - g0) * (p1 - p0), 2)
                            break
                jeongsi_rows.append(make_jeongsi_row(
                    학년도=yr, 대학명=univ, 모집군="나군", 세부전형명="수능(일반학생)", 계열="인문",
                    **{"모집단위(학과)": "초등교육과", "표준모집단위명(3개년추적용)": "초등교육과"},
                    모집인원=j_quota, 지원인원=j_apply, 경쟁률=j_rate, 충원합격순위=j_wait,
                    **{
                        "대학환산점수_만점기준": 800.0,
                        "대학환산점수_50%컷": j_sc_avg,
                        "대학환산점수_70%컷": j_sc_min,
                        "입학처_백분위기준": "입학처 수능평균등급 환산참고" if approx_pct is not None else None,
                        "입학처_평균백분위": approx_pct,
                        "출처구분": "입학처 공식",
                        "원본URL_또는_파일명": f"raw_data/{univ}/{jp.name}",
                        "비고": f"입학처 최종등록자 수능평균등급 {j_grade_avg}등급 (환산점수 평균 {j_sc_avg}/800)" if j_grade_avg else "",
                    }
                ))
    return susi_rows, jeongsi_rows, extra_rows


# ---------------------------------------------------------------------------
# 5. 경상국립대 (2024~2026 수시 공식 PDF — 80%컷·평균등급·환산점수)
# ---------------------------------------------------------------------------
def parse_gnu_official() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    univ = "경상국립대"
    u_dir = RAW_DIR / univ
    susi_rows: List[Dict[str, Any]] = []
    jeongsi_rows: List[Dict[str, Any]] = []
    extra_rows: List[Dict[str, Any]] = []

    for yr in (2024, 2025, 2026):
        sp = u_dir / f"official_{yr}_susi.pdf"
        if not sp.exists():
            continue
        doc = pymupdf.open(sp)
        lines = []
        for pg in doc:
            lines.extend([clean_str(ln) for ln in pg.get_text("text").splitlines() if clean_str(ln)])
        i = 0
        while i < len(lines) - 10:
            if lines[i] in ("학생부교과", "학생부종합") and lines[i + 1] == "정원내":
                kind_raw = lines[i]
                kind = "교과" if kind_raw == "학생부교과" else "종합"
                adm_sub = lines[i + 2]
                col_txt = lines[i + 3]
                dept = lines[i + 4]
                quota = _zero_none(parse_int(lines[i + 5]))
                apply_n = _zero_none(parse_int(lines[i + 6]))
                rate = _zero_none(parse_float(lines[i + 7]))
                # lines[i+8]=등록, lines[i+9]=충원, lines[i+10]=평균등급, lines[i+11]=80컷
                wait = parse_int(lines[i + 9]) if i + 9 < len(lines) else None
                avg_g = _zero_none(parse_float(lines[i + 10])) if i + 10 < len(lines) else None
                cut80 = _zero_none(parse_float(lines[i + 11])) if i + 11 < len(lines) else None
                if avg_g is not None and avg_g > 9.0:
                    avg_g = None
                if cut80 is not None and cut80 > 9.0:
                    cut80 = None
                if not is_excluded_admission(univ, adm_sub) and is_valid_dept(dept) and not is_branch_dept(univ, f"{col_txt} {dept}"):
                    adm_full = f"{kind_raw}({adm_sub})"
                    std_dept, d_note = normalize_dept(univ, dept)
                    susi_rows.append(make_susi_row(
                        학년도=yr, 대학명=univ, 전형유형=kind, 세부전형명=adm_full, 계열=infer_track(dept, col_txt),
                        **{"모집단위(학과)": dept, "표준모집단위명(3개년추적용)": std_dept},
                        모집인원=quota, 지원인원=apply_n, 경쟁률=rate, 충원합격순위=wait,
                        **{
                            "평균등급": avg_g,
                            "최저등급(입학처)": cut80,
                            "충원율(%)": round(wait / quota * 100, 1) if (wait is not None and quota and quota > 0) else None,
                            "출처구분": "입학처 공식",
                            "원본URL_또는_파일명": f"raw_data/{univ}/{sp.name}",
                            "비고": d_note,
                        }
                    ))
                i += 12
            else:
                i += 1
    return susi_rows, jeongsi_rows, extra_rows


def parse_all_official_national20() -> Dict[str, Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]]:
    parsers = {
        "경북대": parse_knu_official,
        "전북대": parse_jbnu_official,
        "경상국립대": parse_gnu_official,
        "춘천교대": parse_cnue_official,
        "진주교대": parse_cue_official,
    }
    out: Dict[str, Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]] = {}
    for u, fn in parsers.items():
        try:
            s, j, e = fn()
            out[u] = (s, j, e)
            print(f"[OFFICIAL-N20 {u}] susi={len(s)}, jeongsi={len(j)}, extra={len(e)}")
        except Exception as exc:
            print(f"[OFFICIAL-N20 ERR {u}] {exc}")
            out[u] = ([], [], [])
    return out


if __name__ == "__main__":
    parse_all_official_national20()
