import type {
  CsatRule,
  HakjongPosition,
  HighSchoolType,
  JeongsiJudgment,
  JeongsiSimRow,
  RegionCode,
  StudentProfile,
  SusiJudgment,
  SusiSimRow,
} from '../types';

export const REGION_GROUPS: Array<{ group: string; regions: RegionCode[] }> = [
  { group: '수도권 (지방 지역인재 불가)', regions: ['서울', '경기', '인천'] },
  { group: '강원권', regions: ['강원'] },
  { group: '충청권', regions: ['대전', '세종', '충남', '충북'] },
  { group: '호남권', regions: ['광주', '전남', '전북'] },
  { group: '대구·경북권', regions: ['대구', '경북'] },
  { group: '부산·울산·경남권', regions: ['부산', '울산', '경남'] },
  { group: '제주권', regions: ['제주'] },
];

export const ALL_17_REGIONS: RegionCode[] = REGION_GROUPS.flatMap((g) => g.regions);

export function normalizeRegionCode(raw: unknown): RegionCode {
  if (typeof raw === 'string' && ALL_17_REGIONS.includes(raw as RegionCode)) {
    return raw as RegionCode;
  }
  return '서울';
}

export const G9_TABLE = [
  { grade: 1, start: 0, end: 4, mid: 2.0 },
  { grade: 2, start: 4, end: 11, mid: 7.5 },
  { grade: 3, start: 11, end: 23, mid: 17.0 },
  { grade: 4, start: 23, end: 40, mid: 31.5 },
  { grade: 5, start: 40, end: 60, mid: 50.0 },
  { grade: 6, start: 60, end: 77, mid: 68.5 },
  { grade: 7, start: 77, end: 89, mid: 83.0 },
  { grade: 8, start: 89, end: 96, mid: 92.5 },
  { grade: 9, start: 96, end: 100, mid: 98.0 },
] as const;

export const G5_TABLE = [
  { grade: 1, start: 0, end: 10, mid: 5.0 },
  { grade: 2, start: 10, end: 34, mid: 22.0 },
  { grade: 3, start: 34, end: 66, mid: 50.0 },
  { grade: 4, start: 66, end: 90, mid: 78.0 },
  { grade: 5, start: 90, end: 100, mid: 95.0 },
] as const;

/**
 * 엑셀 Sheet 4 K5 수식 1:1 구현:
 * 5등급제 내신 평균(1.00~5.00) → 구간 중앙값 선형 보간 상위 누적 백분위(%)
 */
export function grade5ToCumPct(grade5: number): number {
  if (grade5 >= 5) return 95.0;
  if (grade5 < 1) return 2.0;
  const idx = Math.min(Math.floor(grade5) - 1, 3); // 0..3 -> 1..4등급 구간
  const cur = G5_TABLE[idx];
  const next = G5_TABLE[idx + 1];
  return cur.mid + (grade5 - cur.grade) * (next.mid - cur.mid);
}

/**
 * 상위 누적 백분위(%) → 5등급제 내신 평균(1.00~5.00) 역산
 * (상위 5.0% 이내는 5등급제 1등급 중앙 이하 구간이므로 1.00등급으로 매핑)
 */
export function cumPctToGrade5(cumPct: number): number {
  if (cumPct <= G5_TABLE[0].mid) return 1.0;
  if (cumPct >= G5_TABLE[4].mid) return 5.0;
  for (let i = 0; i < 4; i++) {
    const cur = G5_TABLE[i];
    const next = G5_TABLE[i + 1];
    if (cumPct <= next.mid) {
      const g = cur.grade + (cumPct - cur.mid) / (next.mid - cur.mid);
      return Math.round(g * 100) / 100;
    }
  }
  return 5.0;
}

/**
 * 엑셀 Sheet 4 K17:K... 수식 1:1 구현:
 * 9등급제 3개년 평균 70%컷 → 구간 중앙값 선형 보간 요구 상위 누적 백분위(%)
 */
export function grade9ToCumPct(avgCut9: number | null): number | null {
  if (avgCut9 === null || Number.isNaN(avgCut9)) return null;
  if (avgCut9 >= 9) return 98.0;
  if (avgCut9 < 1) return 2.0;
  const idx = Math.min(Math.floor(avgCut9) - 1, 7); // 0..7 -> 1..8등급 구간
  const cur = G9_TABLE[idx];
  const next = G9_TABLE[idx + 1];
  return cur.mid + (avgCut9 - cur.grade) * (next.mid - cur.mid);
}

/**
 * 학생 최종 적용 상위 누적 백분위(%) 계산
 */
export function getEffectiveStudentCumPct(grade5: number, customCumPct: number | null): number {
  if (customCumPct !== null && !Number.isNaN(customCumPct)) {
    return Math.max(0.01, Math.min(100, customCumPct));
  }
  return grade5ToCumPct(grade5);
}

/**
 * 수시 · 교과전형 정량 비교 판정
 * - 1개년 단년도 데이터는 확정 판정(안정/적정) 오인을 막기 위해 '참고(단년도)'로 분리
 */
export function evaluateSusiJudgment(
  reqCumPct: number | null,
  studentGrade5: number,
  studentCustomPct: number | null,
  effectiveStudentPct: number,
  yrCnt?: number
): SusiJudgment {
  if (reqCumPct === null || Number.isNaN(reqCumPct)) {
    return '참고(컷미공개)';
  }
  if (yrCnt === 1) {
    return '참고(단년도)';
  }
  if (studentCustomPct === null && studentGrade5 < 1.5 && reqCumPct <= 10.0) {
    return '참고(1등급내 경합)';
  }
  const diff = reqCumPct - effectiveStudentPct;
  if (diff >= 2.0) return '안정';
  if (diff >= -1.0) return '적정';
  if (diff >= -4.0) return '소신';
  return '상향';
}

export function normalizeHighSchoolType(raw: unknown): HighSchoolType {
  if (raw === 'special') return 'jasago';
  if (raw === 'general' || raw === 'jasago' || raw === 'foreign' || raw === 'science') {
    return raw;
  }
  return 'general';
}

/**
 * 수시 · 학생부종합전형(학종) 내신 분포 위치 참고 분류
 * - 학종은 정성평가이므로 '안정/적정/소신/상향' 단정 라벨을 사용하지 않음
 * - 대학알리미 4-자 실측 비일반고 비중 + 학과 분포폭(cutGap) + 지원자격 제한을 결합해 정교화
 */
