import React, { useEffect, useState } from 'react';
import {
  SlidersHorizontal,
  Calculator,
  Table2,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  X,
  Sparkles,
  Search,
  CornerDownRight,
  MapPin,
} from 'lucide-react';
import type {
  ExamDiffPref,
  GeneralSchoolLevel,
  HighSchoolType,
  JeongsiInputMode,
  RegionCode,
  SimMode,
  StudentGender,
  StudentProfile,
} from '../types';
import {
  G5_TABLE,
  G9_TABLE,
  HIGH_SCHOOL_LABELS,
  REGION_GROUPS,
  cumPctToGrade5,
  estimateTopPctFromZScore,
  getEffectiveMockPct,
  getEffectiveStudentCumPct,
  grade5ToCumPct,
  normalizeHighSchoolType,
  normalizeRegionCode,
} from '../lib/simulatorEngine';

interface ScoreControlPanelProps {
  mode: SimMode;
  profile: StudentProfile;
  onApply: (next: StudentProfile) => void;
}

const clampGrade5 = (v: number) => Math.round(Math.max(1.0, Math.min(5.0, v)) * 100) / 100;
const clampCumPct = (v: number) => Math.round(Math.max(0.1, Math.min(100.0, v)) * 10) / 10;
const clampMockPct = (v: number) => Math.round(Math.max(0.0, Math.min(100.0, v)) * 10) / 10;

const MODE_BUTTON_THEMES: Record<
  SimMode,
  {
    stepBtn: string;
    submitBtn: string;
    submitRing: string;
    badgeBg: string;
  }
> = {
  gyogwa: {
    stepBtn: 'bg-[#D44685] hover:bg-[#BE3A74]',
    submitBtn: 'bg-gradient-to-b from-[#EB67A1] to-[#D44685] hover:from-[#E05592] hover:to-[#BE3A74]',
    submitRing: 'ring-2 ring-[#F2C3D8] shadow-sm',
    badgeBg: 'bg-[#FCEEF4] text-[#B53F74] ring-1 ring-[#F2C3D8]',
  },
  hakjong: {
    stepBtn: 'bg-[#5D49A6] hover:bg-[#4D3B91]',
    submitBtn: 'bg-gradient-to-b from-[#7B66C9] to-[#5D49A6] hover:from-[#6C56BB] hover:to-[#4D3B91]',
    submitRing: 'ring-2 ring-[#D4C8F2] shadow-sm',
    badgeBg: 'bg-[#EFEBFB] text-[#5A4896] ring-1 ring-[#D4C8F2]',
  },
  jeongsi: {
    stepBtn: 'bg-[#148C7E] hover:bg-[#10786C]',
    submitBtn: 'bg-gradient-to-b from-[#20B2A0] to-[#148C7E] hover:from-[#1A9E8E] hover:to-[#10786C]',
    submitRing: 'ring-2 ring-[#A9E0D9] shadow-sm',
    badgeBg: 'bg-[#E3F5F3] text-[#0E7D70] ring-1 ring-[#A9E0D9]',
  },
};

