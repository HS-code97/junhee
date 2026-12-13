# -*- coding: utf-8 -*-
"""
42개 대학 2028 대입개편(2029학년도 현 고1) 전형 로직 메타DB 생성기
- 출력: intermediate/univ_admission_logic_2029.json
- 근거: intermediate/2028_시행계획_42개교.json + 지방대육성법 시행령(지역인재 6대 권역) + 각 대학 2028 시행계획
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict, List

from schema_utils import ALL_UNIVS, INTERMEDIATE_DIR

ALL_17_REGIONS = [
    "서울", "경기", "인천",
    "강원",
    "대전", "세종", "충남", "충북",
    "광주", "전남", "전북",
    "대구", "경북",
    "부산", "울산", "경남",
    "제주",
]

REGION_GROUPS = {
    "수도권": ["서울", "경기", "인천"],
    "강원권": ["강원"],
    "충청권": ["대전", "세종", "충남", "충북"],
    "호남권": ["광주", "전남", "전북"],
    "대구·경북권": ["대구", "경북"],
    "부산·울산·경남권": ["부산", "울산", "경남"],
    "제주권": ["제주"],
}

ENG_PEN_LOW = [0.0, 0.25, 0.8, 1.8, 3.2]
ENG_PEN_MID = [0.0, 0.6, 1.6, 3.2, 5.0]
ENG_PEN_HIGH = [0.0, 1.1, 2.6, 4.8, 7.2]


def w(kor: float, math: float, tam: float, label: str | None = None) -> Dict[str, Any]:
    s = kor + math + tam
    rk = round(kor / s, 3)
    rm = round(math / s, 3)
    rt = round(1.0 - rk - rm, 3)
    lbl = label or f"국{round(rk*100)}·수{round(rm*100)}·탐{round(rt*100)}"
    return {"kor": rk, "math": rm, "tam": rt, "label": lbl}


def rule(req: bool, cnt: int = 0, sum_v: int = 0, label: str = "최저 없음", each: int | None = None, hist: bool = False) -> Dict[str, Any]:
    d: Dict[str, Any] = {"req": req, "cnt": cnt, "sum": sum_v, "label": label}
    if each is not None:
        d["each"] = each
    if hist:
        d["hist"] = True
    return d


NO_CSAT = rule(False, 0, 0, "최저 없음")


def build_data() -> Dict[str, Any]:
    univs: Dict[str, Dict[str, Any]] = {
        "서울대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": NO_CSAT,
                "hakjongDefault": NO_CSAT,
                "overrides": [
                    {"match": "지역균형", "rule": rule(False, 0, 0, "2028 최저 없음(일반고전용)")},
                ],
            },
            "jeongsiMetric": "등급+백분위",
            "jeongsiWeights": {
                "인문": w(100, 120, 80, "국33·수40·탐27"),
                "자연": w(100, 120, 80, "국33·수40·탐27"),
                "자유전공": w(100, 120, 80, "국33·수40·탐27"),
                "예체능": w(100, 100, 80, "국36·수36·탐28"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 40,
            "jeongsiSusiNote2028": "2단계 교과역량평가 40%",
        },
        "연세대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 25,
            "susiCsat": {
                "gyogwaDefault": NO_CSAT,
                "hakjongDefault": rule(True, 3, 6, "3합6(의약 별도)"),
                "overrides": [
                    {"match": "국제형", "rule": NO_CSAT},
                ],
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(300, 200, 300, "국38·수25·탐38"),
                "자연": w(200, 300, 300, "국25·수38·탐38"),
                "자유전공": w(200, 200, 200, "국33·수33·탐33"),
                "예체능": w(300, 200, 300, "국38·수25·탐38"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "학생부 서류평가 10%",
        },
        "고려대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 20,
            "susiCsat": {
                "gyogwaDefault": rule(False, 0, 0, "2028 최저폐지(의학 4합5)"),
                "hakjongDefault": rule(True, 4, 9, "2028 완화 4합9"),
                "overrides": [
                    {"match": "계열적합", "rule": NO_CSAT},
                    {"match": "사이버국방", "rule": NO_CSAT},
                ],
                "medOverride": rule(True, 4, 5, "의학 4합5"),
            },
            "jeongsiMetric": "표준점수",
            "jeongsiMetricOverrides": [
                {"match": "교과우수", "metric": "백분위"},
            ],
            "jeongsiWeights": {
                "인문": w(200, 200, 160, "국36·수36·탐29"),
                "자연": w(200, 240, 200, "국31·수38·탐31"),
                "자유전공": w(200, 240, 200, "국31·수38·탐31"),
                "예체능": w(200, 200, 160, "국36·수36·탐29"),
            },
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiPctOverrides": [
                {"match": "교과우수", "pct": 20, "note": "교과 20%(고3 재학생 전용)"},
            ],
        },
        "서강대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 9, "3개 각 3등급", each=3),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(120, 140, 40, "국40·수47·탐13"),
                "자연": w(120, 140, 40, "국40·수47·탐13"),
                "자유전공": w(120, 140, 40, "국40·수47·탐13"),
                "예체능": w(120, 140, 40, "국40·수47·탐13"),
            },
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiNote2028": "일반 수능100(신설 지균 학생부20)",
        },
        "성균관대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 7, "3합6~7"),
                "hakjongDefault": NO_CSAT,
                "overrides": [
                    {"match": "융합", "rule": rule(True, 3, 7, "3합7(2028)")},
                ],
                "medOverride": rule(True, 3, 4, "의학·약학 3합4"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(40, 30, 30, "국40·수30·탐30"),
                "자연": w(30, 40, 30, "국30·수40·탐30"),
                "자유전공": w(35, 35, 30, "국35·수35·탐30"),
                "예체능": w(40, 30, 30, "국40·수30·탐30"),
            },
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 0,
        },
        "한양대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 40,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 7, "3합7"),
                "hakjongDefault": NO_CSAT,
                "overrides": [
                    {"match": "추천형", "rule": rule(True, 3, 7, "수학포함 3합7")},
                ],
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 30, 25, "국39·수33·탐28"),
                "자연": w(30, 35, 25, "국33·수39·탐28"),
                "자유전공": w(37.5, 37.5, 15, "우수40/35·탐17"),
                "예체능": w(40, 30, 20, "국44·수33·탐22"),
            },
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 0,
        },
        "중앙대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 7, "3합7(약학 4합5)"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 4, 5, "약학 4합5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(40, 35, 25, "국40·수35·탐25"),
                "자연": w(30, 40, 30, "국30·수40·탐30"),
                "자유전공": w(35, 35, 30, "국35·수35·탐30"),
                "예체능": w(40, 35, 25, "국40·수35·탐25"),
            },
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 11,
            "jeongsiSusiNote2028": "수능89(출결11)·수능67(서류33) 병행",
        },
        "경희대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 5, "2합5(의약 3합4)"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 4, "의약 3합4"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiNote2028": "수능·학생부형(10%) 병행 신설",
        },
        "한국외대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 5, "2합4~5"),
                "hakjongDefault": NO_CSAT,
                "overrides": [
                    {"match": "서류형", "rule": rule(True, 2, 5, "2028신설 2합5")},
                ],
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 30, 25, "국39·수33·탐28"),
                "자연": w(25, 35, 30, "국28·수39·탐33"),
                "자유전공": w(35, 30, 25, "국39·수33·탐28"),
                "예체능": w(35, 30, 25, "국39·수33·탐28"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 0,
        },
        "서울시립대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 40,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 8, "3합7~8"),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 35, 30, "국35·수35·탐30"),
                "자연": w(25, 40, 35, "국25·수40·탐35"),
                "자유전공": w(30, 35, 35, "국30·수35·탐35"),
                "예체능": w(35, 35, 30, "국35·수35·탐30"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 20,
            "jeongsiSusiNote2028": "2028 교과18%+출결2% 도입",
        },
        "건국대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 8, "2028신설 3합8(한포함)", hist=True),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 4, "수의예 3합4"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 30, 25, "국39·수33·탐28"),
                "자연": w(25, 35, 30, "국28·수39·탐33"),
                "자유전공": w(30, 35, 25, "국33·수39·탐28"),
                "예체능": w(35, 30, 25, "국39·수33·탐28"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiNote2028": "단과대 자유전공 교과정성 10%",
        },
        "동국대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": NO_CSAT,
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 20,
            "jeongsiSusiNote2028": "2028 정시 학생부정성 20%",
        },
        "홍익대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 8, "3합8"),
                "hakjongDefault": rule(True, 3, 8, "3합8(면접형 없음)"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(30, 30, 25, "국35·수35·탐29"),
                "자연": w(20, 35, 30, "국24·수41·탐35"),
                "자유전공": w(25, 35, 25, "국29·수41·탐29"),
                "예체능": w(30, 30, 25, "국35·수35·탐29"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "다군 교과 정량 10% 도입",
        },
        "이화여대": {
            "womens": True,
            "region": "서울",
            "gyogwaDocRatio": 15,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 5, "2합5"),
                "hakjongDefault": rule(True, 2, 5, "2합5(면접형 없음)"),
                "overrides": [
                    {"match": "면접형", "rule": NO_CSAT},
                ],
                "medOverride": rule(True, 4, 5, "의·약 4합5~6"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(30, 30, 30, "국33·수33·탐33"),
                "자연": w(30, 30, 30, "국33·수33·탐33"),
                "자유전공": w(30, 30, 30, "국33·수33·탐33"),
                "예체능": w(30, 30, 30, "국33·수33·탐33"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiNote2028": "수능-학생부형(서류15%) 병행",
        },
        "숙명여대": {
            "womens": True,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": NO_CSAT,
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 5, "약학 3합5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 20,
            "jeongsiSusiNote2028": "가군 학생부서류 20% 도입",
        },
        "국민대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 6, "2합5~6"),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(40, 30, 20, "국44·수33·탐22"),
                "자연": w(25, 35, 30, "국28·수39·탐33"),
                "자유전공": w(35, 35, 20, "국39·수39·탐22"),
                "예체능": w(40, 30, 20, "국44·수33·탐22"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "숭실대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 10,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 5, "2합5~6"),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(35, 20, 25, "국44·수25·탐31"),
                "자연": w(20, 35, 25, "국25·수44·탐31"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 20, 25, "국44·수25·탐31"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 0,
        },
        "세종대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 5, "2028강화 2합5"),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(35, 30, 25, "국39·수33·탐28"),
                "자연": w(20, 40, 30, "국22·수44·탐33"),
                "자유전공": w(30, 35, 25, "국33·수39·탐28"),
                "예체능": w(35, 30, 25, "국39·수33·탐28"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiNote2028": "융합형(학과모집) 학생부정성 10%",
        },
        "단국대": {
            "womens": False,
            "region": "경기",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 6, "2합6"),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {
                "인문": w(35, 25, 20, "국44·수31·탐25"),
                "자연": w(20, 35, 25, "국25·수44·탐31"),
                "자유전공": w(30, 30, 20, "국38·수38·탐25"),
                "예체능": w(35, 25, 20, "국44·수31·탐25"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "2028 죽전 일반 학생부정성 10%",
        },
        "서울과기대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 6, "2합6"),
                "hakjongDefault": NO_CSAT,
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(35, 25, 20, "국44·수31·탐25"),
                "자연": w(20, 40, 20, "국25·수50·탐25"),
                "자유전공": w(30, 30, 20, "국38·수38·탐25"),
                "예체능": w(35, 25, 20, "국44·수31·탐25"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 0,
        },
        "아주대": {
            "womens": False,
            "region": "경기",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 5, "자연2합5·인문2합6"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 4, 6, "의학 4합6"),
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(20, 40, 30, "국22·수44·탐33"),
                "자유전공": w(30, 35, 25, "국33·수39·탐28"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 0,
        },
        "인하대": {
            "womens": False,
            "region": "인천",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 6, "2합6(의예 별도)"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 4, "의예 3합4"),
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(35, 30, 25, "국39·수33·탐28"),
                "자연": w(25, 35, 30, "국28·수39·탐33"),
                "자유전공": w(30, 35, 25, "국33·수39·탐28"),
                "예체능": w(35, 30, 25, "국39·수33·탐28"),
            },
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 0,
        },
        # 지방 거점국립대 9개교
        "강원대": {
            "womens": False,
            "region": "강원",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 8, "2합8(모집단위 상이)"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 5, "의약 3합5~6"),
            },
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {
                "인문": w(30, 25, 25, "국38·수31·탐31"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(30, 25, 25, "국38·수31·탐31"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "충북대": {
            "womens": False,
            "region": "충북",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 10, "3합10 내외"),
                "hakjongDefault": NO_CSAT,
                "overrides": [
                    {"match": "학생부종합Ⅱ", "rule": rule(True, 3, 10, "3합10 내외")},
                ],
                "medOverride": rule(True, 3, 4, "의·약·수 3합4~5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(30, 25, 25, "국38·수31·탐31"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(30, 25, 25, "국38·수31·탐31"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "충남대": {
            "womens": False,
            "region": "대전",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 10, "3합10 내외"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 5, "의·약·수 3합4~5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "2028 정시 학생부(교과·출결) 결합",
        },
        "전북대": {
            "womens": False,
            "region": "전북",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 7, "2합7 내외"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 5, "의·치·약·수 3합5"),
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "전남대": {
            "womens": False,
            "region": "광주",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 6, "2합6 내외"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 5, "의·치·약·수 3합4~5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "경북대": {
            "womens": False,
            "region": "대구",
            "gyogwaDocRatio": 20,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 6, "2합5~6(학과별 상이)"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 4, "의·치·약·수 3합4~5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "2028 일반학과 교과 10% 도입",
        },
        "부산대": {
            "womens": False,
            "region": "부산",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 7, "2합5~3합7"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 4, "의·치·한·약 3합4"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "2028 정시 학업충실도평가 결합",
        },
        "경상국립대": {
            "womens": False,
            "region": "경남",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 7, "2합7 내외"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 4, "의·약·수 3합4~5"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {
                "인문": w(35, 25, 25, "국41·수29·탐29"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(35, 25, 25, "국41·수29·탐29"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "제주대": {
            "womens": False,
            "region": "제주",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 2, 7, "2합7 내외"),
                "hakjongDefault": NO_CSAT,
                "medOverride": rule(True, 3, 5, "의·약·수 3합5"),
            },
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {
                "인문": w(30, 25, 25, "국38·수31·탐31"),
                "자연": w(25, 35, 25, "국29·수41·탐29"),
                "자유전공": w(30, 30, 25, "국35·수35·탐29"),
                "예체능": w(30, 25, 25, "국38·수31·탐31"),
            },
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        # 전국 교대 10개교 + 한국교원대 1개교
        "서울교대": {
            "womens": False,
            "region": "서울",
            "gyogwaDocRatio": 30,
            "susiCsat": {
                "gyogwaDefault": rule(False, 0, 0, "2028 최저폐지"),
                "hakjongDefault": rule(True, 4, 10, "4합10 내외"),
            },
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "경인교대": {
            "womens": False,
            "region": "인천",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 4,
            "jeongsiSusiNote2028": "비교과/출결 4%",
        },
        "춘천교대": {
            "womens": False,
            "region": "강원",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": rule(True, 3, 9, "3합9 수준")},
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "청주교대": {
            "womens": False,
            "region": "충북",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "공주교대": {
            "womens": False,
            "region": "충남",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "전주교대": {
            "womens": False,
            "region": "전북",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_HIGH,
            "jeongsiSusiPct2028": 0,
            "jeongsiSusiNote2028": "영어 감점 폭 큼 · 정시 면접 유지",
        },
        "광주교대": {
            "womens": False,
            "region": "광주",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 10,
            "jeongsiSusiNote2028": "비교과(출결) 10%",
        },
        "대구교대": {
            "womens": False,
            "region": "대구",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_LOW,
            "jeongsiSusiPct2028": 0,
        },
        "부산교대": {
            "womens": False,
            "region": "부산",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "표준점수",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "진주교대": {
            "womens": False,
            "region": "경남",
            "gyogwaDocRatio": 0,
            "susiCsat": {"gyogwaDefault": NO_CSAT, "hakjongDefault": NO_CSAT},
            "jeongsiMetric": "백분위",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
        "한국교원대": {
            "womens": False,
            "region": "충북",
            "gyogwaDocRatio": 0,
            "susiCsat": {
                "gyogwaDefault": rule(True, 3, 8, "3합8 내외"),
                "hakjongDefault": rule(True, 3, 8, "3합8 내외"),
            },
            "jeongsiMetric": "표준점수+변표",
            "jeongsiWeights": {"인문": w(1, 1, 1, "국33·수33·탐33"), "자연": w(1, 1, 1, "국33·수33·탐33"), "자유전공": w(1, 1, 1, "국33·수33·탐33")},
            "engPen": ENG_PEN_MID,
            "jeongsiSusiPct2028": 0,
        },
    }

    missing = [u for u in ALL_UNIVS if u not in univs]
    if missing:
        raise ValueError(f"Missing universities in logic DB: {missing}")

    return {
        "version": "2029.1",
        "all17Regions": ALL_17_REGIONS,
        "regionGroups": REGION_GROUPS,
        "universities": univs,
    }


def main():
    payload = build_data()
    out_path = INTERMEDIATE_DIR / "univ_admission_logic_2029.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Wrote {out_path} ({len(payload['universities'])} universities)")


if __name__ == "__main__":
    main()