export function evaluateHakjongPosition(
  reqCumPct: number | null,
  studentGrade5: number,
  studentCustomPct: number | null,
  effectiveStudentPct: number,
  yrCnt?: number,
  hsBias?: 'high' | 'mid' | 'low',
  highSchoolType: HighSchoolType = 'general',
  genAdjPct?: number,
  eligFlag?: SusiSimRow['eligFlag']
): HakjongPosition {
  if (highSchoolType !== 'general' && eligFlag === 'general_only_2028') {
    return '지원제한(2028 일반고전용)';
  }
  if (reqCumPct === null || Number.isNaN(reqCumPct)) {
    return '참고(컷미공개)';
  }
  if (yrCnt === 1) {
    return '참고(단년도)';
  }
  if (studentCustomPct === null && studentGrade5 < 1.5 && reqCumPct <= 10.0) {
    return '참고(1등급내 경합)';
  }
  const adj = genAdjPct !== undefined ? genAdjPct : hsBias === 'high' ? 4.0 : 0.0;
  const adjustedReqPct =
    highSchoolType === 'general' && adj > 0 ? Math.max(1.0, reqCumPct - adj) : reqCumPct;

  const diff = adjustedReqPct - effectiveStudentPct;
  if (diff >= 2.5) return '내신 여유 구간';
  if (diff >= -2.0) return '70%컷 부근(참고)';
  return '내신 열세 구간';
}

const MED_DEPT_RE = /의예|의학|치의|한의|약학|수의/;
const LANG_SOCIAL_DEPT_RE =
  /어문|영어|영문|중어|중국|불어|프랑스|독어|독일|노어|러시아|서어|스페인|일어|일본|아랍|국제|외교|정치|사회|행정|경제|경영|미디어|신문|홍보|언론|교육(?!.*공학)/;

export interface HsStrategyBadge {
  label: string;
  tone: 'danger' | 'warn' | 'info' | 'good';
}

export function evaluateHsStrategyBadge(
  row: SusiSimRow,
  highSchoolType: HighSchoolType,
  mode: 'gyogwa' | 'hakjong',
  effectiveStudentPct: number
): HsStrategyBadge | null {
  if (highSchoolType !== 'general' && row.eligFlag === 'general_only_2028') {
    return { label: '2028 지원배제(일반고 전용)', tone: 'danger' };
  }
  if (highSchoolType === 'science' && MED_DEPT_RE.test(row.d)) {
    return { label: '의약학 과고·영재고 불이익 확인', tone: 'danger' };
  }
  if (highSchoolType === 'foreign' && row.tr === '자연') {
    return { label: '자연계 교차 주의(수·과 이수확인)', tone: 'danger' };
  }

  if (highSchoolType === 'jasago' && mode === 'gyogwa') {
    if ((row.tags ?? []).includes('교과+서류')) {
      return { label: '교과+서류 혼합(자사고 보완여지)', tone: 'info' };
    }
    return { label: '정량 교과(자사고 내신 불리 주의)', tone: 'warn' };
  }

  if (highSchoolType === 'jasago' && mode === 'hakjong') {
    if (
      row.hsBias === 'high' &&
      row.reqPct !== null &&
      effectiveStudentPct <= row.reqPct + 8.0
    ) {
      return { label: '자사고 세특·이수과목 만회 검토권', tone: 'good' };
    }
    if (row.hsBias === 'low') {
      return { label: '일반고 중심 대학(자사고 내신 비중 큼)', tone: 'warn' };
    }
  }

  if (highSchoolType === 'foreign' && mode === 'hakjong') {
    if (LANG_SOCIAL_DEPT_RE.test(row.d) && row.hsBias !== 'low') {
      return { label: '외고·국제 전공적합 강세 영역', tone: 'good' };
    }
  }

  if (highSchoolType === 'science' && mode === 'hakjong') {
    if (row.tr === '자연' && row.hsBias === 'high') {
      return { label: '과고·영재 심화역량 중심(내신 단순비교 비적합)', tone: 'info' };
    }
    if (row.tr === '인문' || row.d.includes('초등교육')) {
      return { label: '이공 특화 과정과 계열 차이 주의', tone: 'warn' };
    }
  }

  return null;
}

/**
 * 5등급제 → 9등급제 환산의 보간 오차를 감안한 구간(Range) 기반 비교 문구 생성
 */
export function formatSusiRangeLabel(diffPct: number | null): {
  title: string;
  sub: string;
  tone: 'good' | 'mid' | 'warn' | 'muted';
} {
  if (diffPct === null || Number.isNaN(diffPct)) {
    return { title: '비교 불가', sub: '컷 미공개', tone: 'muted' };
  }
  if (diffPct >= 2.0) {
    return {
      title: `여유 (+${diffPct.toFixed(1)}%p)`,
      sub: '70%컷보다 상위권',
      tone: 'good',
    };
  }
  if (diffPct >= -1.0) {
    return {
      title: '70%컷 유사 구간',
      sub: `차이 ${diffPct >= 0 ? '+' : ''}${diffPct.toFixed(1)}%p (±1%p 내)`,
      tone: 'mid',
    };
  }
  return {
    title: `부족 (${diffPct.toFixed(1)}%p)`,
    sub: '70%컷보다 하위권',
    tone: 'warn',
  };
}

export const HIGH_SCHOOL_LABELS: Record<
  HighSchoolType,
  { label: string; short: string; strategyTip: string; desc: string }
> = {
  general: {
    label: '일반고',
    short: '일반고',
    strategyTip: '교과(추천) 1순위 + 학종 비일반고 혼재 전형 보수 보정(-1.5~4.5%p) 적용',
    desc: '대학알리미 실측 비일반고 비중이 높은 학종에 최대 -4.5%p 보수 보정과 경고를 표시합니다',
  },
  jasago: {
    label: '자사고',
    short: '자사고',
    strategyTip: '교과+서류 혼합형 및 비일반고 비중 높은 학종 세특 만회권 우선 검토 (서울대 지균 제외)',
    desc: '전체 70%컷 원수치를 표시하고, 교과+서류 혼합 여부·세특 만회 검토권·2028 지균 제한을 안내합니다',
  },
  foreign: {
    label: '외고·국제고',
    short: '외고·국제고',
    strategyTip: '어문·국제·사회계열 학종 전공적합 강점 활용 (자연계 수·과 이수 및 서울대 지균 주의)',
    desc: '어문·사회 학종 강세 영역을 안내하고, 자연·이공계 교차지원 시 필수이수과목 경고를 표시합니다',
  },
  science: {
    label: '과학고·영재고',
    short: '과고·영재고',
    strategyTip: '이공 심화역량·연구 중심 학종 참고 (의약학계열 지원 제한·서울대 지균 제외 확인 필수)',
    desc: '이공계 특화 심화역량 전형을 표시하고 의약학 불이익·서울대 2028 지균 지원배제를 경고합니다',
  },
};

