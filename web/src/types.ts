export type HighSchoolType = 'general' | 'jasago' | 'foreign' | 'science';

export type SimMode = 'gyogwa' | 'hakjong' | 'jeongsi';

export type SusiJudgment =
  | '안정'
  | '적정'
  | '소신'
  | '상향'
  | '참고(1등급내 경합)'
  | '참고(단년도)'
  | '참고(컷미공개)';

export type HakjongPosition =
  | '내신 여유 구간'
  | '70%컷 부근(참고)'
  | '내신 열세 구간'
  | '참고(1등급내 경합)'
  | '참고(단년도)'
  | '참고(컷미공개)'
  | '지원제한(2028 일반고전용)';

export type JeongsiJudgment =
  | '안정'
  | '적정'
  | '소신'
  | '상향'
  | '참고(미공개)';

export interface StudentProfile {
  /** ① 학생 5등급제 내신 평균 (1.00 ~ 5.00) */
  grade5: number;
  /** ② 학생 추정 상위 누적 백분위(%) - null이면 미입력(5등급 중앙보간 자동 적용) */
  customCumPct: number | null;
  /** ③ 모의고사 국수탐 평균 백분위 (0 ~ 100) */
  mockPct: number;
  /** ④ 출신 고교 유형 (학종 해석 보정용) */
  highSchoolType: HighSchoolType;
}

export interface SusiSimRow {
  id: number;
  u: string;
  t: string; // 교과 | 종합 | 논술
  adm: string;
  tr: string; // 인문 | 자연 | 자유전공 | 예체능
  d: string; // 표준모집단위명
  c24: number | null;
  c25: number | null;
  c26: number | null;
  avg: number | null;
  trend: string;
  reqPct: number | null;
  g5Label: string;
  q26: number | null;
  r26: number | null;
  note: string;
  /** 실제 70%컷 보유 연도 수 (1~3) */
  yrCnt?: number;
  /** 3개년 내 최고-최저 컷 편차(등급) */
  spread?: number | null;
  /** 특목·자사고 혼재 영향도 */
  hsBias?: 'high' | 'mid' | 'low';
  /** 50%컷 ↔ 70%컷 실측 등급 분포폭 */
  cutGap?: number | null;
  /** 입학처 공식 등급 표준편차 (공개 대학·학과 한정) */
  gradeStd?: number | null;
  /** 일반고 조회 시 3중 실증 기반 보수 보정폭(%p: 0 | 1.5 | 3.0 | 4.5) */
  genAdjPct?: number;
  /** 지원자격 제한 플래그 */
  eligFlag?: 'general_only_2028' | 'regional_only' | null;
  /** 수능 최저학력기준 적용 여부 */
  csatMin?: boolean;
  /** 면접 평가 유무 */
  interview?: boolean;
  /** 전형 특성 요약 태그 */
  tags?: string[];
}

export interface JeongsiSimRow {
  id: number;
  u: string;
  gun: string; // 가 | 나 | 다
  adm: string;
  tr: string;
  d: string;
  p24: number | null;
  p25: number | null;
  p26: number | null;
  s24?: '70' | 'off80' | null;
  s25?: '70' | 'off80' | null;
  s26?: '70' | 'off80' | null;
  basis?: '70%컷' | '70%컷+80%평균보완' | '입학처80%평균' | string;
  avg: number | null;
  trend: string;
  q26: number | null;
  r26: number | null;
  note: string;
}

export interface SusiRawRow {
  id: number;
  yr: number;
  u: string;
  t: string;
  adm: string;
  tr: string;
  dept: string;
  stdDept: string;
  quota: number | null;
  app: number | null;
  rate: number | null;
  wait: number | null;
  c50: number | null;
  c70: number | null;
  cAvg: number | null;
  cInit: number | null;
  realRate: number | null;
  minPassRate: number | null;
  replRate: number | null;
  sc50: number | null;
  sc70: number | null;
  cMin: number | null;
  src: string;
  url: string;
  note: string;
}

export interface JeongsiRawRow {
  id: number;
  yr: number;
  u: string;
  gun: string;
  adm: string;
  tr: string;
  dept: string;
  stdDept: string;
  quota: number | null;
  app: number | null;
  rate: number | null;
  wait: number | null;
  sMax: number | null;
  s50: number | null;
  s70: number | null;
  p50: number | null;
  p70: number | null;
  eng: number | null;
  k50: number | null;
  m50: number | null;
  t50: number | null;
  e50: number | null;
  h50: number | null;
  k70: number | null;
  m70: number | null;
  t70: number | null;
  e70: number | null;
  h70: number | null;
  offBasis: string;
  offK: number | null;
  offM: number | null;
  offT: number | null;
  offAvg: number | null;
  offEng: number | null;
  offStd: number | null;
  src: string;
  url: string;
  note: string;
}

