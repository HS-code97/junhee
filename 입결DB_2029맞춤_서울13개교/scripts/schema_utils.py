# -*- coding: utf-8 -*-
"""
서울 주요 13개 대학 3개년 입결 표준 스키마 및 정제 유틸리티
"""
from __future__ import annotations
import csv
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(r"c:/Vibe Coding/23. junhee/입결DB_2029맞춤_서울13개교")
RAW_DIR = BASE_DIR / "raw_data"
INTERMEDIATE_DIR = BASE_DIR / "intermediate"
OUTPUT_DIR = BASE_DIR / "output"

UNIV_BATCH_1 = ["서울대", "연세대", "고려대", "서강대", "성균관대", "한양대"]
UNIV_BATCH_2 = ["이화여대", "중앙대", "경희대", "한국외대", "서울시립대", "건국대", "동국대", "홍익대", "숙명여대"]
UNIV_BATCH_3 = ["국민대", "숭실대", "세종대", "단국대", "서울과기대", "아주대", "인하대"]
UNIV_BATCH_4 = ["강원대", "충북대", "충남대", "전북대", "전남대", "경북대", "부산대", "경상국립대", "제주대"]
UNIV_BATCH_5 = [
    "서울교대", "경인교대", "춘천교대", "청주교대", "공주교대",
    "전주교대", "광주교대", "대구교대", "부산교대", "진주교대", "한국교원대"
]
ALL_UNIVS = UNIV_BATCH_1 + UNIV_BATCH_2 + UNIV_BATCH_3 + UNIV_BATCH_4 + UNIV_BATCH_5

UNIV_FULL_NAMES = {
    "서울대": "서울대학교",
    "연세대": "연세대학교",
    "고려대": "고려대학교",
    "서강대": "서강대학교",
    "성균관대": "성균관대학교",
    "한양대": "한양대학교",
    "이화여대": "이화여자대학교",
    "중앙대": "중앙대학교",
    "경희대": "경희대학교",
    "한국외대": "한국외국어대학교",
    "서울시립대": "서울시립대학교",
    "건국대": "건국대학교",
    "동국대": "동국대학교",
    "홍익대": "홍익대학교",
    "숙명여대": "숙명여자대학교",
    "국민대": "국민대학교",
    "숭실대": "숭실대학교",
    "세종대": "세종대학교",
    "단국대": "단국대학교(죽전)",
    "서울과기대": "서울과학기술대학교",
    "아주대": "아주대학교",
    "인하대": "인하대학교",
    # 지방 거점국립대 9개교 (서울대 포함 10개교)
    "강원대": "강원대학교(춘천)",
    "충북대": "충북대학교",
    "충남대": "충남대학교",
    "전북대": "전북대학교",
    "전남대": "전남대학교(광주)",
    "경북대": "경북대학교(대구)",
    "부산대": "부산대학교",
    "경상국립대": "경상국립대학교",
    "제주대": "제주대학교",
    # 전국 교육대 10개교 + 한국교원대 1개교
    "서울교대": "서울교육대학교",
    "경인교대": "경인교육대학교",
    "춘천교대": "춘천교육대학교",
    "청주교대": "청주교육대학교",
    "공주교대": "공주교육대학교",
    "전주교대": "전주교육대학교",
    "광주교대": "광주교육대학교",
    "대구교대": "대구교육대학교",
    "부산교대": "부산교육대학교",
    "진주교대": "진주교육대학교",
    "한국교원대": "한국교원대학교",
}

SUSI_COLUMNS = [
    "학년도",
    "대학명",
    "전형유형",
    "세부전형명",
    "계열",
    "모집단위(학과)",
    "표준모집단위명(3개년추적용)",
    "모집인원",
    "지원인원",
    "경쟁률",
    "충원합격순위",
    "최종등록자_50%컷(9등급)",
    "최종등록자_70%컷(9등급)",
    "평균등급",
    "최초합격컷",
    "실질경쟁률",
    "수능최저충족률(%)",
    "충원율(%)",
    "학생부환산점수_50%컷",
    "학생부환산점수_70%컷",
    "최저등급(입학처)",
    "출처구분",
    "원본URL_또는_파일명",
    "비고",
]