/**
 * 정시 백분위 → 9등급제 추정 등급 변환 (누적 4/11/23/40/60/77/89/96%)
 */
export function pctToGrade9(pct: number): number {
  if (pct >= 96) return 1;
  if (pct >= 89) return 2;
  if (pct >= 77) return 3;
  if (pct >= 60) return 4;
  if (pct >= 40) return 5;
  if (pct >= 23) return 6;
  if (pct >= 11) return 7;
  if (pct >= 4) return 8;
  return 9;
}

export function getEffectiveMockPct(profile: StudentProfile): number {
  if (
    profile.jeongsiInputMode === 'detailed' &&
    profile.korPct !== null &&
    profile.mathPct !== null &&
    profile.tamPct !== null
  ) {
    return Math.round(((profile.korPct + profile.mathPct + profile.tamPct) / 3) * 10) / 10;
  }
  return profile.mockPct;
}

const EXCLUDED_SPEC_TYPES = new Set([
  'vocational_worker',
  'agri_special',
  'social_care',
  'practical_arts',
  'abolished_2028',
]);

export interface EligibilityResult {
  eligible: boolean;
  reason?: 'special_or_abolished' | 'womens_univ' | 'regional_ineligible';
  isRegionalMatch: boolean;
  isRegionalMismatch: boolean;
  isMedicalRegional: boolean;
}

export function checkRowEligibility(
  row: {
    d: string;
    specType?: SusiSimRow['specType'];
    womens?: boolean;
    regAllowed?: RegionCode[];
  },
  profile: StudentProfile,
  showOtherRegions = false
): EligibilityResult {
  if (row.specType && EXCLUDED_SPEC_TYPES.has(row.specType)) {
    return {
      eligible: false,
      reason: 'special_or_abolished',
      isRegionalMatch: false,
      isRegionalMismatch: false,
      isMedicalRegional: false,
    };
  }
  if (row.womens && profile.gender === 'male') {
    return {
      eligible: false,
      reason: 'womens_univ',
      isRegionalMatch: false,
      isRegionalMismatch: false,
      isMedicalRegional: false,
    };
  }
  const hasRegional = Boolean(row.regAllowed && row.regAllowed.length > 0);
  const isRegionalMatch = hasRegional ? row.regAllowed!.includes(profile.region) : false;
  const isRegionalMismatch = hasRegional && !isRegionalMatch;
  const isMedicalRegional = hasRegional && MED_DEPT_RE.test(row.d);

  if (isRegionalMismatch && !showOtherRegions) {
    return {
      eligible: false,
      reason: 'regional_ineligible',
      isRegionalMatch: false,
      isRegionalMismatch: true,
      isMedicalRegional,
    };
  }
  return {
    eligible: true,
    isRegionalMatch,
    isRegionalMismatch,
    isMedicalRegional,
  };
}

export interface CsatMinResult {
  status: 'none' | 'pass_safe' | 'pass_border' | 'fail_risk';
  label: string;
  detail: string;
}

/**
 * 2028 수능최저학력기준 충족 가능성 시뮬레이션
 */
export function evaluateCsatMinStatus(
  csatRule: CsatRule | undefined,
  profile: StudentProfile
): CsatMinResult {
  if (!csatRule || !csatRule.req || csatRule.cnt <= 0) {
    return {
      status: 'none',
      label: csatRule?.label || '최저 없음',
      detail: '수능최저학력기준 미적용',
    };
  }

  const kPct =
    profile.jeongsiInputMode === 'detailed' && profile.korPct !== null
      ? profile.korPct
      : profile.mockPct;
  const mPct =
    profile.jeongsiInputMode === 'detailed' && profile.mathPct !== null
      ? profile.mathPct
      : profile.mockPct;
  const tPct =
    profile.jeongsiInputMode === 'detailed' && profile.tamPct !== null
      ? profile.tamPct
      : profile.mockPct;

  const kG = pctToGrade9(kPct);
  const mG = pctToGrade9(mPct);
  const tG = pctToGrade9(tPct);
  const eG = Math.max(1, Math.min(9, Math.round(profile.engGrade || 2)));

  const candidates = csatRule.hist ? [kG, mG, tG, eG, 1] : [kG, mG, tG, eG];
  const sorted = [...candidates].sort((a, b) => a - b);
  const picked = sorted.slice(0, csatRule.cnt);
  const sumPicked = picked.reduce((acc, v) => acc + v, 0);
  const eachOk = csatRule.each ? picked.every((g) => g <= csatRule.each!) : true;

  const gradeSummary = `예상 국${kG}·수${mG}·영${eG}·탐${tG}`;
  if (!eachOk || sumPicked > csatRule.sum) {
    return {
      status: 'fail_risk',
      label: `${csatRule.label} · 미달 위험`,
      detail: `${gradeSummary} (상위${csatRule.cnt} 합 ${sumPicked} > 기준 ${csatRule.sum})`,
    };
  }
  if (sumPicked === csatRule.sum) {
    return {
      status: 'pass_border',
      label: `${csatRule.label} · 경계 충족`,
      detail: `${gradeSummary} (상위${csatRule.cnt} 합 ${sumPicked} = 기준, 수능 당일 변수 주의)`,
    };
  }
  return {
    status: 'pass_safe',
    label: `${csatRule.label} · 충족 예상`,
    detail: `${gradeSummary} (상위${csatRule.cnt} 합 ${sumPicked} ≤ 기준 ${csatRule.sum})`,
  };
}

export interface SusiPrecisionResult {
  judgment: SusiJudgment;
  diffPct: number | null;
  schoolAdjApplied: number;
  csatResult: CsatMinResult;
  thresholds: { stable: number; fit: number; reach: number };
  reasonText: string;
}

