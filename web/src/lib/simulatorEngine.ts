import type {
  HakjongPosition,
  HighSchoolType,
  JeongsiJudgment,
  SusiJudgment,
  SusiSimRow,
} from '../types';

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
 * 엑셀 Sheet 4 Z17:Z... 정시 판정 수식 1:1 구현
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
