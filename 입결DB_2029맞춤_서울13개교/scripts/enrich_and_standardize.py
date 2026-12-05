# -*- coding: utf-8 -*-
"""
13개 대학 3개년 수시/정시 원천 데이터(입학처 공식 PDF/XLSX 최우선 + 어디가 HTML 보완) 통합 병합·정제·체크포인트 생성기
- 원본 최우선 원칙: 대학 입학처가 직접 발표한 공식 자료를 기본으로 채택하고, 누락된 항목/연도/대학은 어디가(adiga.kr)로 보완합니다.
- 재실행 가능(Idempotent): ./raw_data/{대학명}/ 에 원본 파일 추가 후 재실행하면 자동 병합됩니다.
"""
from __future__ import annotations
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from schema_utils import (
    ALL_UNIVS, BASE_DIR, RAW_DIR, INTERMEDIATE_DIR,
    SUSI_COLUMNS, JEONGSI_COLUMNS,
    clean_str, parse_float, normalize_dept,
    save_checkpoint_csv, save_collection_log, save_extra_csv
)
from parse_adiga import parse_adiga_susi_html, parse_adiga_jeongsi_html
from parse_official_pdfs import parse_all_official


# 한국외대 서울캠퍼스 공식 모집단위 키워드
HUFS_SEOUL_DEPTS = {
    "ELLT학과", "영미문학·문화학과", "영미문학.문화학과", "영어통번역학과", "영어대학", "영어대학[통합모집]",
    "프랑스어학부", "독일어과", "노어과", "스페인어과", "이탈리아어과", "포르투갈어과", "네덜란드어과", "스칸디나비아어과",
    "핵심외국어계열", "특수외국어(유럽지역)계열",
    "말레이·인도네시아어과", "말레이·인도네시아학과", "말레이인도네시아어과", "태국어과", "태국학과",
    "베트남어과", "베트남학과", "인도어과", "인도·남아시아학과", "아랍어과",
    "튀르키예·아제르바이잔학과", "터키·아제르바이잔어과", "페르시아어·이란학과", "몽골어과",
    "특수외국어(인도·아세안지역)계열", "특수외국어(중동지역)계열",
    "중국언어문화학부", "중국외교통상학부", "중국학대학", "일본언어문화학부", "융합일본지역학부", "일본학대학",
    "정치외교학과", "행정학과", "미디어커뮤니케이션학부", "사회과학대학",
    "국제통상학과", "경제학부", "상경대학", "경영학부", "경영대학",
    "영어교육과", "프랑스어교육과", "독일어교육과", "한국어교육과", "중국어교육과",
    "국제학부", "Language&Diplomacy학부", "Language&Trade학부",
    "Language&AI융합학부", "SocialScience&AI융합학부", "자유전공학부(서울)", "자유전공학부",
    "KFL학부", "AI데이터융합학부", "Finance&AI융합학부", "글로벌자유전공학부(서울)",
}


def is_hufs_seoul(dept: str) -> bool:
    d_norm = re.sub(r"\s+", "", dept).replace("・", "·").replace("‧", "·").replace(".", "·")
    if "(글로벌)" in d_norm or "글로벌캠퍼스" in d_norm:
        return False
    if "(서울)" in d_norm:
        return True
    global_only = [
        "그리스", "불가리아", "루마니아", "체코", "슬로바키아", "폴란드", "헝가리", "세르비아", "크로아티아",
        "우크라이나", "중앙아시아", "아프리카", "브라질", "인도네시아", "바이오메디컬", "반도체전자",
        "생명공학", "수학과", "통계학과", "전자물리", "환경학과", "화학과", "컴퓨터공학", "정보통신공학",
        "산업경영공학", "기후변화융합", "글로벌스포츠", "디지털콘텐츠", "국제금융", "GlobalBusiness",
        "언어인지과학", "철학과", "사학과", "한국학과", "국제경영", "지식콘텐츠", "투어리즘", "국제스포츠",
    ]
    if any(g in d_norm for g in global_only):
        return False
    return True


def _dept_merge_key(univ: str, dept: str) -> str:
    std_d, _ = normalize_dept(univ, dept)
    k = re.sub(r"[\s·.,\-/()\[\]]", "", std_d)
    # Remove trailing 전형/전공 tags if exact match needs fallback
    return k.lower()


def _dept_loose_key(univ: str, dept: str) -> str:
    std_d, _ = normalize_dept(univ, dept)
    # Strip parenthetical detail like 국어국문학부(국어국문학) -> 국어국문학부
    base = re.sub(r"\([^)]*\)", "", std_d)
    base = re.sub(r"[\s·.,\-/\[\]]", "", base).lower()
    if univ == "한국외대":
        base = base.replace("학과", "어과") if base.endswith("학과") and not base.endswith(("교육과", "융합과", "통상과")) else base
        base = base.replace("어과", "")
    return base


def canonical_susi_adm(univ: str, kind: str, adm: str) -> str:
    s = re.sub(r"[\s·\-:()\[\]]", "", adm).replace("전형", "").replace("계약학과", "")
    if univ == "한양대" and kind == "교과" and "지역균형발전" in s:
        return "학생부교과추천형"
    if univ == "한양대" and kind == "종합" and "일반" in s:
        return "학생부종합서류형"
    if univ == "동국대" and kind == "교과" and "학교장추천" in s:
        return "학교장추천인재"
    if univ == "동국대" and kind == "종합":
        if "소프트웨어" in s:
            return "dodream소프트웨어"
        if "dodream" in s.lower():
            return "dodream"
    if univ == "한국외대":
        if "면접형" in s:
            return "학생부종합면접형"
        if "서류형" in s:
            return "학생부종합서류형"
        if "학교장추천" in s:
            return "학생부교과학교장추천"
    if univ == "중앙대":
        if "융합형" in s:
            return "cau융합형인재"
        if "탐구형" in s:
            return "cau탐구형인재"
        if "지역균형" in s:
            return "학생부교과지역균형"
    return s.lower()