/**
 * 수시·교과 정밀 판정:
 * 1) 전형별 서류 반영비율(docRatio)과 고교유형/학업수준(competitive) 반영
 * 2) 요구컷 위치(reqPct) · 학과 분포폭(cutGap) · 충원율(replAvg) 기반 동적 판정 구간
 * 3) 2028 수능최저 교차검증(미달 위험 시 안정 배제)
 */
export function evaluateSusiPrecision(
  row: SusiSimRow,
  profile: StudentProfile,
  effectiveStudentPct: number
): SusiPrecisionResult {
  const csatResult = evaluateCsatMinStatus(row.csatRule, profile);
  const hsType = normalizeHighSchoolType(profile.highSchoolType);
  const docRatio = row.docRatio ?? 0;

  if (row.reqPct === null || Number.isNaN(row.reqPct)) {
    return {
      judgment: '참고(컷미공개)',
      diffPct: null,
      schoolAdjApplied: 0,
      csatResult,
      thresholds: { stable: 2.0, fit: -1.0, reach: -4.0 },
      reasonText: '70%컷이 공식 공개되지 않은 모집단위입니다.',
    };
  }

  // Dynamic thresholds scaled by selectivity & department spread/replenishment
  let scale = 1.0;
  if (row.reqPct <= 4.5) scale = 0.65;
  else if (row.reqPct <= 12.0) scale = 0.65 + ((row.reqPct - 4.5) / 7.5) * 0.35;
  else scale = Math.min(1.25, 1.0 + ((row.reqPct - 12.0) / 30.0) * 0.25);

  if ((row.cutGap ?? 0) >= 0.45 || (row.replAvg ?? 0) >= 150) {
    scale = Math.min(1.35, scale + 0.12);
  }

  const stableTh = Math.round(2.0 * scale * 10) / 10;
  const fitTh = -Math.round(1.0 * scale * 10) / 10;
  const reachTh = -Math.round(4.0 * scale * 10) / 10;

  // School-level effect ONLY on 교과+서류 정성 혼합 전형 (docRatio > 0)
  const mockTopPct = 100 - getEffectiveMockPct(profile);
  const academicGap = effectiveStudentPct - mockTopPct; // positive = mock rank much better than school grade
  let schoolAdjApplied = 0;
  if (docRatio >= 10) {
    const docWeight = Math.min(1.0, docRatio / 40);
    if (hsType !== 'general') {
      schoolAdjApplied = Math.round((0.5 + 0.7 * docWeight) * 10) / 10;
    } else if (profile.generalSchoolLevel === 'competitive' || academicGap >= 8.0) {
      schoolAdjApplied = Math.round((0.4 + 0.6 * docWeight) * 10) / 10;
    } else if (docRatio >= 30 && academicGap <= -15.0) {
      schoolAdjApplied = -0.5;
    }
  }

  const diffPct = row.reqPct - effectiveStudentPct + schoolAdjApplied;

  if (row.yrCnt === 1) {
    return {
      judgment: '참고(단년도)',
      diffPct,
      schoolAdjApplied,
      csatResult,
      thresholds: { stable: stableTh, fit: fitTh, reach: reachTh },
      reasonText: '1개년 데이터만 존재해 단정적 적정·안정 판정을 보류했습니다.',
    };
  }
  if (profile.customCumPct === null && profile.grade5 < 1.5 && row.reqPct <= 10.0) {
    return {
      judgment: '참고(1등급내 경합)',
      diffPct,
      schoolAdjApplied,
      csatResult,
      thresholds: { stable: stableTh, fit: fitTh, reach: reachTh },
      reasonText: '1등급 내 세밀한 석차 입력 시 정밀 비교됩니다.',
    };
  }

  let judgment: SusiJudgment;
  if (diffPct >= stableTh) judgment = '안정';
  else if (diffPct >= fitTh) judgment = '적정';
  else if (diffPct >= reachTh) judgment = '소신';
  else judgment = '상향';

  let reasonText =
    docRatio > 0
      ? `교과+서류${docRatio}% 혼합형 · 동적 판정폭(적정 ${fitTh.toFixed(1)}~+${stableTh.toFixed(1)}%p)`
      : `순수 정량 교과(서류0%) · 동적 판정폭(적정 ${fitTh.toFixed(1)}~+${stableTh.toFixed(1)}%p)`;

  if (csatResult.status === 'fail_risk' && (judgment === '안정' || judgment === '적정')) {
    judgment = '소신';
    reasonText = `내신은 여유권이나 ${csatResult.label}으로 소신 하향 조정`;
  }

  return {
    judgment,
    diffPct,
    schoolAdjApplied,
    csatResult,
    thresholds: { stable: stableTh, fit: fitTh, reach: reachTh },
    reasonText,
  };
}

export interface HakjongPrecisionResult {
  judgment: HakjongPosition;
  diffPct: number | null;
  appliedGenAdj: number;
  csatResult: CsatMinResult;
}

export function evaluateHakjongPrecision(
  row: SusiSimRow,
  profile: StudentProfile,
  effectiveStudentPct: number
): HakjongPrecisionResult {
  const hsType = normalizeHighSchoolType(profile.highSchoolType);
  const csatResult = evaluateCsatMinStatus(row.csatRule, profile);
  const baseAdj = row.genAdjPct ?? (row.hsBias === 'high' ? 4.0 : 0.0);
  const appliedGenAdj =
    hsType === 'general' && baseAdj > 0
      ? profile.generalSchoolLevel === 'competitive'
        ? Math.round(baseAdj * 0.65 * 10) / 10
        : baseAdj
      : 0;

  const judgment = evaluateHakjongPosition(
    row.reqPct,
    profile.grade5,
    profile.customCumPct,
    effectiveStudentPct,
    row.yrCnt,
    row.hsBias,
    hsType,
    appliedGenAdj,
    row.eligFlag
  );
  const diffPct = row.reqPct !== null ? row.reqPct - effectiveStudentPct : null;
  return { judgment, diffPct, appliedGenAdj, csatResult };
}

export interface JeongsiPrecisionResult {
  judgment: JeongsiJudgment;
  diffPct: number | null;
  effectiveStudentPct: number;
  effectiveCutPct: number | null;
  rawCutPct: number | null;
  singleYrMargin: number;
  skewFlag: boolean;
  skewNote?: string;
  weightedStudentPct: number;
  baseStudentPct: number;
  subjectDelta: number;
  engDelta: number;
  metricDelta: number;
  susiDelta: number;
  thresholds: { stable: number; fit: number; reach: number };
  badges: Array<{ label: string; tone: 'good' | 'info' | 'warn' | 'danger' }>;
  reasonText: string;
}