JEONGSI_COLUMNS = [
    "학년도",
    "대학명",
    "모집군",
    "세부전형명",
    "계열",
    "모집단위(학과)",
    "표준모집단위명(3개년추적용)",
    "모집인원",
    "지원인원",
    "경쟁률",
    "충원합격순위",
    "대학환산점수_만점기준",
    "대학환산점수_50%컷",
    "대학환산점수_70%컷",
    "국수탐_평균백분위_50%컷",
    "국수탐_평균백분위_70%컷",
    "영어_평균등급",
    "국어_50%컷",
    "수학_50%컷",
    "탐구_50%컷",
    "영어_50%컷",
    "한국사_50%컷",
    "국어_70%컷",
    "수학_70%컷",
    "탐구_70%컷",
    "영어_70%컷",
    "한국사_70%컷",
    "입학처_백분위기준",
    "입학처_국어",
    "입학처_수학",
    "입학처_탐구",
    "입학처_평균백분위",
    "입학처_영어등급",
    "입학처_표준편차",
    "출처구분",
    "원본URL_또는_파일명",
    "비고",
]

UNIV_EXTRA_COLUMNS = [
    "대학명",
    "학년도",
    "구분",
    "세부전형명",
    "모집단위(학과)",
    "지표분류",
    "항목명",
    "값",
    "단위_및_기준",
    "출처파일",
]

REFORM_2028_COLUMNS = [
    "대학명",
    "수시_교과전형_5등급제반영및정성평가여부",
    "수시_학종_주요변화(면접/수능최저등)",
    "정시_학생부반영여부및비율",
    "정시_통합수능_영역별반영특징",
    "2029학년도_현고1_준비포인트",
    "출처URL_및_발표시점",
]

MISSING_TOKENS = {
    "", "-", "--", "—", "–", "N/A", "n/a", "NULL", "null", "None", "none",
    "미공개", "비공개", "공식 비공개", "해당없음", "없음", "미산출", "미발표",
    "발표안함", "공개안함", "미제공", "미집계", "*", "·", "."
}


def clean_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).replace("\r", " ").replace("\n", " ").replace("\xa0", " ").strip()
    s = re.sub(r"\s+", " ", s)
    return s


def parse_int(val: Any) -> Optional[int]:
    s = clean_str(val)
    if not s or s in MISSING_TOKENS:
        return None
    s = s.replace(",", "").replace("명", "").replace("번", "").replace("위", "").strip()
    m = re.search(r"^-?\d+", s)
    if not m:
        return None
    try:
        return int(m.group(0))
    except ValueError:
        return None