def canonical_jeongsi_adm(univ: str, gun: str, adm: str) -> str:
    s = re.sub(r"[\s·\-:()\[\]]", "", adm)
    if any(sp in s for sp in ["체육", "조소", "미술", "디자인", "스포츠", "실기", "국제계열", "사범계열"]):
        if "사범" in s:
            return f"{gun}_사범"
        if "국제" in s:
            return f"{gun}_국제"
        return f"{gun}_예체능_{s}"
    if "교과우수" in s:
        return f"{gun}_교과우수"
    return f"{gun}_일반"


def merge_susi_rows(
    univ: str, adiga_rows: List[Dict[str, Any]], official_rows: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    # Index adiga rows by (yr, kind, canon_adm, dept_key)
    merged: List[Dict[str, Any]] = [dict(r) for r in adiga_rows]
    idx_strict: Dict[Tuple, int] = {}
    idx_loose: Dict[Tuple, int] = {}
    for i, r in enumerate(merged):
        k_adm = canonical_susi_adm(univ, r["전형유형"], r["세부전형명"])
        idx_strict[(r["학년도"], r["전형유형"], k_adm, _dept_merge_key(univ, r["모집단위(학과)"]))] = i
        idx_loose.setdefault((r["학년도"], r["전형유형"], k_adm, _dept_loose_key(univ, r["모집단위(학과)"])), i)

    matched = 0
    off_only = 0
    for off in official_rows:
        k_adm = canonical_susi_adm(univ, off["전형유형"], off["세부전형명"])
        k1 = (off["학년도"], off["전형유형"], k_adm, _dept_merge_key(univ, off["모집단위(학과)"]))
        k2 = (off["학년도"], off["전형유형"], k_adm, _dept_loose_key(univ, off["모집단위(학과)"]))
        hit_i = idx_strict.get(k1)
        if hit_i is None:
            hit_i = idx_loose.get(k2)
        if hit_i is not None:
            matched += 1
            base = merged[hit_i]
            # Official-First override for fields present in official PDF
            priority_cols = [
                "모집인원", "지원인원", "경쟁률", "충원합격순위",
                "최종등록자_50%컷(9등급)", "최종등록자_70%컷(9등급)",
                "평균등급", "최초합격컷", "실질경쟁률", "수능최저충족률(%)",
                "충원율(%)", "학생부환산점수_50%컷", "학생부환산점수_70%컷", "최저등급(입학처)",
            ]
            for c in priority_cols:
                if off.get(c) not in (None, ""):
                    base[c] = off[c]
            base["출처구분"] = "입학처+어디가"
            if off.get("원본URL_또는_파일명") and off["원본URL_또는_파일명"] not in str(base.get("원본URL_또는_파일명", "")):
                base["원본URL_또는_파일명"] = f"{off['원본URL_또는_파일명']} + {base.get('원본URL_또는_파일명', '')}"
            notes = [n for n in [clean_str(off.get("비고")), clean_str(base.get("비고"))] if n]
            base["비고"] = " | ".join(dict.fromkeys(notes))
        else:
            off_only += 1
            merged.append(dict(off))

    return merged, {"matched": matched, "official_only": off_only, "adiga_only": len(adiga_rows) - matched}


def merge_jeongsi_rows(
    univ: str, adiga_rows: List[Dict[str, Any]], official_rows: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    merged: List[Dict[str, Any]] = [dict(r) for r in adiga_rows]
    idx_strict: Dict[Tuple, int] = {}
    idx_loose: Dict[Tuple, int] = {}
    idx_gun_dept: Dict[Tuple, int] = {}
    for i, r in enumerate(merged):
        k_adm = canonical_jeongsi_adm(univ, r["모집군"], r["세부전형명"])
        dk = _dept_merge_key(univ, r["모집단위(학과)"])
        lk = _dept_loose_key(univ, r["모집단위(학과)"])
        idx_strict[(r["학년도"], r["모집군"], k_adm, dk)] = i
        idx_loose.setdefault((r["학년도"], r["모집군"], k_adm, lk), i)
        idx_gun_dept.setdefault((r["학년도"], r["모집군"], dk), i)

    matched = 0
    off_only = 0
    for off in official_rows:
        k_adm = canonical_jeongsi_adm(univ, off["모집군"], off["세부전형명"])
        dk = _dept_merge_key(univ, off["모집단위(학과)"])
        lk = _dept_loose_key(univ, off["모집단위(학과)"])
        hit_i = idx_strict.get((off["학년도"], off["모집군"], k_adm, dk))
        if hit_i is None:
            hit_i = idx_loose.get((off["학년도"], off["모집군"], k_adm, lk))
        if hit_i is None and "_일반" in k_adm:
            hit_i = idx_gun_dept.get((off["학년도"], off["모집군"], dk))
        if hit_i is not None:
            matched += 1
            base = merged[hit_i]
            priority_cols = [
                "모집인원", "지원인원", "경쟁률", "충원합격순위",
                "대학환산점수_만점기준", "대학환산점수_50%컷", "대학환산점수_70%컷",
                "국수탐_평균백분위_50%컷", "국수탐_평균백분위_70%컷", "영어_평균등급",
                "국어_50%컷", "수학_50%컷", "탐구_50%컷", "영어_50%컷", "한국사_50%컷",
                "국어_70%컷", "수학_70%컷", "탐구_70%컷", "영어_70%컷", "한국사_70%컷",
                "입학처_백분위기준", "입학처_국어", "입학처_수학", "입학처_탐구",
                "입학처_평균백분위", "입학처_영어등급", "입학처_표준편차",
            ]
            for c in priority_cols:
                if off.get(c) not in (None, ""):
                    base[c] = off[c]
            base["출처구분"] = "입학처+어디가"
            if off.get("원본URL_또는_파일명") and off["원본URL_또는_파일명"] not in str(base.get("원본URL_또는_파일명", "")):
                base["원본URL_또는_파일명"] = f"{off['원본URL_또는_파일명']} + {base.get('원본URL_또는_파일명', '')}"
            notes = [n for n in [clean_str(off.get("비고")), clean_str(base.get("비고"))] if n]
            base["비고"] = " | ".join(dict.fromkeys(notes))
        else:
            off_only += 1
            merged.append(dict(off))

    return merged, {"matched": matched, "official_only": off_only, "adiga_only": len(adiga_rows) - matched}


def build_2028_reform_json() -> List[Dict[str, str]]:
    """13개 대학 공식 2028학년도 대학입학전형 시행계획 원문 PDF 기반 7컬럼 구조화"""
    data = [
        {
            "대학명": "서울대",
            "수시_교과전형_5등급제반영및정성평가여부": "학생부교과전형 미운영 (수시 전 전형 학생부종합전형 정성평가)",
            "수시_학종_주요변화(면접/수능최저등)": "정시 지역균형 폐지→수시 지역균형 확대(고교별 추천 2명→3명, 자사고·외고·국제고·과학고·영재고 지원 배제, 수능최저 미적용). 일반전형 면접을 '분석적 주제토론 / 심층적 문제해결 / 융합적 과제수행' 3유형으로 개편",
            "정시_학생부반영여부및비율": "정시 일반전형 2단계 교과역량평가 40점(40%) 반영 확대 (1단계 수능 100% 3배수 → 2단계 수능 60점 + 교과역량평가 40점; 의·수의는 수능 60 + 교과역량 20 + 적성·인성면접 20)",
            "정시_통합수능_영역별반영특징": "1단계는 국·수·영·한·탐(사·과 평균) 등급 환산합(1등급 10점~9등급 2점). 2단계는 백분위 활용(인문 국100:수120:사50:과30 / 자연 국100:수120:사30:과50 / 학부대학·간호 국100:수120:사40:과40, 영어 2등급 -0.5점 차등감점)",
            "2029학년도_현고1_준비포인트": "일반고 최상위권은 수시 지균(특목·자사 배제, 수능최저 없음) 기회 확대. 정시 지망생도 2단계 교과역량평가 40점(A+~C) 비중이 크므로 전공 연계 심화 선택과목 이수 및 세특 관리 필수",
            "출처URL_및_발표시점": "서울대 입학본부 2028 시행계획 PDF (2026.04) | https://admission.snu.ac.kr/undergraduate/notice?md=v&bbsidx=168854 | raw_data/서울대/2028_시행계획.pdf",
        },
        {
            "대학명": "연세대",
            "수시_교과전형_5등급제반영및정성평가여부": "추천형 일괄합산(교과100)→단계별 전형 변경, 교과 정량평가 외 학생부 종합평가(서류평가) 추가 반영",
            "수시_학종_주요변화(면접/수능최저등)": "활동우수형+국제형 통합→'종합인재형'(1,015명, 2단계 서류70+면접30+수능최저) 및 '탐구인재형'(399명, 서류60+면접40) 신설·재편. 논술전형 전 모집단위 수능최저 신설(국수 포함 3합6, 영3, 한4 / 약학 3합5)",
            "정시_학생부반영여부및비율": "정시 일반전형 기존 학생부 정량평가(교과·출결 50점) 폐지 → 학생부 종합평가(서류평가 100점, 10%) 신설 (수능 900 + 서류 100 = 1,000점; 의예과는 2단계 수능850+서류100+면접50)",
            "정시_통합수능_영역별반영특징": "탐구영역 가산점 폐지. 유형Ⅰ(인문) 국300·수200·영100·사200·과100 / 유형Ⅱ(자연) 국200·수300·영100·사100·과200 / 유형Ⅲ(국제·통합) 국200·수200·영100·사100·과100 (국제계열 면접 폐지·일반 통합)",
            "2029학년도_현고1_준비포인트": "5등급제 내신 1등급 변별력 보완을 위해 교과(추천형)·정시 일반 모두 학생부 서류평가 전면 도입. 논술전형 수능최저 신설로 정시·수능 경쟁력 동시 확보 필수",
            "출처URL_및_발표시점": "연세대 입학처 2028 시행계획 PDF (2026.04) | https://www2.yonsei.ac.kr/entrance/plan/2028_plan.pdf | raw_data/연세대/2028_시행계획.pdf",
        },
        {
            "대학명": "고려대",
            "수시_교과전형_5등급제반영및정성평가여부": "학교추천전형 교과 80% + 서류 20%로 서류 비중 확대(기존 90+10). 5등급 석차등급/성취도(A~E: 100/95/83/67/55) 반영. 인문·자연 수능최저 폐지(의학과만 4합5), 학업우수전형과 중복지원 허용",
            "수시_학종_주요변화(면접/수능최저등)": "학업우수전형(823명) 일괄→단계별(1단계 서류5배수, 2단계 서류80+면접20) 면접 신설 및 수능최저 완화(4합8→4합9, 탐구 상위1). 계열적합전형은 면접 폐지→서류 100% 일괄선발 전환",
            "정시_학생부반영여부및비율": "수능 일반전형은 수능 100% 유지. 수능 교과우수전형(수능 80% + 교과 20%)은 지원자격을 당해연도 졸업예정자(고3 재학생)로 제한",
            "정시_통합수능_영역별반영특징": "일반전형: 국·수·탐 표준점수 반영(탐구 변환표준점수→표준점수 변경), 자연 국200·수240·탐200 / 인문 국200·수200·탐160, 영어 2등급 -1점/3등급 -3점 감점. 교과우수전형은 국·수·탐 백분위 반영",
            "2029학년도_현고1_준비포인트": "학교추천전형 수능최저 폐지+학업우수 중복지원 허용으로 고3 내신 우수자 수시 카드 2장 동시 활용 가능. 정시 일반은 탐구 표준점수 직접 반영으로 사·과탐 표준점수 유불리 주시 필요",
            "출처URL_및_발표시점": "고려대 인재발굴처 2028 시행계획 PDF (2026.04) | https://oku.korea.ac.kr/oku/cms/FR_CON/index.do?MENU_ID=750 | raw_data/고려대/2028_시행계획.pdf",
        },
        {
            "대학명": "서강대",
            "수시_교과전형_5등급제반영및정성평가여부": "지역균형(180명) 고교별 추천인원 제한 폐지(20명→제한없음). 정량 100% 유지하되 교과 90%(석차등급 80%+성취도 10%) + 출결 10% 반영. 수능최저 3개 각 3등급 이내",
            "수시_학종_주요변화(면접/수능최저등)": "일반Ⅰ(497명, 서류100, 최저없음) 외 '일반Ⅱ'(74명, 서류100, 수능최저 3합7·탐구1 신설) 이원화. 논술(일반)은 논술100→논술80+교과10+출결10으로 변경",
            "정시_학생부반영여부및비율": "정시 일반(나군 439명·다군 95명)은 수능 100% 유지. 정시 나군 '수능(지역균형)' 90명 신설(고3 재학생·학교장추천, 수능 80% + 교과 정량 10% + 출결 10%)",
            "정시_통합수능_영역별반영특징": "정시 일반 국어·수학 가중치 강화 및 탐구 비중 축소(국1.1/수1.3/탐0.6 → 국1.2/수1.4/탐0.4). 신설 정시 지역균형은 수능 전 영역 백분위 반영",
            "2029학년도_현고1_준비포인트": "정시 일반은 수학(1.4)·국어(1.2) 고비중으로 통합수능 수학 강점 학생에게 극도로 유리. 고3 재학생은 신설 정시 지역균형(백분위+교과/출결 20%) 및 학종 일반Ⅱ(최저3합7) 전략적 활용",
            "출처URL_및_발표시점": "서강대 입학처 2028 시행계획 PDF (2026.04.30) | https://admission.sogang.ac.kr/enter/html/counsel/noticeView.asp?idx=28940 | raw_data/서강대/2028_시행계획.pdf",
        },
        {
            "대학명": "성균관대",
            "수시_교과전형_5등급제반영및정성평가여부": "추천인재(415명) 지원자격 고3 졸업예정자 제한. 정량 70%(공통과목 35+선택과목 35 분리계산) + 정성평가 30%(기존 80+20에서 정성 확대). 수능최저 적용(사·과 2과목 등급 분리 적용)",
            "수시_학종_주요변화(면접/수능최저등)": "서류형 융합인재(325명, 수능최저○) / 탐구인재(568명, 최저×), 면접형 성균인재(222명, 2단계 서류70+면접30)를 사회과학·공학계열까지 확대. 과학인재(155명) 운영",
            "정시_학생부반영여부및비율": "정시 수능위주(일반형 1,307명, 특화형 150명)는 수능 100% 유지. 별도 정시 학생부종합(서류형) 융합인재 40명(학생부 100%, 수능최저 적용) 운영",
            "정시_통합수능_영역별반영특징": "정시 수능위주 '일반형(전 영역)'과 '특화형(150명: 인문·사회 국어+탐구 특화 / 자연·공학 수학+탐구 특화)' 분리 선발 신설. 학폭 1호 10% 감점, 2~9호 총점 0점 처리",
            "2029학년도_현고1_준비포인트": "추천인재의 정성평가 30% 확대 및 공통·선택과목 분리 반영으로 2~3학년 선택과목 성취도 관리 중요. 정시 특화형(국+탐 또는 수+탐) 신설로 특정 영역 강점 수험생 지원 전략 다변화",
            "출처URL_및_발표시점": "성균관대 입학처 2028 시행계획 PDF (2026.04.30) | https://admission.skku.edu/admission/html/ipsi/noticeView.html?idx=59465 | raw_data/성균관대/2028_시행계획.pdf",
        },
        {
            "대학명": "한양대",
            "수시_교과전형_5등급제반영및정성평가여부": "학생부교과(추천형) 교과 정량 60% + 학생부종합평가(정성) 40% 반영(고3 재학생 등 지원자격 제한 및 수능최저 적용)",
            "수시_학종_주요변화(면접/수능최저등)": "기존 학생부종합(서류형 481명) 폐지 → 학생부종합(추천형 291명)을 '학생부종합(학업형)'(811명, 종합평가 100%)으로 확대 개편. 자연·상경·인터칼리지는 수학 포함 3합7 수능최저 적용, 면접형은 2단계(1단계70+면접30)",
            "정시_학생부반영여부및비율": "정시 일반전형(가·나·다군) 수능 중심 반영 및 컴퓨터소프트웨어학부·파이낸스경영학과 나군→다군 이동 (raw_data/한양대/2028_시행계획.pdf p.7 참조)",
            "정시_통합수능_영역별반영특징": "통합형 수능 도입에 따라 자연·인문·상경·영화 계열별 유형 A(국/수 우수순 35·30, 영10, 탐25 2과목) / 유형 B(우수순 40·35, 영10, 탐15 2과목) 이원 반영",
            "2029학년도_현고1_준비포인트": "교과 추천형 정성평가 40% 비중과 학종 학업형(811명)의 수학 포함 3합7 수능최저 신설이 핵심. 세특 역량과 수능 수학·탐구 균형 대비 필수",
            "출처URL_및_발표시점": "한양대 입학처 2028 신입학 전형계획 PDF (2026.06.18) | https://go.hanyang.ac.kr/web/search/search_list.do?keyword=2028 | raw_data/한양대/2028_시행계획.pdf",
        },
        {
            "대학명": "중앙대",
            "수시_교과전형_5등급제반영및정성평가여부": "지역균형전형(505명) 내신 5등급제 하에서도 정량 100%(교과 90% + 출결 10%) 유지, 수능최저 서울 전체 3합7(한4) / 약학부 4합5 적용",
            "수시_학종_주요변화(면접/수능최저등)": "학종 3트랙 전면 개편(CAU FORMULA 2028): ① 탐구하는 학종(Core, 499명, 면접40%, 최저×) ② 모두의 학종(All, 면접40%, 최저×) ③ 최저있는 학종(Up, 서류100%·의학부 면접, 수능최저○). 논술은 모두의 논술·재학생 논술 이원화",
            "정시_학생부반영여부및비율": "정시 이원화: '수능(수능89)'(수능 89% + 출결 11%) 및 신설 '수능(수능67)'(수능 67% + 서류평가 33%) 병행 운영",
            "정시_통합수능_영역별반영특징": "선택과목 폐지·통합수능 체제에 맞춰 계열별 영역 반영비율 개편 및 영어 2등급 누적비율 연동 감점 기준 정비 (raw_data/중앙대/2028_시행계획.pdf 참조)",
            "2029학년도_현고1_준비포인트": "교과 지역균형 정량 100%(교과90+출결10) 유지로 5등급제 내신 1등급대 최상위권에 유리. 정시 수능67(서류33%) 신설로 정시 지망생도 학생부 세특 관리 필요",
            "출처URL_및_발표시점": "중앙대 입학처 2028 시행계획 PDF (CAU FORMULA 2028, 2026.07.27) | https://admission.cau.ac.kr/main.do | raw_data/중앙대/2028_시행계획.pdf",
        },
        {
            "대학명": "경희대",
            "수시_교과전형_5등급제반영및정성평가여부": "지역균형전형 교과 56% + 비교과(출결·봉사) 14% + 교과종합평가(정성) 30% 구조 유지, 수능최저 적용",
            "수시_학종_주요변화(면접/수능최저등)": "학생부종합전형(네오르네상스 등)을 면접형·서류형으로 이원화 및 수능최저 적용 트랙 정비",
            "정시_학생부반영여부및비율": "정시 일반전형을 '수능형(수능 100%)'과 '수능·학생부형(수능 90% + 교과·출결·봉사 10%)'으로 이원화 신설. 자연계열 수학·과학 권장 이수학점 충족 시 최대 8점 가산",
            "정시_통합수능_영역별반영특징": "통합형 수능 반영 및 자연계열 고교 수학·과학 과목 이수 연계 가산점 도입",
            "2029학년도_현고1_준비포인트": "자연계열 정시 지망생이라도 '수능·학생부형' 수학·과학 이수 가산점(최대 8점)을 놓치지 않도록 고교학점제 권장 과목 이수 계획 수립 필수",
            "출처URL_및_발표시점": "경희대 입학처 2028 시행계획 PDF (2026.04.29) | https://iphak.khu.ac.kr/main.do | raw_data/경희대/2028_시행계획.pdf",
        },
        {
            "대학명": "한국외대",
            "수시_교과전형_5등급제반영및정성평가여부": "학교장추천전형(375명) 교과 100%→학생부 교과 70% + 서류(교과종합평가) 30% 변경. 원점수 환산 미적용·석차등급 반영, 추천인원 제한 폐지, 졸업예정자 제한, 수능최저 적용, 학폭 기재 시 지원불가",
            "수시_학종_주요변화(면접/수능최저등)": "학생부종합(서류형, 464명) 수능최저학력기준 신설. 면접형(601명, 1단계 서류3배수→2단계 서류50+면접50, 최저×) 및 SW인재(34명, 서류100, 최저×) 유지. 논술(449명) 논술 100%+수능최저",
            "정시_학생부반영여부및비율": "정시 수능(일반전형, 1,367명) 수능 100% 유지 (학생부 미반영, 학폭 조치사항 호수별 감점)",
            "정시_통합수능_영역별반영특징": "통합수능 영역별 반영방법 및 반영비율 변경, 탐구영역 상위 1과목 반영 기조 적용 (세부 모집단위별 비율은 raw_data/한국외대/2028_시행계획.pdf 참조)",
            "2029학년도_현고1_준비포인트": "학교장추천 서류 30% 신설 및 학종 서류형 수능최저 도입으로 내신+세특+수능 3박자 요구. 반면 정시 일반은 수능 100% 유지로 내신 불리 학생의 정시 역전 루트 확보",
            "출처URL_및_발표시점": "한국외대 입학처 2028 시행계획 PDF (2026.04) | https://adms.hufs.ac.kr/cms/FrCon/index.do?MENU_ID=380 | raw_data/한국외대/2028_시행계획.pdf",
        },
        {
            "대학명": "서울시립대",
            "수시_교과전형_5등급제반영및정성평가여부": "지역균형선발전형(346명 확대) 학생부 교과 60% + 서류평가 40%(기존 교과80+교과정성20에서 서류 대폭 확대). 추천인원 제한 폐지, 졸업예정자 제한, 수능최저 적용",
            "수시_학종_주요변화(면접/수능최저등)": "학생부종합전형Ⅱ(서류형, 99명) 폐지 → 면접형 단일 학종(424명, 1단계 서류3배수→2단계 서류50+면접50, 수능최저×)으로 통합. 논술전형(86명) 논술80+교과20→논술 100% + 수능최저 신설",
            "정시_학생부반영여부및비율": "정시 일반전형(인문·자연) 기존 수능 100% → 수능 80% + 학생부교과 18% + 출결 2%로 학생부 정량 반영(20%) 전면 도입",
            "정시_통합수능_영역별반영특징": "영어·한국사 등급별 점수부여, 인문Ⅰ(국35·수35·탐30, 800점 만점) / 인문Ⅱ(국40·수25·탐35) 등 탐구 비중 확대(기존 사·과탐 2과목 선택 3% 가산 구조 개편)",
            "2029학년도_현고1_준비포인트": "정시에도 교과 18%+출결 2%가 직접 반영되므로 정시 준비생도 내신·출결 방치 절대 금지. 수시 교과는 서류 40% 확대, 논술은 수능최저 신설에 맞춘 전략 수정 필수",
            "출처URL_및_발표시점": "서울시립대 입학처 2028 시행계획 PDF (2026.04.29) | https://admission.uos.ac.kr/admissionNew/noticeBoard/view.do?seq=1300&list_id=OB1 | raw_data/서울시립대/2028_시행계획.pdf",
        },
        {
            "대학명": "건국대",
            "수시_교과전형_5등급제반영및정성평가여부": "KU지역균형(346명) 학생부 교과정량 70% + 교과정성 30% 유지. 2028학년도 수능최저학력기준 신설(인문·자연: 한·국·수·영·탐(상위1) 5개 중 3합8 / 수의예 3합4)",
            "수시_학종_주요변화(면접/수능최저등)": "KU자기추천(920명, +17명 확대) 중심 운영, 논술전형명 'KU논술'(328명)로 변경. 학사구조 개편으로 컴퓨터공학부→인공지능학과(50명)+컴퓨터공학과(70명) 분리",
            "정시_학생부반영여부및비율": "수능(KU일반) 학과/학부는 수능 100% 유지. 단, '단과대학 자유전공학부'에 한해 수능 90% + 학생부(교과정성) 10% 신설 도입",
            "정시_통합수능_영역별반영특징": "정시 일반(1,072명) 및 실기(247명) 분리 운영, 통합수능 반영방법 적용 (세부 영역별 반영비율은 raw_data/건국대/2028_시행계획.pdf p.48 참조)",
            "2029학년도_현고1_준비포인트": "KU지역균형 수능최저 신설(한국사 포함 5개 중 3합8)로 한국사 1등급 활용 시 실질 부담 완화. 정시 일반 학과는 수능 100% 유지, 단과대 자유전공 지망 시 교과정성 10% 대비 필요",
            "출처URL_및_발표시점": "건국대 입학처 2028 시행계획 PDF (2026.04.13 구조개편 반영) | https://admission.konkuk.ac.kr/bbs/admission/6282/1201658/artclView.do | raw_data/건국대/2028_시행계획.pdf",
        },
        {
            "대학명": "동국대",
            "수시_교과전형_5등급제반영및정성평가여부": "학교장추천인재 추천인원 제한 폐지, 학생부교과 70% + 교과 관련 영역 서류종합평가 30% 반영, 수능최저 미적용",
            "수시_학종_주요변화(면접/수능최저등)": "Do Dream(894명, 1단계 서류100%→2단계 서류+면접, 수능최저×) 중심 유지. 논술전형 모집 확대 및 경찰행정학부 등 일부 수능최저 완화",
            "정시_학생부반영여부및비율": "정시 일반전형 전 모집군에서 수능 80% + 학생부평가(정성) 20% 전면 도입 (성취도·상대등급 연계 2차원 매트릭스 평가 적용)",
            "정시_통합수능_영역별반영특징": "정시 수능 80% + 학생부 20% 체제 전환 및 통합수능 영역별 반영방법 개편 (세부 비율은 raw_data/동국대/2028_시행계획.pdf 참조)",
            "2029학년도_현고1_준비포인트": "정시 전 모집군에 학생부 정성평가 20%가 전면 도입되므로 정시파도 성취도(A) 및 세특 관리가 필수. 수시 학교장추천인재는 수능최저 없이 교과70+서류30으로 승부",
            "출처URL_및_발표시점": "동국대 입학처 2028 시행계획 PDF (2026.04) | https://ipsi.dongguk.edu/admission/html/counsel/noticeView.asp?BOARD_IDX=37098 | raw_data/동국대/2028_시행계획.pdf",
        },
        {
            "대학명": "홍익대",
            "수시_교과전형_5등급제반영및정성평가여부": "학교장추천자전형 모집 확대(307→420명) 및 고교 추천인원 제한 폐지(10명→제한없음), 고3 재학생 제한. 교과 100%→교과 95%(성취도 A~E + 5등급 석차등급) + 비교과(출결) 5% 변경",
            "수시_학종_주요변화(면접/수능최저등)": "학생부종합 '학교생활우수자(면접형)' 신설(캠퍼스자율전공 인문·자연, 1단계 서류5배수→2단계 서류50+면접50, 수능최저×). 논술전형 교과 반영지표를 석차등급→성취도(A~E)로 변경",
            "정시_학생부반영여부및비율": "정시 수능우수자전형 다군(인문·자연) 기존 수능 100% → 수능 90% + 학생부교과 정량평가 10% 도입",
            "정시_통합수능_영역별반영특징": "자연계열·캠퍼스자율전공(자연) 미적분/기하·과탐 3% 가산 폐지. 인문(국30·수30·사15·과10·영15) / 자연(국20·수35·사10·과20·영15)으로 사·과탐 별도 배분",
            "2029학년도_현고1_준비포인트": "정시 다군 교과 10% 반영 및 자연계 수학(35%)·과탐(20%)+사탐(10%) 분리 반영 주의. 수시 논술은 내신 성취도(A~E)만 반영하므로 등급보다 성취도 A 확보가 유리",
            "출처URL_및_발표시점": "홍익대 입학처 2028 시행계획 PDF (2026.07.09 수정) | https://www.hongik.ac.kr/kr/admission/notice-admission.do?mode=view&articleNo=151353 | raw_data/홍익대/2028_시행계획.pdf",
        },
    ]
    return data


def run_all():
    max_sc_path = RAW_DIR / "_adiga" / "jeongsi_max_scores.json"
    max_scores_map = json.loads(max_sc_path.read_text(encoding="utf-8")) if max_sc_path.exists() else {}

    off_susi_all, off_jeongsi_all, extra_all = parse_all_official()
    off_susi_by_u: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    off_jeongsi_by_u: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in off_susi_all:
        if r["대학명"] == "한국외대" and not is_hufs_seoul(r["모집단위(학과)"]):
            continue
        off_susi_by_u[r["대학명"]].append(r)
    for r in off_jeongsi_all:
        if r["대학명"] == "한국외대" and not is_hufs_seoul(r["모집단위(학과)"]):
            continue
        off_jeongsi_by_u[r["대학명"]].append(r)
    extra_all = [
        e for e in extra_all
        if not (e["대학명"] == "한국외대" and not is_hufs_seoul(e["모집단위(학과)"]))
    ]

    log_data: Dict[str, Any] = {
        "universities": {},
        "dept_mappings": [
            {"대학명": "서울대", "원모집단위명": "첨단융합학부", "표준모집단위명": "첨단융합학부", "변동구분": "2024 신설", "비고": "통합 첨단분야 신설 모집단위"},
            {"대학명": "고려대", "원모집단위명": "학부대학", "표준모집단위명": "학부대학", "변동구분": "2025 신설(무전공)", "비고": "자유전공 유형1"},
            {"대학명": "서강대", "원모집단위명": "인문학기반자유전공학부 / AI기반자유전공학부 / SCIENCE기반자유전공학부", "표준모집단위명": "각 자유전공학부", "변동구분": "2025 신설(무전공)", "비고": "2024 미개설, 2025~2026 추이 별도 관리"},
            {"대학명": "성균관대", "원모집단위명": "자유전공계열", "표준모집단위명": "자유전공계열", "변동구분": "2025 신설(무전공)", "비고": "2028 전자전기→전자전기정보, 소프트웨어→컴퓨터공학 명칭변경 예정"},
            {"대학명": "한양대", "원모집단위명": "한양인터칼리지학부", "표준모집단위명": "한양인터칼리지학부", "변동구분": "2025 신설(무전공)", "비고": "2025 신설 자유전공"},
            {"대학명": "건국대", "원모집단위명": "KU자유전공학부", "표준모집단위명": "KU자유전공학부", "변동구분": "2025 신설(무전공)", "비고": "2028 컴퓨터공학부→인공지능학과+컴퓨터공학과 분리 예정"},
            {"대학명": "동국대", "원모집단위명": "열린전공학부(인문/자연) / 문화재학과→문화유산학과", "표준모집단위명": "열린전공학부(인문/자연) / 문화유산학과", "변동구분": "2025 신설·명칭변경", "비고": "2024 문화재학과를 2025~2026 문화유산학과로 3개년 연결"},
            {"대학명": "서울시립대", "원모집단위명": "자유전공학부(인문/자연)", "표준모집단위명": "자유전공학부(인문/자연)", "변동구분": "2025 신설(무전공)", "비고": "2025 신설 무전공"},
            {"대학명": "한국외대", "원모집단위명": "자유전공학부(서울)", "표준모집단위명": "자유전공학부(서울)", "변동구분": "2025 신설(무전공)", "비고": "서울 본캠퍼스 필터 적용(글로벌캠퍼스 제외)"},
            {"대학명": "전대학 공통", "원모집단위명": "가운데점(ㆍ/・/∙) 및 전각괄호 혼용", "표준모집단위명": "반각 괄호·표준 가운데점(·) 통일", "변동구분": "표기 표준화", "비고": "3개년 동일 학과 매칭 왜곡 방지"},
            {"대학명": "고려대", "원모집단위명": "학생부교과-학교추천(24) vs 학생부교과:학교추천(25~26)", "표준모집단위명": "시뮬레이터 전형명 정규화", "변동구분": "전형명 구분자 통일", "비고": "원본 시트 원문 보존, 시뮬레이터 3개년 자동 연결"},
        ],
        "sampling_checks": [],
    }

    univ_urls = {
        "서울대": "https://admission.snu.ac.kr / https://www.adiga.kr",
        "연세대": "https://admission.yonsei.ac.kr / https://www.adiga.kr",
        "고려대": "https://oku.korea.ac.kr / https://www.adiga.kr",
        "서강대": "https://admission.sogang.ac.kr / https://www.adiga.kr",
        "성균관대": "https://admission.skku.edu / https://www.adiga.kr",
        "한양대": "https://go.hanyang.ac.kr / https://www.adiga.kr",
        "중앙대": "https://admission.cau.ac.kr / https://www.adiga.kr",
        "경희대": "https://iphak.khu.ac.kr / https://www.adiga.kr",
        "한국외대": "https://adms.hufs.ac.kr / https://www.adiga.kr",
        "서울시립대": "https://admission.uos.ac.kr / https://www.adiga.kr",
        "건국대": "https://admission.konkuk.ac.kr / https://www.adiga.kr",
        "동국대": "https://ipsi.dongguk.edu / https://www.adiga.kr",
        "홍익대": "https://www.hongik.ac.kr/kr/admission/ / https://www.adiga.kr",
    }

    summary_stats = []
    for u in ALL_UNIVS:
        adiga_susi: List[Dict[str, Any]] = []
        adiga_jeongsi: List[Dict[str, Any]] = []
        for yr in [2026, 2025, 2024]:
            for kind in ["종합", "교과"]:
                p = RAW_DIR / u / f"adiga_{yr}_{kind}.html"
                if p.exists():
                    r_list, _ = parse_adiga_susi_html(u, yr, kind, p)
                    if u == "한국외대":
                        r_list = [r for r in r_list if is_hufs_seoul(r["모집단위(학과)"])]
                    adiga_susi.extend(r_list)
            pj = RAW_DIR / u / f"adiga_{yr}_정시.html"
            if pj.exists():
                rj_list, _ = parse_adiga_jeongsi_html(u, yr, pj)
                if u == "한국외대":
                    rj_list = [r for r in rj_list if is_hufs_seoul(r["모집단위(학과)"])]
                yr_ms = max_scores_map.get(u, {}).get(str(yr), {})
                for r in rj_list:
                    ms = yr_ms.get(r["세부전형명"])
                    if not ms and yr_ms:
                        for k_adm, v_ms in yr_ms.items():
                            if "일반" in k_adm and "일반" in r["세부전형명"]:
                                ms = v_ms
                                break
                    if ms:
                        r["대학환산점수_만점기준"] = parse_float(ms)
                adiga_jeongsi.extend(rj_list)

        susi_rows, s_merge = merge_susi_rows(u, adiga_susi, off_susi_by_u.get(u, []))
        jeongsi_rows, j_merge = merge_jeongsi_rows(u, adiga_jeongsi, off_jeongsi_by_u.get(u, []))

        save_checkpoint_csv(u, "수시", susi_rows)
        save_checkpoint_csv(u, "정시", jeongsi_rows)

        raw_files = sorted([f.name for f in (RAW_DIR / u).iterdir() if f.is_file()])
        has_2028_pdf = (RAW_DIR / u / "2028_시행계획.pdf").exists()

        off_s_cnt = sum(1 for r in susi_rows if "입학처" in str(r.get("출처구분", "")))
        off_j_cnt = sum(1 for r in jeongsi_rows if "입학처" in str(r.get("출처구분", "")))
        tot_cnt = len(susi_rows) + len(jeongsi_rows)
        off_pct = round(((off_s_cnt + off_j_cnt) / tot_cnt * 100.0), 1) if tot_cnt else 0.0
        subj_cnt = sum(
            1 for r in jeongsi_rows
            if r.get("국어_70%컷") is not None or r.get("입학처_국어") is not None
        )
        u_extra_cnt = sum(1 for e in extra_all if e["대학명"] == u)

        notes = []
        if off_s_cnt or off_j_cnt:
            notes.append(f"입학처 공식 반영 {off_s_cnt + off_j_cnt}건({off_pct}%) + 어디가 보완")
        else:
            notes.append("어디가(adiga.kr) 공시 원천 반영 (입학처 별도 학과별 입결 PDF 미공개)")
        if u_extra_cnt:
            notes.append(f"고유심화지표 {u_extra_cnt}건 수록")

        log_data["universities"][u] = {
            "url": univ_urls[u],
            "raw_files": raw_files,
            "has_2028_pdf": has_2028_pdf,
            "susi_counts": {str(y): sum(1 for r in susi_rows if r["학년도"] == y) for y in [2024, 2025, 2026]},
            "susi_by_type": {t: sum(1 for r in susi_rows if r["전형유형"] == t) for t in ["교과", "종합", "논술"]},
            "jeongsi_counts": {str(y): sum(1 for r in jeongsi_rows if r["학년도"] == y) for y in [2024, 2025, 2026]},
            "official_susi_count": off_s_cnt,
            "official_jeongsi_count": off_j_cnt,
            "official_pct": off_pct,
            "subject_pct_count": subj_cnt,
            "extra_count": u_extra_cnt,
            "status": "완료" if (off_s_cnt + off_j_cnt > 0 or u == "서울대") else "어디가완료",
            "missing_or_notes": " | ".join(notes),
        }
        summary_stats.append({
            "대학명": u,
            "수시": len(susi_rows),
            "정시": len(jeongsi_rows),
            "입학처비율%": off_pct,
            "과목별백분위": subj_cnt,
            "고유심화": u_extra_cnt,
            "s_merge": s_merge,
            "j_merge": j_merge,
        })

    save_extra_csv(extra_all)
    reform_data = build_2028_reform_json()
    (INTERMEDIATE_DIR / "2028_시행계획_13개교.json").write_text(
        json.dumps(reform_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    save_collection_log(log_data)

    print(json.dumps(summary_stats, ensure_ascii=False, indent=2))
    print(
        f"TOTAL 수시: {sum(x['수시'] for x in summary_stats)} | "
        f"정시: {sum(x['정시'] for x in summary_stats)} | "
        f"고유심화: {len(extra_all)}"
    )


if __name__ == "__main__":
    run_all()