/**
 * 표준정규분포 역누적분포함수 (Acklam 근사, 정밀도 < 1.15e-9)
 * 수능 백분위(0~100)를 표준점수 근사 z-score 공간으로 비선형 변환
 */
export function pctToStdZ(pct: number): number {
  const p = Math.max(0.005, Math.min(0.9965, pct / 100));
  const a1 = -3.969683028665376e1;
  const a2 = 2.209460984245205e2;
  const a3 = -2.759285104469687e2;
  const a4 = 1.38357751867269e2;
  const a5 = -3.066479806614716e1;
  const a6 = 2.506628277459239;

  const b1 = -5.447609879822406e1;
  const b2 = 1.615858368580409e2;
  const b3 = -1.556989798598866e2;
  const b4 = 6.680131188771972e1;
  const b5 = -1.328068155288572e1;

  const c1 = -7.784894002430293e-3;
  const c2 = -3.223964580411365e-1;
  const c3 = -2.400758277161838;
  const c4 = -2.549732539343734;
  const c5 = 4.374664141464968;
  const c6 = 2.938163982698783;

  const d1 = 7.784695709041462e-3;
  const d2 = 3.224671290700398e-1;
  const d3 = 2.445134137142996;
  const d4 = 3.754408661907416;

  const pLow = 0.02425;
  const pHigh = 1 - pLow;
  let q: number;
  if (p < pLow) {
    q = Math.sqrt(-2 * Math.log(p));
    return (
      (((((c1 * q + c2) * q + c3) * q + c4) * q + c5) * q + c6) /
      ((((d1 * q + d2) * q + d3) * q + d4) * q + 1)
    );
  }
  if (p <= pHigh) {
    q = p - 0.5;
    const r = q * q;
    return (
      ((((((a1 * r + a2) * r + a3) * r + a4) * r + a5) * r + a6) * q) /
      (((((b1 * r + b2) * r + b3) * r + b4) * r + b5) * r + 1)
    );
  }
  q = Math.sqrt(-2 * Math.log(1 - p));
  return -(
    (((((c1 * q + c2) * q + c3) * q + c4) * q + c5) * q + c6) /
    ((((d1 * q + d2) * q + d3) * q + d4) * q + 1)
  );
}

/**
 * 표준정규분포 누적분포함수 (Abramowitz & Stegun 7.1.26)
 * 표준점수 근사 z-score를 등가 백분위(0.5~99.8)로 역변환
 */
export function stdZToPct(z: number): number {
  const sign = z < 0 ? -1 : 1;
  const x = Math.abs(z) / Math.SQRT2;
  const t = 1 / (1 + 0.3275911 * x);
  const a1 = 0.254829592;
  const a2 = -0.284496736;
  const a3 = 1.421413741;
  const a4 = -1.453152027;
  const a5 = 1.061405429;
  const erf = 1 - (((((a5 * t + a4) * t + a3) * t + a2) * t + a1) * t) * Math.exp(-x * x);
  const cdf = 0.5 * (1 + sign * erf);
  return Math.max(0.5, Math.min(99.8, cdf * 100));
}

/**
 * 정시 대학별 맞춤 환산·판정 엔진 (현실 보수형 v2):
 * 1) 표준점수 대학은 정규분포 분위수(z-score) 공간에서 과목 반영비율 비선형 가중 환산
 * 2) 어디가 70%컷 단일 표본 착시 보정 실효 컷(adjCut) + 단일연도 보수 마진(+0.4p) 적용
 * 3) 대학별 영어 등급 감점 차등
 * 4) 표준점수(+변표) 대학 vs 백분위 대학 난이도 유불리
 * 5) 2028 정시 학생부 반영(susiPct2028) 보수 보정
 * 6) 최상위권 현실 보수 임계값 적용 (70%컷 동점 → 소신, +0.3p 이상 → 적정)
 */
