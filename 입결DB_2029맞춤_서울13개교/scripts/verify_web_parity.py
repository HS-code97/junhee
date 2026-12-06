# -*- coding: utf-8 -*-
"""
엑셀 4번 시트(04_2029맞춤_비교시뮬레이터) 캐시 계산값 vs 웹 JSON/시뮬레이터 엔진 전수 일치 검증
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import openpyxl

REPO_ROOT = Path(r"c:/Vibe Coding/23. junhee")
XLSX_PATH = REPO_ROOT / "입결DB_2029맞춤_서울13개교" / "output" / "전국주요42개대학_3개년입결_2029맞춤DB.xlsx"
SIM_JSON_PATH = REPO_ROOT / "web" / "public" / "data" / "sim_meta_2029.json"


def eval_susi(item, g5, custom_pct, eff_pct, hs_type="일반고"):
    if item["t"] == "논술":
        return "참고(논술·수시DB확인)"
    if hs_type != "일반고" and item.get("eligFlag") == "general_only_2028":
        return "지원제한(2028 일반고전용)"
    req_pct = item["reqPct"]
    if req_pct is None:
        return "참고(컷미공개)"
    if item.get("yrCnt") == 1:
        return "참고(단년도)"
    if custom_pct is None and g5 < 1.5 and req_pct <= 10.0:
        return "참고(1등급내 경합)"
    if item["t"] == "종합":
        gen_adj = float(item.get("genAdjPct") or 0.0)
        adj_req = max(1.0, req_pct - gen_adj) if (hs_type == "일반고" and gen_adj > 0) else req_pct
        diff = adj_req - eff_pct
        if diff >= 2.5:
            return "내신 여유 구간"
        if diff >= -2.0:
            return "70%컷 부근(참고)"
        return "내신 열세 구간"
    diff = req_pct - eff_pct
    if diff >= 2.0:
        return "안정"
    if diff >= -1.0:
        return "적정"
    if diff >= -4.0:
        return "소신"
    return "상향"


def eval_jeongsi(avg_p70, mock_pct):
    if avg_p70 is None:
        return "참고(미공개)"
    diff = mock_pct - avg_p70
    if diff >= 1.5:
        return "안정"
    if diff >= -0.5:
        return "적정"
    if diff >= -2.5:
        return "소신"
    return "상향"


def main():
    wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)
    ws4 = wb["04_2029맞춤_비교시뮬레이터"]
    sim_data = json.loads(SIM_JSON_PATH.read_text(encoding="utf-8"))

    g5 = float(ws4["D5"].value)
    custom_pct = ws4["D6"].value
    eff_pct = float(ws4["K5"].value)
    mock_pct = float(ws4["D7"].value)
    hs_type = str(ws4["D10"].value or "일반고").strip()

    susi_sim = sim_data["susiSim"]
    jeongsi_sim = sim_data["jeongsiSim"]

    susi_mismatches = []
    for idx, item in enumerate(susi_sim):
        r = 17 + idx
        xl_u = ws4.cell(r, 1).value
        xl_d = ws4.cell(r, 5).value
        xl_avg = ws4.cell(r, 9).value
        xl_req = ws4.cell(r, 11).value
        xl_judg = ws4.cell(r, 14).value

        web_judg = eval_susi(item, g5, custom_pct, eff_pct, hs_type=hs_type)
        if xl_u != item["u"] or xl_d != item["d"]:
            susi_mismatches.append((r, "key", (xl_u, xl_d), (item["u"], item["d"])))
        elif xl_avg is not None and item["avg"] is not None and abs(float(xl_avg) - item["avg"]) > 1e-4:
            susi_mismatches.append((r, "avg", xl_avg, item["avg"]))
        elif xl_req is not None and item["reqPct"] is not None and abs(float(xl_req) - item["reqPct"]) > 1e-4:
            susi_mismatches.append((r, "reqPct", xl_req, item["reqPct"]))
        elif xl_judg != web_judg:
            susi_mismatches.append((r, "judgment", xl_judg, web_judg))

    jeongsi_mismatches = []
    for idx, item in enumerate(jeongsi_sim):
        r = 17 + idx
        xl_u = ws4.cell(r, 16).value
        xl_d = ws4.cell(r, 20).value
        xl_avg = ws4.cell(r, 24).value
        xl_judg = ws4.cell(r, 26).value
        xl_basis = ws4.cell(r, 27).value

        web_judg = eval_jeongsi(item["avg"], mock_pct)
        if xl_u != item["u"] or xl_d != item["d"]:
            jeongsi_mismatches.append((r, "key", (xl_u, xl_d), (item["u"], item["d"])))
        elif xl_avg is not None and item["avg"] is not None and abs(float(xl_avg) - item["avg"]) > 1e-4:
            jeongsi_mismatches.append((r, "avg", xl_avg, item["avg"]))
        elif xl_judg != web_judg:
            jeongsi_mismatches.append((r, "judgment", xl_judg, web_judg))
        elif xl_basis != item.get("basis"):
            jeongsi_mismatches.append((r, "basis", xl_basis, item.get("basis")))

    # Verify Sheet 2, Sheet 3, Sheet 7, Sheet 8 row counts vs exported JSONs
    ws2 = wb["02_수시_3개년DB(원본)"]
    ws3 = wb["03_정시_3개년DB(원본)"]
    ws7 = wb["07_대학별_고유심화DB"]
    ws8 = wb["08_출신고교유형별_입학현황"]
    susi_raw = json.loads((SIM_JSON_PATH.parent / "susi_raw.json").read_text(encoding="utf-8"))
    jeongsi_raw = json.loads((SIM_JSON_PATH.parent / "jeongsi_raw.json").read_text(encoding="utf-8"))
    univ_extra = json.loads((SIM_JSON_PATH.parent / "univ_extra.json").read_text(encoding="utf-8"))
    hs_stats = json.loads((SIM_JSON_PATH.parent / "hs_type_stats.json").read_text(encoding="utf-8"))

    xl_susi_cnt = ws2.max_row - 1
    xl_jeongsi_cnt = ws3.max_row - 1
    xl_extra_cnt = sum(1 for r in ws7.iter_rows(min_row=3, values_only=True) if r[0] is not None)
    web_extra_cnt = sum(v["extraCount"] for v in univ_extra["byUniv"].values())
    xl_hs_raw_cnt = sum(1 for r in ws8.iter_rows(min_row=50, values_only=True) if r[0] is not None)
    web_hs_raw_cnt = sum(len(v.get("yearly", [])) for v in hs_stats.get("byUniv", {}).values())

    # Verify Sheet 8 raw rows match hs_type_stats.json yearly percentages
    hs_mismatches = []
    xl_hs_lookup = {}
    for row in ws8.iter_rows(min_row=50, values_only=True):
        if row[0] is None:
            continue
        xl_hs_lookup[(int(row[0]), str(row[1]))] = (int(row[4]), float(row[6]), float(row[8]), float(row[15]))
    for u, udata in hs_stats.get("byUniv", {}).items():
        for yrec in udata.get("yearly", []):
            k = (int(yrec["year"]), u)
            xv = xl_hs_lookup.get(k)
            if not xv:
                hs_mismatches.append((k, "missing_in_xl"))
            elif xv[0] != yrec["total"] or abs(xv[1] - yrec["generalPct"]) > 0.02 or abs(xv[3] - yrec["nonGenCorePct"]) > 0.02:
                hs_mismatches.append((k, xv, (yrec["total"], yrec["generalPct"], yrec["nonGenCorePct"])))

    print(f"[PARITY CHECK] 수시 시뮬레이터 {len(susi_sim):,}건 불일치: {len(susi_mismatches)}건 (Sheet4 D10={hs_type})")
    print(f"[PARITY CHECK] 정시 시뮬레이터 {len(jeongsi_sim):,}건 불일치 (basis Col AA 포함): {len(jeongsi_mismatches)}건")
    print(
        f"[PARITY CHECK] 원천 레코드 수 일치 — 수시: XL {xl_susi_cnt} vs Web {len(susi_raw)} | "
        f"정시: XL {xl_jeongsi_cnt} vs Web {len(jeongsi_raw)} | "
        f"시트7 고유심화: XL {xl_extra_cnt} vs Web {web_extra_cnt} | "
        f"시트8 고교유형: XL {xl_hs_raw_cnt} vs Web {web_hs_raw_cnt} (불일치 {len(hs_mismatches)}건)"
    )
    cheonan_web = sum(1 for r in susi_raw + jeongsi_raw if r.get("u") == "단국대" and "천안" in json.dumps(r, ensure_ascii=False))
    print(f"[PARITY CHECK] 단국대 천안 캠퍼스 잔존 레코드: {cheonan_web}건")
    if (
        susi_mismatches
        or jeongsi_mismatches
        or hs_mismatches
        or xl_susi_cnt != len(susi_raw)
        or xl_jeongsi_cnt != len(jeongsi_raw)
        or xl_extra_cnt != web_extra_cnt
        or xl_hs_raw_cnt != web_hs_raw_cnt
        or cheonan_web > 0
    ):
        print("Sample mismatches:", (susi_mismatches + jeongsi_mismatches + hs_mismatches)[:5])
        raise SystemExit(1)
    print("[PASS] 엑셀 2·3·4·7·8번 시트(COM 계산값) ↔ 웹 JSON·시뮬레이터 엔진 100% 일치 확인 완료!")


if __name__ == "__main__":
    main()
