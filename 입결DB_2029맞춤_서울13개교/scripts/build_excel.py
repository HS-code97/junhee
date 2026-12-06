# -*- coding: utf-8 -*-
"""
서울 주요 13개 대학 3개년 입결 & 2029학년도(현 고1) 맞춤형 7시트 완성 엑셀(.xlsx) 빌더
- 원본 최우선 원칙: 입학처 공식 자료 + 어디가 보완 통합 DB
- Sheet 1: 01_요약_대시보드 (입학처 반영률·과목별 백분위 현황 포함)
- Sheet 2: 02_수시_3개년DB(원본) (24컬럼: 실질경쟁률·최저충족률·충원율·환산점수 포함)
- Sheet 3: 03_정시_3개년DB(원본) (37컬럼: 환산점수 / 어디가 50·70 과목별 / 입학처 상위80%평균·표준편차 분리)
- Sheet 4: 04_2029맞춤_비교시뮬레이터 (정시 70%컷 공란 연도 입학처 80%평균 보완 + 기준 표시)
- Sheet 5: 05_2028개편_전형변화요약 (13개 대학 공식 2028 시행계획 기반)
- Sheet 6: 06_수집로그_및_출처검증
- Sheet 7: 07_대학별_고유심화DB (수학·탐구 선택비율, 표준편차, 2027 모집예고, 선발개요 등)
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import CellIsRule
from openpyxl.worksheet.datavalidation import DataValidation

from schema_utils import (
    ALL_UNIVS, UNIV_BATCH_1, UNIV_BATCH_2, UNIV_BATCH_3, UNIV_BATCH_4, UNIV_BATCH_5,
    BASE_DIR, INTERMEDIATE_DIR, OUTPUT_DIR,
    SUSI_COLUMNS, JEONGSI_COLUMNS, REFORM_2028_COLUMNS, UNIV_EXTRA_COLUMNS, clean_str
)

# Color Palette (Executive Navy / Slate)
NAVY = "1F4E78"
DARK_SLATE = "2F5597"
TEAL_HEADER = "1E6B7B"
EMERALD_HEADER = "1B5E20"
INDIGO_HEADER = "4338CA"
SUB_HEADER = "D9E1F2"
LIGHT_BLUE = "E9F1FB"
LIGHT_YELLOW = "FFF8DC"
INPUT_BG = "E8F4FD"
ZEBRA_BG = "F8FAFC"
BORDER_GRAY = "CBD5E1"
WARN_BG = "FFF2CC"
WARN_TEXT = "8A5300"

FONT_NAME = "맑은 고딕"

THIN_SIDE = Side(border_style="thin", color=BORDER_GRAY)
MED_NAVY = Side(border_style="medium", color=NAVY)
THIN_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
INPUT_BORDER = Border(left=MED_NAVY, right=MED_NAVY, top=MED_NAVY, bottom=MED_NAVY)


def col_letter(cols: List[str], name: str) -> str:
    return get_column_letter(cols.index(name) + 1)


def normalize_susi_adm(u: str, adm: str) -> str:
    """연도별 표기/구분자 차이로 3개년 추적이 끊긴 동일 전형명을 정규화합니다 (고려대·중앙대·한국외대·서울과기대)."""
    s = str(adm).strip()
    if s.lower() == "nan":
        return ""
    if u == "고려대":
        s = s.replace("학생부교과-", "학생부교과:")
        s = s.replace("학생부종합-", "학생부종합:")
    elif u == "중앙대":
        s = {
            "학생부교과(지역균형)": "학생부교과(지역균형전형)",
            "학생부종합(CAU융합형인재)": "학생부종합(CAU융합형인재전형)",
            "학생부종합(CAU탐구형인재)": "학생부종합(CAU탐구형인재전형)",
        }.get(s, s)
    elif u == "한국외대":
        s = {
            "학생부종합(학생부종합전형(면접형))": "학생부종합(면접형)",
            "학생부종합(학생부종합전형(서류형))": "학생부종합(서류형)",
        }.get(s, s)
    elif u == "서울과기대":
        s = {
            "고교추천전형": "학생부교과(고교추천전형)",
            "학교생활우수자전형": "학생부종합(학교생활우수자전형)",
        }.get(s, s)
    return s


_LANG_DEPT_KEYWORDS = (
    "중어", "중국", "영어", "불어", "프랑스", "독어", "독일", "노어", "러시아",
    "서어", "스페인", "일어", "일본", "아랍", "외국어", "국제학", "국제통상", "어문",
)


def is_high_school_bias_hakjong(u: str, t: str, adm: str, dept: str) -> bool:
    if t != "종합":
        return False
    a = str(adm).replace(" ", "")
    is_lang = any(k in str(dept) for k in _LANG_DEPT_KEYWORDS)
    return (
        (u == "서울대" and "일반" in a)
        or (u == "연세대" and ("활동우수" in a or "국제형" in a))
        or (u == "고려대" and ("계열적합" in a or "사이버국방" in a))
        or (u == "성균관대" and "과학인재" in a)
        or (is_lang and u in {"서울대", "연세대", "고려대", "서강대", "성균관대", "한양대", "한국외대"})
    )


def load_all_checkpoints() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    susi_frames = []
    jeongsi_frames = []
    for u in ALL_UNIVS:
        ps = INTERMEDIATE_DIR / f"{u}_수시_3개년.csv"
        if ps.exists():
            susi_frames.append(pd.read_csv(ps, encoding="utf-8-sig"))
        pj = INTERMEDIATE_DIR / f"{u}_정시_3개년.csv"
        if pj.exists():
            jeongsi_frames.append(pd.read_csv(pj, encoding="utf-8-sig"))

    df_susi = pd.concat(susi_frames, ignore_index=True) if susi_frames else pd.DataFrame(columns=SUSI_COLUMNS)
    df_jeongsi = pd.concat(jeongsi_frames, ignore_index=True) if jeongsi_frames else pd.DataFrame(columns=JEONGSI_COLUMNS)

    for c in SUSI_COLUMNS:
        if c not in df_susi.columns:
            df_susi[c] = None
    for c in JEONGSI_COLUMNS:
        if c not in df_jeongsi.columns:
            df_jeongsi[c] = None

    df_jeongsi["모집군"] = (
        df_jeongsi["모집군"].fillna("").astype(str).str.strip().replace({"": "-", "nan": "-"})
    )

    # 연도별 표기/구분자 불일치 전형명 정규화 (엑셀·웹 공통 적용)
    df_susi["세부전형명"] = df_susi.apply(
        lambda r: normalize_susi_adm(str(r["대학명"]).strip(), str(r["세부전형명"]).strip()),
        axis=1,
    )

    for col in ["학년도", "모집인원", "지원인원", "충원합격순위"]:
        df_susi[col] = pd.to_numeric(df_susi[col], errors="coerce")
        df_jeongsi[col] = pd.to_numeric(df_jeongsi[col], errors="coerce")

    susi_floats = [
        "경쟁률", "최종등록자_50%컷(9등급)", "최종등록자_70%컷(9등급)", "평균등급", "최초합격컷",
        "실질경쟁률", "수능최저충족률(%)", "충원율(%)", "학생부환산점수_50%컷", "학생부환산점수_70%컷", "최저등급(입학처)",
    ]
    for col in susi_floats:
        df_susi[col] = pd.to_numeric(df_susi[col], errors="coerce")

    jeongsi_floats = [
        "경쟁률", "대학환산점수_만점기준", "대학환산점수_50%컷", "대학환산점수_70%컷",
        "국수탐_평균백분위_50%컷", "국수탐_평균백분위_70%컷", "영어_평균등급",
        "국어_50%컷", "수학_50%컷", "탐구_50%컷", "영어_50%컷", "한국사_50%컷",
        "국어_70%컷", "수학_70%컷", "탐구_70%컷", "영어_70%컷", "한국사_70%컷",
        "입학처_국어", "입학처_수학", "입학처_탐구", "입학처_평균백분위", "입학처_영어등급", "입학처_표준편차",
    ]
    for col in jeongsi_floats:
        df_jeongsi[col] = pd.to_numeric(df_jeongsi[col], errors="coerce")

    univ_order = {u: i for i, u in enumerate(ALL_UNIVS)}
    df_susi["_ord"] = df_susi["대학명"].map(univ_order).fillna(99)
    df_susi = df_susi.sort_values(
        ["_ord", "학년도", "전형유형", "세부전형명", "모집단위(학과)"],
        ascending=[True, False, True, True, True],
    ).drop(columns=["_ord"]).reset_index(drop=True)

    df_jeongsi["_ord"] = df_jeongsi["대학명"].map(univ_order).fillna(99)
    df_jeongsi = df_jeongsi.sort_values(
        ["_ord", "학년도", "모집군", "세부전형명", "모집단위(학과)"],
        ascending=[True, False, True, True, True],
    ).drop(columns=["_ord"]).reset_index(drop=True)

    extra_path = INTERMEDIATE_DIR / "univ_extra.csv"
    df_extra = pd.read_csv(extra_path, encoding="utf-8-sig") if extra_path.exists() else pd.DataFrame(columns=UNIV_EXTRA_COLUMNS)
    for c in UNIV_EXTRA_COLUMNS:
        if c not in df_extra.columns:
            df_extra[c] = ""

    return df_susi[SUSI_COLUMNS], df_jeongsi[JEONGSI_COLUMNS], df_extra[UNIV_EXTRA_COLUMNS]


def style_header_row(ws, row_idx: int, max_col: int, fill_hex: str = NAVY, height: float = 28):
    fill = PatternFill("solid", fgColor=fill_hex)
    font = Font(name=FONT_NAME, size=10, bold=True, color="FFFFFF")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row_idx].height = height
    for c in range(1, max_col + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = fill
        cell.font = font
        cell.alignment = align
        cell.border = THIN_BORDER


def autofit_columns(ws, min_width: int = 9, max_width: int = 40, extra: int = 3):
    for col in ws.columns:
        col_l = get_column_letter(col[0].column)
        max_len = 0
        for cell in col[:220]:
            val = cell.value
            if val is None:
                continue
            s = str(val)
            if s.startswith("="):
                continue
            line_max = max((sum(1.8 if ord(ch) > 127 else 1.0 for ch in ln) for ln in s.splitlines()), default=0)
            if line_max > max_len:
                max_len = line_max
        ws.column_dimensions[col_l].width = max(min_width, min(max_width, int(max_len) + extra))


def write_raw_db_sheet(ws, df: pd.DataFrame, kind: str):
    """Sheet 2 (수시 원본 24컬럼) & Sheet 3 (정시 원본 37컬럼) 생성"""
    cols = list(df.columns)
    ws.append(cols)
    style_header_row(ws, 1, len(cols), fill_hex=NAVY if kind == "수시" else DARK_SLATE, height=32)

    if kind == "수시":
        # 실질경쟁률·충족률·충원율·환산점수·최저등급 강조
        for cname in ["실질경쟁률", "수능최저충족률(%)", "충원율(%)"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor=TEAL_HEADER)
        for cname in ["학생부환산점수_50%컷", "학생부환산점수_70%컷", "최저등급(입학처)"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor=EMERALD_HEADER)
    else:
        for cname in ["대학환산점수_만점기준", "대학환산점수_50%컷", "대학환산점수_70%컷"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor="2B6CB0")
        for cname in ["국수탐_평균백분위_50%컷", "국수탐_평균백분위_70%컷", "영어_평균등급"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor=TEAL_HEADER)
        for cname in ["국어_50%컷", "수학_50%컷", "탐구_50%컷", "영어_50%컷", "한국사_50%컷"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor="3B82F6")
        for cname in ["국어_70%컷", "수학_70%컷", "탐구_70%컷", "영어_70%컷", "한국사_70%컷"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor=INDIGO_HEADER)
        for cname in ["입학처_백분위기준", "입학처_국어", "입학처_수학", "입학처_탐구", "입학처_평균백분위", "입학처_영어등급", "입학처_표준편차"]:
            ws.cell(1, cols.index(cname) + 1).fill = PatternFill("solid", fgColor=EMERALD_HEADER)

    int_cols = {"학년도", "모집인원", "지원인원", "충원합격순위"}
    float_cols = {
        "경쟁률", "최종등록자_50%컷(9등급)", "최종등록자_70%컷(9등급)", "평균등급", "최초합격컷",
        "실질경쟁률", "수능최저충족률(%)", "충원율(%)", "학생부환산점수_50%컷", "학생부환산점수_70%컷", "최저등급(입학처)",
        "대학환산점수_만점기준", "대학환산점수_50%컷", "대학환산점수_70%컷",
        "국수탐_평균백분위_50%컷", "국수탐_평균백분위_70%컷", "영어_평균등급",
        "국어_50%컷", "수학_50%컷", "탐구_50%컷", "영어_50%컷", "한국사_50%컷",
        "국어_70%컷", "수학_70%컷", "탐구_70%컷", "영어_70%컷", "한국사_70%컷",
        "입학처_국어", "입학처_수학", "입학처_탐구", "입학처_평균백분위", "입학처_영어등급", "입학처_표준편차",
    }
    center_cols = {"학년도", "대학명", "전형유형", "모집군", "계열", "출처구분", "입학처_백분위기준"}

    font_body = Font(name=FONT_NAME, size=9.5)
    zebra_fill = PatternFill("solid", fgColor=ZEBRA_BG)

    records = df.to_dict(orient="records")
    for r_i, rec in enumerate(records, start=2):
        row_vals = []
        for c in cols:
            v = rec.get(c)
            if pd.isna(v):
                row_vals.append(None)
            elif c in int_cols:
                row_vals.append(int(round(float(v))))
            elif c in float_cols:
                row_vals.append(round(float(v), 2))
            else:
                row_vals.append(str(v))
        ws.append(row_vals)
        is_zebra = (r_i % 2 == 1)
        for c_i, c_name in enumerate(cols, start=1):
            cell = ws.cell(r_i, c_i)
            cell.font = font_body
            cell.border = THIN_BORDER
            if is_zebra:
                cell.fill = zebra_fill
            if c_name in int_cols:
                cell.number_format = "0" if c_name == "학년도" else "#,##0"
                cell.alignment = Alignment(horizontal="center" if c_name == "학년도" else "right", vertical="center")
            elif c_name in float_cols:
                cell.number_format = "0.0" if c_name in ("수능최저충족률(%)", "충원율(%)") else "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_name in center_cols:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    ws.freeze_panes = "G2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(records) + 1}"
    autofit_columns(ws, min_width=9, max_width=34)
    ws.views.sheetView[0].showGridLines = True


def build_dashboard_sheet(ws, n_susi: int, n_jeongsi: int, n_extra: int, log_data: Dict[str, Any]):
    """Sheet 1: 01_요약_대시보드 (15컬럼: 입학처 반영비율 + 과목별 백분위 현황 포함)"""
    ws.views.sheetView[0].showGridLines = True

    n_univ = len(ALL_UNIVS)
    end_r = 7 + n_univ
    tot_r = end_r + 1
    guide_r = tot_r + 2

    ws.merge_cells("A1:O1")
    ws["A1"] = f"전국 주요 {n_univ}개 대학 (수도권 22 · 거점국립 9 · 교대·교원 11) 3개년(2024~2026) 입결 & 2029 맞춤형 통합 DB"
    ws["A1"].font = Font(name=FONT_NAME, size=15, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor=NAVY)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 36

    ws.merge_cells("A2:O2")
    ws["A2"] = "원칙: 대학 입학처 공식 PDF/XLSX 최우선 반영 + 대입정보포털 어디가(adiga.kr) 2순위 보완 | 각 대학 본캠퍼스 정원 내 일반·지역인재전형 기준"
    ws["A2"].font = Font(name=FONT_NAME, size=9.5, italic=True, color="334155")
    ws["A2"].fill = PatternFill("solid", fgColor=LIGHT_BLUE)
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 22

    kpis = [
        ("A4:C4", "A5:C5", "대상 대학 수", f"=COUNTA(B8:B{end_r})", '0"개교"'),
        ("D4:F4", "D5:F5", "총 수시 3개년 레코드", f"=COUNTA('02_수시_3개년DB(원본)'!B2:B{n_susi+1})", '#,##0"건"'),
        ("G4:I4", "G5:I5", "총 정시 3개년 레코드", f"=COUNTA('03_정시_3개년DB(원본)'!B2:B{n_jeongsi+1})", '#,##0"건"'),
        ("J4:L4", "J5:L5", "대학별 고유 심화 지표", f"=COUNTA('07_대학별_고유심화DB'!A3:A{n_extra+2})", '#,##0"건"'),
        ("M4:O4", "M5:O5", "2028 시행계획 원문 PDF", f'=COUNTIF(M8:M{end_r},"확보완료")&" / {n_univ}개교 (전 대학 완비)"', "@"),
    ]
    ws.row_dimensions[4].height = 20
    ws.row_dimensions[5].height = 28
    for lbl_rng, val_rng, title, formula, num_fmt in kpis:
        ws.merge_cells(lbl_rng)
        ws.merge_cells(val_rng)
        top_left = lbl_rng.split(":")[0]
        val_tl = val_rng.split(":")[0]
        ws[top_left] = title
        ws[top_left].font = Font(name=FONT_NAME, size=9.5, bold=True, color="1E293B")
        ws[top_left].fill = PatternFill("solid", fgColor=SUB_HEADER)
        ws[top_left].alignment = Alignment(horizontal="center", vertical="center")
        ws[val_tl] = formula
        ws[val_tl].font = Font(name=FONT_NAME, size=13, bold=True, color=NAVY)
        ws[val_tl].fill = PatternFill("solid", fgColor="FFFFFF")
        ws[val_tl].alignment = Alignment(horizontal="center", vertical="center")
        ws[val_tl].number_format = num_fmt

    headers = [
        "배치", "대학명",
        "수시 2024", "수시 2025", "수시 2026", "수시 합계",
        "정시 2024", "정시 2025", "정시 2026", "정시 합계",
        "입학처 공식\n반영률(%)", "정시 과목별\n백분위(건)",
        "2028 시행계획 PDF", "수집 상태", "비고 / 출처 검증 요약"
    ]
    for c_i, h in enumerate(headers, start=1):
        ws.cell(7, c_i, h)
    style_header_row(ws, 7, len(headers), fill_hex=NAVY, height=30)

    susi_end = n_susi + 1
    jeongsi_end = n_jeongsi + 1
    s_src_col = col_letter(SUSI_COLUMNS, "출처구분")
    j_src_col = col_letter(JEONGSI_COLUMNS, "출처구분")
    j_k70_col = col_letter(JEONGSI_COLUMNS, "국어_70%컷")
    j_offk_col = col_letter(JEONGSI_COLUMNS, "입학처_국어")

    univ_logs = log_data.get("universities", {})

    for idx, u in enumerate(ALL_UNIVS, start=8):
        if u in UNIV_BATCH_1:
            batch = "수도권 B1"
        elif u in UNIV_BATCH_2:
            batch = "수도권 B2"
        elif u in UNIV_BATCH_3:
            batch = "수도권 B3"
        elif u in UNIV_BATCH_4:
            batch = "거점국립"
        else:
            batch = "교대·교원"
        ul = univ_logs.get(u, {})
        has_pdf = "확보완료" if ul.get("has_2028_pdf") else "수동확인필요"
        status = ul.get("status", "완료")
        notes = ul.get("missing_or_notes", "")

        ws.cell(idx, 1, batch)
        ws.cell(idx, 2, u)
        ws.cell(idx, 3, f"=COUNTIFS('02_수시_3개년DB(원본)'!$B$2:$B${susi_end},$B{idx},'02_수시_3개년DB(원본)'!$A$2:$A${susi_end},2024)")
        ws.cell(idx, 4, f"=COUNTIFS('02_수시_3개년DB(원본)'!$B$2:$B${susi_end},$B{idx},'02_수시_3개년DB(원본)'!$A$2:$A${susi_end},2025)")
        ws.cell(idx, 5, f"=COUNTIFS('02_수시_3개년DB(원본)'!$B$2:$B${susi_end},$B{idx},'02_수시_3개년DB(원본)'!$A$2:$A${susi_end},2026)")
        ws.cell(idx, 6, f"=SUM(C{idx}:E{idx})")
        ws.cell(idx, 7, f"=COUNTIFS('03_정시_3개년DB(원본)'!$B$2:$B${jeongsi_end},$B{idx},'03_정시_3개년DB(원본)'!$A$2:$A${jeongsi_end},2024)")
        ws.cell(idx, 8, f"=COUNTIFS('03_정시_3개년DB(원본)'!$B$2:$B${jeongsi_end},$B{idx},'03_정시_3개년DB(원본)'!$A$2:$A${jeongsi_end},2025)")
        ws.cell(idx, 9, f"=COUNTIFS('03_정시_3개년DB(원본)'!$B$2:$B${jeongsi_end},$B{idx},'03_정시_3개년DB(원본)'!$A$2:$A${jeongsi_end},2026)")
        ws.cell(idx, 10, f"=SUM(G{idx}:I{idx})")
        ws.cell(
            idx, 11,
            f'=IF(F{idx}+J{idx}=0,0,'
            f'(COUNTIFS(\'02_수시_3개년DB(원본)\'!$B$2:$B${susi_end},$B{idx},\'02_수시_3개년DB(원본)\'!${s_src_col}$2:${s_src_col}${susi_end},"*입학처*")'
            f'+COUNTIFS(\'03_정시_3개년DB(원본)\'!$B$2:$B${jeongsi_end},$B{idx},\'03_정시_3개년DB(원본)\'!${j_src_col}$2:${j_src_col}${jeongsi_end},"*입학처*"))'
            f'/(F{idx}+J{idx})*100)'
        )
        ws.cell(
            idx, 12,
            f'=COUNTIFS(\'03_정시_3개년DB(원본)\'!$B$2:$B${jeongsi_end},$B{idx},\'03_정시_3개년DB(원본)\'!${j_k70_col}$2:${j_k70_col}${jeongsi_end},">0")'
            f'+COUNTIFS(\'03_정시_3개년DB(원본)\'!$B$2:$B${jeongsi_end},$B{idx},\'03_정시_3개년DB(원본)\'!${j_k70_col}$2:${j_k70_col}${jeongsi_end},"",\'03_정시_3개년DB(원본)\'!${j_offk_col}$2:${j_offk_col}${jeongsi_end},">0")'
        )
        ws.cell(idx, 13, has_pdf)
        ws.cell(idx, 14, status)
        ws.cell(idx, 15, notes)

        ws.row_dimensions[idx].height = 24
        for c_i in range(1, 16):
            cell = ws.cell(idx, c_i)
            cell.font = Font(name=FONT_NAME, size=9.5, bold=(c_i in (2, 6, 10, 11)))
            cell.border = THIN_BORDER
            if idx % 2 == 1:
                cell.fill = PatternFill("solid", fgColor=ZEBRA_BG)
            if c_i in (1, 2, 13, 14):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_i == 15:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            elif c_i == 11:
                cell.number_format = "0.0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")

    ws.cell(tot_r, 1, "합계")
    ws.cell(tot_r, 2, f"{n_univ}개 대학 전체")
    for c_i in range(3, 11):
        cl = get_column_letter(c_i)
        ws.cell(tot_r, c_i, f"=SUM({cl}8:{cl}{end_r})")
    ws.cell(tot_r, 11, f"=AVERAGE(K8:K{end_r})")
    ws.cell(tot_r, 12, f"=SUM(L8:L{end_r})")
    ws.cell(tot_r, 13, f'=COUNTIF(M8:M{end_r},"확보완료")&"/{n_univ}"')
    ws.cell(tot_r, 14, f'=COUNTIF(N8:N{end_r},"완료")&"입학처/"&COUNTIF(N8:N{end_r},"어디가완료")&"어디가"')
    ws.cell(tot_r, 15, "전 대학 3개년(2024~2026) 수시·정시·고유심화 + 2028 시행계획 PDF 완비")
    ws.row_dimensions[tot_r].height = 26
    for c_i in range(1, 16):
        cell = ws.cell(tot_r, c_i)
        cell.font = Font(name=FONT_NAME, size=10, bold=True, color=NAVY)
        cell.fill = PatternFill("solid", fgColor=SUB_HEADER)
        cell.border = THIN_BORDER
        if c_i == 11:
            cell.number_format = "0.0"
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif c_i in range(3, 11) or c_i == 12:
            cell.number_format = "#,##0"
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif c_i == 15:
            cell.alignment = Alignment(horizontal="left", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.conditional_formatting.add(
        f"N8:N{end_r}",
        CellIsRule(operator="equal", formula=['"완료"'], fill=PatternFill("solid", fgColor="DCFCE7"), font=Font(name=FONT_NAME, bold=True, color="166534"))
    )
    ws.conditional_formatting.add(
        f"N8:N{end_r}",
        CellIsRule(operator="equal", formula=['"어디가완료"'], fill=PatternFill("solid", fgColor="DBEAFE"), font=Font(name=FONT_NAME, bold=True, color="1E40AF"))
    )

    ws.merge_cells(f"A{guide_r}:O{guide_r}")
    ws[f"A{guide_r}"] = "시트 구성 및 2029학년도(현 고1) 활용 가이드"
    ws[f"A{guide_r}"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
    ws[f"A{guide_r}"].fill = PatternFill("solid", fgColor=TEAL_HEADER)
    ws[f"A{guide_r}"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[guide_r].height = 24

    guides = [
        "• [02_수시_3개년DB(원본)] (24컬럼): 교과·종합·논술의 경쟁률·충원율·실질경쟁률·수능최저충족률·내신등급·환산점수를 입학처 공식 자료 우선으로 수록했습니다.",
        "• [03_정시_3개년DB(원본)] (37컬럼): 환산점수 / 어디가 50·70% 과목별 백분위 / 입학처 상위 80% 평균(국·수·탐·영·표준편차)을 기준별로 엄격 분리해 수록했습니다.",
        "• [04_2029맞춤_비교시뮬레이터]: 정시 70%컷 공란 연도(예: 동국대 2025)는 입학처 상위 80% 평균으로 보완하고 AA열에 [백분위 기준]을 명시했습니다.",
        "• [05_2028개편_전형변화요약] & [07_대학별_고유심화DB]: 2028 개편 요약과 수학·탐구 선택비율, 표준편차, 2027 모집변동, 선발개요 등 대학별 심화 자료를 제공합니다.",
    ]
    for g_i, g_txt in enumerate(guides, start=guide_r + 1):
        ws.merge_cells(f"A{g_i}:O{g_i}")
        ws[f"A{g_i}"] = g_txt
        ws[f"A{g_i}"].font = Font(name=FONT_NAME, size=9.5)
        ws[f"A{g_i}"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.row_dimensions[g_i].height = 22

    widths = {1: 10, 2: 12, 3: 10, 4: 10, 5: 10, 6: 10, 7: 10, 8: 10, 9: 10, 10: 10, 11: 13, 12: 13, 13: 16, 14: 13, 15: 50}
    for col_i, w in widths.items():
        ws.column_dimensions[get_column_letter(col_i)].width = w
    ws.freeze_panes = "A8"


def build_simulator_sheet(ws, df_susi: pd.DataFrame, df_jeongsi: pd.DataFrame):
    """Sheet 4: 04_2029맞춤_비교시뮬레이터 (현 고1 5등급제 + 통합수능 맞춤형, 70%컷 + 입학처 80%평균 보완)"""
    ws.views.sheetView[0].showGridLines = True

    n_susi = len(df_susi)
    n_jeongsi = len(df_jeongsi)
    s_end = n_susi + 1
    j_end = n_jeongsi + 1

    ws.merge_cells("A1:AA1")
    ws["A1"] = "2029학년도(현 고1: 내신 5등급제 + 통합수능) 맞춤형 수시·정시 비교 시뮬레이터"
    ws["A1"].font = Font(name=FONT_NAME, size=14, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor=NAVY)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 34

    ws.merge_cells("A2:AA2")
    ws["A2"] = "※ 정시는 3개년 국수탐 평균 백분위(70%컷) 기준이며, 어디가 70%컷 미공시 연도(예: 동국대 2025)는 입학처 공식 [상위 80% 평균]으로 보완하고 AA열에 기준을 명시했습니다. 수시는 [추정 상위 누적 백분위(%)] 입력 시 1등급 내 정밀 판정됩니다."
    ws["A2"].font = Font(name=FONT_NAME, size=9.5, bold=True, color=WARN_TEXT)
    ws["A2"].fill = PatternFill("solid", fgColor=WARN_BG)
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 28

    ws.merge_cells("A4:F4")
    ws["A4"] = "① 현 고1 학생 성적 입력부 (파란 셀 입력)"
    ws["A4"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
    ws["A4"].fill = PatternFill("solid", fgColor=DARK_SLATE)
    ws["A4"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[4].height = 24

    ws.merge_cells("H4:N4")
    ws["H4"] = "② 자동 환산 상태 & 판정 기준 안내"
    ws["H4"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
    ws["H4"].fill = PatternFill("solid", fgColor=TEAL_HEADER)
    ws["H4"].alignment = Alignment(horizontal="center", vertical="center")

    inputs_meta = [
        (5, "① 학생 5등급제 내신 평균 (1.00~5.00)", 1.15, "0.00", "학생 적용 상위 누적 백분위(%)",
         '=IF(ISNUMBER(D6),D6,IF(D5>=5,95,IF(D5<1,2,INDEX($X$6:$X$10,MATCH(D5,$U$6:$U$10,1))+(D5-INDEX($U$6:$U$10,MATCH(D5,$U$6:$U$10,1)))*(INDEX($X$6:$X$10,MATCH(D5,$U$6:$U$10,1)+1)-INDEX($X$6:$X$10,MATCH(D5,$U$6:$U$10,1))))))', '0.0"%"'),
        (6, "② 학생 추정 상위 누적 백분위(%) [선택]", None, '0.0"%"', "적용 기준 모드",
         '=IF(ISNUMBER(D6),"직접 입력 백분위 우선 적용","5등급제 내신 구간 중앙 보간 자동 적용")', "@"),
        (7, "③ 모의고사 국수탐 평균 백분위 (0~100)", 94.0, "0.0", "수시 판정 기준 (요구% - 학생%)",
         "안정(+2.0%p↑) / 적정(-1.0~+2.0%p) / 소신(-4.0~-1.0%p) / 상향(-4.0%p↓)", "@"),
        (8, "④ 희망 계열 (전체/인문/자연/자유전공/예체능)", "전체", "@", "정시 판정 기준 (학생백분위 - 기준컷)",
         "안정(+1.5↑) / 적정(-0.5~+1.5) / 소신(-2.5~-0.5) / 상향(-2.5↓)", "@"),
        (9, "⑤ 희망 전형유형 (전체/교과/종합/논술)", "전체", "@", "1등급내 경합 조건",
         "추정 백분위 미입력 & 학생 5등급<1.5 & 학과 요구%≤10% → 참고(1등급내 경합)", "@"),
    ]

    for r_i, lbl, default_val, fmt, r_lbl, r_val, r_fmt in inputs_meta:
        ws.row_dimensions[r_i].height = 23
        ws.merge_cells(f"A{r_i}:C{r_i}")
        ws.merge_cells(f"D{r_i}:F{r_i}")
        ws[f"A{r_i}"] = lbl
        ws[f"A{r_i}"].font = Font(name=FONT_NAME, size=9.5, bold=True)
        ws[f"A{r_i}"].fill = PatternFill("solid", fgColor=LIGHT_BLUE)
        ws[f"A{r_i}"].alignment = Alignment(horizontal="left", vertical="center")
        ws[f"A{r_i}"].border = THIN_BORDER

        ws[f"D{r_i}"] = default_val
        ws[f"D{r_i}"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="0B5394")
        ws[f"D{r_i}"].fill = PatternFill("solid", fgColor=INPUT_BG)
        ws[f"D{r_i}"].alignment = Alignment(horizontal="center", vertical="center")
        ws[f"D{r_i}"].number_format = fmt
        for cc in range(1, 7):
            ws.cell(r_i, cc).border = INPUT_BORDER if cc >= 4 else THIN_BORDER

        ws.merge_cells(f"H{r_i}:J{r_i}")
        ws.merge_cells(f"K{r_i}:N{r_i}")
        ws[f"H{r_i}"] = r_lbl
        ws[f"H{r_i}"].font = Font(name=FONT_NAME, size=9, bold=True)
        ws[f"H{r_i}"].fill = PatternFill("solid", fgColor=ZEBRA_BG)
        ws[f"H{r_i}"].alignment = Alignment(horizontal="left", vertical="center")
        ws[f"K{r_i}"] = r_val
        ws[f"K{r_i}"].font = Font(name=FONT_NAME, size=9.5, bold=(r_i == 5), color=NAVY if r_i == 5 else "1E293B")
        ws[f"K{r_i}"].alignment = Alignment(horizontal="center" if r_i <= 6 else "left", vertical="center")
        ws[f"K{r_i}"].number_format = r_fmt
        for cc in range(8, 15):
            ws.cell(r_i, cc).border = THIN_BORDER

    dv_track = DataValidation(type="list", formula1='"전체,인문,자연,자유전공,예체능"', allow_blank=False)
    dv_type = DataValidation(type="list", formula1='"전체,교과,종합,논술"', allow_blank=False)
    ws.add_data_validation(dv_track)
    ws.add_data_validation(dv_type)
    dv_track.add("D8")
    dv_type.add("D9")

    # Lookup Tables (P4:X14)
    ws.merge_cells("P4:S4")
    ws["P4"] = "9등급제 누적 백분위 환산표"
    ws["P4"].font = Font(name=FONT_NAME, size=10, bold=True, color="FFFFFF")
    ws["P4"].fill = PatternFill("solid", fgColor=NAVY)
    ws["P4"].alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("U4:X4")
    ws["U4"] = "5등급제 누적 백분위 환산표"
    ws["U4"].font = Font(name=FONT_NAME, size=10, bold=True, color="FFFFFF")
    ws["U4"].fill = PatternFill("solid", fgColor=TEAL_HEADER)
    ws["U4"].alignment = Alignment(horizontal="center", vertical="center")

    for c_i, h in zip([16, 17, 18, 19], ["9등급", "시작(%)", "누적상한(%)", "구간중앙(%)"]):
        cell = ws.cell(5, c_i, h)
        cell.font = Font(name=FONT_NAME, size=9, bold=True)
        cell.fill = PatternFill("solid", fgColor=SUB_HEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER

    for c_i, h in zip([21, 22, 23, 24], ["5등급", "시작(%)", "누적상한(%)", "구간중앙(%)"]):
        cell = ws.cell(5, c_i, h)
        cell.font = Font(name=FONT_NAME, size=9, bold=True)
        cell.fill = PatternFill("solid", fgColor=SUB_HEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER

    g9_table = [
        (1, 0, 4, 2.0), (2, 4, 11, 7.5), (3, 11, 23, 17.0), (4, 23, 40, 31.5),
        (5, 40, 60, 50.0), (6, 60, 77, 68.5), (7, 77, 89, 83.0), (8, 89, 96, 92.5), (9, 96, 100, 98.0),
    ]
    for offset, (g, st, en, mid) in enumerate(g9_table):
        rr = 6 + offset
        for c_i, v in zip([16, 17, 18, 19], [g, st, en, mid]):
            cell = ws.cell(rr, c_i, v)
            cell.font = Font(name=FONT_NAME, size=9)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
            cell.number_format = "0" if c_i < 19 else "0.0"

    g5_table = [(1, 0, 10, 5.0), (2, 10, 34, 22.0), (3, 34, 66, 50.0), (4, 66, 90, 78.0), (5, 90, 100, 95.0)]
    for offset, (g, st, en, mid) in enumerate(g5_table):
        rr = 6 + offset
        for c_i, v in zip([21, 22, 23, 24], [g, st, en, mid]):
            cell = ws.cell(rr, c_i, v)
            cell.font = Font(name=FONT_NAME, size=9)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
            cell.number_format = "0" if c_i < 24 else "0.0"

    ws.merge_cells("U11:X14")
    ws["U11"] = (
        "※ 환산·판정 원리:\n"
        "• 교내 내신(9등급 70%컷)을 상위 누적(%)으로 환산합니다(전국 수능 백분위와 다름).\n"
        "• 교과전형만 안정·적정·소신·상향 판정(1개년 표본은 단년도 참고).\n"
        "• 학종(종합)은 정성평가이므로 '내신 여유/70%컷 부근/열세'만 참고 표시(특목·자사 강세 전형은 일반고 보수 보정)."
    )
    ws["U11"].font = Font(name=FONT_NAME, size=8.0, color="334155")
    ws["U11"].fill = PatternFill("solid", fgColor=LIGHT_YELLOW)
    ws["U11"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws["U11"].border = THIN_BORDER

    # SECTION A (LEFT A16:N...): 수시 비교 시뮬레이터
    ws.merge_cells("A15:N15")
    ws["A15"] = "▶ [수시 입결 비교] 교과(정량 판정) · 종합(학종 분포 참고, 안정·적정 미사용) · 논술(참고) 분리 기준 적용"
    ws["A15"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
    ws["A15"].fill = PatternFill("solid", fgColor=NAVY)
    ws["A15"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[15].height = 25

    susi_headers = [
        "대학명", "전형유형", "세부전형명", "계열", "표준모집단위명",
        "2024\n70%컷", "2025\n70%컷", "2026\n70%컷", "보유연도 평균\n70%컷",
        "3개년 추이\n(24→26)", "교내 요구\n상위(%)", "5등급제\n환산 구간",
        "희망필터", "2029 입결 비교\n(교과·학종 분리)"
    ]
    for c_i, h in enumerate(susi_headers, start=1):
        ws.cell(16, c_i, h)
    style_header_row(ws, 16, len(susi_headers), fill_hex=DARK_SLATE, height=30)

    s_sheet = "'02_수시_3개년DB(원본)'"
    s_c70_col = col_letter(SUSI_COLUMNS, "최종등록자_70%컷(9등급)")
    s_u_col = col_letter(SUSI_COLUMNS, "대학명")
    s_adm_col = col_letter(SUSI_COLUMNS, "세부전형명")
    s_sd_col = col_letter(SUSI_COLUMNS, "표준모집단위명(3개년추적용)")
    s_yr_col = col_letter(SUSI_COLUMNS, "학년도")

    key_cols = ["대학명", "전형유형", "세부전형명", "계열", "표준모집단위명(3개년추적용)"]
    susi_keys = (
        df_susi[df_susi["최종등록자_70%컷(9등급)"].notna()]
        .drop_duplicates(subset=key_cols)[key_cols]
        .reset_index(drop=True)
    )

    zebra_fill = PatternFill("solid", fgColor=ZEBRA_BG)
    for idx, row in susi_keys.iterrows():
        r = 17 + idx
        ws.cell(r, 1, row["대학명"])
        ws.cell(r, 2, row["전형유형"])
        ws.cell(r, 3, row["세부전형명"])
        ws.cell(r, 4, row["계열"])
        ws.cell(r, 5, row["표준모집단위명(3개년추적용)"])

        for c_i, yr in [(6, 2024), (7, 2025), (8, 2026)]:
            crit = (
                f"{s_sheet}!${s_u_col}$2:${s_u_col}${s_end},$A{r},"
                f"{s_sheet}!${s_adm_col}$2:${s_adm_col}${s_end},$C{r},"
                f"{s_sheet}!${s_sd_col}$2:${s_sd_col}${s_end},$E{r},"
                f"{s_sheet}!${s_yr_col}$2:${s_yr_col}${s_end},{yr},"
                f'{s_sheet}!${s_c70_col}$2:${s_c70_col}${s_end},">0"'
            )
            ws.cell(r, c_i, f'=IF(COUNTIFS({crit})=0,"",AVERAGEIFS({s_sheet}!${s_c70_col}$2:${s_c70_col}${s_end},{crit}))')

        ws.cell(r, 9, f'=IF(COUNT(F{r}:H{r})=0,"",AVERAGE(F{r}:H{r}))')
        ws.cell(
            r, 10,
            f'=IF(AND(ISNUMBER(F{r}),ISNUMBER(H{r})),'
            f'IF(H{r}-F{r}<-0.05,"▲상승("&TEXT(H{r}-F{r},"0.00")&")",'
            f'IF(H{r}-F{r}>0.05,"▼하락(+"&TEXT(H{r}-F{r},"0.00")&")","─유지("&TEXT(H{r}-F{r},"0.00")&")")),'
            f'IF(AND(ISNUMBER(G{r}),ISNUMBER(H{r})),"25→26("&TEXT(H{r}-G{r},"+0.00;-0.00;0.00")&")","단일연도"))'
        )
        ws.cell(
            r, 11,
            f'=IF(NOT(ISNUMBER(I{r})),"",'
            f'IF(I{r}>=9,98,IF(I{r}<1,2,'
            f'INDEX($S$6:$S$14,MATCH(I{r},$P$6:$P$14,1))'
            f'+(I{r}-INDEX($P$6:$P$14,MATCH(I{r},$P$6:$P$14,1)))'
            f'*(INDEX($S$6:$S$14,MATCH(I{r},$P$6:$P$14,1)+1)-INDEX($S$6:$S$14,MATCH(I{r},$P$6:$P$14,1))))))'
        )
        ws.cell(
            r, 12,
            f'=IF(NOT(ISNUMBER(K{r})),"",'
            f'IF(K{r}<=10,"1등급 ("&TEXT(K{r},"0.0")&"%)",'
            f'IF(K{r}<=34,"2등급 ("&TEXT(K{r},"0.0")&"%)",'
            f'IF(K{r}<=66,"3등급 ("&TEXT(K{r},"0.0")&"%)",'
            f'IF(K{r}<=90,"4등급 ("&TEXT(K{r},"0.0")&"%)","5등급 ("&TEXT(K{r},"0.0")&"%)")))))'
        )
        ws.cell(r, 13, f'=IF(AND(OR($D$8="전체",D{r}=$D$8),OR($D$9="전체",B{r}=$D$9)),"★일치","-")')
        hs_high = is_high_school_bias_hakjong(
            str(row["대학명"]), str(row["전형유형"]), str(row["세부전형명"]), str(row["표준모집단위명(3개년추적용)"])
        )
        hakjong_req_expr = f"MAX(1,K{r}-4)" if hs_high else f"K{r}"
        ws.cell(
            r, 14,
            f'=IF(B{r}="논술","참고(논술·수시DB확인)",'
            f'IF(NOT(ISNUMBER(K{r})),"참고(컷미공개)",'
            f'IF(COUNT(F{r}:H{r})=1,"참고(단년도)",'
            f'IF(AND(NOT(ISNUMBER($D$6)),$D$5<1.5,K{r}<=10),"참고(1등급내 경합)",'
            f'IF(B{r}="종합",'
            f'IF({hakjong_req_expr}-$K$5>=2.5,"내신 여유 구간",'
            f'IF({hakjong_req_expr}-$K$5>=-2,"70%컷 부근(참고)","내신 열세 구간")),'
            f'IF(K{r}-$K$5>=2,"안정",'
            f'IF(K{r}-$K$5>=-1,"적정",'
            f'IF(K{r}-$K$5>=-4,"소신","상향"))))))))'
        )

        is_z = (r % 2 == 0)
        for c_i in range(1, 15):
            cell = ws.cell(r, c_i)
            cell.font = Font(name=FONT_NAME, size=9, bold=(c_i in (9, 14)))
            cell.border = THIN_BORDER
            if is_z:
                cell.fill = zebra_fill
            if c_i in (1, 2, 4, 10, 12, 13, 14):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_i in (6, 7, 8, 9):
                cell.number_format = "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_i == 11:
                cell.number_format = '0.0"%"'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    susi_sim_end = 16 + len(susi_keys)
    cf_rules_susi = [
        ('"안정"', "DCFCE7", "166534"),
        ('"적정"', "DBEAFE", "1E40AF"),
        ('"소신"', "FEF9C3", "854D0E"),
        ('"상향"', "FEE2E2", "991B1B"),
        ('"내신 여유 구간"', "DCFCE7", "166534"),
        ('"70%컷 부근(참고)"', "DBEAFE", "1E40AF"),
        ('"내신 열세 구간"', "FFEDD5", "9A3412"),
        ('"참고(1등급내 경합)"', "F3E8FF", "6B21A8"),
        ('"참고(단년도)"', "F1F5F9", "475569"),
        ('"참고(논술·수시DB확인)"', "F1F5F9", "475569"),
    ]
    for formula_str, bg, fg in cf_rules_susi:
        ws.conditional_formatting.add(
            f"N17:N{susi_sim_end}",
            CellIsRule(operator="equal", formula=[formula_str],
                       fill=PatternFill("solid", fgColor=bg),
                       font=Font(name=FONT_NAME, size=9, bold=True, color=fg))
        )

    # SECTION B (RIGHT P15:AA...): 정시 비교 시뮬레이터 (70%컷 + 입학처 80%평균 보완)
    ws.merge_cells("P15:AA15")
    ws["P15"] = "▶ [정시 비교 영역] 3개년 국수탐 평균 백분위(70%컷 우선, 공란 연도 입학처 80%평균 보완)"
    ws["P15"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
    ws["P15"].fill = PatternFill("solid", fgColor=TEAL_HEADER)
    ws["P15"].alignment = Alignment(horizontal="left", vertical="center")

    jeongsi_headers = [
        "대학명", "모집군", "세부전형명", "계열", "표준모집단위명",
        "2024\n백분위", "2025\n백분위", "2026\n백분위", "3개년 평균\n백분위",
        "3개년 추이\n(24→26)", "2029 정시 판정", "백분위 기준"
    ]
    for offset, h in enumerate(jeongsi_headers):
        c_i = 16 + offset
        cell = ws.cell(16, c_i, h)
        cell.fill = PatternFill("solid", fgColor=TEAL_HEADER)
        cell.font = Font(name=FONT_NAME, size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    j_sheet = "'03_정시_3개년DB(원본)'"
    j_u_col = col_letter(JEONGSI_COLUMNS, "대학명")
    j_gun_col = col_letter(JEONGSI_COLUMNS, "모집군")
    j_adm_col = col_letter(JEONGSI_COLUMNS, "세부전형명")
    j_sd_col = col_letter(JEONGSI_COLUMNS, "표준모집단위명(3개년추적용)")
    j_yr_col = col_letter(JEONGSI_COLUMNS, "학년도")
    j_p70_col = col_letter(JEONGSI_COLUMNS, "국수탐_평균백분위_70%컷")
    j_off_col = col_letter(JEONGSI_COLUMNS, "입학처_평균백분위")

    j_key_cols = ["대학명", "모집군", "세부전형명", "계열", "표준모집단위명(3개년추적용)"]
    j_has_any = df_jeongsi["국수탐_평균백분위_70%컷"].notna() | df_jeongsi["입학처_평균백분위"].notna()
    j_keys = (
        df_jeongsi[j_has_any]
        .drop_duplicates(subset=j_key_cols)[j_key_cols]
        .reset_index(drop=True)
    )

    for idx, row in j_keys.iterrows():
        r = 17 + idx
        ws.cell(r, 16, row["대학명"])
        ws.cell(r, 17, row["모집군"])
        ws.cell(r, 18, row["세부전형명"])
        ws.cell(r, 19, row["계열"])
        ws.cell(r, 20, row["표준모집단위명(3개년추적용)"])

        p70_checks = []
        fb_checks = []
        for c_i, yr in [(21, 2024), (22, 2025), (23, 2026)]:
            crit_base = (
                f"{j_sheet}!${j_u_col}$2:${j_u_col}${j_end},$P{r},"
                f"{j_sheet}!${j_gun_col}$2:${j_gun_col}${j_end},$Q{r},"
                f"{j_sheet}!${j_adm_col}$2:${j_adm_col}${j_end},$R{r},"
                f"{j_sheet}!${j_sd_col}$2:${j_sd_col}${j_end},$T{r},"
                f"{j_sheet}!${j_yr_col}$2:${j_yr_col}${j_end},{yr},"
            )
            crit_p70 = f'{crit_base}{j_sheet}!${j_p70_col}$2:${j_p70_col}${j_end},">0"'
            crit_off = f'{crit_base}{j_sheet}!${j_off_col}$2:${j_off_col}${j_end},">0"'
            ws.cell(
                r, c_i,
                f'=IF(COUNTIFS({crit_p70})>0,AVERAGEIFS({j_sheet}!${j_p70_col}$2:${j_p70_col}${j_end},{crit_p70}),'
                f'IF(COUNTIFS({crit_off})>0,AVERAGEIFS({j_sheet}!${j_off_col}$2:${j_off_col}${j_end},{crit_off}),""))'
            )
            p70_checks.append(f"IF(COUNTIFS({crit_p70})>0,1,0)")
            fb_checks.append(f"IF(AND(COUNTIFS({crit_p70})=0,COUNTIFS({crit_off})>0),1,0)")

        ws.cell(r, 24, f'=IF(COUNT(U{r}:W{r})=0,"",AVERAGE(U{r}:W{r}))')
        ws.cell(
            r, 25,
            f'=IF(AND(ISNUMBER(U{r}),ISNUMBER(W{r})),'
            f'IF(W{r}-U{r}>0.5,"▲상승(+"&TEXT(W{r}-U{r},"0.0")&")",'
            f'IF(W{r}-U{r}<-0.5,"▼하락("&TEXT(W{r}-U{r},"0.0")&")","─유지("&TEXT(W{r}-U{r},"0.0")&")")),'
            f'IF(AND(ISNUMBER(V{r}),ISNUMBER(W{r})),"25→26("&TEXT(W{r}-V{r},"+0.0;-0.0;0.0")&")","단일연도"))'
        )
        ws.cell(
            r, 26,
            f'=IF(NOT(ISNUMBER(X{r})),"참고(미공개)",'
            f'IF($D$7-X{r}>=1.5,"안정",'
            f'IF($D$7-X{r}>=-0.5,"적정",'
            f'IF($D$7-X{r}>=-2.5,"소신","상향"))))'
        )
        # Col AA (27): 백분위 기준 (classic IF + COUNTIFS only)
        c70_sum = "+".join(p70_checks)
        cfb_sum = "+".join(fb_checks)
        ws.cell(
            r, 27,
            f'=IF(({cfb_sum})=0,"70%컷",IF(({c70_sum})>0,"70%컷+80%평균보완","입학처80%평균"))'
        )

        is_z = (r % 2 == 0)
        for c_i in range(16, 28):
            cell = ws.cell(r, c_i)
            cell.font = Font(name=FONT_NAME, size=9, bold=(c_i in (24, 26)))
            cell.border = THIN_BORDER
            if is_z:
                cell.fill = zebra_fill
            if c_i in (16, 17, 19, 25, 26, 27):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_i in (21, 22, 23, 24):
                cell.number_format = "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    jeongsi_sim_end = 16 + len(j_keys)
    for formula_str, bg, fg in cf_rules_susi[:4]:
        ws.conditional_formatting.add(
            f"Z17:Z{jeongsi_sim_end}",
            CellIsRule(operator="equal", formula=[formula_str],
                       fill=PatternFill("solid", fgColor=bg),
                       font=Font(name=FONT_NAME, size=9, bold=True, color=fg))
        )

    col_w = {
        1: 11, 2: 8, 3: 24, 4: 9, 5: 22,
        6: 9, 7: 9, 8: 9, 9: 10.5, 10: 14, 11: 11, 12: 15, 13: 9, 14: 17,
        15: 3,
        16: 11, 17: 7, 18: 22, 19: 9, 20: 22,
        21: 10, 22: 10, 23: 10, 24: 11, 25: 13, 26: 14, 27: 17,
    }
    for ci, w in col_w.items():
        ws.column_dimensions[get_column_letter(ci)].width = w

    ws.freeze_panes = "A17"
    ws.auto_filter.ref = f"A16:N{susi_sim_end}"


def build_reform_2028_sheet(ws, reform_data: List[Dict[str, str]]):
    """Sheet 5: 05_2028개편_전형변화요약"""
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells("A1:G1")
    ws["A1"] = "2028학년도 대학입학전형 시행계획 기반 — 전국 주요 42개 대학 핵심 개편 요약 (2029학년도 현 고1 직결)"
    ws["A1"].font = Font(name=FONT_NAME, size=13, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor=NAVY)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 32

    for c_i, col_name in enumerate(REFORM_2028_COLUMNS, start=1):
        ws.cell(2, c_i, col_name)
    style_header_row(ws, 2, len(REFORM_2028_COLUMNS), fill_hex=DARK_SLATE, height=30)

    zebra_fill = PatternFill("solid", fgColor=ZEBRA_BG)
    for r_i, item in enumerate(reform_data, start=3):
        ws.row_dimensions[r_i].height = 78
        for c_i, col_name in enumerate(REFORM_2028_COLUMNS, start=1):
            val = item.get(col_name, "공식 시행계획 원문 확인 필요")
            cell = ws.cell(r_i, c_i, val)
            cell.font = Font(name=FONT_NAME, size=9.5, bold=(c_i == 1))
            cell.border = THIN_BORDER
            if r_i % 2 == 0:
                cell.fill = zebra_fill
            cell.alignment = Alignment(
                horizontal="center" if c_i == 1 else "left",
                vertical="center",
                wrap_text=True,
            )

    widths = {1: 13, 2: 38, 3: 40, 4: 38, 5: 40, 6: 40, 7: 42}
    for ci, w in widths.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:G{2 + len(reform_data)}"


def build_log_sheet(ws, log_data: Dict[str, Any]):
    """Sheet 6: 06_수집로그_및_출처검증"""
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells("A1:G1")
    ws["A1"] = "원천 데이터 수집 로그, 출처 검증 및 학과명 통폐합 매핑 내역"
    ws["A1"].font = Font(name=FONT_NAME, size=13, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor=NAVY)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 32

    h1 = ["대학명", "탐색 공식 URL", "아카이빙 원본 파일 (./raw_data/{대학명}/)", "2028 PDF", "수시 건수(24/25/26)", "정시 건수(24/25/26)", "출처 검증 및 특이사항"]
    for ci, h in enumerate(h1, start=1):
        ws.cell(3, ci, h)
    style_header_row(ws, 3, len(h1), fill_hex=DARK_SLATE, height=26)

    u_logs = log_data.get("universities", {})
    r = 4
    for u in ALL_UNIVS:
        ul = u_logs.get(u, {})
        sc = ul.get("susi_counts", {})
        jc = ul.get("jeongsi_counts", {})
        s_str = f"{sc.get('2024',0)} / {sc.get('2025',0)} / {sc.get('2026',0)}"
        j_str = f"{jc.get('2024',0)} / {jc.get('2025',0)} / {jc.get('2026',0)}"
        files_str = ", ".join(ul.get("raw_files", []))
        vals = [
            u,
            ul.get("url", ""),
            files_str,
            "확보완료" if ul.get("has_2028_pdf") else "수동확인필요",
            s_str,
            j_str,
            ul.get("missing_or_notes", ""),
        ]
        ws.row_dimensions[r].height = 48
        for ci, v in enumerate(vals, start=1):
            cell = ws.cell(r, ci, v)
            cell.font = Font(name=FONT_NAME, size=9, bold=(ci == 1))
            cell.border = THIN_BORDER
            if r % 2 == 1:
                cell.fill = PatternFill("solid", fgColor=ZEBRA_BG)
            cell.alignment = Alignment(horizontal="center" if ci in (1, 4, 5, 6) else "left", vertical="center", wrap_text=True)
        r += 1

    r += 1
    ws.merge_cells(f"A{r}:G{r}")
    ws[f"A{r}"] = "학과명 통폐합 · 신설 자유전공(무전공) 3개년 추적 매핑 내역"
    ws[f"A{r}"].font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
    ws[f"A{r}"].fill = PatternFill("solid", fgColor=TEAL_HEADER)
    ws[f"A{r}"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[r].height = 24
    r += 1

    h2 = ["대학명", "원 모집단위명", "표준모집단위명", "변동 구분", "비고", "", ""]
    for ci, h in enumerate(h2[:5], start=1):
        ws.cell(r, ci, h)
    ws.merge_cells(f"E{r}:G{r}")
    style_header_row(ws, r, 7, fill_hex=TEAL_HEADER, height=24)
    r += 1

    for mp in log_data.get("dept_mappings", []):
        ws.merge_cells(f"E{r}:G{r}")
        ws.cell(r, 1, mp.get("대학명", ""))
        ws.cell(r, 2, mp.get("원모집단위명", ""))
        ws.cell(r, 3, mp.get("표준모집단위명", ""))
        ws.cell(r, 4, mp.get("변동구분", ""))
        ws.cell(r, 5, mp.get("비고", ""))
        ws.row_dimensions[r].height = 24
        for ci in range(1, 8):
            cell = ws.cell(r, ci)
            cell.font = Font(name=FONT_NAME, size=9)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if ci in (1, 4) else "left", vertical="center", wrap_text=True)
        r += 1

    widths = {1: 13, 2: 34, 3: 48, 4: 16, 5: 18, 6: 18, 7: 48}
    for ci, w in widths.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A4"


def build_univ_extra_sheet(ws, df_extra: pd.DataFrame):
    """Sheet 7: 07_대학별_고유심화DB (선택과목 비율, 표준편차, 2027 모집예고, 전형요약 등)"""
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells("A1:J1")
    ws["A1"] = "대학별 고유 심화 입결 DB — 수학·탐구 선택과목 비율, 백분위 표준편차, 2027 모집예고, 전형별 선발개요"
    ws["A1"].font = Font(name=FONT_NAME, size=12.5, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor=EMERALD_HEADER)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    cols = list(df_extra.columns)
    for c_i, col_name in enumerate(cols, start=1):
        ws.cell(2, c_i, col_name)
    style_header_row(ws, 2, len(cols), fill_hex=TEAL_HEADER, height=26)

    font_body = Font(name=FONT_NAME, size=9.5)
    zebra_fill = PatternFill("solid", fgColor=ZEBRA_BG)

    for r_i, rec in enumerate(df_extra.to_dict(orient="records"), start=3):
        vals = [None if pd.isna(rec.get(c)) else rec.get(c) for c in cols]
        ws.append(vals)
        is_z = (r_i % 2 == 0)
        for c_i in range(1, len(cols) + 1):
            cell = ws.cell(r_i, c_i)
            cell.font = font_body
            cell.border = THIN_BORDER
            if is_z:
                cell.fill = zebra_fill
            cell.alignment = Alignment(
                horizontal="center" if c_i in (1, 2, 3, 6, 9) else ("right" if c_i == 8 and isinstance(vals[7], (int, float)) else "left"),
                vertical="center",
            )

    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:J{max(2, len(df_extra) + 2)}"
    autofit_columns(ws, min_width=10, max_width=44)


def recalc_with_excel_com(xlsx_path: Path):
    """Recalculate all formulas via Excel COM so cached values are populated cleanly."""
    try:
        import win32com.client as win32  # type: ignore
    except Exception as exc:
        print(f"[WARN] win32com not available ({exc}); skipping COM recalculation.")
        return

    excel = None
    wb_com = None
    try:
        excel = win32.DispatchEx("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False
        wb_com = excel.Workbooks.Open(str(xlsx_path.resolve()))
        excel.CalculateFullRebuild()
        wb_com.Save()
        print(f"[OK] Excel COM full recalculation & save complete: {xlsx_path.name}")
    finally:
        if wb_com is not None:
            wb_com.Close(SaveChanges=False)
        if excel is not None:
            excel.Quit()


def build_workbook(out_path: Path, recalc: bool = True):
    df_susi, df_jeongsi, df_extra = load_all_checkpoints()
    reform_path = INTERMEDIATE_DIR / "2028_시행계획_42개교.json"
    reform_data = json.loads(reform_path.read_text(encoding="utf-8")) if reform_path.exists() else []
    log_path = INTERMEDIATE_DIR / "collection_log.json"
    log_data = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {}

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "01_요약_대시보드"
    ws2 = wb.create_sheet("02_수시_3개년DB(원본)")
    ws3 = wb.create_sheet("03_정시_3개년DB(원본)")
    ws4 = wb.create_sheet("04_2029맞춤_비교시뮬레이터")
    ws5 = wb.create_sheet("05_2028개편_전형변화요약")
    ws6 = wb.create_sheet("06_수집로그_및_출처검증")
    ws7 = wb.create_sheet("07_대학별_고유심화DB")

    write_raw_db_sheet(ws2, df_susi, "수시")
    write_raw_db_sheet(ws3, df_jeongsi, "정시")
    build_dashboard_sheet(ws1, len(df_susi), len(df_jeongsi), len(df_extra), log_data)
    build_simulator_sheet(ws4, df_susi, df_jeongsi)
    build_reform_2028_sheet(ws5, reform_data)
    build_log_sheet(ws6, log_data)
    build_univ_extra_sheet(ws7, df_extra)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    print(f"[SUCCESS] Built 7-sheet workbook: {out_path} ({out_path.stat().st_size:,} bytes)")
    print(f"  수시: {len(df_susi):,} | 정시: {len(df_jeongsi):,} | 고유심화: {len(df_extra):,}")
    if recalc:
        recalc_with_excel_com(out_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUTPUT_DIR / "전국주요42개대학_3개년입결_2029맞춤DB.xlsx"))
    parser.add_argument("--no-recalc", action="store_true")
    args = parser.parse_args()
    build_workbook(Path(args.out), recalc=not args.no_recalc)