export function evaluateJeongsiPrecision(
  row: JeongsiSimRow,
  profile: StudentProfile,
  effectiveSusiCumPct: number
): JeongsiPrecisionResult {
  const baseStudentPct = getEffectiveMockPct(profile);
  const badges: JeongsiPrecisionResult['badges'] = [];

  if (row.avg === null || Number.isNaN(row.avg)) {
    return {
      judgment: '참고(미공개)',
      diffPct: null,
      effectiveStudentPct: baseStudentPct,
      effectiveCutPct: null,
      rawCutPct: null,
      singleYrMargin: 0,
      skewFlag: false,
      weightedStudentPct: baseStudentPct,
      baseStudentPct,
      subjectDelta: 0,
      engDelta: 0,
      metricDelta: 0,
      susiDelta: 0,
      thresholds: { stable: 1.5, fit: -0.5, reach: -2.5 },
      badges,
      reasonText: '백분위 70%컷이 미공개된 모집단위입니다.',
    };
  }

  const w = row.weights ?? { kor: 0.333, math: 0.333, tam: 0.334, label: '국33·수33·탐33' };
  const metric = row.metric ?? '표준점수+변표';
  const isStdUniv = metric === '표준점수+변표' || metric === '표준점수';
  const isPctUniv = metric === '백분위';

  const isDetailed =
    profile.jeongsiInputMode === 'detailed' &&
    profile.korPct !== null &&
    profile.mathPct !== null &&
    profile.tamPct !== null;

  let weightedStudentPct = baseStudentPct;
  if (isDetailed) {
    if (isStdUniv) {
      const zStu =
        w.kor * pctToStdZ(profile.korPct!) +
        w.math * pctToStdZ(profile.mathPct!) +
        w.tam * pctToStdZ(profile.tamPct!);
      weightedStudentPct = stdZToPct(zStu);
    } else {
      weightedStudentPct =
        w.kor * profile.korPct! + w.math * profile.mathPct! + w.tam * profile.tamPct!;
    }
  }
  const subjectDelta = Math.round((weightedStudentPct - baseStudentPct) * 10) / 10;

  // 실효 컷: 표점 비선형 환산 및 50%컷 교차검증이 반영된 adjCut 우선 + 단일연도 보수 마진(+0.4p)
  const rawCutPct = Math.round(row.avg * 100) / 100;
  const baseAdjCut = row.adjCut !== undefined && row.adjCut !== null ? row.adjCut : row.avg;
  const singleYrMargin = row.yrCnt === 1 ? 0.4 : 0;
  const effectiveCutPct = Math.min(99.8, baseAdjCut + singleYrMargin);
  const skewFlag = Boolean(row.skewFlag);

  // English grade penalty delta relative to expected tier of this department
  const engPen = row.engPen ?? [0, 0.6, 1.6, 3.2, 5.0];
  const expectedEng = Math.max(
    1,
    Math.min(4, Math.round(row.eAvg ?? (effectiveCutPct >= 93 ? 1 : effectiveCutPct >= 84 ? 2 : 3)))
  );
  const stuEngIdx = Math.max(1, Math.min(5, Math.round(profile.engGrade || 2))) - 1;
  const expEngIdx = expectedEng - 1;
  const rawEngDelta = (engPen[expEngIdx] ?? 0) - (engPen[stuEngIdx] ?? 0);
  const engDelta = Math.round(Math.max(-3.5, Math.min(0.4, rawEngDelta)) * 100) / 100;

  // Score metric (표점+변표 vs 백분위) leverage
  let metricDelta = 0;

  if (profile.examDiffPref === 'hard_std') {
    if (isStdUniv) {
      metricDelta = 0.45;
      badges.push({ label: '표점 유리 성향 적합', tone: 'good' });
    } else if (isPctUniv) {
      metricDelta = -0.25;
    }
  } else if (profile.examDiffPref === 'defend_pct') {
    if (isPctUniv) {
      metricDelta = 0.4;
      badges.push({ label: '백분위 방어 적합', tone: 'good' });
    } else if (isStdUniv) {
      metricDelta = -0.2;
    }
  } else if (isDetailed && isStdUniv) {
    const korStrong = profile.korPct! >= 95 && w.kor >= 0.36;
    const mathStrong = profile.mathPct! >= 95 && w.math >= 0.36;
    if (korStrong || mathStrong) {
      metricDelta = 0.35;
      badges.push({ label: '고득점 표점 레버리지', tone: 'good' });
    }
  }

  // 2028 정시 학생부 반영 보수 보정
  const susiPct2028 = row.susiPct2028 ?? 0;
  let susiDelta = 0;
  const approxNatTopPct = Math.max(0.1, 100 - weightedStudentPct);
  if (susiPct2028 >= 10 && effectiveSusiCumPct - approxNatTopPct >= 18.0) {
    susiDelta = -Math.round(Math.min(1.2, (susiPct2028 / 40) * 1.1) * 100) / 100;
    badges.push({ label: `2028 학생부${susiPct2028}% 불리주의`, tone: 'warn' });
  } else if (susiPct2028 >= 15) {
    badges.push({ label: `2028 학생부${susiPct2028}% 반영`, tone: 'info' });
  }

  if (skewFlag) {
    badges.push({ label: '표점·표본 보정', tone: 'warn' });
  } else if (singleYrMargin > 0) {
    badges.push({ label: '단일연도 보수(+0.4p)', tone: 'info' });
  }

  if (subjectDelta >= 0.6) {
    badges.push({ label: `반영비율 +${subjectDelta.toFixed(1)}p 유리`, tone: 'good' });
  } else if (subjectDelta <= -0.6) {
    badges.push({ label: `반영비율 ${subjectDelta.toFixed(1)}p 불리`, tone: 'warn' });
  }
  if (engDelta <= -0.8) {
    badges.push({ label: `영어 ${profile.engGrade}등급 감점주의`, tone: 'warn' });
  }

  const effectiveStudentPct =
    Math.round(Math.max(0, Math.min(100, weightedStudentPct + engDelta + metricDelta + susiDelta)) * 100) /
    100;
  const diffPct = Math.round((effectiveStudentPct - effectiveCutPct) * 100) / 100;

  // 현실 보수형 판정 임계값: 70%컷은 합격자 하위 30% 선이므로 최상위권 동점(+0.0p)은 소신으로 분류
  let thresholds: { stable: number; fit: number; reach: number };
  if (effectiveCutPct >= 95.0) {
    thresholds = { stable: 1.3, fit: 0.3, reach: -1.0 };
  } else if (effectiveCutPct >= 92.0) {
    thresholds = { stable: 1.4, fit: 0.1, reach: -1.4 };
  } else if (effectiveCutPct >= 85.0) {
    thresholds = { stable: 1.6, fit: -0.2, reach: -2.0 };
  } else {
    thresholds = { stable: 1.8, fit: -0.5, reach: -2.5 };
  }

  let judgment: JeongsiJudgment;
  if (diffPct >= thresholds.stable) judgment = '안정';
  else if (diffPct >= thresholds.fit) judgment = '적정';
  else if (diffPct >= thresholds.reach) judgment = '소신';
  else judgment = '상향';

  const reasonParts = [`${metric}(${w.label})`];
  if (skewFlag && row.skewNote) {
    reasonParts.push(row.skewNote);
  }
  if (singleYrMargin > 0) {
    reasonParts.push(`단일연도 +${singleYrMargin.toFixed(1)}p`);
  }
  if (isDetailed && Math.abs(subjectDelta) >= 0.2) {
    reasonParts.push(`가중 ${subjectDelta >= 0 ? '+' : ''}${subjectDelta.toFixed(1)}p`);
  }
  if (engDelta <= -0.4) {
    reasonParts.push(`영어 ${engDelta.toFixed(1)}p`);
  }
  if (susiDelta < 0) {
    reasonParts.push(`내신 ${susiDelta.toFixed(1)}p`);
  }

  return {
    judgment,
    diffPct,
    effectiveStudentPct,
    effectiveCutPct: Math.round(effectiveCutPct * 100) / 100,
    rawCutPct,
    singleYrMargin,
    skewFlag,
    skewNote: row.skewNote,
    weightedStudentPct: Math.round(weightedStudentPct * 100) / 100,
    baseStudentPct,
    subjectDelta,
    engDelta,
    metricDelta,
    susiDelta,
    thresholds,
    badges: badges.slice(0, 3),
    reasonText: reasonParts.join(' · '),
  };
}

/**
 * 엑셀 Sheet 4 Z17:Z... 정시 판정 수식 1:1 구현 (기본 호환용)
 */
