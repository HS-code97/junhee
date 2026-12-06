# -*- coding: utf-8 -*-
"""
대학알리미 4-자(신입생의 출신 고등학교 유형별 현황) 3개년 공시 원본 및 입학처 전형통계 파서
- 입력:
  1) raw_data/_academyinfo/academyinfo_4ja_{2024,2025,2026}.zip (또는 .xlsx)
  2) raw_data/_academyinfo/official_by_adm.json (서울대·숭실대·서울과기대·춘천교대 등 입학처 공식 전형통계)
- 출력:
  1) intermediate/hs_type_3yr.csv
  2) intermediate/hs_type_summary.json
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, List

import openpyxl

from schema_utils import ALL_UNIVS, INTERMEDIATE_DIR, RAW_DIR, UNIV_FULL_NAMES

ACADEMY_DIR = RAW_DIR / "_academyinfo"

SPLIT_BRANCH_UNIVS = {
    "연세대", "고려대", "한양대", "중앙대", "건국대",
    "동국대", "홍익대", "단국대", "강원대", "전남대",
}
INTEGRATED_CAMPUS_UNIVS = {
    "경희대", "한국외대", "경북대", "부산대", "경상국립대",
}

CSV_COLUMNS = [
    "공시연도", "대학명", "대학정식명", "캠퍼스기준", "입학생총계",
    "일반고_수", "일반고_비율",
    "자율고_수", "자율고_비율",
    "자사고_수", "자사고_비율",
    "자공고_수", "자공고_비율",
    "특목고_수", "특목고_비율",
    "과학고_수", "과학고_비율",
    "외고국제고_수", "외고국제고_비율",
    "예체고_수", "마이스터고_수",
    "영재학교_수", "영재학교_비율",
    "특성화고_수", "특성화고_비율",
    "기타_수", "기타_비율",
    "자사특목영재_핵심비율", "세부특목분리여부", "출처", "비고",
]


def n_int(v: Any) -> int:
    if v is None or v == "":
        return 0
    return int(round(float(v)))


def campus_note_for(u: str) -> str:
    if u in SPLIT_BRANCH_UNIVS:
        return "본·분캠 분리 공시 (본캠퍼스 기준)"
    if u in INTEGRATED_CAMPUS_UNIVS:
        return "본·분캠 통합 공시"
    return "단일 캠퍼스 공시"


def load_year_rows(yr: int) -> Dict[str, tuple]:
    zp = ACADEMY_DIR / f"academyinfo_4ja_{yr}.zip"
    if not zp.exists():
        raise FileNotFoundError(f"Missing official archive: {zp}")
    with zipfile.ZipFile(zp) as zf:
        xlsx_names = [n for n in zf.namelist() if n.lower().endswith(".xlsx")]
        if not xlsx_names:
            raise ValueError(f"No .xlsx inside {zp}")
        raw_bytes = zf.read(xlsx_names[0])

    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    ws = wb.active
    ws.reset_dimensions()

    target_by_exact_name = {
        UNIV_FULL_NAMES[u].split("(")[0].strip(): u for u in ALL_UNIVS
    }
    found: Dict[str, tuple] = {}
    for row in ws.iter_rows(values_only=True):
        if not row or len(row) < 34 or not row[5]:
            continue
        school_kind = str(row[1] or "").strip()
        if school_kind not in ("대학교", "교육대학", "산업대학"):
            continue
        school_name = str(row[5]).strip()
        if school_name in target_by_exact_name:
            u = target_by_exact_name[school_name]
            if u in found:
                raise ValueError(f"Duplicate main-campus row for {u} in {yr}: {school_name}")
            found[u] = row

    missing = [u for u in ALL_UNIVS if u not in found]
    if missing:
        raise AssertionError(f"{yr}년 대학알리미 4-자 누락 대학: {missing}")
    return found


def parse() -> None:
    by_adm_path = ACADEMY_DIR / "official_by_adm.json"
    official_by_adm: Dict[str, List[Dict[str, Any]]] = {}
    if by_adm_path.exists():
        official_by_adm = json.loads(by_adm_path.read_text(encoding="utf-8"))

    years = [2024, 2025, 2026]
    csv_rows: List[Dict[str, Any]] = []
    univ_yearly: Dict[str, List[Dict[str, Any]]] = {u: [] for u in ALL_UNIVS}

    for yr in years:
        found = load_year_rows(yr)
        for u in ALL_UNIVS:
            r = found[u]
            school_name = str(r[5]).strip()
            total = n_int(r[6])
            gen_cnt = n_int(r[7])
            sci_cnt = n_int(r[9])
            for_cnt = n_int(r[11])
            art_cnt = n_int(r[13])
            mei_cnt = n_int(r[15])
            voc_cnt = n_int(r[17])
            jasago_cnt = n_int(r[19])
            jagong_cnt = n_int(r[21])
            gifted_cnt = n_int(r[23])
            other_cnt = n_int(r[25]) + n_int(r[27]) + n_int(r[29]) + n_int(r[31])

            auto_cnt = jasago_cnt + jagong_cnt
            spec_core_cnt = sci_cnt + for_cnt
            spec_all_cnt = spec_core_cnt + art_cnt + mei_cnt
            non_gen_core_cnt = jasago_cnt + spec_core_cnt + gifted_cnt

            check_sum = gen_cnt + spec_all_cnt + voc_cnt + auto_cnt + gifted_cnt + other_cnt
            if total <= 0 or abs(check_sum - total) > 1:
                raise AssertionError(
                    f"Count mismatch {yr} {u}: total={total}, sum={check_sum}"
                )

            pct = lambda c: round((c / total) * 100.0, 2)
            gen_pct = pct(gen_cnt)
            auto_pct = pct(auto_cnt)
            jasago_pct = pct(jasago_cnt)
            jagong_pct = pct(jagong_cnt)
            spec_pct = pct(spec_all_cnt)
            spec_core_pct = pct(spec_core_cnt)
            sci_pct = pct(sci_cnt)
            for_pct = pct(for_cnt)
            gifted_pct = pct(gifted_cnt)
            voc_pct = pct(voc_cnt)
            other_pct = pct(other_cnt)
            non_gen_core_pct = pct(non_gen_core_cnt)

            pct_sum = gen_pct + auto_pct + spec_pct + gifted_pct + voc_pct + other_pct
            if not (99.5 <= pct_sum <= 100.5):
                raise AssertionError(f"Pct sum out of range {yr} {u}: {pct_sum:.2f}%")

            cnote = campus_note_for(u)
            src = f"대학알리미(academyinfo.go.kr) {yr}년 4-자 공시 (전체 신입생 기준)"

            csv_rows.append({
                "공시연도": yr,
                "대학명": u,
                "대학정식명": school_name,
                "캠퍼스기준": cnote,
                "입학생총계": total,
                "일반고_수": gen_cnt,
                "일반고_비율": gen_pct,
                "자율고_수": auto_cnt,
                "자율고_비율": auto_pct,
                "자사고_수": jasago_cnt,
                "자사고_비율": jasago_pct,
                "자공고_수": jagong_cnt,
                "자공고_비율": jagong_pct,
                "특목고_수": spec_all_cnt,
                "특목고_비율": spec_pct,
                "과학고_수": sci_cnt,
                "과학고_비율": sci_pct,
                "외고국제고_수": for_cnt,
                "외고국제고_비율": for_pct,
                "예체고_수": art_cnt,
                "마이스터고_수": mei_cnt,
                "영재학교_수": gifted_cnt,
                "영재학교_비율": gifted_pct,
                "특성화고_수": voc_cnt,
                "특성화고_비율": voc_pct,
                "기타_수": other_cnt,
                "기타_비율": other_pct,
                "자사특목영재_핵심비율": non_gen_core_pct,
                "세부특목분리여부": "Y",
                "출처": src,
                "비고": cnote,
            })

            univ_yearly[u].append({
                "year": yr,
                "total": total,
                "generalCnt": gen_cnt,
                "generalPct": gen_pct,
                "autonomousCnt": auto_cnt,
                "autonomousPct": auto_pct,
                "jasagoCnt": jasago_cnt,
                "jasagoPct": jasago_pct,
                "jagongCnt": jagong_cnt,
                "jagongPct": jagong_pct,
                "specialCnt": spec_all_cnt,
                "specialPct": spec_pct,
                "specialCoreCnt": spec_core_cnt,
                "specialCorePct": spec_core_pct,
                "scienceCnt": sci_cnt,
                "sciencePct": sci_pct,
                "foreignCnt": for_cnt,
                "foreignPct": for_pct,
                "artsPeCnt": art_cnt,
                "meisterCnt": mei_cnt,
                "giftedCnt": gifted_cnt,
                "giftedPct": gifted_pct,
                "vocationalCnt": voc_cnt,
                "vocationalPct": voc_pct,
                "otherCnt": other_cnt,
                "otherPct": other_pct,
                "nonGenCorePct": non_gen_core_pct,
            })

    # Write intermediate/hs_type_3yr.csv
    INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)
    csv_out = INTERMEDIATE_DIR / "hs_type_3yr.csv"
    with csv_out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(csv_rows)

    # Aggregate 3-year weighted summary per university
    by_univ: Dict[str, Any] = {}
    for u in ALL_UNIVS:
        ylist = univ_yearly[u]
        tot = sum(x["total"] for x in ylist)
        s_gen = sum(x["generalCnt"] for x in ylist)
        s_auto = sum(x["autonomousCnt"] for x in ylist)
        s_jasa = sum(x["jasagoCnt"] for x in ylist)
        s_jago = sum(x["jagongCnt"] for x in ylist)
        s_spec = sum(x["specialCnt"] for x in ylist)
        s_spec_core = sum(x["specialCoreCnt"] for x in ylist)
        s_sci = sum(x["scienceCnt"] for x in ylist)
        s_for = sum(x["foreignCnt"] for x in ylist)
        s_art = sum(x["artsPeCnt"] for x in ylist)
        s_mei = sum(x["meisterCnt"] for x in ylist)
        s_gift = sum(x["giftedCnt"] for x in ylist)
        s_voc = sum(x["vocationalCnt"] for x in ylist)
        s_oth = sum(x["otherCnt"] for x in ylist)
        s_non_gen_core = s_jasa + s_spec_core + s_gift

        wpct = lambda c: round((c / tot) * 100.0, 2) if tot > 0 else 0.0
        by_univ[u] = {
            "yearsCount": len(ylist),
            "totalFreshmen3yr": tot,
            "generalPct": wpct(s_gen),
            "autonomousPct": wpct(s_auto),
            "jasagoPct": wpct(s_jasa),
            "jagongPct": wpct(s_jago),
            "specialPct": wpct(s_spec),
            "specialCorePct": wpct(s_spec_core),
            "sciencePct": wpct(s_sci),
            "foreignPct": wpct(s_for),
            "artsPePct": wpct(s_art),
            "meisterPct": wpct(s_mei),
            "giftedPct": wpct(s_gift),
            "vocationalPct": wpct(s_voc),
            "otherPct": wpct(s_oth),
            "nonGenCorePct": wpct(s_non_gen_core),
            "specialHasArts": False,
            "campusNote": campus_note_for(u),
            "yearly": ylist,
            "byAdmission": official_by_adm.get(u, []),
        }

    summary = {
        "years": years,
        "sourceLabel": "대학알리미(academyinfo.go.kr) 법정 공시 '4-자. 신입생의 출신 고등학교 유형별 현황' (2024~2026 공시 · 대학 전체 신입생 기준)",
        "byUniv": by_univ,
    }
    json_out = INTERMEDIATE_DIR / "hs_type_summary.json"
    json_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Quick console summary
    top_non_gen = sorted(
        [(u, d["generalPct"], d["nonGenCorePct"], d["jasagoPct"], d["specialCorePct"], d["giftedPct"]) for u, d in by_univ.items()],
        key=lambda x: -x[2],
    )
    print(f"[PASS] Parsed {len(csv_rows)} rows ({len(ALL_UNIVS)} univs x {len(years)} yrs) -> {csv_out.name}, {json_out.name}")
    print("Top 15 by nonGenCorePct (자사고+과고+외고국제+영재):")
    for u, gp, ng, ja, sc, gf in top_non_gen[:15]:
        print(f"  {u:8s}: 일반고 {gp:5.2f}% | 핵심비일반고 {ng:5.2f}% (자사고 {ja:5.2f}% · 과/외/국 {sc:5.2f}% · 영재 {gf:5.2f}%)")
    print("Bottom 5:")
    for u, gp, ng, ja, sc, gf in top_non_gen[-5:]:
        print(f"  {u:8s}: 일반고 {gp:5.2f}% | 핵심비일반고 {ng:5.2f}% (자사고 {ja:5.2f}% · 과/외/국 {sc:5.2f}% · 영재 {gf:5.2f}%)")


if __name__ == "__main__":
    parse()
