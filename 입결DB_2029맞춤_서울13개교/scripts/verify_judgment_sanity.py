# -*- coding: utf-8 -*-
"""
전국 41개교 정시 판정 엔진(v2 현실 보수형) 회귀 검증(Sanity Benchmark) 스크립트.
- simulatorEngine.ts의 evaluateJeongsiPrecision과 1:1 동일한 수식으로
  대표 성적 프로파일별 판정 현실성(Acceptance Criteria)을 자동 검증합니다.
"""
from __future__ import annotations
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import NormalDist

STD_NORM = NormalDist(0.0, 1.0)
SIM_META_PATH = Path(r"c:/Vibe Coding/23. junhee/web/public/data/sim_meta_2029.json")


def pct_to_std_z(pct: float) -> float:
    return STD_NORM.inv_cdf(max(0.005, min(0.9965, pct / 100.0)))


def std_z_to_pct(z: float) -> float:
    return max(0.5, min(99.8, STD_NORM.cdf(z) * 100.0))


def eval_jeongsi_v2(
    row: dict,
    mock_pct: float,
    eng_grade: int = 1,
    kor_pct: float | None = None,
    math_pct: float | None = None,
    tam_pct: float | None = None,
) -> tuple[str, float, float, float]:
    avg = row.get("avg")
    if avg is None:
        return ("참고(미공개)", 0.0, 0.0, 0.0)

    w = row.get("weights") or {"kor": 0.333, "math": 0.333, "tam": 0.334}
    metric = row.get("metric") or "표준점수+변표"
    is_std = metric in ("표준점수", "표준점수+변표")
    detailed = kor_pct is not None and math_pct is not None and tam_pct is not None

    if detailed:
        base_stu = round((kor_pct + math_pct + tam_pct) / 3.0, 1)
        if is_std:
            z_stu = w["kor"] * pct_to_std_z(kor_pct) + w["math"] * pct_to_std_z(math_pct) + w["tam"] * pct_to_std_z(tam_pct)
            w_stu = std_z_to_pct(z_stu)
        else:
            w_stu = w["kor"] * kor_pct + w["math"] * math_pct + w["tam"] * tam_pct
    else:
        base_stu = mock_pct
        w_stu = mock_pct

    base_adj = row.get("adjCut") if row.get("adjCut") is not None else avg
    single_margin = 0.4 if row.get("yrCnt") == 1 else 0.0
    eff_cut = min(99.8, base_adj + single_margin)

    eng_pen = row.get("engPen") or [0.0, 0.6, 1.6, 3.2, 5.0]
    exp_eng = max(1, min(4, round(row.get("eAvg") or (1 if eff_cut >= 93 else 2 if eff_cut >= 84 else 3))))
    raw_eng = eng_pen[exp_eng - 1] - eng_pen[max(1, min(5, eng_grade)) - 1]
    eng_delta = round(max(-3.5, min(0.4, raw_eng)), 2)

    metric_delta = 0.0
    if detailed and is_std:
        if (kor_pct >= 95 and w["kor"] >= 0.36) or (math_pct >= 95 and w["math"] >= 0.36):
            metric_delta = 0.35

    eff_stu = round(max(0.0, min(100.0, w_stu + eng_delta + metric_delta)), 2)
    diff = round(eff_stu - eff_cut, 2)

    if eff_cut >= 95.0:
        st, ft, rc = 1.3, 0.3, -1.0
    elif eff_cut >= 92.0:
        st, ft, rc = 1.4, 0.1, -1.4
    elif eff_cut >= 85.0:
        st, ft, rc = 1.6, -0.2, -2.0
    else:
        st, ft, rc = 1.8, -0.5, -2.5

    if diff >= st:
        j = "안정"
    elif diff >= ft:
        j = "적정"
    elif diff >= rc:
        j = "소신"
    else:
        j = "상향"
    return (j, diff, eff_stu, round(eff_cut, 2))