export function evaluateJeongsiJudgment(
  avgPct70: number | null,
  studentMockPct: number
): JeongsiJudgment {
  if (avgPct70 === null || Number.isNaN(avgPct70)) {
    return '참고(미공개)';
  }
  const diff = studentMockPct - avgPct70;
  if (diff >= 1.5) return '안정';
  if (diff >= -0.5) return '적정';
  if (diff >= -2.5) return '소신';
  return '상향';
}

/**
 * 원점수 · 과목평균 · 표준편차 기반 표준정규분포 상위 누적 백분위(%) 보조 계산기
 */
export function estimateTopPctFromZScore(
  rawScore: number,
  mean: number,
  stdDev: number
): { z: number; topPct: number } | null {
  if (!Number.isFinite(rawScore) || !Number.isFinite(mean) || !Number.isFinite(stdDev) || stdDev <= 0) {
    return null;
  }
  const z = (rawScore - mean) / stdDev;
  // Standard normal CDF via Abramowitz & Stegun 7.1.26 erf approximation
  const sign = z < 0 ? -1 : 1;
  const x = Math.abs(z) / Math.SQRT2;
  const t = 1 / (1 + 0.3275911 * x);
  const a1 = 0.254829592;
  const a2 = -0.284496736;
  const a3 = 1.421413741;
  const a4 = -1.453152027;
  const a5 = 1.061405429;
  const erf = 1 - (((((a5 * t + a4) * t + a3) * t + a2) * t + a1) * t) * Math.exp(-x * x);
  const cdf = 0.5 * (1 + sign * erf);
  const topPct = Math.max(0.05, Math.min(99.9, (1 - cdf) * 100));
  return { z: Math.round(z * 100) / 100, topPct: Math.round(topPct * 10) / 10 };
}

export const JUDGMENT_STYLES: Record<
  string,
  { bg: string; text: string; ring: string; dot: string; shortLabel: string }
> = {
  안정: {
    bg: 'bg-[#E8F6F1]',
    text: 'text-[#1D6E5C]',
    ring: 'ring-[#BEE4D7]',
    dot: 'bg-[#2E9982]',
    shortLabel: '안정',
  },
  적정: {
    bg: 'bg-[#EBF3FC]',
    text: 'text-[#245D94]',
    ring: 'ring-[#C3DBF4]',
    dot: 'bg-[#3F84C6]',
    shortLabel: '적정',
  },
  소신: {
    bg: 'bg-[#FDF5E4]',
    text: 'text-[#8F5B10]',
    ring: 'ring-[#F2D7A4]',
    dot: 'bg-[#D9962B]',
    shortLabel: '소신',
  },
  상향: {
    bg: 'bg-[#FCEEF4]',
    text: 'text-[#B53F74]',
    ring: 'ring-[#F2C3D8]',
    dot: 'bg-[#D45D92]',
    shortLabel: '상향',
  },
  '참고(1등급내 경합)': {
    bg: 'bg-[#EFEBFB]',
    text: 'text-[#5A4896]',
    ring: 'ring-[#D8CEEF]',
    dot: 'bg-[#7F6BBF]',
    shortLabel: '1등급내 경합',
  },
  '참고(단년도)': {
    bg: 'bg-[#F4F3F8]',
    text: 'text-[#5D5670]',
    ring: 'ring-[#DCD8E8]',
    dot: 'bg-[#8E86A3]',
    shortLabel: '단년도 참고',
  },
  '내신 여유 구간': {
    bg: 'bg-[#E8F6F1]',
    text: 'text-[#1D6E5C]',
    ring: 'ring-[#BEE4D7]',
    dot: 'bg-[#2E9982]',
    shortLabel: '내신 여유 구간',
  },
  '70%컷 부근(참고)': {
    bg: 'bg-[#EEF4FC]',
    text: 'text-[#2B5889]',
    ring: 'ring-[#C7DCF4]',
    dot: 'bg-[#4C82BE]',
    shortLabel: '70%컷 부근',
  },
  '내신 열세 구간': {
    bg: 'bg-[#FDF3EE]',
    text: 'text-[#A04B2D]',
    ring: 'ring-[#F2D1C2]',
    dot: 'bg-[#D66E49]',
    shortLabel: '내신 열세 구간',
  },
  '참고(컷미공개)': {
    bg: 'bg-[#F2F1F6]',
    text: 'text-[#625D73]',
    ring: 'ring-[#E2E0EC]',
    dot: 'bg-[#9892A8]',
    shortLabel: '컷 미공개',
  },
  '참고(미공개)': {
    bg: 'bg-[#F2F1F6]',
    text: 'text-[#625D73]',
    ring: 'ring-[#E2E0EC]',
    dot: 'bg-[#9892A8]',
    shortLabel: '미공개',
  },
  '지원제한(2028 일반고전용)': {
    bg: 'bg-[#FEE2E2]',
    text: 'text-[#991B1B]',
    ring: 'ring-[#FCA5A5]',
    dot: 'bg-[#DC2626]',
    shortLabel: '지원제한(일반고전용)',
  },
};

export interface UnivTheme {
  badgeBg: string;
  badgeText: string;
  accent: string;
  shortMark: string;
  logoFile: string;
}

const DEFAULT_BADGE = {
  badgeBg: 'bg-[#F2F1F7]',
  badgeText: 'text-[#1F1B2C]',
};