export interface Reform2028Item {
  대학명: string;
  수시_교과전형_5등급제반영및정성평가여부: string;
  '수시_학종_주요변화(면접/수능최저등)': string;
  정시_학생부반영여부및비율: string;
  정시_통합수능_영역별반영특징: string;
  '2029학년도_현고1_준비포인트': string;
  출처URL_및_발표시점: string;
}

export interface DashboardUnivRow {
  batch: string;
  univ: string;
  fullName: string;
  s24: number;
  s25: number;
  s26: number;
  sTotal: number;
  j24: number;
  j25: number;
  j26: number;
  jTotal: number;
  officialPct: number;
  subjectPctCount: number;
  extraCount: number;
  has2028Pdf: boolean;
  status: string;
  notes: string;
  url: string;
}

export interface UnivHsTypeYearRow {
  year: number;
  total: number;
  generalCnt: number;
  generalPct: number;
  autonomousCnt: number;
  autonomousPct: number;
  jasagoCnt: number;
  jasagoPct: number;
  jagongCnt: number;
  jagongPct: number;
  specialCnt: number;
  specialPct: number;
  specialCoreCnt: number;
  specialCorePct: number;
  scienceCnt: number;
  sciencePct: number;
  foreignCnt: number;
  foreignPct: number;
  artsPeCnt: number;
  meisterCnt: number;
  giftedCnt: number;
  giftedPct: number;
  vocationalCnt: number;
  vocationalPct: number;
  otherCnt: number;
  otherPct: number;
  nonGenCorePct: number;
}

export interface UnivHsByAdmissionRow {
  year: number;
  category: string;
  admission: string;
  total: number | null;
  generalPct: number;
  jagongPct: number | null;
  jasagoPct: number | null;
  specialCorePct: number;
  giftedPct: number;
  nonGenCorePct: number;
  source: string;
}

export interface UnivHsTypeStat {
  yearsCount: number;
  totalFreshmen3yr: number;
  generalPct: number;
  autonomousPct: number;
  jasagoPct: number;
  jagongPct: number;
  specialPct: number;
  specialCorePct: number;
  sciencePct: number;
  foreignPct: number;
  artsPePct: number;
  meisterPct: number;
  giftedPct: number;
  vocationalPct: number;
  otherPct: number;
  nonGenCorePct: number;
  specialHasArts: boolean;
  campusNote: string;
  yearly: UnivHsTypeYearRow[];
  byAdmission: UnivHsByAdmissionRow[];
}

export interface HsTypeSummaryPayload {
  years: number[];
  sourceLabel: string;
  byUniv: Record<string, UnivHsTypeStat>;
}

export interface SimMetaPayload {
  meta: {
    generatedAt: string;
    totalSusi: number;
    totalJeongsi: number;
    totalExtra?: number;
    totalRecords: number;
    susiSimCount: number;
    jeongsiSimCount: number;
    universities: string[];
    batch1: string[];
    batch2: string[];
    batch3?: string[];
    batch4?: string[];
    batch5?: string[];
  };
  hsStats?: HsTypeSummaryPayload;
  dashboard: DashboardUnivRow[];
  reform2028: Reform2028Item[];
  susiSim: SusiSimRow[];
  jeongsiSim: JeongsiSimRow[];
}

export interface CollectionLogPayload {
  universities: Record<
    string,
    {
      url: string;
      raw_files: string[];
      has_2028_pdf: boolean;
      susi_counts: Record<string, number>;
      jeongsi_counts: Record<string, number>;
      status: string;
      missing_or_notes: string;
    }
  >;
  dept_mappings: Array<{
    대학명: string;
    원모집단위명: string;
    표준모집단위명: string;
    변동구분: string;
    비고: string;
  }>;
}

export interface UnivExtraSummaryItem {
  yr: number | null;
  gubun: string;
  adm: string;
  dept: string;
  cat: string;
  item: string;
  val: string | number;
  unit: string;
  src: string;
}

export interface UnivDeptExtra {
  mathRatios: Record<string, Record<string, number>>;
  tamguRatios: Record<string, Record<string, number>>;
  quota2027: Array<{ gubun: string; adm: string; val: string | number }>;
  stdDev: Record<string, number>;
}

export interface UnivExtraUnivEntry {
  officialPct: number;
  subjectPctCount: number;
  extraCount: number;
  rawFiles: string[];
  summaryTables: UnivExtraSummaryItem[];
  deptExtras: Record<string, UnivDeptExtra>;
}

export interface UnivExtraPayload {
  generatedAt: string;
  byUniv: Record<string, UnivExtraUnivEntry>;
}