def main() -> int:
    data = json.loads(SIM_META_PATH.read_text(encoding="utf-8"))
    js = [r for r in data["jeongsiSim"] if r.get("specType") != "abolished_2028" and r.get("u") != "제주대"]

    failures: list[str] = []

    # 1. 메타데이터 교정 검증
    snu_metrics = Counter(r.get("metric") for r in js if r["u"] == "서울대")
    ku_metrics = Counter(r.get("metric") for r in js if r["u"] == "고려대")
    print("[CHECK 1] Metrics -> 서울대:", dict(snu_metrics), "| 고려대:", dict(ku_metrics))
    if set(snu_metrics.keys()) != {"표준점수"}:
        failures.append(f"서울대 metric 오류: {dict(snu_metrics)}")
    if set(ku_metrics.keys()) != {"표준점수+변표"}:
        failures.append(f"고려대 metric 오류: {dict(ku_metrics)}")

    # 2. 균등 96.0 · 영1등급 벤치마크 검증
    print("\n[CHECK 2] 균등 백분위 96.0 · 영1등급 주요 학과 판정:")
    snu_eng_ok = []
    med_ok = []
    for r in js:
        if "지역인재" in r["adm"] or "지역균형" in r["adm"] or "교과우수" in r["adm"]:
            continue
        j, diff, stu, cut = eval_jeongsi_v2(r, 96.0, 1)
        if r["u"] == "서울대" and any(k in r["d"] for k in ("산업공학", "컴퓨터공학", "기계공학", "전기·정보공학")):
            print(f"  서울대 {r['d']:14s}: {j:2s} (diff={diff:+.2f}p, raw={r['avg']:.1f} -> effCut={cut:.2f})")
            if j in ("안정", "적정"):
                snu_eng_ok.append((r["d"], j, diff))
        if "의예" in r["d"] and r["u"] in ("서울대", "충남대", "충북대", "전북대", "경상국립대"):
            print(f"  {r['u']:5s} {r['d']:14s}: {j:2s} (diff={diff:+.2f}p, raw={r['avg']:.1f} -> effCut={cut:.2f})")
            if j in ("안정", "적정"):
                med_ok.append((r["u"], r["d"], j, diff))
        if (r["u"], r["d"]) in [
            ("연세대", "기계공학부"),
            ("고려대", "기계공학부"),
            ("서강대", "기계공학과"),
            ("중앙대", "기계공학부"),
            ("경희대", "기계공학과"),
        ]:
            print(f"  {r['u']:5s} {r['d']:14s}: {j:2s} (diff={diff:+.2f}p, raw={r['avg']:.1f} -> effCut={cut:.2f})")

    if snu_eng_ok:
        failures.append(f"96.0 기준 서울대 공대 적정/안정 오판 잔존: {snu_eng_ok}")
    if med_ok:
        failures.append(f"96.0 기준 의예과 적정/안정 오판 잔존: {med_ok}")

    # 3. 과목 편차형 (국99·수97·탐91.5, 단순평균 95.8) vs 균등 96.0 비교
    snu_ie = [r for r in js if r["u"] == "서울대" and r["d"] == "산업공학과" and "일반전형" in r["adm"]][0]
    j_flat, diff_flat, stu_flat, cut_ie = eval_jeongsi_v2(snu_ie, 96.0, 1)
    j_skew, diff_skew, stu_skew, _ = eval_jeongsi_v2(snu_ie, 95.8, 1, kor_pct=99.0, math_pct=97.0, tam_pct=91.5)
    print(f"\n[CHECK 3] 서울대 산공(effCut={cut_ie:.2f}) 민감도:")
    print(f"  균등 96.0          -> {j_flat} (effStu={stu_flat:.2f}, diff={diff_flat:+.2f}p)")
    print(f"  국99·수97·탐91.5   -> {j_skew} (effStu={stu_skew:.2f}, diff={diff_skew:+.2f}p)")
    if stu_skew <= stu_flat + 0.8:
        failures.append(f"표점 민감도 부족: skew({stu_skew}) <= flat({stu_flat}) + 0.8")

    # 4. 전 구간 분포 요약
    print("\n[CHECK 4] 대표 성적대별 전국 41개교 정시 판정 분포 (일반/타권역제외 미필터 전체):")
    for score in (99.0, 96.0, 92.0, 85.0, 75.0):
        cnt = Counter(eval_jeongsi_v2(r, score, 1 if score >= 92 else 2)[0] for r in js)
        print(f"  백분위 {score:4.1f}: 안정 {cnt['안정']:4d} | 적정 {cnt['적정']:3d} | 소신 {cnt['소신']:3d} | 상향 {cnt['상향']:4d}")

    if failures:
        print("\n[FAIL] 검증 실패 항목:")
        for f in failures:
            print("  -", f)
        return 1
    print("\n[PASS] 전국 41개교 정시 판정 회귀 검증(Sanity Benchmark) 전 항목 통과!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