export const ScoreControlPanel: React.FC<ScoreControlPanelProps> = ({ mode, profile, onApply }) => {
  const [expanded, setExpanded] = useState(true);
  const [showCalc, setShowCalc] = useState(false);
  const [showConvModal, setShowConvModal] = useState(false);

  // Z-score helper state
  const [rawScore, setRawScore] = useState('96');
  const [meanScore, setMeanScore] = useState('78');
  const [stdDev, setStdDev] = useState('10.5');

  // Draft input values (applied when clicking lookup button)
  const appliedCum = getEffectiveStudentCumPct(profile.grade5, profile.customCumPct);
  const appliedMock = getEffectiveMockPct(profile);
  const [g5Text, setG5Text] = useState(profile.grade5.toFixed(2));
  const [cumText, setCumText] = useState(appliedCum.toFixed(1));
  const [mockText, setMockText] = useState(appliedMock.toFixed(1));
  const [hsType, setHsType] = useState<HighSchoolType>(
    normalizeHighSchoolType(profile.highSchoolType)
  );
  const [region, setRegion] = useState<RegionCode>(normalizeRegionCode(profile.region));
  const [schoolLevel, setSchoolLevel] = useState<GeneralSchoolLevel>(
    profile.generalSchoolLevel ?? 'normal'
  );
  const [gender, setGender] = useState<StudentGender>(profile.gender ?? 'any');
  const [jeongsiInputMode, setJeongsiInputMode] = useState<JeongsiInputMode>(
    profile.jeongsiInputMode ?? 'simple'
  );
  const [korText, setKorText] = useState((profile.korPct ?? appliedMock).toFixed(1));
  const [mathText, setMathText] = useState((profile.mathPct ?? appliedMock).toFixed(1));
  const [tamText, setTamText] = useState((profile.tamPct ?? appliedMock).toFixed(1));
  const [engGrade, setEngGrade] = useState<number>(profile.engGrade ?? 2);
  const [examDiffPref, setExamDiffPref] = useState<ExamDiffPref>(
    profile.examDiffPref ?? 'neutral'
  );

  // Sync draft when external profile changes
  useEffect(() => {
    const nextCum = getEffectiveStudentCumPct(profile.grade5, profile.customCumPct);
    const nextMock = getEffectiveMockPct(profile);
    setG5Text(profile.grade5.toFixed(2));
    setCumText(nextCum.toFixed(1));
    setMockText(nextMock.toFixed(1));
    setHsType(normalizeHighSchoolType(profile.highSchoolType));
    setRegion(normalizeRegionCode(profile.region));
    setSchoolLevel(profile.generalSchoolLevel ?? 'normal');
    setGender(profile.gender ?? 'any');
    setJeongsiInputMode(profile.jeongsiInputMode ?? 'simple');
    setKorText((profile.korPct ?? nextMock).toFixed(1));
    setMathText((profile.mathPct ?? nextMock).toFixed(1));
    setTamText((profile.tamPct ?? nextMock).toFixed(1));
    setEngGrade(profile.engGrade ?? 2);
    setExamDiffPref(profile.examDiffPref ?? 'neutral');
  }, [profile]);

  const parsedG5 = (() => {
    const n = parseFloat(g5Text);
    return Number.isNaN(n) ? profile.grade5 : clampGrade5(n);
  })();

  const parsedCum = (() => {
    const n = parseFloat(cumText);
    return Number.isNaN(n) ? appliedCum : clampCumPct(n);
  })();

  const parsedKor = (() => {
    const n = parseFloat(korText);
    return Number.isNaN(n) ? profile.korPct ?? appliedMock : clampMockPct(n);
  })();
  const parsedMath = (() => {
    const n = parseFloat(mathText);
    return Number.isNaN(n) ? profile.mathPct ?? appliedMock : clampMockPct(n);
  })();
  const parsedTam = (() => {
    const n = parseFloat(tamText);
    return Number.isNaN(n) ? profile.tamPct ?? appliedMock : clampMockPct(n);
  })();

  const parsedMock = (() => {
    if (jeongsiInputMode === 'detailed') {
      return clampMockPct((parsedKor + parsedMath + parsedTam) / 3);
    }
    const n = parseFloat(mockText);
    return Number.isNaN(n) ? appliedMock : clampMockPct(n);
  })();

  const hasChanges =
    Math.abs(parsedG5 - profile.grade5) > 0.001 ||
    Math.abs(parsedCum - appliedCum) > 0.05 ||
    Math.abs(parsedMock - appliedMock) > 0.05 ||
    hsType !== (profile.highSchoolType ?? 'general') ||
    region !== normalizeRegionCode(profile.region) ||
    schoolLevel !== (profile.generalSchoolLevel ?? 'normal') ||
    gender !== (profile.gender ?? 'any') ||
    jeongsiInputMode !== (profile.jeongsiInputMode ?? 'simple') ||
    Math.abs(parsedKor - (profile.korPct ?? appliedMock)) > 0.05 ||
    Math.abs(parsedMath - (profile.mathPct ?? appliedMock)) > 0.05 ||
    Math.abs(parsedTam - (profile.tamPct ?? appliedMock)) > 0.05 ||
    engGrade !== (profile.engGrade ?? 2) ||
    examDiffPref !== (profile.examDiffPref ?? 'neutral');

  const isSusiMode = mode === 'gyogwa' || mode === 'hakjong';
  const modeTheme = MODE_BUTTON_THEMES[mode];

  // Direction 1: 5등급제 내신 평균 변경 -> 추정 상위 누적(%) 즉시 연동
  const applyGrade5Change = (nextVal: number) => {
    const nextG5 = clampGrade5(nextVal);
    const syncedCum = clampCumPct(grade5ToCumPct(nextG5));
    setG5Text(nextG5.toFixed(2));
    setCumText(syncedCum.toFixed(1));
  };

  const handleGrade5InputChange = (raw: string) => {
    setG5Text(raw);
    const num = parseFloat(raw);
    if (!Number.isNaN(num) && num >= 1 && num <= 5) {
      const syncedCum = clampCumPct(grade5ToCumPct(clampGrade5(num)));
      setCumText(syncedCum.toFixed(1));
    }
  };

  // Direction 2: 추정 상위 누적(%) 변경 -> 5등급제 내신 평균 즉시 역산 연동
  const applyCumPctChange = (nextVal: number) => {
    const nextCum = clampCumPct(nextVal);
    const syncedG5 = clampGrade5(cumPctToGrade5(nextCum));
    setCumText(nextCum.toFixed(1));
    setG5Text(syncedG5.toFixed(2));
  };

  const handleCumInputChange = (raw: string) => {
    setCumText(raw);
    const num = parseFloat(raw);
    if (!Number.isNaN(num) && num >= 0.1 && num <= 100) {
      const syncedG5 = clampGrade5(cumPctToGrade5(clampCumPct(num)));
      setG5Text(syncedG5.toFixed(2));
    }
  };

  const stepMockPct = (delta: number) => {
    const nextMock = clampMockPct(parsedMock + delta);
    setMockText(nextMock.toFixed(1));
    if (jeongsiInputMode === 'simple') {
      setKorText(nextMock.toFixed(1));
      setMathText(nextMock.toFixed(1));
      setTamText(nextMock.toFixed(1));
    }
  };

  const handleApplySubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const nextG5 = clampGrade5(parseFloat(g5Text) || profile.grade5);
    const nextCum = clampCumPct(parseFloat(cumText) || grade5ToCumPct(nextG5));
    const nextKor = clampMockPct(parseFloat(korText) || parsedMock);
    const nextMath = clampMockPct(parseFloat(mathText) || parsedMock);
    const nextTam = clampMockPct(parseFloat(tamText) || parsedMock);
    const nextMock =
      jeongsiInputMode === 'detailed'
        ? clampMockPct((nextKor + nextMath + nextTam) / 3)
        : clampMockPct(parseFloat(mockText) || appliedMock);

    setG5Text(nextG5.toFixed(2));
    setCumText(nextCum.toFixed(1));
    setMockText(nextMock.toFixed(1));
    setKorText((jeongsiInputMode === 'detailed' ? nextKor : nextMock).toFixed(1));
    setMathText((jeongsiInputMode === 'detailed' ? nextMath : nextMock).toFixed(1));
    setTamText((jeongsiInputMode === 'detailed' ? nextTam : nextMock).toFixed(1));

    onApply({
      grade5: nextG5,
      customCumPct: nextCum,
      mockPct: nextMock,
      highSchoolType: hsType,
      region,
      generalSchoolLevel: schoolLevel,
      gender,
      jeongsiInputMode,
      korPct: jeongsiInputMode === 'detailed' ? nextKor : nextMock,
      mathPct: jeongsiInputMode === 'detailed' ? nextMath : nextMock,
      tamPct: jeongsiInputMode === 'detailed' ? nextTam : nextMock,
      engGrade,
      examDiffPref,
    });
  };

  const handleResetDefaults = () => {
    setG5Text('1.65');
    setCumText('16.0');
    setMockText('84.0');
    setKorText('84.0');
    setMathText('84.0');
    setTamText('84.0');
    setEngGrade(2);
    setExamDiffPref('neutral');
    setJeongsiInputMode('simple');
    setHsType('general');
    setRegion('서울');
    setSchoolLevel('normal');
    setGender('any');
  };

  const zResult = estimateTopPctFromZScore(
    parseFloat(rawScore),
    parseFloat(meanScore),
    parseFloat(stdDev)
  );

  return (
    <>
      <section className="glass-card rounded-[24px] p-4 ring-1 ring-[#E6E4EE]">
        {/* Compact Header Row */}
        <div className="flex items-start justify-between gap-2 sm:items-center">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
          >
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#E4DBFA] text-[#1F1B2C]">
              <SlidersHorizontal className="h-4.5 w-4.5" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[13px] font-extrabold text-[#1F1B2C]">내 성적 기준 입력</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10.5px] font-bold ${
                    hasChanges
                      ? modeTheme.badgeBg
                      : 'bg-[#F2F1F7] text-[#5F5A70]'
                  }`}
                >
                  {hasChanges ? '수정됨 · 조회 버튼을 눌러주세요' : '현재 조회 적용 중'}
                </span>
              </div>
            </div>
          </button>

          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowConvModal(true)}
              className="inline-flex items-center gap-1 rounded-xl bg-[#F3F2F7] px-2.5 py-1.5 text-xs font-bold text-[#494459] ring-1 ring-[#E4E2EC] transition hover:bg-[#EAE8F2]"
            >
              <Table2 className="h-3.5 w-3.5 text-[#5F5A70]" />
              환산표
            </button>
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="inline-flex items-center gap-1 rounded-xl bg-[#1F1B2C] px-2.5 py-1.5 text-xs font-bold text-white transition hover:bg-[#312B44]"
            >
              {expanded ? '접기' : '성적 수정'}
              {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>

        {/* Applied Score Summary Row */}
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="mt-2.5 flex w-full flex-col gap-0.5 text-left text-xs text-[#5F5A70] tabular-nums sm:mt-1 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-2 sm:pl-[50px]"
        >
          <span className="inline-flex items-center gap-1 font-bold text-[#1F1B2C]">
            <MapPin className="h-3 w-3 text-[#6350A8]" />
            {normalizeRegionCode(profile.region)} 고교
            {profile.gender === 'male' ? ' · 남학생' : profile.gender === 'female' ? ' · 여학생' : ''}
          </span>
          <span className="hidden text-[#D4D1DF] sm:inline">·</span>
          <span className={isSusiMode ? 'font-semibold text-[#1F1B2C]' : 'opacity-70'}>
            교내 5등급 <strong className="text-[#6350A8]">{profile.grade5.toFixed(2)}</strong>{' '}
            <span className="whitespace-nowrap text-[11px] text-[#7A748A]">
              (상위 {appliedCum.toFixed(1)}% · {HIGH_SCHOOL_LABELS[profile.highSchoolType ?? 'general'].short}
              {(profile.highSchoolType ?? 'general') === 'general' &&
              profile.generalSchoolLevel === 'competitive'
                ? '·학군/비평준'
                : ''}
              )
            </span>
          </span>
          <span className="hidden text-[#D4D1DF] sm:inline">·</span>
          <span className={mode === 'jeongsi' ? 'font-semibold text-[#1F1B2C]' : 'opacity-70'}>
            모의 백분위 <strong className="text-[#22746A]">{appliedMock.toFixed(1)}</strong>{' '}
            <span className="text-[11px] text-[#7A748A]">
              ({profile.jeongsiInputMode === 'detailed' &&
              profile.korPct !== null &&
              profile.mathPct !== null &&
              profile.tamPct !== null
                ? `국${profile.korPct.toFixed(0)}·수${profile.mathPct.toFixed(0)}·탐${profile.tamPct.toFixed(0)} · `
                : ''}
              영{profile.engGrade ?? 2}등급)
            </span>
          </span>
        </button>

        {/* Expanded Input Controls — Single-mode view matching active tab */}
        {expanded && (
          <form onSubmit={handleApplySubmit} className="mt-4 space-y-3 border-t border-[#EFEFF4] pt-3.5">
            {/* Common High School Region & Gender Eligibility Strip */}
            <div className="rounded-2xl bg-[#F6F5FA] px-3 py-2.5 ring-1 ring-[#E8E6F0]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <label htmlFor="region-select" className="inline-flex items-center gap-1 text-[11.5px] font-extrabold text-[#1F1B2C]">
                    <MapPin className="h-3.5 w-3.5 text-[#6350A8]" />
                    고교 소재 지역
                  </label>
                  <select
                    id="region-select"
                    value={region}
                    onChange={(e) => setRegion(normalizeRegionCode(e.target.value))}
                    className="h-8 rounded-xl bg-white px-2.5 text-xs font-extrabold text-[#1F1B2C] ring-1 ring-[#DFDDE8] focus:outline-none focus:ring-2 focus:ring-[#1F1B2C]"
                  >
                    {REGION_GROUPS.map((g) => (
                      <optgroup key={g.group} label={g.group}>
                        {g.regions.map((r) => (
                          <option key={r} value={r}>
                            {r}
                          </option>
                        ))}
                      </optgroup>
                    ))}
                  </select>
                </div>

                <div className="flex items-center gap-1">
                  <span className="mr-1 text-[11px] font-bold text-[#686378]">성별</span>
                  {(
                    [
                      { key: 'any', label: '전체' },
                      { key: 'male', label: '남(여대제외)' },
                      { key: 'female', label: '여' },
                    ] as Array<{ key: StudentGender; label: string }>
                  ).map((g) => (
                    <button
                      key={g.key}
                      type="button"
                      onClick={() => setGender(g.key)}
                      className={`rounded-lg px-2 py-1 text-[11px] font-bold transition ${
                        gender === g.key
                          ? 'bg-[#1F1B2C] text-white'
                          : 'bg-white text-[#5F5A70] ring-1 ring-[#DFDDE8] hover:bg-[#EAE8F2]'
                      }`}
                    >
                      {g.label}
                    </button>
                  ))}
                </div>
              </div>
              <p className="mt-1 text-[10px] text-[#7A748A]">
                수시·정시 지역인재전형 지원자격을 자동 판별해 타 권역 전형이 적정·안정에 섞이지 않도록 걸러줍니다.
              </p>
            </div>
            {isSusiMode ? (
              /* Card 1: 수시 — 5등급제 내신 평균 + 교내 석차 추정 상위(%) + 출신 고교 유형 */
              <div className="rounded-2xl bg-[#F6F5FA] p-3.5 ring-1 ring-[#E8E6F0] flex flex-col justify-between gap-2.5">
                <div>
                  <div className="flex items-center justify-between gap-1.5">
                    <div className="flex items-center gap-2">
                      <span className="rounded-lg bg-[#EAE3FA] px-2.5 py-0.5 text-xs font-extrabold text-[#59469B]">
                        {mode === 'hakjong' ? '수시 · 종합' : '수시 · 교과'}
                      </span>
                      <label className="text-[13px] font-extrabold text-[#1F1B2C]">
                        5등급제 교내 내신 평균
                      </label>
                    </div>
                    <span className="text-[11px] font-bold text-[#7A748A] tabular-nums">
                      1.00~5.00등급
                    </span>
                  </div>

                  {/* Primary Grade5 Control */}
                  <div className="mt-2.5 flex items-center gap-1.5">
                    <button
                      type="button"
                      aria-label="내신 평균 0.05 감소"
                      onClick={() => applyGrade5Change(parsedG5 - 0.05)}
                      className={`cursor-pointer h-9 w-9 shrink-0 rounded-xl ${modeTheme.stepBtn} text-base font-extrabold text-white shadow-xs transition active:scale-95`}
                    >
                      -
                    </button>
                    <input
                      type="number"
                      inputMode="decimal"
                      step="0.01"
                      min="1"
                      max="5"
                      aria-label="5등급제 내신 평균"
                      value={g5Text}
                      onChange={(e) => handleGrade5InputChange(e.target.value)}
                      onBlur={() => setG5Text(parsedG5.toFixed(2))}
                      className="h-9 w-full rounded-xl bg-white px-2 text-center text-[15px] font-extrabold text-[#1F1B2C] tabular-nums ring-1 ring-[#DFDDE8] focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
                    />
                    <button
                      type="button"
                      aria-label="내신 평균 0.05 증가"
                      onClick={() => applyGrade5Change(parsedG5 + 0.05)}
                      className={`cursor-pointer h-9 w-9 shrink-0 rounded-xl ${modeTheme.stepBtn} text-base font-extrabold text-white shadow-xs transition active:scale-95`}
                    >
                      +
                    </button>
                  </div>
                </div>

                {/* Subordinate Linked Row: 추정 상위 누적(%) — compact & bidirectionally synced */}
                <div className="rounded-xl bg-white/90 px-2.5 py-2 ring-1 ring-[#E8E6F0]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1 text-[11px] font-bold text-[#5F5A70]">
                      <CornerDownRight className="h-3.5 w-3.5 text-[#6350A8] shrink-0" />
                      <span>교내 석차 추정 상위(%)</span>
                      <span className="text-[10px] font-medium text-[#938DA3]">· 소속 고교 기준</span>
                    </div>

                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        aria-label="상위 누적 0.5% 감소"
                        onClick={() => applyCumPctChange(parsedCum - 0.5)}
                        className={`cursor-pointer h-7 w-7 shrink-0 rounded-lg ${modeTheme.stepBtn} text-sm font-extrabold text-white shadow-xs transition active:scale-95`}
                      >
                        -
                      </button>
                      <input
                        type="number"
                        inputMode="decimal"
                        step="0.1"
                        min="0.1"
                        max="100"
                        aria-label="추정 상위 누적 백분위"
                        value={cumText}
                        onChange={(e) => handleCumInputChange(e.target.value)}
                        onBlur={() => setCumText(parsedCum.toFixed(1))}
                        className="h-7 w-16 rounded-lg bg-[#F6F5FA] px-1.5 text-center text-xs font-extrabold text-[#6350A8] tabular-nums ring-1 ring-[#E2E0EC] focus:bg-white focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
                      />
                      <button
                        type="button"
                        aria-label="상위 누적 0.5% 증가"
                        onClick={() => applyCumPctChange(parsedCum + 0.5)}
                        className={`cursor-pointer h-7 w-7 shrink-0 rounded-lg ${modeTheme.stepBtn} text-sm font-extrabold text-white shadow-xs transition active:scale-95`}
                      >
                        +
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowCalc((v) => !v)}
                        className={`ml-1 inline-flex h-7 items-center gap-1 rounded-lg px-2 text-[10.5px] font-bold transition ${
                          showCalc
                            ? 'bg-[#1F1B2C] text-white'
                            : 'bg-[#F3F2F7] text-[#494459] hover:bg-[#EAE8F2]'
                        }`}
                      >
                        <Calculator className="h-3 w-3" />
                        Z계산기
                      </button>
                    </div>
                  </div>
                  <div className="mt-1 text-[10px] text-[#8C879C]">
                    {parsedCum <= 5.0
                      ? '교내 상위 5.0% 이내는 모두 5등급제 1.00등급 구간이며, 입력한 교내 상위%로 비교됩니다.'
                      : '내신 평균 또는 교내 석차 상위(%) 중 편한 쪽을 조정하면 다른 쪽이 자동 연동됩니다. (전국 수능 백분위와 다른 교내 기준입니다)'}
                  </div>
                </div>

                {/* High School Type Selector (critical for Hakjong interpretation) */}
                <div
                  className={`rounded-xl px-2.5 py-2 ring-1 ${
                    mode === 'hakjong'
                      ? 'bg-[#FDF8EE] ring-[#EFE0BE]'
                      : 'bg-white/90 ring-[#E8E6F0]'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] font-extrabold text-[#1F1B2C]">
                      출신 고교 유형{' '}
                      <span className="font-medium text-[#7A748A]">
                        ({mode === 'hakjong' ? '학종 보정 안내 적용' : '학종 참고용'})
                      </span>
                    </span>
                    <div className="flex flex-wrap items-center gap-1">
                      {(['general', 'jasago', 'foreign', 'science'] as HighSchoolType[]).map((t) => {
                        const active = hsType === t;
                        return (
                          <button
                            key={t}
                            type="button"
                            onClick={() => setHsType(t)}
                            className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                              active
                                ? 'bg-[#1F1B2C] text-white'
                                : 'bg-white text-[#5F5A70] ring-1 ring-[#DFDDE8] hover:bg-[#F3F2F7]'
                            }`}
                          >
                            {HIGH_SCHOOL_LABELS[t].short}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                  <p className="mt-1.5 text-[10.5px] font-bold text-[#494459]">
                    전략 핵심: {HIGH_SCHOOL_LABELS[hsType].strategyTip}
                  </p>
                  <p className="mt-0.5 text-[10px] text-[#6E6880]">
                    {HIGH_SCHOOL_LABELS[hsType].desc}
                  </p>

                  {hsType === 'general' && (
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[#EFEFF4] pt-2">
                      <span className="text-[10.5px] font-bold text-[#494459]">
                        일반고 학업 수준 (교과+서류 · 학종 보정 반영)
                      </span>
                      <div className="flex items-center gap-1">
                        {(
                          [
                            { key: 'normal', label: '일반 평준화' },
                            { key: 'competitive', label: '학력우수(학군·비평준)' },
                          ] as Array<{ key: GeneralSchoolLevel; label: string }>
                        ).map((lv) => (
                          <button
                            key={lv.key}
                            type="button"
                            onClick={() => setSchoolLevel(lv.key)}
                            className={`rounded-lg px-2 py-0.5 text-[10.5px] font-bold transition ${
                              schoolLevel === lv.key
                                ? 'bg-[#5D49A6] text-white'
                                : 'bg-white text-[#5F5A70] ring-1 ring-[#DFDDE8] hover:bg-[#F3F2F7]'
                            }`}
                          >
                            {lv.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Linked CSAT Minimum Check Bar */}
                <div className="rounded-xl bg-white/90 px-2.5 py-2 ring-1 ring-[#E8E6F0]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] font-extrabold text-[#1F1B2C]">
                      수능최저 판정용 모의고사{' '}
                      <span className="font-medium text-[#7A748A]">(정시 탭과 연동)</span>
                    </span>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] tabular-nums">
                      <label className="inline-flex items-center gap-1 font-bold text-[#494459]">
                        백분위
                        <input
                          type="number"
                          inputMode="decimal"
                          step="1"
                          min="0"
                          max="100"
                          value={mockText}
                          onChange={(e) => {
                            setMockText(e.target.value);
                            setJeongsiInputMode('simple');
                          }}
                          className="h-7 w-14 rounded-lg bg-[#F6F5FA] px-1.5 text-center text-xs font-extrabold text-[#22746A] ring-1 ring-[#E2E0EC] focus:bg-white focus:outline-none"
                        />
                      </label>
                      <div className="inline-flex items-center gap-1">
                        <span className="font-bold text-[#494459]">영어</span>
                        {[1, 2, 3, 4].map((eg) => (
                          <button
                            key={eg}
                            type="button"
                            onClick={() => setEngGrade(eg)}
                            className={`h-6 rounded-md px-1.5 text-[10.5px] font-bold transition ${
                              engGrade === eg
                                ? 'bg-[#22746A] text-white'
                                : 'bg-[#F6F5FA] text-[#5F5A70] ring-1 ring-[#E2E0EC]'
                            }`}
                          >
                            {eg}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              /* Card 2: 정시 — 간편 평균 or 과목별(국·수·탐) + 영어 + 시험 난이도 */
              <div className="rounded-2xl bg-[#F6F5FA] p-3.5 ring-1 ring-[#E8E6F0] flex flex-col justify-between gap-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded-lg bg-[#DFF2EE] px-2.5 py-0.5 text-xs font-extrabold text-[#22746A]">
                      정시
                    </span>
                    <span className="text-[13px] font-extrabold text-[#1F1B2C]">
                      {jeongsiInputMode === 'detailed'
                        ? '과목별(국·수·탐) 정밀 백분위'
                        : '모의 국수탐 평균 백분위'}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      if (jeongsiInputMode === 'simple') {
                        setKorText(parsedMock.toFixed(1));
                        setMathText(parsedMock.toFixed(1));
                        setTamText(parsedMock.toFixed(1));
                        setJeongsiInputMode('detailed');
                      } else {
                        setMockText(parsedMock.toFixed(1));
                        setJeongsiInputMode('simple');
                      }
                    }}
                    className={`rounded-xl px-2.5 py-1 text-[11px] font-extrabold ring-1 transition ${
                      jeongsiInputMode === 'detailed'
                        ? 'bg-[#148C7E] text-white ring-[#148C7E]'
                        : 'bg-white text-[#148C7E] ring-[#A9E0D9] hover:bg-[#E6F5F2]'
                    }`}
                  >
                    {jeongsiInputMode === 'detailed'
                      ? '간편 평균 입력으로 전환'
                      : '과목별(국·수·탐) 반영비율 정밀 계산'}
                  </button>
                </div>

                {jeongsiInputMode === 'simple' ? (
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      aria-label="모의 백분위 0.5 감소"
                      onClick={() => stepMockPct(-0.5)}
                      className={`cursor-pointer h-9 w-9 shrink-0 rounded-xl ${modeTheme.stepBtn} text-base font-extrabold text-white shadow-xs transition active:scale-95`}
                    >
                      -
                    </button>
                    <input
                      type="number"
                      inputMode="decimal"
                      step="0.5"
                      min="0"
                      max="100"
                      aria-label="모의고사 국수탐 평균 백분위"
                      value={mockText}
                      onChange={(e) => setMockText(e.target.value)}
                      onBlur={() => setMockText(parsedMock.toFixed(1))}
                      className="h-9 w-full rounded-xl bg-white px-2 text-center text-[15px] font-extrabold text-[#22746A] tabular-nums ring-1 ring-[#DFDDE8] focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
                    />
                    <button
                      type="button"
                      aria-label="모의 백분위 0.5 증가"
                      onClick={() => stepMockPct(0.5)}
                      className={`cursor-pointer h-9 w-9 shrink-0 rounded-xl ${modeTheme.stepBtn} text-base font-extrabold text-white shadow-xs transition active:scale-95`}
                    >
                      +
                    </button>
                  </div>
                ) : (
                  <div className="space-y-2">
                    <div className="grid grid-cols-3 gap-2">
                      {[
                        { label: '국어 백분위', val: korText, set: setKorText, parsed: parsedKor },
                        { label: '수학 백분위', val: mathText, set: setMathText, parsed: parsedMath },
                        { label: '탐구 평균 백분위', val: tamText, set: setTamText, parsed: parsedTam },
                      ].map((f) => (
                        <div key={f.label} className="rounded-xl bg-white p-2 ring-1 ring-[#DFDDE8]">
                          <label className="block text-center text-[10.5px] font-bold text-[#5F5A70]">
                            {f.label}
                          </label>
                          <input
                            type="number"
                            inputMode="decimal"
                            step="0.5"
                            min="0"
                            max="100"
                            value={f.val}
                            onChange={(e) => f.set(e.target.value)}
                            onBlur={() => f.set(f.parsed.toFixed(1))}
                            className="mt-1 h-8 w-full rounded-lg bg-[#F6F5FA] px-1 text-center text-sm font-extrabold text-[#22746A] tabular-nums ring-1 ring-[#E2E0EC] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#1F1B2C]"
                          />
                        </div>
                      ))}
                    </div>
                    <div className="text-right text-[11px] font-bold text-[#5F5A70] tabular-nums">
                      단순 3과목 평균 백분위: <strong className="text-[#1F1B2C]">{parsedMock.toFixed(1)}</strong> (대학별 반영비율에 따라 자동 가중 환산)
                    </div>
                  </div>
                )}

                {/* English Grade & Exam Difficulty Preference */}
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div className="flex items-center justify-between rounded-xl bg-white/90 px-2.5 py-2 ring-1 ring-[#E8E6F0]">
                    <span className="text-[11px] font-extrabold text-[#1F1B2C]">영어 등급</span>
                    <div className="flex items-center gap-1">
                      {[1, 2, 3, 4, 5].map((eg) => (
                        <button
                          key={eg}
                          type="button"
                          onClick={() => setEngGrade(eg)}
                          className={`rounded-lg px-2 py-0.5 text-[11px] font-bold transition ${
                            engGrade === eg
                              ? 'bg-[#148C7E] text-white'
                              : 'bg-[#F6F5FA] text-[#5F5A70] ring-1 ring-[#DFDDE8]'
                          }`}
                        >
                          {eg}등급
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center justify-between rounded-xl bg-white/90 px-2.5 py-2 ring-1 ring-[#E8E6F0]">
                    <span className="text-[11px] font-extrabold text-[#1F1B2C]">지표 성향</span>
                    <div className="flex items-center gap-1">
                      {(
                        [
                          { key: 'neutral', label: '기본' },
                          { key: 'hard_std', label: '표점유리' },
                          { key: 'defend_pct', label: '백분위방어' },
                        ] as Array<{ key: ExamDiffPref; label: string }>
                      ).map((p) => (
                        <button
                          key={p.key}
                          type="button"
                          onClick={() => setExamDiffPref(p.key)}
                          className={`rounded-lg px-2 py-0.5 text-[10.5px] font-bold transition ${
                            examDiffPref === p.key
                              ? 'bg-[#1F1B2C] text-white'
                              : 'bg-[#F6F5FA] text-[#5F5A70] ring-1 ring-[#DFDDE8]'
                          }`}
                        >
                          {p.label}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="rounded-xl bg-white/90 px-3 py-2 ring-1 ring-[#E8E6F0] text-[10.5px] leading-relaxed text-[#5F5A70]">
                  <span className="font-bold text-[#22746A]">정시 정밀 비교:</span> 대학별{' '}
                  <strong className="text-[#1F1B2C]">표점(+변표) vs 백분위 구분 · 영역별 가중치 · 영어 감점 · 2028 정시 학생부 반영 · 상위권 동점자 밀집도</strong>를 반영해 판정합니다.
                </div>
              </div>
            )}

            {/* Optional Z-Score Top % Helper */}
            {showCalc && isSusiMode && (
              <div className="rounded-2xl bg-[#F6F5FA] p-3.5 ring-1 ring-[#DFDDE8] animate-pop-in">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-extrabold text-[#1F1B2C] flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-[#D45D92]" />
                    원점수 · 과목평균 · 표준편차 → 상위 누적(%) 계산 도우미
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowCalc(false)}
                    className="text-xs font-semibold text-[#5F5A70] hover:text-[#1F1B2C]"
                  >
                    닫기
                  </button>
                </div>
                <p className="mt-1 text-[11.5px] text-[#5F5A70]">
                  성적표의 원점수·평균·표준편차를 넣으면 정규분포 Z점수로 상위 누적 %를 계산해 ①번 수시 기준에 바로 연동해 줘요.
                </p>
                <div className="mt-2.5 grid grid-cols-3 gap-2">
                  <div>
                    <label className="block text-[10.5px] font-bold text-[#5F5A70]">내 원점수</label>
                    <input
                      type="number"
                      inputMode="decimal"
                      value={rawScore}
                      onChange={(e) => setRawScore(e.target.value)}
                      className="mt-1 h-8 w-full rounded-xl bg-white px-2 text-center text-xs font-bold text-[#1F1B2C] ring-1 ring-[#DFDDE8] focus:outline-none focus:ring-2 focus:ring-[#1F1B2C]"
                    />
                  </div>
                  <div>
                    <label className="block text-[10.5px] font-bold text-[#5F5A70]">과목 평균</label>
                    <input
                      type="number"
                      inputMode="decimal"
                      value={meanScore}
                      onChange={(e) => setMeanScore(e.target.value)}
                      className="mt-1 h-8 w-full rounded-xl bg-white px-2 text-center text-xs font-bold text-[#1F1B2C] ring-1 ring-[#DFDDE8] focus:outline-none focus:ring-2 focus:ring-[#1F1B2C]"
                    />
                  </div>
                  <div>
                    <label className="block text-[10.5px] font-bold text-[#5F5A70]">표준편차</label>
                    <input
                      type="number"
                      inputMode="decimal"
                      value={stdDev}
                      onChange={(e) => setStdDev(e.target.value)}
                      className="mt-1 h-8 w-full rounded-xl bg-white px-2 text-center text-xs font-bold text-[#1F1B2C] ring-1 ring-[#DFDDE8] focus:outline-none focus:ring-2 focus:ring-[#1F1B2C]"
                    />
                  </div>
                </div>
                {zResult && (
                  <div className="mt-2.5 flex items-center justify-between rounded-xl bg-white px-3 py-2 ring-1 ring-[#E6E4EE]">
                    <div className="text-xs text-[#494459] tabular-nums">
                      Z점수 <strong className="text-[#1F1B2C]">{zResult.z.toFixed(2)}</strong> → 추정 상위{' '}
                      <strong className="text-[#D45D92]">{zResult.topPct.toFixed(1)}%</strong>
                      <span className="ml-1.5 text-[11px] text-[#7A748A]">
                        (환산 {cumPctToGrade5(zResult.topPct).toFixed(2)}등급)
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        applyCumPctChange(zResult.topPct);
                        setShowCalc(false);
                      }}
                      className={`rounded-xl ${modeTheme.stepBtn} px-3 py-1 text-xs font-bold text-white transition`}
                    >
                      수시 기준에 적용
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Explicit Apply / Search Action Row */}
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between pt-0.5">
              <div className="flex items-center gap-2 text-[11.5px] text-[#5F5A70]">
                <span>
                  성적을 조정한 뒤 <strong className="text-[#1F1B2C]">조회 버튼</strong>을 누르면 아래 판정이 갱신됩니다.
                </span>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={handleResetDefaults}
                  title="기본 성적(1.65등급 / 상위 16.0% / 모의 84.0)으로 되돌리기"
                  className="inline-flex h-10 items-center justify-center gap-1 rounded-xl bg-[#F3F2F7] px-3 text-xs font-bold text-[#494459] ring-1 ring-[#E4E2EC] transition hover:bg-[#EAE8F2] active:scale-95"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  기본값
                </button>
                <button
                  type="submit"
                  className={`flex-1 sm:flex-initial inline-flex h-10 items-center justify-center gap-1.5 rounded-xl ${modeTheme.submitBtn} px-5 text-xs font-extrabold text-white transition active:scale-[0.98] ${
                    hasChanges ? `${modeTheme.submitRing} animate-compare-blink` : ''
                  }`}
                >
                  <Search className="h-3.5 w-3.5" />
                  {hasChanges ? '변경 성적으로 다시 비교하기' : '내 성적 기준으로 비교하기'}
                </button>
              </div>
            </div>
          </form>
        )}
      </section>

      {/* Conversion Reference Bottom Sheet Modal */}
      {showConvModal && (
        <div
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#1F1B2C]/35 p-0 sm:p-4 backdrop-blur-xs"
          onClick={() => setShowConvModal(false)}
        >
          <div
            className="glass-sheet max-h-[85vh] w-full max-w-lg overflow-y-auto soft-scrollbar rounded-t-[28px] sm:rounded-[28px] p-5 ring-1 ring-[#E6E4EE] animate-sheet-up"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mx-auto mb-3 h-1.5 w-11 rounded-full bg-[#D6D3E0] sm:hidden" />
            <div className="flex items-center justify-between pb-3 border-b border-[#EFEFF4]">
              <div>
                <h3 className="text-base font-extrabold text-[#1F1B2C]">
                  9등급제 ↔ 5등급제 누적 백분위(%) 환산표
                </h3>
                <p className="text-xs text-[#5F5A70]">
                  과거 9등급제 ↔ 현 고1 5등급제 상위 누적(%) 대조 환산표 (엑셀 4번 시트 기준)
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowConvModal(false)}
                className="rounded-full bg-[#F3F2F7] p-1.5 text-[#5F5A70] hover:bg-[#EAE8F2]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <h4 className="mb-2 text-xs font-extrabold text-[#1F1B2C]">과거 9등급제 누적 비율</h4>
                <table className="w-full text-center text-xs tabular-nums border-collapse overflow-hidden rounded-xl ring-1 ring-[#E8E6F0]">
                  <thead>
                    <tr className="bg-[#F3F2F7] text-[#494459]">
                      <th className="py-1.5 px-2">등급</th>
                      <th className="py-1.5 px-2">구간(%)</th>
                      <th className="py-1.5 px-2">중앙(%)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFEFF4]">
                    {G9_TABLE.map((r) => (
                      <tr key={r.grade}>
                        <td className="py-1.5 font-bold text-[#1F1B2C]">{r.grade}등급</td>
                        <td className="py-1.5 text-[#5F5A70]">
                          {r.start}~{r.end}%
                        </td>
                        <td className="py-1.5 font-bold text-[#6350A8]">{r.mid.toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="space-y-3">
                <div>
                  <h4 className="mb-2 text-xs font-extrabold text-[#1F1B2C]">현 고1 5등급제 누적 비율</h4>
                  <table className="w-full text-center text-xs tabular-nums border-collapse overflow-hidden rounded-xl ring-1 ring-[#E8E6F0]">
                    <thead>
                      <tr className="bg-[#E4DBFA] text-[#1F1B2C]">
                        <th className="py-1.5 px-2">등급</th>
                        <th className="py-1.5 px-2">구간(%)</th>
                        <th className="py-1.5 px-2">중앙(%)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EFEFF4]">
                      {G5_TABLE.map((r) => (
                        <tr key={r.grade}>
                          <td className="py-1.5 font-bold text-[#1F1B2C]">{r.grade}등급</td>
                          <td className="py-1.5 text-[#5F5A70]">
                            {r.start}~{r.end}%
                          </td>
                          <td className="py-1.5 font-bold text-[#D45D92]">{r.mid.toFixed(1)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="rounded-2xl bg-[#F6F5FA] p-3 text-[11.5px] leading-relaxed text-[#494459] ring-1 ring-[#E6E4EE]">
                  <strong className="text-[#1F1B2C]">판정 기준 요약</strong>
                  <div className="mt-1 space-y-0.5">
                    <div>• 수시(요구% - 내 상위%): +2.0%p↑ 안정 / -1.0~+2.0 적정 / -4.0~-1.0 소신 (-4.0↓ 상향 제외)</div>
                    <div>• 정시(내 백분위 - 70%컷): +1.5↑ 안정 / -0.5~+1.5 적정 / -2.5~-0.5 소신 (-2.5↓ 상향 제외)</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