export const UNIV_THEMES: Record<string, UnivTheme> = {
  서울대: { ...DEFAULT_BADGE, accent: '#0F0F70', shortMark: '샤', logoFile: 'snu.svg' },
  연세대: { ...DEFAULT_BADGE, accent: '#003876', shortMark: 'Y', logoFile: 'yonsei.svg' },
  고려대: { ...DEFAULT_BADGE, accent: '#8B0029', shortMark: 'K', logoFile: 'korea.svg' },
  서강대: { ...DEFAULT_BADGE, accent: '#B01D2D', shortMark: 'S', logoFile: 'sogang.png' },
  성균관대: { ...DEFAULT_BADGE, accent: '#004C3F', shortMark: '성', logoFile: 'skku.png' },
  한양대: { ...DEFAULT_BADGE, accent: '#0E4A84', shortMark: 'H', logoFile: 'hanyang.png' },
  중앙대: { ...DEFAULT_BADGE, accent: '#005CB9', shortMark: 'C', logoFile: 'cau.png' },
  경희대: { ...DEFAULT_BADGE, accent: '#9E1B32', shortMark: '경', logoFile: 'khu.png' },
  한국외대: { ...DEFAULT_BADGE, accent: '#002D56', shortMark: '외', logoFile: 'hufs.svg' },
  서울시립대: { ...DEFAULT_BADGE, accent: '#0051A3', shortMark: '시', logoFile: 'uos.svg' },
  건국대: { ...DEFAULT_BADGE, accent: '#036B3F', shortMark: '건', logoFile: 'konkuk.svg' },
  동국대: { ...DEFAULT_BADGE, accent: '#D96514', shortMark: '동', logoFile: 'dongguk.png' },
  홍익대: { ...DEFAULT_BADGE, accent: '#002D72', shortMark: '홍', logoFile: 'hongik.svg' },
  이화여대: { ...DEFAULT_BADGE, accent: '#00462A', shortMark: '이', logoFile: 'ewha.svg' },
  숙명여대: { ...DEFAULT_BADGE, accent: '#00338D', shortMark: '숙', logoFile: 'sookmyung.svg' },
  국민대: { ...DEFAULT_BADGE, accent: '#2A2633', shortMark: '국', logoFile: 'kookmin.png' },
  숭실대: { ...DEFAULT_BADGE, accent: '#0072BC', shortMark: '숭', logoFile: 'ssu.png' },
  세종대: { ...DEFAULT_BADGE, accent: '#B5121B', shortMark: '세', logoFile: 'sejong.svg' },
  단국대: { ...DEFAULT_BADGE, accent: '#004098', shortMark: '단', logoFile: 'dankook.png' },
  서울과기대: { ...DEFAULT_BADGE, accent: '#003A70', shortMark: '과', logoFile: 'seoultech.png' },
  아주대: { ...DEFAULT_BADGE, accent: '#0054A6', shortMark: '아', logoFile: 'ajou.png' },
  인하대: { ...DEFAULT_BADGE, accent: '#005BAC', shortMark: '인', logoFile: 'inha.png' },
  // 지방 거점국립대 9개교 (서울대 포함 10개교)
  강원대: { ...DEFAULT_BADGE, accent: '#004A98', shortMark: '강', logoFile: 'kangwon.png' },
  충북대: { ...DEFAULT_BADGE, accent: '#8E1B3A', shortMark: '충북', logoFile: 'cbnu.png' },
  충남대: { ...DEFAULT_BADGE, accent: '#003F87', shortMark: '충남', logoFile: 'cnu.png' },
  전북대: { ...DEFAULT_BADGE, accent: '#5B2C6F', shortMark: '전북', logoFile: 'jbnu.png' },
  전남대: { ...DEFAULT_BADGE, accent: '#006B3F', shortMark: '전남', logoFile: 'jnu.svg' },
  경북대: { ...DEFAULT_BADGE, accent: '#C8102E', shortMark: '경북', logoFile: 'knu.png' },
  부산대: { ...DEFAULT_BADGE, accent: '#004B8D', shortMark: '부산', logoFile: 'pnu.svg' },
  경상국립대: { ...DEFAULT_BADGE, accent: '#0066B3', shortMark: '경상', logoFile: 'gnu.png' },
  제주대: { ...DEFAULT_BADGE, accent: '#005A8B', shortMark: '제주', logoFile: 'jejunu.png' },
  // 전국 교대 10개교 + 한국교원대 1개교
  서울교대: { ...DEFAULT_BADGE, accent: '#1B365D', shortMark: '서교', logoFile: 'snue.png' },
  경인교대: { ...DEFAULT_BADGE, accent: '#005BAC', shortMark: '경인', logoFile: 'ginue.png' },
  춘천교대: { ...DEFAULT_BADGE, accent: '#007A53', shortMark: '춘교', logoFile: 'cnue.png' },
  청주교대: { ...DEFAULT_BADGE, accent: '#0054A6', shortMark: '청교', logoFile: 'cje.png' },
  공주교대: { ...DEFAULT_BADGE, accent: '#004E89', shortMark: '공교', logoFile: 'gjue.png' },
  전주교대: { ...DEFAULT_BADGE, accent: '#1E6091', shortMark: '전교', logoFile: 'jnue.png' },
  광주교대: { ...DEFAULT_BADGE, accent: '#2D6A4F', shortMark: '광교', logoFile: 'gnue.png' },
  대구교대: { ...DEFAULT_BADGE, accent: '#005F73', shortMark: '대교', logoFile: 'dnue.png' },
  부산교대: { ...DEFAULT_BADGE, accent: '#0A4D8C', shortMark: '부교', logoFile: 'bnue.png' },
  진주교대: { ...DEFAULT_BADGE, accent: '#1D4E89', shortMark: '진교', logoFile: 'cue.png' },
  한국교원대: { ...DEFAULT_BADGE, accent: '#003876', shortMark: '교원', logoFile: 'knue.png' },
};

export type UnivGroupKey = '전체' | '수도권' | '거점국립' | '교대·교원';

export const METRO_22_SET = new Set([
  '서울대', '연세대', '고려대', '서강대', '성균관대', '한양대',
  '이화여대', '중앙대', '경희대', '한국외대', '서울시립대', '건국대',
  '동국대', '홍익대', '숙명여대', '국민대', '숭실대', '세종대',
  '단국대', '서울과기대', '아주대', '인하대',
]);

export const FLAGSHIP_NATIONAL_SET = new Set([
  '서울대', '강원대', '충북대', '충남대', '전북대', '전남대',
  '경북대', '부산대', '경상국립대',
]);

export const EDU_UNIV_SET = new Set([
  '서울교대', '경인교대', '춘천교대', '청주교대', '공주교대',
  '전주교대', '광주교대', '대구교대', '부산교대', '진주교대', '한국교원대',
]);

export function matchesUnivSelection(univ: string, selected: string): boolean {
  if (!selected || selected === '전체') return true;
  if (selected === 'GROUP:수도권') return METRO_22_SET.has(univ);
  if (selected === 'GROUP:거점국립') return FLAGSHIP_NATIONAL_SET.has(univ);
  if (selected === 'GROUP:교대·교원') return EDU_UNIV_SET.has(univ);
  return univ === selected;
}

export const EXCEL_DOWNLOAD_URL = `${import.meta.env.BASE_URL}downloads/national42_2029_admissions_db.xlsx`;
export const EXCEL_DOWNLOAD_FILENAME = '전국주요42개대학_3개년입결_2029맞춤DB.xlsx';
