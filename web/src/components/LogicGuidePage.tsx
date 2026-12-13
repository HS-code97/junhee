import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  Compass,
  Filter,
  GitBranch,
  Layers,
  MapPin,
  Scale,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import type { JeongsiSimRow, SimMetaPayload, StudentProfile, SusiSimRow } from '../types';
import {
  G5_TABLE,
  G9_TABLE,
  HIGH_SCHOOL_LABELS,
  JUDGMENT_STYLES,
  checkRowEligibility,
  evaluateJeongsiPrecision,
  evaluateSusiPrecision,
  getEffectiveMockPct,
  getEffectiveStudentCumPct,
  grade5ToCumPct,
  normalizeHighSchoolType,
  normalizeRegionCode,
} from '../lib/simulatorEngine';

const STORAGE_PROFILE_KEY = 'admissions2029_profile_v2';

const DEFAULT_PROFILE: StudentProfile = {
  grade5: 1.65,
  customCumPct: 16.0,
  mockPct: 84.0,
  highSchoolType: 'general',
  region: '서울',
  generalSchoolLevel: 'normal',
  gender: 'any',
  jeongsiInputMode: 'simple',
  korPct: 84.0,
  mathPct: 84.0,
  tamPct: 84.0,
  engGrade: 2,
  examDiffPref: 'neutral',
};

function loadSavedProfile(): StudentProfile {
  try {
    const saved = localStorage.getItem(STORAGE_PROFILE_KEY);
    if (saved) {
      const parsed = { ...DEFAULT_PROFILE, ...JSON.parse(saved) } as StudentProfile;
      parsed.highSchoolType = normalizeHighSchoolType(parsed.highSchoolType);
      parsed.region = normalizeRegionCode(parsed.region);
      if (parsed.customCumPct === null || Number.isNaN(parsed.customCumPct)) {
        parsed.customCumPct = Math.round(grade5ToCumPct(parsed.grade5) * 10) / 10;
      }
      if (parsed.korPct === null || Number.isNaN(parsed.korPct)) parsed.korPct = parsed.mockPct;
      if (parsed.mathPct === null || Number.isNaN(parsed.mathPct)) parsed.mathPct = parsed.mockPct;
      if (parsed.tamPct === null || Number.isNaN(parsed.tamPct)) parsed.tamPct = parsed.mockPct;
      if (!parsed.engGrade || Number.isNaN(parsed.engGrade)) parsed.engGrade = 2;
      return parsed;
    }
  } catch {
    /* ignore */
  }
  return DEFAULT_PROFILE;
}

type PresetKey = 'mine' | 'caseA' | 'caseB' | 'caseC';

const PRESET_PROFILES: Record<Exclude<PresetKey, 'mine'>, { label: string; desc: string; profile: StudentProfile }> = {
  caseA: {
    label: '사례 A · 서울 일반고 (1.35 / 모의 68)',
    desc: '내신 최상위지만 수능 모의고사 4등급대 · 지방 지역인재 차단 및 수능최저 미달 제어 확인',
    profile: {
      ...DEFAULT_PROFILE,
      grade5: 1.35,
      customCumPct: 5.0,
      mockPct: 68.0,
      korPct: 68.0,
      mathPct: 68.0,
      tamPct: 68.0,
      engGrade: 3,
      region: '서울',
    },
  },
  caseB: {
    label: '사례 B · 대구 일반고 (2.10 / 모의 82)',
    desc: '대구 고교 재학 · 경북대/대구교대 대구지역인재 허용 vs 타권역·경북지역인재 차단 확인',
    profile: {
      ...DEFAULT_PROFILE,
      grade5: 2.1,
      customCumPct: 24.5,
      mockPct: 82.0,
      korPct: 82.0,
      mathPct: 82.0,
      tamPct: 82.0,
      engGrade: 2,
      region: '대구',
    },
  },
  caseC: {
    label: '사례 C · 수학 강점 정시 (국84·수96·탐90)',
    desc: '단순 평균은 90.0이지만 수학 고비중 대학(과기대·홍익대)과 국어 고비중 대학의 환산 역전 확인',
    profile: {
      ...DEFAULT_PROFILE,
      grade5: 2.4,
      customCumPct: 30.0,
      mockPct: 90.0,
      jeongsiInputMode: 'detailed',
      korPct: 84.0,
      mathPct: 96.0,
      tamPct: 90.0,
      engGrade: 1,
      region: '서울',
    },
  },
};