def parse_float(val: Any) -> Optional[float]:
    s = clean_str(val)
    if not s or s in MISSING_TOKENS:
        return None
    # Strip trailing ':1', '%', '점', '등급'
    s = s.replace(",", "").replace(":1", "").replace("%", "").replace("점", "").replace("등급", "").strip()
    m = re.search(r"^-?\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return round(float(m.group(0)), 4)
    except ValueError:
        return None


def infer_susi_type(admission_name: str, raw_type: str = "") -> str:
    t = f"{raw_type} {admission_name}"
    if "논술" in t:
        return "논술"
    if "교과" in t or "학교장추천" in t or "지역균형" in t and "서울대" not in t:
        # 주의: 서울대 지역균형전형은 학생부종합전형!
        if "종합" in t:
            return "종합"
        return "교과"
    if "종합" in t or "학종" in t or "계열적합" in t or "학업우수" in t or "네오르네상스" in t or "다빈치" in t or "탐구형" in t or "KU자기추천" in t or "Do Dream" in t or "두드림" in t or "큰사람" in t or "교직적성" in t or "교직인성" in t or "교직적" in t or "21세기형" in t or "강원교육인재" in t:
        return "종합"
    if "추천" in t and "자기추천" not in t:
        return "교과"
    return raw_type.strip() or "기타"


def infer_track(dept: str, college: str = "", raw_track: str = "") -> str:
    combined = f"{raw_track} {college} {dept}"
    free_kw = [
        "자유전공", "무전공", "전공자율", "인터칼리지", "열린전공", "자율전공",
        "창의융합학부", "첨단융합", "글로벌융합학부", "학부대학", "광역",
        "융합전공학부", "KU자유전공", "자연계열(광역)", "인문계열(광역)",
        "사회과학계열", "인문과학계열", "공학계열", "자연과학계열",
    ]
    if any(k in dept for k in ["자유전공", "무전공", "인터칼리지", "열린전공", "자율전공", "학부대학", "KU자유전공", "전공자율", "캠퍼스자율전공"]):
        return "자유전공"
    if "예체능" in raw_track or any(k in combined for k in [
        "미술", "음악", "성악", "작곡", "기악", "국악", "디자인", "조소", "회화", "공예",
        "체육", "스포츠", "무용", "연극", "영화", "연기", "방송영상", "실용음악", "도예", "섬유미술", "판화", "시각디자인", "산업디자인", "예술"
    ]):
        if not any(ex in dept for ex in ["예술경영", "문화예술경영", "고고미술사", "미술사", "예술학", "미술이론"]):
            return "예체능"
    if "(인문)" in dept or "인문계" in dept or "인문사회" in dept or "사회과학" in dept or "농경제사회" in dept or "문과" in dept or "경영" in dept or "경제" in dept or "행정" in dept or "정치" in dept or "사회학" in dept or "심리" in dept or "미디어" in dept or "신문방송" in dept or "언론" in dept or "국어국문" in dept or "영어영문" in dept or "사학" in dept or "철학" in dept or "법학" in dept or "교육학" in dept:
        if not any(n in dept for n in ["산업경영공학", "경영공학", "금융공학", "수학교육", "과학교육", "물리교육", "화학교육", "생물교육", "지구과학교육", "컴퓨터교육", "데이터사이언스", "생명과학"]):
            return "인문"
    if "자연" in raw_track or "공학" in raw_track or "이학" in raw_track or "의약" in raw_track:
        return "자연"
    if "인문" in raw_track or "사회" in raw_track or "상경" in raw_track:
        return "인문"
    nat_kw = [
        "공학", "과학", "수학", "물리", "화학", "생명", "생물", "지구", "천문", "대기", "통계",
        "컴퓨터", "소프트웨어", "인공지능", "AI", "데이터", "전자", "전기", "기계", "화공", "신소재",
        "재료", "건축", "토목", "도시", "환경", "에너지", "반도체", "시스템", "로봇", "바이오",
        "의예", "의학", "치의", "한의", "약학", "수의", "간호", "보건", "식품", "영양", "농", "산림",
        "원예", "조경", "스마트", "모빌리티", "배터리", "양자", "지능", "사이버", "정보보호", "융합전자",
        "산업경영공학", "수학교육", "과학교육", "물리교육", "화학교육", "생물교육", "지구과학교육", "가정교육", "컴퓨터교육"
    ]
    if any(k in combined for k in nat_kw):
        # 예외: 통계학과/건축학과(인문) 등 인문 표기가 명시된 경우
        if "(인문)" in dept or "인문계" in dept:
            return "인문"
        return "자연"
    return "인문"


# 3개년 모집단위 표준화 매핑(명칭 변경/캠퍼스 표기 정리/공백 제거)
DEPT_NORMALIZE_RULES: List[Tuple[str, str, str]] = [
    # (pattern_regex, replacement, note)
    (r"\s+", "", ""),
    (r"^\[서울\]", "", ""),
    (r"^\[서울캠퍼스\]", "", ""),
    (r"\(서울\)$", "", ""),
    (r"^\[춘천\]", "", ""),
    (r"\(춘천\)$", "", ""),
    (r"^\[광주\]", "", ""),
    (r"\(광주\)$", "", ""),
    (r"^\[대구\]", "", ""),
    (r"\(대구\)$", "", ""),
]

# 대학별 명시적 명칭 변경/통합 매핑 (수집 과정에서 자동/수동 확장)
EXPLICIT_DEPT_MAP: Dict[Tuple[str, str], Tuple[str, str]] = {
    # (대학명, 원학과명_공백제거): (표준모집단위명, 비고태그)
    ("서울대", "첨단융합학부"): ("첨단융합학부", "2024 신설"),
    ("한양대", "한양인터칼리지학부"): ("한양인터칼리지학부", "2025 신설(무전공)"),
    ("건국대", "KU자유전공학부"): ("KU자유전공학부", "2025 신설(무전공)"),
    ("동국대", "열린전공학부(인문)"): ("열린전공학부(인문)", "2025 신설(무전공)"),
    ("동국대", "열린전공학부(자연)"): ("열린전공학부(자연)", "2025 신설(무전공)"),
    ("동국대", "문화재학과"): ("문화유산학과", "2025 명칭변경(구 문화재학과)"),
    ("동국대", "국어국문·문예창작학부"): ("국어국문·문예창작학부", ""),
    ("동국대", "국어국문.문예창작학부"): ("국어국문·문예창작학부", ""),
    ("서강대", "인문학기반자유전공학부"): ("인문학기반자유전공학부", "2025 신설(무전공)"),
    ("서강대", "AI기반자유전공학부"): ("AI기반자유전공학부", "2025 신설(무전공)"),
    ("서강대", "SCIENCE기반자유전공학부"): ("SCIENCE기반자유전공학부", "2025 신설(무전공)"),
    ("성균관대", "자유전공계열"): ("자유전공계열", "2025 신설(무전공)"),
    ("고려대", "학부대학"): ("학부대학", "2025 신설(무전공)"),
    ("중앙대", "창의ICT공과대학"): ("창의ICT공과대학", "광역모집"),
    ("한국외대", "자유전공학부(서울)"): ("자유전공학부(서울)", "2025 신설(무전공)"),
    ("서울시립대", "자유전공학부(인문)"): ("자유전공학부(인문)", "2025 신설(무전공)"),
    ("서울시립대", "자유전공학부(자연)"): ("자유전공학부(자연)", "2025 신설(무전공)"),
    ("경희대", "자율전공학부"): ("자율전공학부", "무전공/자율전공"),
    ("경희대", "자유전공학부"): ("자유전공학부", "2025 신설(무전공)"),
    ("홍익대", "서울캠퍼스자율전공(자연·예능)"): ("서울캠퍼스자율전공(자연·예능)", "자율전공"),
    ("홍익대", "서울캠퍼스자율전공(인문·예능)"): ("서울캠퍼스자율전공(인문·예능)", "자율전공"),
}


def normalize_dept(univ: str, dept_raw: str) -> Tuple[str, str]:
    d = clean_str(dept_raw)
    if not d:
        return "", ""
    key_clean = re.sub(r"\s+", "", d)
    if (univ, key_clean) in EXPLICIT_DEPT_MAP:
        return EXPLICIT_DEPT_MAP[(univ, key_clean)]
    std = d
    for pat, repl, _ in DEPT_NORMALIZE_RULES:
        std = re.sub(pat, repl, std)
    # 괄호 및 가운데점 표기 통일 (전각 -> 반각, 가운데점 통일)
    std = std.replace("（", "(").replace("）", ")").replace("ㆍ", "·").replace("∙", "·").replace("・", "·")
    note = ""
    if any(k in std for k in ["자유전공", "인터칼리지", "열린전공", "자율전공", "학부대학"]):
        note = "자유전공/무전공"
    return std, note


def save_checkpoint_csv(univ: str, kind: str, rows: List[Dict[str, Any]]) -> Path:
    """
    kind: '수시' or '정시'
    """
    cols = SUSI_COLUMNS if kind == "수시" else JEONGSI_COLUMNS
    out_path = INTERMEDIATE_DIR / f"{univ}_{kind}_3개년.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Deduplicate exact keys while preserving order (prefer 입학처 > 어디가 > 기타)
    src_rank = {"입학처": 0, "입학처+어디가": 1, "어디가": 2, "기타": 3}
    dedup: Dict[Tuple, Dict[str, Any]] = {}
    for r in rows:
        if kind == "수시":
            k = (
                str(r.get("학년도", "")),
                clean_str(r.get("대학명", "")),
                clean_str(r.get("전형유형", "")),
                clean_str(r.get("세부전형명", "")),
                clean_str(r.get("모집단위(학과)", "")),
            )
        else:
            k = (
                str(r.get("학년도", "")),
                clean_str(r.get("대학명", "")),
                clean_str(r.get("모집군", "")),
                clean_str(r.get("세부전형명", "")),
                clean_str(r.get("모집단위(학과)", "")),
            )
        if k not in dedup:
            dedup[k] = r
        else:
            # Merge missing fields from secondary source, prefer higher-priority source
            existing = dedup[k]
            r_rank = src_rank.get(clean_str(r.get("출처구분")), 9)
            e_rank = src_rank.get(clean_str(existing.get("출처구분")), 9)
            primary, secondary = (r, existing) if r_rank < e_rank else (existing, r)
            merged = dict(primary)
            for c in cols:
                if merged.get(c) in (None, "", "공식 비공개") and secondary.get(c) not in (None, ""):
                    merged[c] = secondary[c]
            dedup[k] = merged

    sorted_rows = sorted(
        dedup.values(),
        key=lambda x: (
            -int(x.get("학년도") or 0),
            clean_str(x.get("전형유형") or x.get("모집군") or ""),
            clean_str(x.get("세부전형명") or ""),
            clean_str(x.get("모집단위(학과)") or ""),
        ),
    )

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        for r in sorted_rows:
            writer.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in cols})
    return out_path


