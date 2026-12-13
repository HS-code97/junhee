import React, { useMemo, useRef, useState } from 'react';
import {
  Search,
  Heart,
  AlertTriangle,
  ChevronRight,
  SlidersHorizontal,
  X,
  CheckCircle2,
  Sparkles,
  Info,
  ArrowLeftRight,
  BookOpenCheck,
} from 'lucide-react';
import type {
  HakjongPosition,
  HsTypeSummaryPayload,
  JeongsiJudgment,
  JeongsiSimRow,
  SimMode,
  StudentProfile,
  SusiJudgment,
  SusiSimRow,
} from '../types';
import {
  HIGH_SCHOOL_LABELS,
  JUDGMENT_STYLES,
  checkRowEligibility,
  evaluateHakjongPrecision,
  evaluateHsStrategyBadge,
  evaluateJeongsiPrecision,
  evaluateSusiPrecision,
  formatSusiRangeLabel,
  getEffectiveMockPct,
  getEffectiveStudentCumPct,
  matchesUnivSelection,
  normalizeHighSchoolType,
  normalizeRegionCode,
} from '../lib/simulatorEngine';
import { ScoreControlPanel } from './ScoreControlPanel';
import type { SelectedDetailTarget } from './DeptDetailSheet';
import { UnivLogo } from './UnivLogo';

interface SimulatorTabProps {
  universities: string[];
  susiSim: SusiSimRow[];
  jeongsiSim: JeongsiSimRow[];
  profile: StudentProfile;
  hsStats?: HsTypeSummaryPayload;
  onChangeProfile: (p: StudentProfile) => void;
  favorites: Set<string>;
  onToggleFavorite: (favKey: string) => void;
  onSelectDetail: (target: SelectedDetailTarget) => void;
  onOpenPrinciple: () => void;
}

export function makeSusiFavKey(r: { u: string; adm: string; d: string }) {
  return `susi|${r.u}|${r.adm}|${r.d}`;
}

export function makeJeongsiFavKey(r: { u: string; gun: string; adm: string; d: string }) {
  return `jeongsi|${r.u}|${r.gun}|${r.adm}|${r.d}`;
}