export const LogicGuidePage: React.FC = () => {
  const [savedProfile] = useState<StudentProfile>(loadSavedProfile);
  const [preset, setPreset] = useState<PresetKey>('mine');
  const [simData, setSimData] = useState<SimMetaPayload | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch(`${import.meta.env.BASE_URL}data/sim_meta_2029.json`)
      .then((r) => (r.ok ? r.json() : null))
      .then((json: SimMetaPayload | null) => {
        if (!cancelled && json) setSimData(json);
      })
      .catch(() => null);
    return () => {
      cancelled = true;
    };
  }, []);

  const activeProfile = preset === 'mine' ? savedProfile : PRESET_PROFILES[preset].profile;
  const activeCum = getEffectiveStudentCumPct(activeProfile.grade5, activeProfile.customCumPct);
  const activeMock = getEffectiveMockPct(activeProfile);
  const activeRegion = normalizeRegionCode(activeProfile.region);
  const activeHs = normalizeHighSchoolType(activeProfile.highSchoolType);
  const simHomeUrl = `${import.meta.env.BASE_URL}?from=logic`;

  // Real-time trace computation against actual dataset
  const trace = useMemo(() => {
    if (!simData) return null;
    const susi = simData.susiSim.filter((r) => r.u !== '제주대');
    const jeongsi = simData.jeongsiSim.filter((r) => r.u !== '제주대');

    let susiEligible = 0;
    let susiRegExcluded = 0;
    let susiSpecExcluded = 0;
    for (const r of susi) {
      if (r.t === '논술') continue;
      const el = checkRowEligibility(r, activeProfile, false);
      if (el.eligible) susiEligible += 1;
      else if (el.reason === 'regional_ineligible') susiRegExcluded += 1;
      else if (el.reason === 'special_or_abolished') susiSpecExcluded += 1;
    }

    let jEligible = 0;
    let jRegExcluded = 0;
    for (const r of jeongsi) {
      const el = checkRowEligibility(r, activeProfile, false);
      if (el.eligible) jEligible += 1;
      else if (el.reason === 'regional_ineligible') jRegExcluded += 1;
    }

    const pickSusi = (u: string, admPart: string): SusiSimRow | undefined =>
      susi.find(
        (r) =>
          r.u === u &&
          r.t === '교과' &&
          r.adm.includes(admPart) &&
          (r.yrCnt ?? 1) >= 2 &&
          r.reqPct !== null
      ) || susi.find((r) => r.u === u && r.adm.includes(admPart));

    const susiSamples = [
      pickSusi('동국대', '학교장추천'),
      pickSusi('고려대', '학교추천'),
      pickSusi('서강대', '지역균형'),
      pickSusi('중앙대', '지역균형'),
      pickSusi('경북대', '지역인재'),
      susi.find((r) => r.u === '대구교대' && r.adm.includes('대구지역인재')),
      susi.find((r) => r.u === '대구교대' && r.adm.includes('경북지역인재')),
    ].filter((x): x is SusiSimRow => Boolean(x));

    const susiEvaluatedSamples = susiSamples.map((row) => ({
      row,
      elig: checkRowEligibility(row, activeProfile, false),
      prec: evaluateSusiPrecision(row, activeProfile, activeCum),
    }));

    const pickJeongsi = (u: string, tr: string): JeongsiSimRow | undefined =>
      jeongsi.find((r) => r.u === u && r.tr === tr && r.avg !== null && !r.specType);

    const jeongsiSamples = [
      pickJeongsi('서울과기대', '자연'),
      pickJeongsi('홍익대', '자연'),
      pickJeongsi('서강대', '인문'),
      pickJeongsi('국민대', '인문'),
      pickJeongsi('단국대', '자연'),
    ].filter((x): x is JeongsiSimRow => Boolean(x));

    const jeongsiEvaluatedSamples = jeongsiSamples.map((row) => ({
      row,
      prec: evaluateJeongsiPrecision(row, activeProfile, activeCum),
    }));

    return {
      susiEligible,
      susiRegExcluded,
      susiSpecExcluded,
      jEligible,
      jRegExcluded,
      susiEvaluatedSamples,
      jeongsiEvaluatedSamples,
    };
  }, [simData, activeProfile, activeCum]);

  const anchors = [
    { id: 'sec-pipeline', label: '① 5단계 선정 절차' },
    { id: 'sec-trace', label: '② 내 성적 실시간 추적' },
    { id: 'sec-eligibility', label: '③ 지역·자격 필터' },
    { id: 'sec-susi', label: '④ 수시(교과·학종) 로직' },
    { id: 'sec-jeongsi', label: '⑤ 정시 대학별 환산' },
    { id: 'sec-parity', label: '⑥ 데이터·무결성 검증' },
  ];

  return (
    <div className="min-h-screen flex flex-col text-[#1F1B2C]">
      {/* Sticky Top Header */}
      <header className="glass-bar sticky top-0 z-30 border-b border-[#E6E4EE] pt-safe">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-2 px-4 py-2.5">
          <div className="flex min-w-0 items-center gap-2.5">
            <a
              href={simHomeUrl}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#E4DBFA] text-[#1F1B2C] transition hover:bg-[#D7CBF8]"
              aria-label="시뮬레이터 홈으로"
            >
              <Compass className="h-5 w-5" />
            </a>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="truncate text-[15px] font-extrabold tracking-tight text-[#1F1B2C]">
                  2029 대입 나침반
                </span>
                <span className="rounded-full bg-[#EFEBFB] px-2 py-0.5 text-[10px] font-extrabold text-[#5A4896] whitespace-nowrap">
                  선정 원리 · 알고리즘 백서
                </span>
              </div>
              <p className="truncate text-[11px] font-medium text-[#7A748A]">
                내 성적에 맞는 대학이 어떤 입시 논리와 절차로 선정되는지 공개합니다
              </p>
            </div>
          </div>

          <a
            href={simHomeUrl}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-[#1F1B2C] px-3 py-2 text-xs font-extrabold text-white shadow-xs transition hover:bg-[#312B44] active:scale-95"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>내 입결 비교로 돌아가기</span>
          </a>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 space-y-6 px-3.5 sm:px-5 pt-5 pb-16">
        {/* Hero Banner */}
        <section className="rounded-[28px] bg-gradient-to-br from-[#EDE6FC] via-[#F4F0FD] to-[#E6F5F2] p-5 sm:p-7 ring-1 ring-[#DDD5F3]">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-white/90 px-3 py-1 text-[11px] font-extrabold text-[#5A4896] ring-1 ring-[#D8CEEF]">
              <BookOpenCheck className="h-3.5 w-3.5" />
              ADMISSIONS COMPASS 2029 · ENGINE ARCHITECTURE
            </span>
            <span className="rounded-full bg-white/80 px-2.5 py-1 text-[11px] font-bold text-[#1E6F64]">
              단순 커트라인 뺄셈 배제 · 41개교 실전 로직 탑재
            </span>
          </div>

          <h1 className="mt-3 text-xl sm:text-2xl font-extrabold tracking-tight text-[#1F1B2C] leading-snug">
            내 성적에 맞는 대학, 어떤 논리와 절차로 선정될까요?
          </h1>
          <p className="mt-2 max-w-3xl text-xs sm:text-[13px] leading-relaxed text-[#494459]">
            수험생이 입력할 수 있는 정보는 내신과 모의고사, 고교 정보뿐이지만 실제 대학은{' '}
            <strong className="text-[#1F1B2C]">법정 지역인재 권역 · 교과 서류평가 비율 · 2028 수능최저 · 정시 표점/백분위 유불리 · 영역별 가중치</strong>로 당락을 가릅니다.{' '}
            2029 대입 나침반이 착시를 제거하기 위해 구축한 <strong>5단계 정밀 판정 알고리즘</strong>을 전부 공개합니다.
          </p>

          {/* 4 KPI Trust Cards */}
          <div className="mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            {[
              { title: '41개 주요 대학', sub: '2028 시행계획 전형 로직 반영', accent: 'text-[#5A4896]' },
              { title: '20,262건 원천 DB', sub: '입학처 1순위 + 어디가 3개년', accent: 'text-[#1E6F64]' },
              { title: '대학알리미 4-자', sub: '42개교 3개년 고교유형 공시', accent: 'text-[#B53F74]' },
              { title: '17개 시·도 법령', sub: '지방대육성법 지역인재 필터', accent: 'text-[#1F1B2C]' },
            ].map((k) => (
              <div key={k.title} className="rounded-2xl bg-white/90 p-3 ring-1 ring-[#E4E0F2]">
                <div className={`text-sm sm:text-[15px] font-extrabold ${k.accent}`}>{k.title}</div>
                <div className="mt-0.5 text-[11px] font-medium text-[#5F5A70]">{k.sub}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Sticky Quick Anchor Nav */}
        <nav className="flex items-center gap-1.5 overflow-x-auto no-scrollbar rounded-2xl bg-white/90 p-2 ring-1 ring-[#E6E4EE]">
          {anchors.map((a) => (
            <a
              key={a.id}
              href={`#${a.id}`}
              className="shrink-0 rounded-xl bg-[#F3F2F7] px-3 py-1.5 text-xs font-bold text-[#494459] transition hover:bg-[#1F1B2C] hover:text-white"
            >
              {a.label}
            </a>
          ))}
        </nav>

        {/* Section 1: 5-Stage Pipeline */}
        <section id="sec-pipeline" className="glass-card rounded-[26px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] space-y-4">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#E4DBFA] text-[#4A3B82]">
              <GitBranch className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#1F1B2C]">
                ① 한눈에 보는 5단계 대학 선정 파이프라인
              </h2>
              <p className="text-xs text-[#686378]">
                모든 모집단위는 아래 5개의 관문을 순서대로 통과한 뒤 최종 라벨을 받습니다.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-5">
            {[
              {
                step: 'STEP 1',
                title: '지원자격 하드 게이트',
                desc: '17개 시·도 지역인재, 성별(여대), 특수자격(재직자·영농·배려), 실기, 2028 폐지전형 우선 차단',
                bg: 'bg-[#FCEEF4] ring-[#F2C3D8]',
                tag: 'text-[#B53F74]',
              },
              {
                step: 'STEP 2',
                title: '전형 성격 3분할',
                desc: '수시·교과(정량/서류혼합) · 수시·종합(분포 참고) · 정시(가중 환산) 분리. 논술은 비교 제외',
                bg: 'bg-[#EFEBFB] ring-[#D8CEEF]',
                tag: 'text-[#5A4896]',
              },
              {
                step: 'STEP 3',
                title: '척도 표준화 · 가중 환산',
                desc: '수시는 5등급↔9등급 누적% 보간, 정시는 대학별 국·수·탐 가중치 적용',
                bg: 'bg-[#E8F6F1] ring-[#BEE4D7]',
                tag: 'text-[#1D6E5C]',
              },
              {
                step: 'STEP 4',
                title: '2028 대입개편 교차보정',
                desc: '교과 서류비율·2028 수능최저·학종 비일반고 보정·정시 표점/영어/학생부 반영',
                bg: 'bg-[#FDF5E4] ring-[#F2D7A4]',
                tag: 'text-[#8F5B10]',
              },
              {
                step: 'STEP 5',
                title: '동적 임계값 최종 판정',
                desc: '학과 50↔70컷 폭·충원율·상위권 밀집도 반영해 현실적인 안정/적정/소신 도출',
                bg: 'bg-[#EBF3FC] ring-[#C3DBF4]',
                tag: 'text-[#245D94]',
              },
            ].map((s) => (
              <div key={s.step} className={`rounded-2xl p-3.5 ring-1 ${s.bg}`}>
                <div className={`text-[10.5px] font-extrabold ${s.tag}`}>{s.step}</div>
                <div className="mt-1 text-[13px] font-extrabold text-[#1F1B2C]">{s.title}</div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#494459]">{s.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Section 2: Interactive Real-Time Trace */}
        <section id="sec-trace" className="glass-card rounded-[26px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#DFF2EE] text-[#1E6F64]">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-base font-extrabold text-[#1F1B2C]">
                  ② 내 성적(또는 대표 사례) 실시간 선정 절차 추적
                </h2>
                <p className="text-xs text-[#686378]">
                  시뮬레이터에 입력된 내 성적이나 대표 수험생 사례를 선택하면 실제 판정 엔진이 계산한 과정을 즉시 보여줍니다.
                </p>
              </div>
            </div>
          </div>

          {/* Preset Buttons */}
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setPreset('mine')}
              className={`rounded-xl px-3 py-1.5 text-xs font-extrabold ring-1 transition ${
                preset === 'mine'
                  ? 'bg-[#1F1B2C] text-white ring-[#1F1B2C]'
                  : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC] hover:bg-[#EAE8F2]'
              }`}
            >
              내 저장 프로필 ({normalizeRegionCode(savedProfile.region)} · {savedProfile.grade5.toFixed(2)}등급 · 모의 {getEffectiveMockPct(savedProfile).toFixed(1)})
            </button>
            {(['caseA', 'caseB', 'caseC'] as const).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setPreset(k)}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold ring-1 transition ${
                  preset === k
                    ? 'bg-[#5D49A6] text-white ring-[#5D49A6]'
                    : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC] hover:bg-[#EAE8F2]'
                }`}
              >
                {PRESET_PROFILES[k].label}
              </button>
            ))}
          </div>

          {/* Active Profile Pill */}
          <div className="rounded-2xl bg-[#F6F5FA] p-3.5 text-xs ring-1 ring-[#E8E6F0]">
            <div className="flex flex-wrap items-center gap-2 font-bold text-[#1F1B2C] tabular-nums">
              <span className="rounded-lg bg-white px-2 py-0.5 ring-1 ring-[#DFDDE8]">
                고교 소재지: {activeRegion}
              </span>
              <span className="rounded-lg bg-white px-2 py-0.5 ring-1 ring-[#DFDDE8]">
                고교유형: {HIGH_SCHOOL_LABELS[activeHs].label}
                {activeHs === 'general' && activeProfile.generalSchoolLevel === 'competitive'
                  ? ' (학력우수)'
                  : ''}
              </span>
              <span className="rounded-lg bg-white px-2 py-0.5 ring-1 ring-[#DFDDE8]">
                내신 5등급: {activeProfile.grade5.toFixed(2)} (교내 상위 {activeCum.toFixed(1)}%)
              </span>
              <span className="rounded-lg bg-white px-2 py-0.5 ring-1 ring-[#DFDDE8]">
                모의 백분위: {activeMock.toFixed(1)}
                {activeProfile.jeongsiInputMode === 'detailed' &&
                activeProfile.korPct !== null &&
                activeProfile.mathPct !== null &&
                activeProfile.tamPct !== null
                  ? ` (국${activeProfile.korPct}·수${activeProfile.mathPct}·탐${activeProfile.tamPct})`
                  : ''}{' '}
                · 영{activeProfile.engGrade}등급
              </span>
            </div>
            {preset !== 'mine' && (
              <p className="mt-1.5 text-[11px] font-semibold text-[#5A4896]">
                💡 검증 포인트: {PRESET_PROFILES[preset].desc}
              </p>
            )}
          </div>

          {!trace ? (
            <div className="rounded-2xl bg-[#F6F5FA] py-6 text-center text-xs text-[#7A748A]">
              실제 41개교 입결 데이터를 불러와 실시간 추적 결과를 계산 중입니다...
            </div>
          ) : (
            <div className="space-y-4">
              {/* Gate summary */}
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
                <div className="rounded-2xl bg-[#FAF9FC] p-3 ring-1 ring-[#E6E4EE]">
                  <div className="font-extrabold text-[#C23B76]">[1단계 게이트 · 수시] 자격 필터 결과</div>
                  <p className="mt-1 text-[11.5px] text-[#494459] tabular-nums">
                    지원 가능 <strong>{trace.susiEligible.toLocaleString()}건</strong> 통과 ·{' '}
                    <span className="text-[#991B1B] font-bold">
                      타 권역 지역인재 {trace.susiRegExcluded}건 자동 차단
                    </span>{' '}
                    · 특수/실기 {trace.susiSpecExcluded}건 격리
                  </p>
                </div>
                <div className="rounded-2xl bg-[#FAF9FC] p-3 ring-1 ring-[#E6E4EE]">
                  <div className="font-extrabold text-[#0E7D70]">[1단계 게이트 · 정시] 자격 필터 결과</div>
                  <p className="mt-1 text-[11.5px] text-[#494459] tabular-nums">
                    지원 가능 <strong>{trace.jEligible.toLocaleString()}건</strong> 통과 ·{' '}
                    <span className="text-[#991B1B] font-bold">
                      타 권역 지역인재 {trace.jRegExcluded}건 자동 차단
                    </span>
                  </p>
                </div>
              </div>

              {/* Susi Trace Table */}
              <div>
                <div className="mb-1.5 text-xs font-extrabold text-[#1F1B2C]">
                  ▶ 수시 대표 전형 판정 추적 (지역자격 · 서류비율 · 2028 수능최저 작동 예시)
                </div>
                <div className="overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
                  <table className="w-full min-w-[660px] text-left text-[11px] tabular-nums">
                    <thead className="bg-[#F3F2F7] text-[#494459]">
                      <tr>
                        <th className="px-3 py-2 font-extrabold">대학 · 전형 · 모집단위</th>
                        <th className="px-3 py-2 font-extrabold">1단계 자격</th>
                        <th className="px-3 py-2 font-extrabold">서류비율</th>
                        <th className="px-3 py-2 font-extrabold">2028 수능최저</th>
                        <th className="px-3 py-2 font-extrabold">최종 판정</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EFEFF4] bg-white">
                      {trace.susiEvaluatedSamples.map(({ row, elig, prec }) => {
                        const jSt = JUDGMENT_STYLES[prec.judgment] ?? JUDGMENT_STYLES['참고(컷미공개)'];
                        return (
                          <tr key={row.id}>
                            <td className="px-3 py-2">
                              <strong className="text-[#1F1B2C]">{row.u}</strong>{' '}
                              <span className="text-[#5F5A70]">{row.d}</span>
                              <div className="text-[10px] text-[#7A748A]">
                                {row.adm} (요구 상위 {row.reqPct?.toFixed(1)}%)
                              </div>
                            </td>
                            <td className="px-3 py-2">
                              {elig.eligible ? (
                                <span className="rounded-md bg-[#E8F6F1] px-1.5 py-0.5 text-[10px] font-bold text-[#1D6E5C]">
                                  {elig.isRegionalMatch ? `${activeRegion} 지역 매칭` : '통과'}
                                </span>
                              ) : (
                                <span className="rounded-md bg-[#FEE2E2] px-1.5 py-0.5 text-[10px] font-bold text-[#991B1B]">
                                  차단 ({row.regAllowed?.join('·')} 전용)
                                </span>
                              )}
                            </td>
                            <td className="px-3 py-2 font-bold text-[#494459]">
                              {(row.docRatio ?? 0) > 0 ? `서류 ${row.docRatio}%` : '정량 100%'}
                            </td>
                            <td className="px-3 py-2">
                              <span
                                className={
                                  prec.csatResult.status === 'fail_risk'
                                    ? 'font-extrabold text-[#991B1B]'
                                    : 'text-[#494459]'
                                }
                              >
                                {prec.csatResult.label}
                              </span>
                            </td>
                            <td className="px-3 py-2">
                              {elig.eligible ? (
                                <span
                                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-extrabold ring-1 ${jSt.bg} ${jSt.text} ${jSt.ring}`}
                                >
                                  {jSt.shortLabel}
                                </span>
                              ) : (
                                <span className="text-[10.5px] font-bold text-[#938DA3]">목록 제외</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Jeongsi Trace Table */}
              <div>
                <div className="mb-1.5 text-xs font-extrabold text-[#1F1B2C]">
                  ▶ 정시 대표 대학 맞춤 환산 추적 (동일 평균이라도 대학별 반영비율·지표에 따라 달라지는 환산점수)
                </div>
                <div className="overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
                  <table className="w-full min-w-[660px] text-left text-[11px] tabular-nums">
                    <thead className="bg-[#F3F2F7] text-[#494459]">
                      <tr>
                        <th className="px-3 py-2 font-extrabold">대학 · 모집단위</th>
                        <th className="px-3 py-2 font-extrabold">지표 · 반영비율</th>
                        <th className="px-3 py-2 font-extrabold">기준컷</th>
                        <th className="px-3 py-2 font-extrabold">이 대학 내 환산</th>
                        <th className="px-3 py-2 font-extrabold">최종 판정</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EFEFF4] bg-white">
                      {trace.jeongsiEvaluatedSamples.map(({ row, prec }) => {
                        const jSt = JUDGMENT_STYLES[prec.judgment] ?? JUDGMENT_STYLES['참고(미공개)'];
                        return (
                          <tr key={row.id}>
                            <td className="px-3 py-2">
                              <strong className="text-[#1F1B2C]">
                                {row.u} ({row.gun}군)
                              </strong>{' '}
                              <span className="text-[#5F5A70]">{row.d}</span>
                            </td>
                            <td className="px-3 py-2">
                              <span className="font-bold text-[#5A4896]">{row.metric}</span>{' '}
                              <span className="text-[#5F5A70]">({row.weights?.label})</span>
                            </td>
                            <td className="px-3 py-2 font-bold text-[#1F1B2C]">
                              {prec.effectiveCutPct?.toFixed(1) ?? '-'}
                            </td>
                            <td className="px-3 py-2">
                              <strong className="text-[#0E7D70]">{prec.effectiveStudentPct.toFixed(1)}</strong>{' '}
                              <span className="text-[10px] text-[#686378]">
                                (가중 {prec.subjectDelta >= 0 ? '+' : ''}
                                {prec.subjectDelta.toFixed(1)}p · 영어 {prec.engDelta.toFixed(1)}p)
                              </span>
                            </td>
                            <td className="px-3 py-2">
                              <span
                                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-extrabold ring-1 ${jSt.bg} ${jSt.text} ${jSt.ring}`}
                              >
                                {jSt.shortLabel}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Section 3: Eligibility Gate */}
        <section id="sec-eligibility" className="glass-card rounded-[26px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] space-y-4">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#FCEEF4] text-[#B53F74]">
              <Filter className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#1F1B2C]">
                ③ 1단계 지원자격 게이트: 지역인재 법령 · 특수전형 · 성별 분리
              </h2>
              <p className="text-xs text-[#686378]">
                “서울에 사는 수험생에게 경북대 지역인재가 ‘적정’으로 뜨지 않도록” 17개 시·도 법정 권역을 엄격히 매칭합니다.
              </p>
            </div>
          </div>

          <div className="overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
            <table className="w-full min-w-[580px] text-left text-[11.5px]">
              <thead className="bg-[#F3F2F7] text-[#1F1B2C]">
                <tr>
                  <th className="px-3 py-2 font-extrabold">권역 구분</th>
                  <th className="px-3 py-2 font-extrabold">소속 시·도</th>
                  <th className="px-3 py-2 font-extrabold">광역 지역인재 지원 가능 대학</th>
                  <th className="px-3 py-2 font-extrabold">세부 시·도 한정 예외 (엄격 구분)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFEFF4] bg-white text-[#494459]">
                <tr>
                  <td className="px-3 py-2 font-bold text-[#991B1B]">수도권</td>
                  <td className="px-3 py-2">서울 · 경기 · 인천</td>
                  <td className="px-3 py-2">지방대 지역인재 전체 지원 불가</td>
                  <td className="px-3 py-2">수도권 ‘지역균형’은 전국 고교장추천이므로 제한 없음</td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-bold text-[#1F1B2C]">강원권</td>
                  <td className="px-3 py-2">강원</td>
                  <td className="px-3 py-2">강원대 · 춘천교대(강원교육인재)</td>
                  <td className="px-3 py-2">강원 단일 시·도 일치</td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-bold text-[#1F1B2C]">충청권</td>
                  <td className="px-3 py-2">대전 · 세종 · 충남 · 충북</td>
                  <td className="px-3 py-2">충북대 · 충남대 · 공주교대 · 청주교대 · 한국교원대</td>
                  <td className="px-3 py-2">4개 시·도 공통 지원 가능</td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-bold text-[#1F1B2C]">호남권</td>
                  <td className="px-3 py-2">광주 · 전남 · 전북</td>
                  <td className="px-3 py-2">전남대 · 전북대(2유형)</td>
                  <td className="px-3 py-2">전북대 1유형·전주교대(전북 한정) / 광주교대 광주인재(광주) · 전남인재(전남)</td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-bold text-[#1F1B2C]">대구·경북권</td>
                  <td className="px-3 py-2">대구 · 경북</td>
                  <td className="px-3 py-2">경북대(수시·정시 (지역) 포함)</td>
                  <td className="px-3 py-2">대구교대 대구지역인재(대구 한정) vs 경북지역인재(경북 한정)</td>
                </tr>
                <tr>
                  <td className="px-3 py-2 font-bold text-[#1F1B2C]">부울경권</td>
                  <td className="px-3 py-2">부산 · 울산 · 경남</td>
                  <td className="px-3 py-2">부산대 · 경상국립대 · 부산교대 · 진주교대</td>
                  <td className="px-3 py-2">3개 시·도 공통 지원 가능</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3 text-xs">
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C] flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-[#D45D92]" />
                의약학 지역인재 중학교 요건
              </div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                의예·치의·한의·약학·수의·간호 지역인재는 지방대육성법상 비수도권 중학교 졸업 요건이 적용되므로 별도 확인 태그를 자동 표시합니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C]">특수자격 · 실기 · 폐지 격리</div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                재직자(`취업자`), 영농후계자(`영농창업/후계농업`), 사회배려, 비정량 예체능 실기, 2028 폐지(`서울대 정시 지균`)는 비교 목록에서 제외합니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C]">성별 & 군 계약학과</div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                남학생 선택 시 여대(이화여대·숙명여대)를 제외하며, 사이버국방·국방시스템·국가안보 등은 체력·신검 경고 태그를 부착합니다.
              </p>
            </div>
          </div>
        </section>

        {/* Section 4: Susi Logic */}
        <section id="sec-susi" className="glass-card rounded-[26px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] space-y-4">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#EFEBFB] text-[#5A4896]">
              <Layers className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#1F1B2C]">
                ④ 수시 선정 원리: 5등급↔9등급 보간 · 교과 서류비율 · 수능최저 · 학종 3중 실증 보정
              </h2>
              <p className="text-xs text-[#686378]">
                2028 내신 5등급제 개편에 따른 대학별 교과·학종 평가 로직 차이를 그대로 반영합니다.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Conversion Tables */}
            <div className="rounded-2xl bg-[#FAF9FC] p-4 ring-1 ring-[#E6E4EE] space-y-2.5">
              <div className="text-xs font-extrabold text-[#1F1B2C]">
                1) 과거 9등급제 ↔ 현 고1 5등급제 구간 중앙 선형 보간
              </div>
              <p className="text-[11px] text-[#5F5A70]">
                5등급제 1등급(0~10%)과 2등급(10~34%)은 폭이 매우 넓습니다. 단순 등급 숫자 비교가 아닌{' '}
                <strong>구간 중앙값 선형 보간 상위 누적(%)</strong>으로 변환하며, 원점수·평균·표준편차 Z점수 계산기도 연동됩니다.
              </p>
              <div className="grid grid-cols-2 gap-2 text-center text-[10.5px] tabular-nums">
                <table className="rounded-xl overflow-hidden ring-1 ring-[#E4E2EC] bg-white">
                  <thead className="bg-[#F3F2F7] text-[#494459]">
                    <tr>
                      <th className="py-1">9등급</th>
                      <th className="py-1">누적(%)</th>
                      <th className="py-1">중앙</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFEFF4]">
                    {G9_TABLE.slice(0, 6).map((r) => (
                      <tr key={r.grade}>
                        <td className="py-1 font-bold">{r.grade}등급</td>
                        <td className="py-1 text-[#686378]">{r.start}~{r.end}</td>
                        <td className="py-1 font-bold text-[#6350A8]">{r.mid.toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <table className="rounded-xl overflow-hidden ring-1 ring-[#E4E2EC] bg-white">
                  <thead className="bg-[#E4DBFA] text-[#1F1B2C]">
                    <tr>
                      <th className="py-1">5등급</th>
                      <th className="py-1">누적(%)</th>
                      <th className="py-1">중앙</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFEFF4]">
                    {G5_TABLE.map((r) => (
                      <tr key={r.grade}>
                        <td className="py-1 font-bold">{r.grade}등급</td>
                        <td className="py-1 text-[#686378]">{r.start}~{r.end}</td>
                        <td className="py-1 font-bold text-[#D45D92]">{r.mid.toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Gyogwa & Hakjong Logic Cards */}
            <div className="space-y-3 text-xs">
              <div className="rounded-2xl bg-[#FAF9FC] p-3.5 ring-1 ring-[#E6E4EE]">
                <div className="font-extrabold text-[#C23B76]">2) 수시·교과: 순수 정량 vs 교과+서류 정성혼합</div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#494459]">
                  • <strong>교과+서류 혼합(10~40%):</strong> 한양대·서울시립대·부산대(탐구) 40%, 성균관·경희·한국외대·건국·동국·숙명여대·서울교대 30%, 연세대 25%, 고려·경북대 20%, 이화여대 15%, 숭실대 10%는 자사고·특목고·학력우수 일반고의 세특·학업 보완 여지(+0.4~1.2%p)를 제한 반영합니다.<br />
                  • <strong>순수 정량(서류 0%):</strong> 서강대·중앙대·홍익대·국민대·세종대·단국대·과기대·아주대·인하대·거점국립 등은 고교 수준 보정 없이 교내 석차%를 엄격 적용합니다.
                </p>
              </div>

              <div className="rounded-2xl bg-[#FAF9FC] p-3.5 ring-1 ring-[#E6E4EE]">
                <div className="font-extrabold text-[#1F1B2C]">3) 동적 판정폭 & 2028 수능최저 교차검증</div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#494459]">
                  • 최상위권(요구 상위 4.5% 이하)은 허용 오차를 <strong>0.65배로 축소</strong>하고, 분포폭(50↔70컷 0.45↑)이나 충원율(150%↑)이 큰 학과는 여유폭을 현실화합니다.<br />
                  • 입력한 모의고사 백분위·영어등급으로 41개교 2028 수능최저(예: 서강 3개 각3, 중앙 3합7, 건국 3합8)를 시뮬레이션해 <strong>미달 위험 시 ‘안정·적정’을 차단하고 ‘소신’으로 하향</strong>합니다.
                </p>
              </div>

              <div className="rounded-2xl bg-[#F6F2FF] p-3.5 ring-1 ring-[#DFD6F7]">
                <div className="font-extrabold text-[#5A4896]">4) 수시·종합(학종): 3중 공식 실증 보정</div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#3F3563]">
                  임의 추정 컷 생성 대신 <strong>대학알리미 4-자 비일반고 비율 + 입학처 전형통계 + 학과 50↔70컷 폭</strong>으로 일반고에 0 / -1.5 / -3.0 / -4.5%p 차등 보정(학력우수 일반고는 35% 완화)을 적용하며, 서울대 2028 지균의 비일반고 지원제한을 자동 안내합니다.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Section 5: Jeongsi Logic */}
        <section id="sec-jeongsi" className="glass-card rounded-[26px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] space-y-4">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#DFF2EE] text-[#0E7D70]">
              <Scale className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#1F1B2C]">
                ⑤ 정시 선정 원리: 백분위 동점자 구조와 대학별 맞춤 환산 공식
              </h2>
              <p className="text-xs text-[#686378]">
                “백분위 93 ≠ 상위 7%” — 동점자 밀집도와 대학별 표점·백분위·영역 가중치·정시 내신까지 통합 계산합니다.
              </p>
            </div>
          </div>

          {/* Formula Card (Clean HTML Math) */}
          <div className="rounded-2xl bg-[#FAF9FC] p-4 ring-1 ring-[#E6E4EE] space-y-2">
            <div className="text-xs font-extrabold text-[#1F1B2C]">
              1) 수능 백분위 산출 공식과 ‘표준점수 vs 백분위’ 유불리
            </div>
            <div className="rounded-xl bg-white p-3 text-center text-xs font-bold text-[#1F1B2C] ring-1 ring-[#E4E2EC] tabular-nums">
              수능 백분위 = 반올림[ (나보다 낮은 점수 응시자 수 + 동점자 수 ÷ 2) ÷ 전체 응시자 수 × 100 ]
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 text-[11px] pt-1">
              <div className="rounded-xl bg-white p-3 ring-1 ring-[#E4E2EC]">
                <div className="font-extrabold text-[#5A4896]">표준점수(+탐구 변표) 반영 대학</div>
                <p className="mt-1 text-[#5F5A70]">
                  서울 주요대 다수(연·고·서·성·한·중·경·외·시·건·동·홍·이·숙·국·숭·세·과·아·인) 및 부산·경북·충남·충북·전북·전남·경상·서울교대 등.<br />
                  → <strong>불수능·고난도 과목 고득점(95↑ & 고비중)</strong>일수록 환산 점수가 크게 유리합니다.
                </p>
              </div>
              <div className="rounded-xl bg-white p-3 ring-1 ring-[#E4E2EC]">
                <div className="font-extrabold text-[#0E7D70]">백분위 중심 반영 대학·전형</div>
                <p className="mt-1 text-[#5F5A70]">
                  단국대·강원대·경인교대·청주교대·광주교대·진주교대·고려대(교과우수)·서울대(1단계 등급합+2단계 백분위) 등.<br />
                  → 점수 폭이 압축되어 <strong>특정 과목 실수 방어 및 동점자 구간</strong>에 유리합니다.
                </p>
              </div>
            </div>
          </div>

          {/* Jeongsi 5-Factor Breakdown */}
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C]">① 국·수·탐 대학별 가중치</div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                서강대(국40·수47·탐13), 서울과기대 자연(국25·수50·탐25) 등 41개교×계열 가중치로 내 과목별 백분위와 과목별 입결을 재환산합니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C]">② 영어 등급 차등 감점</div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                감점 미미형(고려·서강·중앙·성균관·한양·인하·대구교대) vs 고비중형(연세·이화·외대·홍익·숭실·과기·아주·전주교대) 3그룹 감점 폭을 적용합니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C]">③ 2028 정시 학생부 반영</div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                서울대 40%, 시립·동국·숙명·고려(교과) 20%, 연세·단국·경북·충남·부산·홍익(다) 10% 등은 내신이 수능 대비 열세면 보수 보정·주의 표시합니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
              <div className="font-extrabold text-[#1F1B2C]">④ 표점 비선형 환산 · 현실 보수 임계값</div>
              <p className="mt-1 text-[11px] text-[#5F5A70]">
                표준점수 대학은 정규분포 분위수(z-score) 공간에서 과목별 70%컷을 비선형 환산하고 단일연도 데이터에 <strong>+0.4p 보수 마진</strong>을 적용합니다. 95.0↑ 최상위권은 적정 폭을 <strong>+0.3~+1.3p</strong>(70%컷 동점은 소신)로 보수화하고, 92~95(+0.1~+1.4p), 85~92(-0.2~+1.6p), 85↓(-0.5~+1.8p)로 차등합니다.
              </p>
            </div>
          </div>
        </section>

        {/* Section 6: Data Normalization & Parity */}
        <section id="sec-parity" className="glass-card rounded-[26px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] space-y-4">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#E8F6F1] text-[#1D6E5C]">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#1F1B2C]">
                ⑥ 데이터 시계열 정규화 · 단년도 분리 · 100% 무결성 검증
              </h2>
              <p className="text-xs text-[#686378]">
                원본 엑셀(8시트)과 웹 JSON 간 단 1건의 불일치도 허용하지 않는 자동 검증 파이프라인을 거칩니다.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3 text-xs">
            <div className="rounded-2xl bg-[#FAF9FC] p-3.5 ring-1 ring-[#E6E4EE]">
              <div className="flex items-center gap-1.5 font-extrabold text-[#1D6E5C]">
                <CheckCircle2 className="h-4 w-4" />
                연도별 전형·모집군 통합
              </div>
              <p className="mt-1 text-[11px] text-[#494459]">
                고려대·충남대·강원대·전남대·성균관대·숭실대·서강대·한양대·외대·경북대·교대의 연도별 표기 차이와 모집군 오타(`가군/나군/나군군`)를 통합해 3개년 추적을 복구했습니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#FAF9FC] p-3.5 ring-1 ring-[#E6E4EE]">
              <div className="flex items-center gap-1.5 font-extrabold text-[#1D6E5C]">
                <TrendingUp className="h-4 w-4" />
                단년도 분리 & 80%평균 투명 표기
              </div>
              <p className="mt-1 text-[11px] text-[#494459]">
                1개년 데이터만 있는 신설 전형은 확정 판정에서 분리(`단년도 참고`)하고, 정시 어디가 70%컷 미공시 연도를 입학처 80% 평균으로 보완한 경우 별도 배지로 명시합니다.
              </p>
            </div>
            <div className="rounded-2xl bg-[#FAF9FC] p-3.5 ring-1 ring-[#E6E4EE]">
              <div className="flex items-center gap-1.5 font-extrabold text-[#1D6E5C]">
                <ShieldCheck className="h-4 w-4" />
                엑셀 COM ↔ 웹 전수 검증
              </div>
              <p className="mt-1 text-[11px] text-[#494459]">
                `verify_web_parity.py`로 엑셀 8시트 전체(수시 5,857건 · 정시 2,059건 시뮬레이터 포함)와 웹 JSON 간 0건 불일치를 검증한 데이터만 배포합니다.
              </p>
            </div>
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="rounded-[26px] bg-[#1F1B2C] p-6 text-center text-white shadow-md">
          <h2 className="text-base sm:text-lg font-extrabold">
            이제 내 성적과 고교 정보로 직접 비교해 볼까요?
          </h2>
          <p className="mt-1 text-xs text-[#D4CEE3]">
            17개 시·도 지원자격, 2028 수능최저, 대학별 정시 가중 환산이 즉시 반영됩니다.
          </p>
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
            <a
              href={simHomeUrl}
              className="inline-flex items-center gap-1.5 rounded-2xl bg-gradient-to-r from-[#EB67A1] to-[#7B66C9] px-5 py-2.5 text-xs font-extrabold text-white shadow-sm transition hover:brightness-105 active:scale-95"
            >
              내 성적으로 입결 비교하러 가기
              <ArrowRight className="h-4 w-4" />
            </a>
          </div>
        </section>
      </main>
    </div>
  );
};