def load_collection_log() -> Dict[str, Any]:
    log_path = INTERMEDIATE_DIR / "collection_log.json"
    if log_path.exists():
        return json.loads(log_path.read_text(encoding="utf-8"))
    return {"universities": {}, "dept_mappings": [], "sampling_checks": []}


def save_collection_log(log_data: Dict[str, Any]) -> Path:
    log_path = INTERMEDIATE_DIR / "collection_log.json"
    log_path.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return log_path


def save_extra_csv(rows: List[Dict[str, Any]]) -> Path:
    """Save Sheet 7 (07_대학별_고유심화DB) intermediate CSV."""
    out_path = INTERMEDIATE_DIR / "univ_extra.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    univ_order = {u: i for i, u in enumerate(ALL_UNIVS)}
    sorted_rows = sorted(
        rows,
        key=lambda x: (
            univ_order.get(clean_str(x.get("대학명", "")), 99),
            -int(parse_int(x.get("학년도")) or 0),
            clean_str(x.get("구분", "")),
            clean_str(x.get("지표분류", "")),
            clean_str(x.get("세부전형명", "")),
            clean_str(x.get("모집단위(학과)", "")),
            clean_str(x.get("항목명", "")),
        ),
    )
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=UNIV_EXTRA_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for r in sorted_rows:
            writer.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in UNIV_EXTRA_COLUMNS})
    return out_path