export const SimulatorTab: React.FC<SimulatorTabProps> = ({
  universities,
  susiSim,
  jeongsiSim,
  profile,
  hsStats,
  onChangeProfile,
  favorites,
  onToggleFavorite,
  onSelectDetail,
  onOpenPrinciple,
}) => {
  const getDefaultJudgmentFilter = (m: SimMode) =>
    m === 'hakjong' ? '70%컷 부근(참고)' : '적정';

  const [mode, setMode] = useState<SimMode>('gyogwa');
  const [univFilter, setUnivFilter] = useState<string>('전체');
  const [trackFilter, setTrackFilter] = useState<string>('전체');
  const [gunFilter, setGunFilter] = useState<string>('전체'); // 가|나|다
  const [judgmentFilter, setJudgmentFilter] = useState<string>('적정');
  const [onlyFavs, setOnlyFavs] = useState<boolean>(false);
  const [showOtherRegions, setShowOtherRegions] = useState<boolean>(false);
  const [query, setQuery] = useState<string>('');
  const [sortBy, setSortBy] = useState<'fit' | 'cutHigh' | 'cutLow' | 'univ'>('fit');
  const [visibleCount, setVisibleCount] = useState<number>(36);

  // Explicit lookup visual feedback
  const [pulseKey, setPulseKey] = useState<number>(0);
  const [appliedBanner, setAppliedBanner] = useState<string | null>(null);
  const resultAnchorRef = useRef<HTMLDivElement | null>(null);
  const bannerTimerRef = useRef<number | null>(null);

  const effectivePct = getEffectiveStudentCumPct(profile.grade5, profile.customCumPct);
  const effectiveMock = getEffectiveMockPct(profile);
  const hsType = normalizeHighSchoolType(profile.highSchoolType);
  const studentRegion = normalizeRegionCode(profile.region);
  const hsLabel = HIGH_SCHOOL_LABELS[hsType];

  const resetPage = () => setVisibleCount(36);

  const handleApplyProfile = (next: StudentProfile) => {
    onChangeProfile(next);
    setJudgmentFilter(getDefaultJudgmentFilter(mode));
    setPulseKey((k) => k + 1);
    resetPage();

    const nextEff = getEffectiveStudentCumPct(next.grade5, next.customCumPct);
    const nextMock = getEffectiveMockPct(next);
    const nextHs = HIGH_SCHOOL_LABELS[normalizeHighSchoolType(next.highSchoolType)].short;
    const nextRegion = normalizeRegionCode(next.region);
    setAppliedBanner(
      `${nextRegion} 고교 · 내신 ${next.grade5.toFixed(2)}등급(상위 ${nextEff.toFixed(1)}% · ${nextHs}) · 모의 백분위 ${nextMock.toFixed(1)} 기준으로 정밀 비교했어요!`
    );

    if (bannerTimerRef.current) {
      window.clearTimeout(bannerTimerRef.current);
    }
    bannerTimerRef.current = window.setTimeout(() => {
      setAppliedBanner(null);
    }, 4500);

    if (resultAnchorRef.current) {
      const rect = resultAnchorRef.current.getBoundingClientRect();
      if (rect.top > window.innerHeight * 0.65 || rect.top < 64) {
        resultAnchorRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    }
  };

  // 논술(40건) 및 특수자격·타권역 지역인재·성별 불일치 전형 분리
  const gyogwaWithElig = useMemo(() => {
    let excludedRegional = 0;
    const rows = [];
    for (const r of susiSim) {
      if (r.t !== '교과') continue;
      const elig = checkRowEligibility(r, profile, showOtherRegions);
      if (!elig.eligible) {
        if (elig.reason === 'regional_ineligible') excludedRegional += 1;
        continue;
      }
      const prec = evaluateSusiPrecision(r, profile, effectivePct);
      rows.push({
        ...r,
        ...prec,
        elig,
        favKey: makeSusiFavKey(r),
      });
    }
    return { rows, excludedRegional };
  }, [susiSim, profile, effectivePct, showOtherRegions]);

  const gyogwaEvaluated = gyogwaWithElig.rows;

  const hakjongWithElig = useMemo(() => {
    let excludedRegional = 0;
    const rows = [];
    for (const r of susiSim) {
      if (r.t !== '종합') continue;
      const elig = checkRowEligibility(r, profile, showOtherRegions);
      if (!elig.eligible) {
        if (elig.reason === 'regional_ineligible') excludedRegional += 1;
        continue;
      }
      const prec = evaluateHakjongPrecision(r, profile, effectivePct);
      rows.push({
        ...r,
        ...prec,
        elig,
        favKey: makeSusiFavKey(r),
      });
    }
    return { rows, excludedRegional };
  }, [susiSim, profile, effectivePct, showOtherRegions]);

  const hakjongEvaluated = hakjongWithElig.rows;

  const jeongsiWithElig = useMemo(() => {
    let excludedRegional = 0;
    const rows = [];
    for (const r of jeongsiSim) {
      const elig = checkRowEligibility(r, profile, showOtherRegions);
      if (!elig.eligible) {
        if (elig.reason === 'regional_ineligible') excludedRegional += 1;
        continue;
      }
      const prec = evaluateJeongsiPrecision(r, profile, effectivePct);
      rows.push({
        ...r,
        ...prec,
        elig,
        favKey: makeJeongsiFavKey(r),
      });
    }
    return { rows, excludedRegional };
  }, [jeongsiSim, profile, effectivePct, showOtherRegions]);

  const jeongsiEvaluated = jeongsiWithElig.rows;

  const excludedRegionalCount =
    mode === 'gyogwa'
      ? gyogwaWithElig.excludedRegional
      : mode === 'hakjong'
        ? hakjongWithElig.excludedRegional
        : jeongsiWithElig.excludedRegional;

  const qNorm = query.trim().toLowerCase();

  const gyogwaBaseFiltered = useMemo(() => {
    return gyogwaEvaluated.filter((r) => {
      if (r.judgment === '상향') return false;
      if (onlyFavs && !favorites.has(r.favKey)) return false;
      if (!matchesUnivSelection(r.u, univFilter)) return false;
      if (trackFilter !== '전체' && r.tr !== trackFilter) return false;
      if (
        qNorm &&
        !r.d.toLowerCase().includes(qNorm) &&
        !r.u.toLowerCase().includes(qNorm) &&
        !r.adm.toLowerCase().includes(qNorm)
      ) {
        return false;
      }
      return true;
    });
  }, [gyogwaEvaluated, onlyFavs, favorites, univFilter, trackFilter, qNorm]);

  const hakjongBaseFiltered = useMemo(() => {
    return hakjongEvaluated.filter((r) => {
      if (r.judgment === '내신 열세 구간') return false;
      if (onlyFavs && !favorites.has(r.favKey)) return false;
      if (!matchesUnivSelection(r.u, univFilter)) return false;
      if (trackFilter !== '전체' && r.tr !== trackFilter) return false;
      if (
        qNorm &&
        !r.d.toLowerCase().includes(qNorm) &&
        !r.u.toLowerCase().includes(qNorm) &&
        !r.adm.toLowerCase().includes(qNorm)
      ) {
        return false;
      }
      return true;
    });
  }, [hakjongEvaluated, onlyFavs, favorites, univFilter, trackFilter, qNorm]);

  const jeongsiBaseFiltered = useMemo(() => {
    return jeongsiEvaluated.filter((r) => {
      if (r.judgment === '상향') return false;
      if (onlyFavs && !favorites.has(r.favKey)) return false;
      if (!matchesUnivSelection(r.u, univFilter)) return false;
      if (trackFilter !== '전체' && r.tr !== trackFilter) return false;
      if (gunFilter !== '전체' && r.gun !== gunFilter) return false;
      if (
        qNorm &&
        !r.d.toLowerCase().includes(qNorm) &&
        !r.u.toLowerCase().includes(qNorm) &&
        !r.adm.toLowerCase().includes(qNorm)
      ) {
        return false;
      }
      return true;
    });
  }, [jeongsiEvaluated, onlyFavs, favorites, univFilter, trackFilter, gunFilter, qNorm]);

  const judgmentCounts = useMemo(() => {
    const list =
      mode === 'gyogwa'
        ? gyogwaBaseFiltered
        : mode === 'hakjong'
          ? hakjongBaseFiltered
          : jeongsiBaseFiltered;
    const counts: Record<string, number> = { 전체: list.length };
    for (const item of list) {
      counts[item.judgment] = (counts[item.judgment] || 0) + 1;
    }
    return counts;
  }, [mode, gyogwaBaseFiltered, hakjongBaseFiltered, jeongsiBaseFiltered]);

  const finalGyogwaList = useMemo(() => {
    const arr =
      judgmentFilter === '전체'
        ? [...gyogwaBaseFiltered]
        : gyogwaBaseFiltered.filter((r) => r.judgment === judgmentFilter);

    const rankOrder: Record<SusiJudgment, number> = {
      적정: 0,
      안정: 1,
      소신: 2,
      '참고(1등급내 경합)': 3,
      상향: 4,
      '참고(단년도)': 5,
      '참고(컷미공개)': 6,
    };

    arr.sort((a, b) => {
      if (sortBy === 'fit') {
        const ra = rankOrder[a.judgment] ?? 9;
        const rb = rankOrder[b.judgment] ?? 9;
        if (ra !== rb) return ra - rb;
        return Math.abs(a.diffPct ?? 99) - Math.abs(b.diffPct ?? 99);
      }
      if (sortBy === 'cutHigh') return (a.avg ?? 99) - (b.avg ?? 99);
      if (sortBy === 'cutLow') return (b.avg ?? -1) - (a.avg ?? -1);
      return a.id - b.id;
    });
    return arr;
  }, [gyogwaBaseFiltered, judgmentFilter, sortBy]);

  const finalHakjongList = useMemo(() => {
    const arr =
      judgmentFilter === '전체'
        ? [...hakjongBaseFiltered]
        : hakjongBaseFiltered.filter((r) => r.judgment === judgmentFilter);

    const rankOrder: Record<HakjongPosition, number> = {
      '70%컷 부근(참고)': 0,
      '내신 여유 구간': 1,
      '참고(1등급내 경합)': 2,
      '내신 열세 구간': 3,
      '참고(단년도)': 4,
      '참고(컷미공개)': 5,
      '지원제한(2028 일반고전용)': 6,
    };

    arr.sort((a, b) => {
      if (sortBy === 'fit') {
        const ra = rankOrder[a.judgment] ?? 9;
        const rb = rankOrder[b.judgment] ?? 9;
        if (ra !== rb) return ra - rb;
        return Math.abs(a.diffPct ?? 99) - Math.abs(b.diffPct ?? 99);
      }
      if (sortBy === 'cutHigh') return (a.avg ?? 99) - (b.avg ?? 99);
      if (sortBy === 'cutLow') return (b.avg ?? -1) - (a.avg ?? -1);
      return a.id - b.id;
    });
    return arr;
  }, [hakjongBaseFiltered, judgmentFilter, sortBy]);

  const finalJeongsiList = useMemo(() => {
    const arr =
      judgmentFilter === '전체'
        ? [...jeongsiBaseFiltered]
        : jeongsiBaseFiltered.filter((r) => r.judgment === judgmentFilter);

    const rankOrder: Record<JeongsiJudgment, number> = {
      적정: 0,
      안정: 1,
      소신: 2,
      상향: 3,
      '참고(미공개)': 4,
    };

    arr.sort((a, b) => {
      if (sortBy === 'fit') {
        const ra = rankOrder[a.judgment] ?? 9;
        const rb = rankOrder[b.judgment] ?? 9;
        if (ra !== rb) return ra - rb;
        return Math.abs(a.diffPct ?? 99) - Math.abs(b.diffPct ?? 99);
      }
      if (sortBy === 'cutHigh') return (b.avg ?? -1) - (a.avg ?? -1);
      if (sortBy === 'cutLow') return (a.avg ?? 999) - (b.avg ?? 999);
      return a.id - b.id;
    });
    return arr;
  }, [jeongsiBaseFiltered, judgmentFilter, sortBy]);

  const favCountInMode = useMemo(() => {
    const list =
      mode === 'gyogwa'
        ? gyogwaEvaluated
        : mode === 'hakjong'
          ? hakjongEvaluated
          : jeongsiEvaluated;
    return list.filter((r) => favorites.has(r.favKey)).length;
  }, [favorites, mode, gyogwaEvaluated, hakjongEvaluated, jeongsiEvaluated]);

  const judgmentChips = useMemo(() => {
    if (mode === 'jeongsi') {
      return [
        { key: '전체', label: '전체' },
        { key: '적정', label: '적정' },
        { key: '안정', label: '안정' },
        { key: '소신', label: '소신' },
      ];
    }
    if (mode === 'hakjong') {
      const base = [
        { key: '전체', label: '전체' },
        { key: '70%컷 부근(참고)', label: '70%컷 부근' },
        { key: '내신 여유 구간', label: '내신 여유 구간' },
      ];
      if ((judgmentCounts['참고(1등급내 경합)'] ?? 0) > 0) {
        base.push({ key: '참고(1등급내 경합)', label: '1등급내 경합' });
      }
      if ((judgmentCounts['참고(단년도)'] ?? 0) > 0) {
        base.push({ key: '참고(단년도)', label: '단년도 참고' });
      }
      if ((judgmentCounts['지원제한(2028 일반고전용)'] ?? 0) > 0) {
        base.push({ key: '지원제한(2028 일반고전용)', label: '지원제한(일반고전용)' });
      }
      return base;
    }
    // gyogwa
    const base = [
      { key: '전체', label: '전체' },
      { key: '적정', label: '적정' },
      { key: '안정', label: '안정' },
      { key: '소신', label: '소신' },
    ];
    if ((judgmentCounts['참고(1등급내 경합)'] ?? 0) > 0) {
      base.push({ key: '참고(1등급내 경합)', label: '1등급내 경합' });
    }
    if ((judgmentCounts['참고(단년도)'] ?? 0) > 0) {
      base.push({ key: '참고(단년도)', label: '단년도 참고' });
    }
    return base;
  }, [mode, judgmentCounts]);

  const activeTotal =
    mode === 'gyogwa'
      ? finalGyogwaList.length
      : mode === 'hakjong'
        ? finalHakjongList.length
        : finalJeongsiList.length;

  const activeSusiList = mode === 'gyogwa' ? finalGyogwaList : finalHakjongList;

  const getYrLabel = (yrCnt?: number) => {
    if (yrCnt === 3) return '3개년 70%컷 평균';
    if (yrCnt === 2) return '2개년 70%컷 평균';
    return '단년도 70%컷';
  };

  return (
    <div className="space-y-4">
      {/* 0. Flat Pastel Lavender Hero Banner */}
      <div className="rounded-[24px] bg-[#E4DBFA] px-5 py-4 text-[#1F1B2C]">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-2.5 py-0.5 text-[10.5px] font-bold text-[#494459]">
              <Sparkles className="h-3 w-3 text-[#D45D92]" />
              2029학년도 현 고1 입결 비교 시뮬레이터
            </span>
            <h2 className="mt-1.5 text-[17px] sm:text-lg font-extrabold tracking-tight text-[#1F1B2C]">
              전형 특성에 맞게 전국 주요 41개교 입결 비교하기
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={onOpenPrinciple}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white/90 px-3 py-1.5 text-[11.5px] font-extrabold text-[#4A3B82] ring-1 ring-[#D4C8F2] shadow-2xs transition hover:bg-white active:scale-95"
            >
              <BookOpenCheck className="h-3.5 w-3.5 text-[#6350A8]" />
              판정 요약
            </button>
            <a
              href={`${import.meta.env.BASE_URL}logic.html`}
              className="inline-flex items-center gap-1 rounded-xl bg-[#1F1B2C] px-3 py-1.5 text-[11.5px] font-extrabold text-white shadow-2xs transition hover:bg-[#312B44] active:scale-95"
            >
              선정 원리 · 알고리즘 상세 →
            </a>
          </div>
        </div>
        <p className="mt-1.5 text-xs font-medium text-[#4E4766] leading-relaxed">
          정량평가인 <strong>수시·교과 / 정시</strong>와 정성평가인 <strong>수시·종합(학종)</strong>을 분리해 오해 없는 기준을 제공합니다.
          <span className="hidden sm:inline"> (논술 40건은 내신 비교 대상에서 제외되어 수시 DB에서 별도 조회합니다.)</span>
        </p>
      </div>

      {/* 1. 3-Way Mode Switcher — 교과 / 종합 / 정시 */}
      <div className="rounded-[22px] bg-[#EAE8F2] p-2 ring-1 ring-[#DCD8EA]">
        <div className="mb-1.5 flex items-center justify-between px-1.5 text-[11px] font-bold text-[#5F5A70]">
          <span className="inline-flex items-center gap-1">
            <ArrowLeftRight className="h-3 w-3 text-[#6350A8]" />
            전형 구분 선택 (정량 · 정성 분리)
          </span>
          <span
            className={
              mode === 'gyogwa'
                ? 'text-[#C23B76]'
                : mode === 'hakjong'
                  ? 'text-[#5A4896]'
                  : 'text-[#0E7D70]'
            }
          >
            {mode === 'gyogwa'
              ? '수시·교과 (내신 정량)'
              : mode === 'hakjong'
                ? '수시·종합 (분포 참고)'
                : '정시 (전국 수능 백분위)'}
          </span>
        </div>
        <div className="grid grid-cols-3 gap-2" role="tablist" aria-label="전형 선택">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'gyogwa'}
            onClick={() => {
              setMode('gyogwa');
              setJudgmentFilter(getDefaultJudgmentFilter('gyogwa'));
              resetPage();
            }}
            className={`cursor-pointer flex flex-col sm:flex-row items-center justify-center gap-1 rounded-[14px] py-2 px-1.5 sm:px-2.5 text-[12px] sm:text-[13px] font-extrabold whitespace-nowrap transition-all active:translate-y-[2px] active:border-b-[2px] ${
              mode === 'gyogwa'
                ? '-translate-y-[1px] bg-gradient-to-b from-[#EB67A1] to-[#D44685] text-white border border-[#C93B7A] border-b-[4px] border-b-[#9B265A] shadow-[0_6px_14px_-3px_rgba(212,70,133,0.42)]'
                : 'bg-gradient-to-b from-white to-[#F7F6FA] text-[#494459] border border-[#D6D2E4] border-b-[4px] border-b-[#C2BDD4] hover:to-white hover:text-[#1F1B2C]'
            }`}
          >
            <span>수시·교과</span>
            <span
              className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                mode === 'gyogwa' ? 'bg-white/25 text-white' : 'bg-[#EFEFF5] text-[#5F5A70]'
              }`}
            >
              {gyogwaEvaluated.length.toLocaleString()}
            </span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={mode === 'hakjong'}
            onClick={() => {
              setMode('hakjong');
              setJudgmentFilter(getDefaultJudgmentFilter('hakjong'));
              resetPage();
            }}
            className={`cursor-pointer flex flex-col sm:flex-row items-center justify-center gap-1 rounded-[14px] py-2 px-1.5 sm:px-2.5 text-[12px] sm:text-[13px] font-extrabold whitespace-nowrap transition-all active:translate-y-[2px] active:border-b-[2px] ${
              mode === 'hakjong'
                ? '-translate-y-[1px] bg-gradient-to-b from-[#7B66C9] to-[#5D49A6] text-white border border-[#523F96] border-b-[4px] border-b-[#3C2C75] shadow-[0_6px_14px_-3px_rgba(93,73,166,0.42)]'
                : 'bg-gradient-to-b from-white to-[#F7F6FA] text-[#494459] border border-[#D6D2E4] border-b-[4px] border-b-[#C2BDD4] hover:to-white hover:text-[#1F1B2C]'
            }`}
          >
            <span>수시·종합</span>
            <span
              className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                mode === 'hakjong' ? 'bg-white/25 text-white' : 'bg-[#EFEFF5] text-[#5F5A70]'
              }`}
            >
              {hakjongEvaluated.length.toLocaleString()}
            </span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={mode === 'jeongsi'}
            onClick={() => {
              setMode('jeongsi');
              setJudgmentFilter(getDefaultJudgmentFilter('jeongsi'));
              resetPage();
            }}
            className={`cursor-pointer flex flex-col sm:flex-row items-center justify-center gap-1 rounded-[14px] py-2 px-1.5 sm:px-2.5 text-[12px] sm:text-[13px] font-extrabold whitespace-nowrap transition-all active:translate-y-[2px] active:border-b-[2px] ${
              mode === 'jeongsi'
                ? '-translate-y-[1px] bg-gradient-to-b from-[#20B2A0] to-[#148C7E] text-white border border-[#127D70] border-b-[4px] border-b-[#0B5C52] shadow-[0_6px_14px_-3px_rgba(20,140,126,0.42)]'
                : 'bg-gradient-to-b from-white to-[#F7F6FA] text-[#494459] border border-[#D6D2E4] border-b-[4px] border-b-[#C2BDD4] hover:to-white hover:text-[#1F1B2C]'
            }`}
          >
            <span>정시</span>
            <span
              className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                mode === 'jeongsi' ? 'bg-white/25 text-white' : 'bg-[#EFEFF5] text-[#5F5A70]'
              }`}
            >
              {jeongsiEvaluated.length.toLocaleString()}
            </span>
          </button>
        </div>
      </div>

      {/* 2. Student Score Input Card */}
      <ScoreControlPanel mode={mode} profile={profile} onApply={handleApplyProfile} />

      {/* Lookup Confirmation Banner */}
      {appliedBanner && (
        <div
          key={`banner-${pulseKey}`}
          className="flex items-center justify-between gap-2 rounded-2xl bg-[#FCEEF4] px-4 py-2.5 text-xs font-bold text-[#8E2B58] ring-1 ring-[#F2C3D8] animate-pop-in"
        >
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[#D45D92]" />
            {appliedBanner}
          </span>
          <button
            type="button"
            onClick={() => setAppliedBanner(null)}
            aria-label="안내 닫기"
            className="text-[#B53F74] hover:text-[#1F1B2C]"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Mode-specific Guide Strip */}
      <div ref={resultAnchorRef}>
        {mode === 'gyogwa' ? (
          <div className="space-y-2">
            <div className="flex items-start gap-2.5 rounded-2xl bg-white px-4 py-2.5 text-xs leading-relaxed text-[#494459] ring-1 ring-[#E6E4EE]">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#D45D92]" />
              <div>
                <strong className="text-[#1F1B2C]">수시·교과 정밀 비교 안내:</strong>{' '}
                <strong>{studentRegion}</strong> 고교 지원자격을 우선 필터링하고,{' '}
                <strong className="text-[#1F1B2C]">순수 정량 vs 교과+서류 비율 · 2028 수능최저 충족 여부 · 학과별 분포폭 동적 기준</strong>을 반영해 판정합니다.
              </div>
            </div>
            {hsType !== 'general' && (
              <div className="flex items-start gap-2.5 rounded-2xl bg-[#FDF8EE] px-4 py-2.5 text-xs leading-relaxed text-[#70490D] ring-1 ring-[#EFE0BE]">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C9851C]" />
                <div>
                  <strong className="text-[#1F1B2C]">{hsLabel.label} 교과전형 전략 안내:</strong> 내신 경쟁이 치열한 {hsLabel.short} 학생은 순수 정량 교과보다{' '}
                  <strong className="text-[#1F1B2C]">‘교과+서류’ 정성 혼합 전형</strong>(한양대40·서울시립40·성균관30·경희30·건국30·동국30·한국외대30·숙명여30·연세·고려20)이나{' '}
                  <strong className="text-[#1F1B2C]">수시·종합(학종)</strong> 탭을 우선 검토하는 것이 현실적입니다.
                </div>
              </div>
            )}
          </div>
        ) : mode === 'hakjong' ? (
          <div className="space-y-2">
            <div className="flex items-start justify-between gap-2.5 rounded-2xl bg-[#F6F2FF] px-4 py-3 text-xs leading-relaxed text-[#3F3563] ring-1 ring-[#DFD6F7]">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#6350A8]" />
                <div>
                  <strong className="text-[#1F1B2C]">학종(학생부종합)은 ‘안정·적정’을 단정하지 않습니다:</strong>{' '}
                  대학별 학과×고교유형 70%컷은 교육부 지침상 비공개이므로 가짜 추정 컷을 만들지 않고,{' '}
                  <strong className="text-[#1F1B2C]">대학알리미 4-자 실측 비율 + 50↔70컷 분포폭 + 전형 특성</strong>을 결합해{' '}
                  <strong>{hsLabel.label}</strong> 맞춤 해석을 제공합니다.
                </div>
              </div>
              <button
                type="button"
                onClick={onOpenPrinciple}
                className="shrink-0 rounded-lg bg-white px-2.5 py-1 text-[11px] font-extrabold text-[#5A4896] ring-1 ring-[#D8CEEF] hover:bg-[#EFEBFB]"
              >
                왜 그런가요?
              </button>
            </div>
            <div className="flex items-start gap-2 rounded-2xl bg-white px-4 py-2 text-[11.5px] leading-relaxed text-[#494459] ring-1 ring-[#E6E4EE]">
              <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5A4896]" />
              <span>
                <strong className="text-[#1F1B2C]">{hsLabel.label} 수시 핵심 전략:</strong> {hsLabel.strategyTip}
              </span>
            </div>
          </div>
        ) : (
          <div className="flex items-start gap-2.5 rounded-2xl bg-white px-4 py-3 text-xs leading-relaxed text-[#494459] ring-1 ring-[#E6E4EE]">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D9962B]" />
            <div>
              <strong className="text-[#1F1B2C]">정시 대학별 맞춤 환산 안내:</strong>{' '}
              <strong>표점(+변표) vs 백분위 반영 구분 · 국·수·탐 대학별 가중치 · 영어 등급 감점 · 2028 정시 학생부 반영 · 상위권 동점자 밀집도</strong>를 반영합니다.{' '}
              {profile.jeongsiInputMode !== 'detailed' && (
                <span className="text-[#0E7D70] font-bold">
                  (위 성적 패널에서 ‘과목별 정밀 계산’을 켜면 대학별 가중치 유불리를 실시간 확인할 수 있어요)
                </span>
              )}
            </div>
          </div>
        )}
      </div>

      {/* 3. Filter & Search Box */}
      <div
        key={`panel-${pulseKey}`}
        className={`glass-card space-y-2.5 rounded-[24px] p-3.5 ring-1 ring-[#E6E4EE] ${
          pulseKey > 0 ? 'animate-result-pulse' : ''
        }`}
      >
        {/* Search + Favorites Toggle */}
        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#938DA3]" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                resetPage();
              }}
              placeholder="학과명, 대학명, 전형명 검색 (예: 컴퓨터, 중어중문, 자유전공)"
              className="h-10 w-full rounded-xl bg-[#F6F5FA] pr-8 pl-9 text-xs font-semibold text-[#1F1B2C] placeholder:font-normal placeholder:text-[#938DA3] ring-1 ring-[#E6E4EE] focus:bg-white focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
            />
            {query && (
              <button
                type="button"
                aria-label="검색어 지우기"
                onClick={() => {
                  setQuery('');
                  resetPage();
                }}
                className="absolute top-1/2 right-2.5 -translate-y-1/2 text-[#938DA3] hover:text-[#1F1B2C]"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={() => {
              setOnlyFavs((v) => !v);
              resetPage();
            }}
            className={`inline-flex h-10 shrink-0 items-center gap-1 rounded-xl px-3 text-xs font-bold ring-1 transition ${
              onlyFavs
                ? 'bg-[#D45D92] text-white ring-[#D45D92]'
                : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC] hover:bg-[#EAE8F2]'
            }`}
          >
            <Heart className={`h-3.5 w-3.5 ${onlyFavs ? 'fill-white text-white' : 'text-[#D45D92]'}`} />
            관심 {favCountInMode}
          </button>
        </div>

        {/* Judgment / Position Live Count Chips */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-0.5">
          {judgmentChips.map((chip) => {
            const cnt = judgmentCounts[chip.key] ?? 0;
            const active = judgmentFilter === chip.key;
            const st = JUDGMENT_STYLES[chip.key];
            return (
              <button
                key={chip.key}
                type="button"
                onClick={() => {
                  setJudgmentFilter(chip.key);
                  resetPage();
                }}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-bold transition ${
                  active
                    ? 'bg-[#1F1B2C] text-white shadow-xs'
                    : 'bg-[#F3F2F7] text-[#494459] ring-1 ring-[#E4E2EC] hover:bg-[#EAE8F2]'
                }`}
              >
                {st && <span className={`h-2 w-2 rounded-full ${active ? 'bg-white' : st.dot}`} />}
                {chip.label}
                <span className="tabular-nums opacity-85">{cnt.toLocaleString()}</span>
              </button>
            );
          })}
        </div>

        {/* University Group + Horizontal Chips */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-0.5">
          {[
            { key: '전체', label: '전체 41' },
            { key: 'GROUP:수도권', label: '수도권 22' },
            { key: 'GROUP:거점국립', label: '거점국립 9' },
            { key: 'GROUP:교대·교원', label: '교대·교원 11' },
          ].map((g) => {
            const active = univFilter === g.key;
            return (
              <button
                key={g.key}
                type="button"
                onClick={() => {
                  setUnivFilter(g.key);
                  resetPage();
                }}
                className={`shrink-0 rounded-xl px-2.5 py-1 text-xs font-extrabold transition ${
                  active
                    ? 'bg-[#4C3F91] text-white shadow-xs'
                    : 'bg-[#EFEBFB] text-[#4C3F91] ring-1 ring-[#DDD6F3] hover:bg-[#E4DBFA]'
                }`}
              >
                {g.label}
              </button>
            );
          })}
          <span className="mx-0.5 h-4 w-px shrink-0 bg-[#E4E2EC]" />
          {universities.map((u) => {
            const active = univFilter === u;
            return (
              <button
                key={u}
                type="button"
                onClick={() => {
                  setUnivFilter(u);
                  resetPage();
                }}
                className={`shrink-0 rounded-xl px-2.5 py-1 text-xs font-bold transition ${
                  active
                    ? 'bg-[#1F1B2C] text-white'
                    : 'bg-[#F3F2F7] text-[#5F5A70] hover:bg-[#EAE8F2]'
                }`}
              >
                {u}
              </button>
            );
          })}
        </div>

        {/* Sub-filters: Track + Gun + Sort */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-[#EFEFF4]">
          <div className="flex flex-wrap items-center gap-1.5">
            <select
              aria-label="희망 계열 선택"
              value={trackFilter}
              onChange={(e) => {
                setTrackFilter(e.target.value);
                resetPage();
              }}
              className={`rounded-xl px-2.5 py-1.5 text-xs font-bold ring-1 focus:outline-none transition ${
                trackFilter !== '전체'
                  ? 'bg-[#1F1B2C] text-white ring-[#1F1B2C]'
                  : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC]'
              }`}
            >
              <option value="전체">계열: 전체</option>
              <option value="인문">인문계열</option>
              <option value="자연">자연계열</option>
              <option value="자유전공">자유전공·무전공</option>
              <option value="예체능">예체능</option>
            </select>

            {mode === 'jeongsi' && (
              <select
                aria-label="정시 모집군 선택"
                value={gunFilter}
                onChange={(e) => {
                  setGunFilter(e.target.value);
                  resetPage();
                }}
                className={`rounded-xl px-2.5 py-1.5 text-xs font-bold ring-1 focus:outline-none transition ${
                  gunFilter !== '전체'
                    ? 'bg-[#1F1B2C] text-white ring-[#1F1B2C]'
                    : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC]'
                }`}
              >
                <option value="전체">모집군: 전체</option>
                <option value="가">가군</option>
                <option value="나">나군</option>
                <option value="다">다군</option>
              </select>
            )}

            <button
              type="button"
              onClick={() => {
                setShowOtherRegions((v) => !v);
                resetPage();
              }}
              className={`rounded-xl px-2.5 py-1.5 text-[11px] font-bold ring-1 transition ${
                showOtherRegions
                  ? 'bg-[#FDF5E4] text-[#8F5B10] ring-[#F2D7A4]'
                  : 'bg-[#F3F2F7] text-[#5F5A70] ring-[#E4E2EC] hover:bg-[#EAE8F2]'
              }`}
            >
              {showOtherRegions
                ? `타권역 지역인재 포함 중`
                : `타권역 지역인재 제외(${excludedRegionalCount}건)`}
            </button>
          </div>

          <div className="flex items-center gap-1.5">
            <SlidersHorizontal className="h-3.5 w-3.5 text-[#938DA3]" />
            <select
              aria-label="정렬 기준"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
              className="rounded-xl bg-[#F3F2F7] px-2.5 py-1.5 text-xs font-bold text-[#494459] ring-1 ring-[#E4E2EC] focus:outline-none"
            >
              <option value="fit">{mode === 'hakjong' ? '70%컷 근접순' : '내 성적 적합순'}</option>
              <option value="cutHigh">입결 높은순</option>
              <option value="cutLow">입결 여유순</option>
              <option value="univ">대학 기본순</option>
            </select>
          </div>
        </div>
      </div>

      {/* Result Count Caption + Applied Criteria Pill */}
      <div className="flex flex-wrap items-center justify-between gap-1.5 px-1 text-xs text-[#5F5A70]">
        <span className="flex flex-wrap items-center gap-1.5">
          조회 결과 <strong className="text-[#1F1B2C] tabular-nums">{activeTotal.toLocaleString()}</strong>개 모집단위
          <span className="rounded-full bg-[#EAE8F2] px-2.5 py-0.5 text-[10.5px] font-bold text-[#1F1B2C] tabular-nums">
            {mode === 'jeongsi'
              ? `${studentRegion} · 모의 백분위 ${effectiveMock.toFixed(1)} (영${profile.engGrade ?? 2})`
              : `${studentRegion} · 교내 상위 ${effectivePct.toFixed(1)}% (${hsLabel.short})`}
          </span>
        </span>
        <span className="text-[11px] text-[#7A748A] font-semibold">
          카드를 누르면 상세 입결·체크리스트가 열려요
        </span>
      </div>

      {/* 4. Department Cards Grid */}
      {activeTotal === 0 ? (
        <div className="glass-card rounded-[24px] py-14 text-center ring-1 ring-[#E6E4EE]">
          <p className="text-sm font-bold text-[#1F1B2C]">조건에 맞는 모집단위가 없어요</p>
          <p className="mt-1 text-xs text-[#7A748A]">필터나 검색어를 초기화해 다시 찾아보세요.</p>
          <button
            type="button"
            onClick={() => {
              setUnivFilter('전체');
              setTrackFilter('전체');
              setGunFilter('전체');
              setJudgmentFilter('전체');
              setOnlyFavs(false);
              setQuery('');
            }}
            className="mt-4 rounded-xl bg-[#1F1B2C] px-4 py-2 text-xs font-bold text-white"
          >
            필터 전체 초기화
          </button>
        </div>
      ) : mode === 'gyogwa' || mode === 'hakjong' ? (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {activeSusiList.slice(0, visibleCount).map((r) => {
            const jSt = JUDGMENT_STYLES[r.judgment] ?? JUDGMENT_STYLES['참고(컷미공개)'];
            const isFav = favorites.has(r.favKey);
            const rangeInfo = formatSusiRangeLabel(r.diffPct);
            const genAdj =
              'appliedGenAdj' in r
                ? r.appliedGenAdj
                : (r.genAdjPct ?? (r.hsBias === 'high' ? 4.0 : 0));
            const showGeneralWarning =
              mode === 'hakjong' && hsType === 'general' && genAdj > 0;
            const isHighVariance = r.spread !== null && r.spread !== undefined && r.spread >= 0.5;
            const strategyBadge = evaluateHsStrategyBadge(
              r,
              hsType,
              mode === 'gyogwa' ? 'gyogwa' : 'hakjong',
              effectivePct
            );
            const uHsStat = hsStats?.byUniv[r.u];

            return (
              <div
                key={r.id}
                onClick={() =>
                  onSelectDetail({
                    mode: 'susi',
                    sim: r,
                    univ: r.u,
                    adm: r.adm,
                    stdDept: r.d,
                    typeLabel: r.t,
                    track: r.tr,
                    judgment: r.judgment,
                  })
                }
                className="glass-card group cursor-pointer rounded-[22px] p-4 ring-1 ring-[#E6E4EE] transition hover:ring-[#1F1B2C]/35 active:scale-[0.995]"
              >
                <div className="flex items-start gap-2.5">
                  <UnivLogo univ={r.u} size="md" className="mt-0.5" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[13px] font-extrabold leading-none tracking-tight text-[#1F1B2C]">
                          {r.u}
                        </span>
                        <span className="rounded-lg bg-[#F6F5FA] px-2 py-0.5 text-[11px] font-semibold leading-none text-[#5F5A70]">
                          {r.t} · {r.tr}
                        </span>
                        {isHighVariance && (
                          <span className="rounded-lg bg-[#FDF5E4] px-1.5 py-0.5 text-[10px] font-bold leading-none text-[#8F5B10] ring-1 ring-[#F2D7A4]">
                            변동성 주의
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-1 shrink-0">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-extrabold ring-1 ${jSt.bg} ${jSt.text} ${jSt.ring}`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${jSt.dot}`} />
                          {jSt.shortLabel}
                        </span>
                        <button
                          type="button"
                          aria-label="관심학과 토글"
                          onClick={(e) => {
                            e.stopPropagation();
                            onToggleFavorite(r.favKey);
                          }}
                          className="rounded-full p-0.5 text-[#C4C0D2] transition hover:text-[#D45D92]"
                        >
                          <Heart
                            className={`h-4 w-4 ${isFav ? 'fill-[#D45D92] text-[#D45D92]' : ''}`}
                          />
                        </button>
                      </div>
                    </div>

                    <div className="mt-0.5 flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="truncate text-[15.5px] font-extrabold leading-snug tracking-tight text-[#1F1B2C]">
                          {r.d}
                        </h3>
                        <p className="truncate text-xs leading-snug text-[#7A748A]">{r.adm}</p>
                      </div>
                      <ChevronRight className="h-4 w-4 shrink-0 text-[#C4C0D2] group-hover:text-[#1F1B2C]" />
                    </div>

                    {/* Admission Feature Tags + Eligibility + CSAT Check + Official HS Ratio */}
                    <div className="mt-1.5 flex flex-wrap items-center gap-1">
                      {r.elig.isRegionalMatch && (
                        <span className="rounded-md bg-[#E8F6F1] px-1.5 py-0.5 text-[10px] font-extrabold text-[#1D6E5C] ring-1 ring-[#BEE4D7]">
                          지역인재({studentRegion} 지원가능)
                        </span>
                      )}
                      {r.elig.isRegionalMismatch && (
                        <span className="rounded-md bg-[#FEE2E2] px-1.5 py-0.5 text-[10px] font-extrabold text-[#991B1B] ring-1 ring-[#FCA5A5]">
                          타권역 지역인재(지원불가)
                        </span>
                      )}
                      {r.elig.isMedicalRegional && (
                        <span className="rounded-md bg-[#FDF5E4] px-1.5 py-0.5 text-[10px] font-bold text-[#8F5B10] ring-1 ring-[#F2D7A4]">
                          비수도권 중학교 졸업요건 확인
                        </span>
                      )}
                      {r.specType === 'military_contract' && (
                        <span className="rounded-md bg-[#F4F3F8] px-1.5 py-0.5 text-[10px] font-bold text-[#4A3B82] ring-1 ring-[#D8CEEF]">
                          군 계약학과(체력·신검)
                        </span>
                      )}
                      {mode === 'gyogwa' && (
                        <span
                          className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                            (r.docRatio ?? 0) > 0
                              ? 'bg-[#EFEBFB] text-[#5A4896]'
                              : 'bg-[#F3F2F7] text-[#494459]'
                          }`}
                        >
                          {(r.docRatio ?? 0) > 0
                            ? `교과+서류${r.docRatio}%`
                            : '교과100(정량)'}
                        </span>
                      )}
                      {r.csatResult.status !== 'none' && (
                        <span
                          className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ring-1 ${
                            r.csatResult.status === 'fail_risk'
                              ? 'bg-[#FEE2E2] text-[#991B1B] ring-[#FCA5A5]'
                              : r.csatResult.status === 'pass_border'
                                ? 'bg-[#FDF5E4] text-[#8F5B10] ring-[#F2D7A4]'
                                : 'bg-[#E8F6F1] text-[#1D6E5C] ring-[#BEE4D7]'
                          }`}
                        >
                          {r.csatResult.label}
                        </span>
                      )}
                      {strategyBadge && (
                        <span
                          className={`rounded-md px-1.5 py-0.5 text-[10px] font-extrabold ring-1 ${
                            strategyBadge.tone === 'danger'
                              ? 'bg-[#FEE2E2] text-[#991B1B] ring-[#FCA5A5]'
                              : strategyBadge.tone === 'good'
                                ? 'bg-[#E8F6F1] text-[#1D6E5C] ring-[#BEE4D7]'
                                : strategyBadge.tone === 'info'
                                  ? 'bg-[#EFEBFB] text-[#4A3B82] ring-[#D4C8F2]'
                                  : 'bg-[#FDF5E4] text-[#8F5B10] ring-[#F2D7A4]'
                          }`}
                        >
                          {strategyBadge.label}
                        </span>
                      )}
                      {r.tags
                        ?.filter((tag) => tag !== '교과+서류' && tag !== '지역인재' && tag !== '수능최저')
                        .map((tag) => (
                          <span
                            key={tag}
                            className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                              tag === '특목·자사 강세'
                                ? 'bg-[#FCEEF4] text-[#A23567]'
                                : tag === '2028 일반고전용'
                                  ? 'bg-[#E8F6F1] text-[#1D6E5C]'
                                  : 'bg-[#F3F2F7] text-[#5F5A70]'
                            }`}
                          >
                            {tag}
                          </span>
                        ))}
                      {uHsStat && (
                        <span className="rounded-md bg-[#F6F5FA] px-1.5 py-0.5 text-[10px] font-semibold text-[#5D5670] ring-1 ring-[#E4E2EC] tabular-nums">
                          일반고 {uHsStat.generalPct.toFixed(0)}% · 자사/특목 {uHsStat.nonGenCorePct.toFixed(0)}%
                        </span>
                      )}
                      {r.cutGap !== null && r.cutGap !== undefined && (
                        <span className="rounded-md bg-[#F3F2F7] px-1.5 py-0.5 text-[10px] font-semibold text-[#5F5A70] tabular-nums">
                          50↔70폭 {r.cutGap.toFixed(2)}
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {/* General High School Empirical Bias Warning for Mixed Hakjong */}
                {showGeneralWarning && (
                  <div className="mt-2.5 flex items-start gap-1.5 rounded-xl bg-[#FDF5E4] px-2.5 py-1.5 text-[11px] font-semibold leading-snug text-[#84530C] ring-1 ring-[#F2D7A4]">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C9851C]" />
                    <span>
                      {uHsStat
                        ? `대학알리미 실측 자사·특목·영재 비율 ${uHsStat.nonGenCorePct.toFixed(1)}%${r.cutGap !== null && r.cutGap !== undefined ? ` · 50↔70폭 ${r.cutGap.toFixed(2)}등급` : ''}. `
                        : ''}
                      일반고 실제 합격선은 전체 70%컷보다 높게 형성되어{' '}
                      <strong>실증 보수 보정 -{genAdj.toFixed(1)}%p</strong>가 반영되었습니다.
                    </span>
                  </div>
                )}

                {/* Numeric Metric Grid */}
                <div className="mt-3 grid grid-cols-3 gap-2 rounded-2xl bg-[#F6F5FA] p-2.5 text-center tabular-nums">
                  <div>
                    <div className="text-[10px] font-semibold text-[#686378]">
                      {getYrLabel(r.yrCnt)}
                    </div>
                    <div className="mt-0.5 text-sm font-extrabold text-[#1F1B2C]">
                      {r.avg !== null ? `${r.avg.toFixed(2)}등급` : '-'}
                    </div>
                    <div className="text-[9.5px] font-medium text-[#938DA3]">
                      과거 9등급 · {r.yrCnt ?? 1}개년
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-semibold text-[#686378]">교내 환산 상위</div>
                    <div className="mt-0.5 text-sm font-extrabold text-[#6350A8]">
                      {r.reqPct !== null ? `상위 ${r.reqPct.toFixed(1)}%` : '-'}
                    </div>
                    <div className="text-[9.5px] font-bold text-[#5F5A70]">
                      {r.g5Label ? `현 5등급: ${r.g5Label.split(' ')[0]}` : '-'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-semibold text-[#686378]">
                      {mode === 'hakjong' ? '전체 컷 대비 위치' : '교내 상위% 비교'}
                    </div>
                    <div
                      className={`mt-0.5 text-xs font-extrabold ${
                        rangeInfo.tone === 'good'
                          ? 'text-[#1D6E5C]'
                          : rangeInfo.tone === 'mid'
                            ? 'text-[#2B5889]'
                            : rangeInfo.tone === 'warn'
                              ? 'text-[#B53F74]'
                              : 'text-[#7A748A]'
                      }`}
                    >
                      {rangeInfo.title}
                    </div>
                    <div className="text-[9.5px] font-medium text-[#938DA3]">{rangeInfo.sub}</div>
                  </div>
                </div>

                {/* Bottom 3-year mini timeline */}
                <div className="mt-2.5 flex items-center justify-between text-[11px] text-[#7A748A] tabular-nums px-0.5">
                  <span>
                    <span className="font-semibold text-[#5F5A70]">9등급 컷</span>{' '}
                    24년 <strong>{r.c24 !== null ? r.c24.toFixed(2) : '-'}</strong> → 25년{' '}
                    <strong>{r.c25 !== null ? r.c25.toFixed(2) : '-'}</strong> → 26년{' '}
                    <strong className="text-[#1F1B2C]">
                      {r.c26 !== null ? r.c26.toFixed(2) : '-'}
                    </strong>
                  </span>
                  <span className="font-semibold text-[#5F5A70]">{r.trend}</span>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {finalJeongsiList.slice(0, visibleCount).map((r) => {
            const jSt = JUDGMENT_STYLES[r.judgment] ?? JUDGMENT_STYLES['참고(미공개)'];
            const isFav = favorites.has(r.favKey);

            return (
              <div
                key={r.id}
                onClick={() =>
                  onSelectDetail({
                    mode: 'jeongsi',
                    sim: r,
                    univ: r.u,
                    gun: r.gun,
                    adm: r.adm,
                    stdDept: r.d,
                    track: r.tr,
                    judgment: r.judgment,
                  })
                }
                className="glass-card group cursor-pointer rounded-[22px] p-4 ring-1 ring-[#E6E4EE] transition hover:ring-[#1F1B2C]/35 active:scale-[0.995]"
              >
                <div className="flex items-start gap-2.5">
                  <UnivLogo univ={r.u} size="md" className="mt-0.5" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[13px] font-extrabold leading-none tracking-tight text-[#1F1B2C]">
                          {r.u}
                        </span>
                        <span className="rounded-lg bg-[#F6F5FA] px-2 py-0.5 text-[11px] font-semibold leading-none text-[#5F5A70]">
                          {r.gun}군 · {r.tr}
                        </span>
                        {r.basis && r.basis !== '70%컷' && (
                          <span
                            title="어디가 70%컷 미공개 연도를 입학처 공식 상위 80% 평균으로 보완했습니다"
                            className="rounded-lg bg-[#FDF5E4] px-2 py-0.5 text-[10.5px] font-bold leading-none text-[#8F5B10]"
                          >
                            {r.basis === '입학처80%평균' ? '입학처 80%평균' : '80%평균보완'}
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-1 shrink-0">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-extrabold ring-1 ${jSt.bg} ${jSt.text} ${jSt.ring}`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${jSt.dot}`} />
                          {jSt.shortLabel}
                        </span>
                        <button
                          type="button"
                          aria-label="관심학과 토글"
                          onClick={(e) => {
                            e.stopPropagation();
                            onToggleFavorite(r.favKey);
                          }}
                          className="rounded-full p-0.5 text-[#C4C0D2] transition hover:text-[#D45D92]"
                        >
                          <Heart
                            className={`h-4 w-4 ${isFav ? 'fill-[#D45D92] text-[#D45D92]' : ''}`}
                          />
                        </button>
                      </div>
                    </div>

                    <div className="mt-0.5 flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="truncate text-[15.5px] font-extrabold leading-snug tracking-tight text-[#1F1B2C]">
                          {r.d}
                        </h3>
                        <p className="truncate text-xs leading-snug text-[#7A748A]">{r.adm}</p>
                      </div>
                      <ChevronRight className="h-4 w-4 shrink-0 text-[#C4C0D2] group-hover:text-[#1F1B2C]" />
                    </div>

                    {/* Jeongsi Metric · Weights · 2028 Student Record · Regional Badges */}
                    <div className="mt-1.5 flex flex-wrap items-center gap-1">
                      {r.elig.isRegionalMatch && (
                        <span className="rounded-md bg-[#E8F6F1] px-1.5 py-0.5 text-[10px] font-extrabold text-[#1D6E5C] ring-1 ring-[#BEE4D7]">
                          지역인재({studentRegion} 지원가능)
                        </span>
                      )}
                      {r.elig.isRegionalMismatch && (
                        <span className="rounded-md bg-[#FEE2E2] px-1.5 py-0.5 text-[10px] font-extrabold text-[#991B1B] ring-1 ring-[#FCA5A5]">
                          타권역 지역인재(지원불가)
                        </span>
                      )}
                      <span
                        className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                          r.metric === '백분위'
                            ? 'bg-[#E3F5F3] text-[#0E7D70]'
                            : 'bg-[#EFEBFB] text-[#5A4896]'
                        }`}
                      >
                        {r.metric ?? '표준점수+변표'}
                      </span>
                      {r.weights && (
                        <span className="rounded-md bg-[#F3F2F7] px-1.5 py-0.5 text-[10px] font-semibold text-[#494459] tabular-nums">
                          {r.weights.label}
                        </span>
                      )}
                      {r.badges.map((b) => (
                        <span
                          key={b.label}
                          className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ring-1 ${
                            b.tone === 'good'
                              ? 'bg-[#E8F6F1] text-[#1D6E5C] ring-[#BEE4D7]'
                              : b.tone === 'warn'
                                ? 'bg-[#FDF5E4] text-[#8F5B10] ring-[#F2D7A4]'
                                : 'bg-[#F3F2F7] text-[#5F5A70] ring-[#E4E2EC]'
                          }`}
                        >
                          {b.label}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-3 gap-2 rounded-2xl bg-[#F6F5FA] p-2.5 text-center tabular-nums">
                  <div>
                    <div className="text-[10px] font-semibold text-[#686378]">
                      {r.rawCutPct !== null &&
                      r.effectiveCutPct !== null &&
                      Math.abs(r.effectiveCutPct - r.rawCutPct) >= 0.05
                        ? '실효 환산 70%컷'
                        : r.basis === '입학처80%평균'
                          ? '입학처 80%평균'
                          : r.basis === '70%컷+80%평균보완'
                            ? '70%컷(+80%보완)'
                            : '국수탐 백분위 70%컷'}
                    </div>
                    <div className="mt-0.5 text-sm font-extrabold text-[#1F1B2C]">
                      {r.effectiveCutPct !== null ? `${r.effectiveCutPct.toFixed(2)}` : '-'}
                    </div>
                    <div className="text-[9.5px] font-medium text-[#938DA3]">
                      {r.rawCutPct !== null &&
                      r.effectiveCutPct !== null &&
                      Math.abs(r.effectiveCutPct - r.rawCutPct) >= 0.05
                        ? `원수치 ${r.rawCutPct.toFixed(1)} · ${r.yrCnt ?? 1}개년`
                        : r.yrCnt
                          ? `${r.yrCnt}개년 · 높을수록 상위`
                          : '높을수록 상위'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-semibold text-[#686378]">이 대학 내 환산</div>
                    <div className="mt-0.5 text-sm font-extrabold text-[#22746A]">
                      {r.effectiveStudentPct.toFixed(1)}
                    </div>
                    <div className="text-[9.5px] font-medium text-[#938DA3]">
                      {Math.abs(r.subjectDelta) >= 0.2
                        ? `단순${r.baseStudentPct.toFixed(1)} (${r.subjectDelta >= 0 ? '+' : ''}${r.subjectDelta.toFixed(1)}p)`
                        : `단순 ${r.baseStudentPct.toFixed(1)} · 영${profile.engGrade ?? 2}`}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-semibold text-[#686378]">대학 환산 차이</div>
                    <div
                      className={`mt-0.5 text-xs font-extrabold ${
                        r.diffPct !== null && r.diffPct >= r.thresholds.fit
                          ? 'text-[#1D6E5C]'
                          : 'text-[#B53F74]'
                      }`}
                    >
                      {r.diffPct === null
                        ? '-'
                        : r.diffPct >= 0
                          ? `+${r.diffPct.toFixed(1)}p`
                          : `${r.diffPct.toFixed(1)}p 부족`}
                    </div>
                    <div className="text-[9.5px] font-medium text-[#938DA3]">
                      적정 {r.thresholds.fit >= 0 ? '+' : ''}
                      {r.thresholds.fit.toFixed(1)}~+{r.thresholds.stable.toFixed(1)}p
                    </div>
                  </div>
                </div>

                {r.skewFlag && r.skewNote && (
                  <div className="mt-2 rounded-xl bg-[#FDF5E4]/70 px-2.5 py-1 text-[10.5px] font-semibold text-[#8F5B10] ring-1 ring-[#F2D7A4]/70">
                    표본·표점 보정: {r.skewNote}
                    {r.singleYrMargin > 0 ? ` · 단일연도 +${r.singleYrMargin.toFixed(1)}p` : ''}
                  </div>
                )}

                <div className="mt-2.5 flex items-center justify-between text-[11px] text-[#7A748A] tabular-nums px-0.5">
                  <span>
                    <span className="font-semibold text-[#5F5A70]">백분위</span>{' '}
                    24년{' '}
                    <strong title={r.s24 === 'off80' ? '입학처 상위 80% 평균 보완' : undefined}>
                      {r.p24 !== null ? `${r.p24.toFixed(1)}${r.s24 === 'off80' ? '*' : ''}` : '-'}
                    </strong>{' '}
                    → 25년{' '}
                    <strong title={r.s25 === 'off80' ? '입학처 상위 80% 평균 보완' : undefined}>
                      {r.p25 !== null ? `${r.p25.toFixed(1)}${r.s25 === 'off80' ? '*' : ''}` : '-'}
                    </strong>{' '}
                    → 26년{' '}
                    <strong
                      title={r.s26 === 'off80' ? '입학처 상위 80% 평균 보완' : undefined}
                      className="text-[#1F1B2C]"
                    >
                      {r.p26 !== null ? `${r.p26.toFixed(1)}${r.s26 === 'off80' ? '*' : ''}` : '-'}
                    </strong>
                    {(r.s24 === 'off80' || r.s25 === 'off80' || r.s26 === 'off80') && (
                      <span className="ml-1 text-[10px] font-bold text-[#8F5B10]">(*80%평균)</span>
                    )}
                  </span>
                  <span className="font-semibold text-[#5F5A70]">{r.trend}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Load More Pagination */}
      {activeTotal > visibleCount && (
        <button
          type="button"
          onClick={() => setVisibleCount((c) => c + 48)}
          className="glass-card w-full rounded-2xl py-3.5 text-xs font-extrabold text-[#1F1B2C] ring-1 ring-[#E6E4EE] transition hover:bg-[#F3F2F7]"
        >
          더 보기 ({visibleCount.toLocaleString()} / {activeTotal.toLocaleString()})
        </button>
      )}
    </div>
  );
};