# ---------------------------------------------------------------------------
# SSOT: 고교유형 공시 요약 로더 및 수시 메타(hsBias, genAdjPct, eligFlag) 추론
# ---------------------------------------------------------------------------

LANG_DEPT_KEYWORDS = (
    "중어", "중국", "영어", "불어", "프랑스", "독어", "독일", "노어", "러시아",
    "서어", "스페인", "일어", "일본", "아랍", "외국어", "국제학", "국제통상", "어문",
)


def load_hs_type_summary() -> Dict[str, Any]:
    """Load intermediate/hs_type_summary.json produced by parse_academyinfo_hs.py."""
    p = INTERMEDIATE_DIR / "hs_type_summary.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"years": [], "sourceLabel": "", "byUniv": {}}


def load_admission_logic_2029() -> Dict[str, Any]:
    """Load intermediate/univ_admission_logic_2029.json produced by build_admission_logic_2029.py."""
    p = INTERMEDIATE_DIR / "univ_admission_logic_2029.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"version": "2029.1", "all17Regions": [], "regionGroups": {}, "universities": {}}


def get_regional_allowed(u: str, adm: str, dept: str = "") -> Optional[List[str]]:
    """
    지방대육성법 시행령(6대 권역) + 대학별 시·도 세분화 기준 지역인재 지원 가능 시·도 목록 반환.
    수도권 '지역균형' 및 전국 단위 추천전형은 None(전국 지원 가능).
    """
    a = clean_str(adm).replace(" ", "")
    d = clean_str(dept).replace(" ", "")
    combined = f"{a} {d}"

    # 수도권 대학 및 서울대 지역균형은 전국 고교 지원 가능 (지역인재 아님)
    if u in (UNIV_BATCH_1 + UNIV_BATCH_2 + UNIV_BATCH_3) or u == "서울교대" or u == "경인교대":
        return None

    is_regional = (
        any(
            k in a
            for k in (
                "지역인재",
                "지역교과",
                "강원인재",
                "강원교육인재",
                "광주인재",
                "전남인재",
                "전남교육감",
                "전라남도교육감",
                "대구지역인재",
                "경북지역인재",
            )
        )
        or "(지역)" in d
    )
    if not is_regional:
        return None

    if u == "대구교대":
        if "대구지역인재" in a:
            return ["대구"]
        if "경북지역인재" in a:
            return ["경북"]
        return ["대구", "경북"]
    if u == "광주교대":
        if "광주인재" in a:
            return ["광주"]
        if "전남" in a or "전라남도" in a:
            return ["전남"]
        return ["광주", "전남", "전북"]
    if u == "전북대":
        if "1유형" in a:
            return ["전북"]
        return ["광주", "전남", "전북"]
    if u == "전주교대":
        return ["전북"]
    if u in ("강원대", "춘천교대"):
        return ["강원"]
    if u in ("충북대", "충남대", "공주교대", "청주교대", "한국교원대"):
        return ["대전", "세종", "충남", "충북"]
    if u == "전남대":
        return ["광주", "전남", "전북"]
    if u == "경북대":
        return ["대구", "경북"]
    if u in ("부산대", "경상국립대", "부산교대", "진주교대"):
        return ["부산", "울산", "경남"]
    if u == "제주대":
        return ["제주"]
    return None


def get_spec_type(u: str, adm: str, dept: str = "", mode: str = "susi") -> Optional[str]:
    """특수지원자격 · 실기 · 군계약 · 2028 폐지확정 전형 분류."""
    a = clean_str(adm).replace(" ", "")
    d = clean_str(dept).replace(" ", "")
    if mode == "jeongsi" and u == "서울대" and "지역균형" in a:
        return "abolished_2028"
    if "취업자" in a:
        return "vocational_worker"
    if "영농" in a or "후계농업" in a:
        return "agri_special"
    if "사회기여" in a or "배려자" in a:
        return "social_care"
    if any(k in a for k in ("사이버국방", "국방시스템", "국방AI", "항공시스템", "국방IT", "국가안보")):
        return "military_contract"
    if any(
        k in a
        for k in ("예체능실기", "예체능우수자", "실기/실적위주", "실기전형", "예술체육실기", "예체능계열")
    ) or "(수능+실기)" in d:
        return "practical_arts"
    return None


def normalize_susi_adm(u: str, adm: Any) -> str:
    """연도별 표기/구분자 차이로 3개년 추적이 끊긴 동일 전형명을 정규화합니다."""
    s = str(adm).strip()
    if s.lower() == "nan":
        return ""
    if s.startswith("학생부종합학생부종합"):
        s = "학생부종합" + s[len("학생부종합학생부종합"):]
    if u == "고려대":
        s = s.replace("학생부교과-", "학생부교과:")
        s = s.replace("학생부종합-", "학생부종합:")
    elif u == "중앙대":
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
    elif u == "강원대":
        mapping = {
            "학생부교과(일반교과전형)": "학생부교과(일반전형)",
            "학생부교과(지역교과전형)": "학생부교과(지역인재전형)",
            "학생부종합(미래인재서류전형)": "학생부종합(미래인재전형Ⅰ)",
            "학생부종합(미래인재면접전형)": "학생부종합(미래인재전형Ⅱ)",
            "학생부종합(지역인재면접전형)": "학생부종합(지역인재전형)",
        }
        s = mapping.get(s, s)
    elif u == "전남대":
        mapping = {
            "학생부교과(일반)": "학생부교과(일반전형)",
            "학생부교과(지역인재)": "학생부교과(지역인재전형)",
            "학생부종합(고교생활우수자전형 유형Ⅰ)": "학생부종합(고교생활우수자Ⅰ)",
            "학생부종합(후계농업경영인)": "학생부종합(후계농업경영인전형)",
            "학생부교과(예체능우수자전형)": "학생부교과(예체능실기)",
        }
        s = mapping.get(s, s)
    elif u == "성균관대":
        mapping = {
            "학생부종합(면접형-과학인재)": "학생부종합(과학인재)",
            "학생부종합(면접형-과학인재-계약학과)": "학생부종합(과학인재-계약학과)",
        }
        s = mapping.get(s, s)
    elif u == "숭실대":
        mapping = {
            "학생부교과(학생부우수자전형)": "학생부교과(교과우수자전형)",
        }
        s = mapping.get(s, s)
    elif u == "광주교대":
        mapping = {
            "학생부종합(전라남도교육감추천전형)": "학생부종합(전남교육감추천전형)",
        }
        s = mapping.get(s, s)
    return s


def normalize_jeongsi_gun(u: str, gun: Any, adm: Any = "", dept: Any = "") -> str:
    """정시 모집군 표기 통일('가군'->'가') 및 '-' 누락 모집군 복구."""
    g = clean_str(gun)
    if g in ("", "nan", "None"):
        g = "-"
    if g in ("가군", "나군", "다군"):
        g = g[0]
    a = clean_str(adm)
    d = clean_str(dept)
    if g == "-":
        if u == "아주대" and "일반전형3" in a:
            return "다"
        if u == "서울과기대":
            if "글로벌테크노" in d:
                return "가"
            if any(k in d for k in ("금속공예", "산업디자인", "시각디자인", "스포츠과학")):
                return "나"
        if u == "단국대":
            if "건축학" in d and "건축공학" not in d:
                return "나"
            if ("영화" in d or "연출" in d) and "실기" not in a:
                return "가"
    return g


def normalize_jeongsi_adm(u: str, gun: Any, adm: Any) -> str:
    """연도별 정시 세부전형명 표기 차이 정규화."""
    s = clean_str(adm)
    if s.lower() == "nan":
        return ""
    if u == "경북대":
        mapping = {
            "수능(일반학생전형)": "수능(일반학생)",
            "수능(지역인재전형)": "수능(지역인재)",
        }
        return mapping.get(s, s)
    if u == "서강대":
        if s in ("수능(일반나군)", "수능(일반다군)"):
            return "수능(일반)"
    elif u == "전남대":
        mapping = {
            "수능(일반)": "수능(일반전형)",
            "수능(지역인재)": "수능(지역인재전형)",
        }
        return mapping.get(s, s)
    elif u == "한양대":
        mapping = {
            "수능(가군(일반))": "수능(가군 일반)",
            "수능(나군(일반))": "수능(나군 일반)",
            "수능(다군(일반))": "수능(다군 일반)",
        }
        return mapping.get(s, s)
    elif u == "한국외대":
        if s in ("수능(가군(일반))", "수능(나군(일반))", "수능(다군(일반))"):
            return "수능(일반전형)"
    elif u == "단국대":
        if s in ("일반학생(수능위주)", "수능위주(일반학생)"):
            return "수능(일반학생)"
        if s == "일반학생(실기/실적위주)":
            return "실기/실적위주(일반학생)"
    return s


def compute_susi_cut_gaps(df_susi: Any) -> Dict[Tuple[str, str, str], Optional[float]]:
    """
    (대학명, 정규화 세부전형명, 표준모집단위명) 별 c50/c70 모두 존재하는 연도들의 평균 (c70 - c50) 계산.
    """
    from collections import defaultdict

    c50_map: Dict[Tuple[str, str, str, int], List[float]] = defaultdict(list)
    c70_map: Dict[Tuple[str, str, str, int], List[float]] = defaultdict(list)

    for _, row in df_susi.iterrows():
        u = clean_str(row.get("대학명", ""))
        adm = normalize_susi_adm(u, row.get("세부전형명", ""))
        sd = clean_str(row.get("표준모집단위명(3개년추적용)", ""))
        yr = parse_int(row.get("학년도"))
        if not yr:
            continue
        c50 = parse_float(row.get("최종등록자_50%컷(9등급)"))
        c70 = parse_float(row.get("최종등록자_70%컷(9등급)"))
        if c50 is not None and c50 > 0:
            c50_map[(u, adm, sd, yr)].append(c50)
        if c70 is not None and c70 > 0:
            c70_map[(u, adm, sd, yr)].append(c70)

    all_keys = {(k[0], k[1], k[2]) for k in c70_map.keys()}
    gaps: Dict[Tuple[str, str, str], Optional[float]] = {}
    for k_base in all_keys:
        yr_diffs: List[float] = []
        for yr in (2024, 2025, 2026):
            a50 = c50_map.get((*k_base, yr))
            a70 = c70_map.get((*k_base, yr))
            if a50 and a70:
                m50 = sum(a50) / len(a50)
                m70 = sum(a70) / len(a70)
                if m50 > 0 and m70 >= m50:
                    yr_diffs.append(m70 - m50)
        gaps[k_base] = round(sum(yr_diffs) / len(yr_diffs), 2) if yr_diffs else None
    return gaps


def infer_susi_meta_v2(
    u: str,
    t: str,
    adm: str,
    dept: str,
    non_gen_core_pct: Optional[float] = None,
    cut_gap: Optional[float] = None,
) -> Dict[str, Any]:
    """
    단일 진실 공급원(SSOT) 수시 메타 추론기.
    - 대학알리미 실측 핵심 비일반고 비율(non_gen_core_pct) + 학과별 분포폭(cut_gap) + 전형 특성을 결합해
      hsBias('high'|'mid'|'low'), genAdjPct(0.0|1.5|3.0|4.5), eligFlag, csatMin, interview, tags를 산출.
    """
    a = str(adm).replace(" ", "")
    is_lang_dept = any(k in str(dept) for k in LANG_DEPT_KEYWORDS)

    # 1. 수능 최저학력기준 적용 여부
    has_csat_min = False
    if t == "교과":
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

    # 2. 면접 평가 유무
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

    # 3. 명시적 최상위 특목·자사 강세 전형 & 4단계 실측 보정(genAdjPct)
    is_explicit_high = (
        (u == "서울대" and "일반" in a)
        or (u == "연세대" and ("활동우수" in a or "국제형" in a))
        or (u == "고려대" and ("계열적합" in a or "사이버국방" in a))
        or (u == "성균관대" and "과학인재" in a)
        or (
            is_lang_dept
            and u in {"서울대", "연세대", "고려대", "서강대", "성균관대", "한양대", "한국외대", "이화여대"}
        )
    )

    non_gen = float(non_gen_core_pct) if non_gen_core_pct is not None else 15.0
    wide_gap = cut_gap is not None and cut_gap >= 0.45

    if t != "종합":
        high_school_bias = "low"
        gen_adj_pct = 0.0
    elif (is_explicit_high and non_gen >= 30.0) or (non_gen >= 35.0 and (not has_csat_min or wide_gap)):
        high_school_bias = "high"
        gen_adj_pct = 4.5
    elif is_explicit_high or (22.0 <= non_gen < 35.0 and (not has_csat_min or has_interview or wide_gap)):
        high_school_bias = "high"
        gen_adj_pct = 3.0
    elif non_gen >= 15.0 and wide_gap:
        high_school_bias = "mid"
        gen_adj_pct = 1.5
    else:
        high_school_bias = "mid" if non_gen >= 10.0 else "low"
        gen_adj_pct = 0.0

    # 4. 지원자격 제한 플래그 (eligFlag)
    is_regional = get_regional_allowed(u, adm, dept) is not None
    if u == "서울대" and "지역균형" in a and t == "종합":
        elig_flag: Optional[str] = "general_only_2028"
    elif is_regional:
        elig_flag = "regional_only"
    else:
        elig_flag = None

    # 5. 교과+서류 정성평가 혼합 여부 (2028 시행계획 기준 반영)
    has_holistic_in_gyogwa = (
        t == "교과"
        and (
            u in {"고려대", "건국대", "경희대", "동국대", "성균관대", "한양대", "서울시립대", "연세대", "한국외대", "숙명여대", "서울교대", "이화여대", "숭실대", "경북대"}
            or (u == "부산대" and "탐구" in a)
        )
    )

    tags: List[str] = []
    if elig_flag == "general_only_2028":
        tags.append("2028 일반고전용")
    elif is_regional:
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
        "genAdjPct": gen_adj_pct,
        "eligFlag": elig_flag,
        "csatMin": has_csat_min,
        "interview": has_interview,
        "tags": tags[:3],
    }
