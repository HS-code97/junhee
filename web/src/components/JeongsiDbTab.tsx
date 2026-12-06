import React, { useMemo, useState } from 'react';
import { Search, LayoutGrid, Table, X, Sparkles } from 'lucide-react';
import type { JeongsiRawRow } from '../types';
import type { SelectedDetailTarget } from './DeptDetailSheet';
import { UnivDropdown } from './UnivDropdown';
import { UnivLogo } from './UnivLogo';
import { matchesUnivSelection } from '../lib/simulatorEngine';

interface JeongsiDbTabProps {
  universities: string[];
  rows: JeongsiRawRow[] | null;
  loading: boolean;
  onSelectDetail: (target: SelectedDetailTarget) => void;
}

export const JeongsiDbTab: React.FC<JeongsiDbTabProps> = ({
  universities,
  rows,
  loading,
  onSelectDetail,
}) => {
  const [yearFilter, setYearFilter] = useState<string>('전체');
  const [univFilter, setUnivFilter] = useState<string>('전체');
  const [gunFilter, setGunFilter] = useState<string>('전체');
  const [trackFilter, setTrackFilter] = useState<string>('전체');
  const [sourceFilter, setSourceFilter] = useState<'전체' | '입학처' | '어디가'>('전체');
  const [query, setQuery] = useState<string>('');
  const [sortBy, setSortBy] = useState<'default' | 'p70Desc' | 'rateDesc' | 'waitDesc'>('default');
  const [viewMode, setViewMode] = useState<'card' | 'table'>('card');
  const [visibleCount, setVisibleCount] = useState<number>(40);

  const qNorm = query.trim().toLowerCase();

  const matchesSource = (src: string) => {
    if (sourceFilter === '전체') return true;
    if (sourceFilter === '입학처') return src.includes('입학처');
    return src === '어디가';
  };

  const univCounts = useMemo(() => {
    const map: Record<string, number> = {};
    if (!rows) return map;
    for (const r of rows) {
      if (yearFilter !== '전체' && String(r.yr) !== yearFilter) continue;
      if (gunFilter !== '전체' && r.gun !== gunFilter) continue;
      if (trackFilter !== '전체' && r.tr !== trackFilter) continue;
      if (!matchesSource(r.src)) continue;
      if (
        qNorm &&
        !r.dept.toLowerCase().includes(qNorm) &&
        !r.stdDept.toLowerCase().includes(qNorm) &&
        !r.u.toLowerCase().includes(qNorm) &&
        !r.adm.toLowerCase().includes(qNorm)
      ) {
        continue;
      }
      map[r.u] = (map[r.u] || 0) + 1;
    }
    return map;
  }, [rows, yearFilter, gunFilter, trackFilter, sourceFilter, qNorm]);

  const totalBeforeUniv = useMemo(
    () => Object.values(univCounts).reduce((acc, v) => acc + v, 0),
    [univCounts]
  );

  const filtered = useMemo(() => {
    if (!rows) return [];
    const list = rows.filter((r) => {
      if (yearFilter !== '전체' && String(r.yr) !== yearFilter) return false;
      if (!matchesUnivSelection(r.u, univFilter)) return false;
      if (gunFilter !== '전체' && r.gun !== gunFilter) return false;
      if (trackFilter !== '전체' && r.tr !== trackFilter) return false;
      if (!matchesSource(r.src)) return false;
      if (
        qNorm &&
        !r.dept.toLowerCase().includes(qNorm) &&
        !r.stdDept.toLowerCase().includes(qNorm) &&
        !r.u.toLowerCase().includes(qNorm) &&
        !r.adm.toLowerCase().includes(qNorm)
      ) {
        return false;
      }
      return true;
    });

    if (sortBy === 'p70Desc') {
      list.sort((a, b) => (b.p70 ?? b.offAvg ?? -1) - (a.p70 ?? a.offAvg ?? -1));
    } else if (sortBy === 'rateDesc') {
      list.sort((a, b) => (b.rate ?? -1) - (a.rate ?? -1));
    } else if (sortBy === 'waitDesc') {
      list.sort((a, b) => (b.wait ?? -1) - (a.wait ?? -1));
    }
    return list;
  }, [rows, yearFilter, univFilter, gunFilter, trackFilter, sourceFilter, qNorm, sortBy]);

  if (loading || !rows) {
    return (
      <div className="glass-card rounded-[24px] py-16 text-center ring-1 ring-[#E6E4EE]">
        <div className="mx-auto h-7 w-7 animate-spin rounded-full border-3 border-[#E4E2EC] border-t-[#1F1B2C]" />
        <p className="mt-3 text-xs font-bold text-[#5F5A70]">
          정시 3개년 원천 데이터베이스(2,282건)를 불러오는 중...
        </p>
      </div>
    );
  }

  const fmt = (v: number | null, d = 2) => (v === null ? '-' : v.toFixed(d));
  const fmtInt = (v: number | null) => (v === null ? '-' : v.toLocaleString());

  return (
    <div className="space-y-4">
      {/* Header Banner — Flat Solid Soft Mint */}
      <div className="rounded-[24px] bg-[#DFF2EE] p-4 text-[#1B2B29]">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-2.5 py-0.5 text-[10.5px] font-bold text-[#22746A]">
            <Sparkles className="h-3 w-3 text-[#22746A]" />
            엑셀 3번 시트 · 환산점수 / 국수탐 백분위 분리
          </span>
          <span className="shrink-0 whitespace-nowrap rounded-2xl bg-white/80 px-3 py-1 text-xs font-extrabold text-[#1E6F64] tabular-nums">
            총 {rows.length.toLocaleString()}건
          </span>
        </div>
        <h2 className="mt-2 text-base sm:text-lg font-extrabold tracking-tight text-[#1B2B29]">
          정시 3개년(2024~2026) 입결 DB 조회
        </h2>
        <p className="mt-1 text-xs font-medium text-[#3C5C57]">
          가·나·다군 대학별 환산점수(50%·70%컷) 및 수능 국수탐 백분위(높을수록 상위 · 만점 100) 원천 데이터
        </p>
      </div>

      {/* Filters */}
      <div className="glass-card relative z-20 space-y-3 rounded-[24px] p-3.5 ring-1 ring-[#E6E4EE]">
        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#938DA3]" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setVisibleCount(40);
              }}
              placeholder="정시 학과명 · 대학명 · 전형명 검색"
              className="h-10 w-full rounded-xl bg-[#F6F5FA] pr-8 pl-9 text-xs font-semibold text-[#1F1B2C] placeholder:font-normal placeholder:text-[#938DA3] ring-1 ring-[#E6E4EE] focus:bg-white focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
            />
            {query && (
              <button
                type="button"
                aria-label="검색어 지우기"
                onClick={() => setQuery('')}
                className="absolute top-1/2 right-2.5 -translate-y-1/2 text-[#938DA3] hover:text-[#1F1B2C]"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          <div className="flex rounded-xl bg-[#EFEFF4] p-1">
            <button
              type="button"
              onClick={() => setViewMode('card')}
              title="모바일 카드 보기"
              className={`rounded-lg p-1.5 transition ${
                viewMode === 'card' ? 'bg-[#1F1B2C] text-white' : 'text-[#7A748A] hover:text-[#1F1B2C]'
              }`}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => setViewMode('table')}
              title="표 보기"
              className={`rounded-lg p-1.5 transition ${
                viewMode === 'table' ? 'bg-[#1F1B2C] text-white' : 'text-[#7A748A] hover:text-[#1F1B2C]'
              }`}
            >
              <Table className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Year Filter Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-0.5">
          {['전체', '2026', '2025', '2024'].map((yr) => (
            <button
              key={yr}
              type="button"
              onClick={() => {
                setYearFilter(yr);
                setVisibleCount(40);
              }}
              className={`shrink-0 rounded-xl px-3 py-1.5 text-xs font-extrabold transition ${
                yearFilter === yr
                  ? 'bg-[#1F1B2C] text-white'
                  : 'bg-[#F3F2F7] text-[#5F5A70] hover:bg-[#EAE8F2]'
              }`}
            >
              {yr === '전체' ? '연도 전체' : `${yr}학년도`}
            </button>
          ))}
        </div>

        {/* Dropdown Filter Row */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#EFEFF4]">
          <div className="flex flex-wrap items-center gap-1.5">
            <UnivDropdown
              universities={universities}
              value={univFilter}
              onChange={(u) => {
                setUnivFilter(u);
                setVisibleCount(40);
              }}
              counts={univCounts}
              totalCount={totalBeforeUniv}
            />

            <select
              aria-label="모집군 선택"
              value={gunFilter}
              onChange={(e) => {
                setGunFilter(e.target.value);
                setVisibleCount(40);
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

            <select
              aria-label="계열 선택"
              value={trackFilter}
              onChange={(e) => {
                setTrackFilter(e.target.value);
                setVisibleCount(40);
              }}
              className={`rounded-xl px-2.5 py-1.5 text-xs font-bold ring-1 focus:outline-none transition ${
                trackFilter !== '전체'
                  ? 'bg-[#1F1B2C] text-white ring-[#1F1B2C]'
                  : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC]'
              }`}
            >
              <option value="전체">계열: 전체</option>
              <option value="인문">인문</option>
              <option value="자연">자연</option>
              <option value="자유전공">자유전공</option>
              <option value="예체능">예체능</option>
            </select>

            <select
              aria-label="출처 선택"
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value as '전체' | '입학처' | '어디가');
                setVisibleCount(40);
              }}
              className={`rounded-xl px-2.5 py-1.5 text-xs font-bold ring-1 focus:outline-none transition ${
                sourceFilter !== '전체'
                  ? 'bg-[#1E6F64] text-white ring-[#1E6F64]'
                  : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC]'
              }`}
            >
              <option value="전체">출처: 전체</option>
              <option value="입학처">입학처 공식 포함</option>
              <option value="어디가">어디가(adiga)</option>
            </select>
          </div>

          <select
            aria-label="정렬 기준"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
            className="rounded-xl bg-[#F3F2F7] px-2.5 py-1.5 text-xs font-bold text-[#494459] ring-1 ring-[#E4E2EC] focus:outline-none"
          >
            <option value="default">대학·연도 기본순</option>
            <option value="p70Desc">백분위(70%·80%평균) 높은순</option>
            <option value="rateDesc">경쟁률 높은순</option>
            <option value="waitDesc">충원합격 많은순</option>
          </select>
        </div>
      </div>

      <div className="flex items-center justify-between px-1 text-xs text-[#5F5A70]">
        <span>
          검색 결과 <strong className="text-[#1F1B2C] tabular-nums">{filtered.length.toLocaleString()}</strong>건
          {univFilter !== '전체' && (
            <span className="ml-1.5 rounded-full bg-[#1F1B2C] px-2 py-0.5 text-[10.5px] font-bold text-white">
              {univFilter}
            </span>
          )}
        </span>
        {(univFilter !== '전체' || yearFilter !== '전체' || gunFilter !== '전체' || trackFilter !== '전체' || sourceFilter !== '전체' || query) && (
          <button
            type="button"
            onClick={() => {
              setYearFilter('전체');
              setUnivFilter('전체');
              setGunFilter('전체');
              setTrackFilter('전체');
              setSourceFilter('전체');
              setQuery('');
              setVisibleCount(40);
            }}
            className="text-[11px] font-bold text-[#D45D92] hover:underline"
          >
            필터 초기화
          </button>
        )}
      </div>

      {viewMode === 'card' ? (
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
          {filtered.slice(0, visibleCount).map((r) => {
            const isOfficial = r.src.includes('입학처');
            const hasOffSub = r.offK !== null || r.offM !== null || r.offT !== null;
            const has70Sub = r.k70 !== null || r.m70 !== null || r.t70 !== null;
            const subK = hasOffSub ? r.offK : r.k70;
            const subM = hasOffSub ? r.offM : r.m70;
            const subT = hasOffSub ? r.offT : r.t70;
            const subEng = r.offEng ?? r.eng;

            return (
              <div
                key={r.id}
                onClick={() =>
                  onSelectDetail({
                    mode: 'jeongsi',
                    univ: r.u,
                    gun: r.gun,
                    adm: r.adm,
                    stdDept: r.stdDept,
                    track: r.tr,
                  })
                }
                className="glass-card cursor-pointer rounded-[22px] p-4 ring-1 ring-[#E6E4EE] transition hover:ring-[#1F1B2C]/35 active:scale-[0.995]"
              >
                <div className="flex items-start gap-2.5">
                  <UnivLogo univ={r.u} size="md" className="mt-0.5" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded-lg bg-[#1F1B2C] px-2 py-0.5 text-[11px] font-extrabold text-white tabular-nums">
                          {r.yr}
                        </span>
                        <span className="text-[13px] font-extrabold tracking-tight text-[#1F1B2C]">
                          {r.u}
                        </span>
                        <span className="rounded-lg bg-[#F6F5FA] px-2 py-0.5 text-[11px] font-semibold text-[#5F5A70]">
                          {r.gun}군 · {r.tr}
                        </span>
                        <span
                          className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                            isOfficial
                              ? 'bg-[#E6F5F2] text-[#1E6F64]'
                              : 'bg-[#F3F2F7] text-[#7A748A]'
                          }`}
                        >
                          {r.src}
                        </span>
                      </div>
                      <span className="text-[11px] text-[#7A748A] tabular-nums shrink-0">
                        모집 {fmtInt(r.quota)} · 경쟁 {r.rate !== null ? `${r.rate.toFixed(1)}:1` : '-'} · 충원{' '}
                        {fmtInt(r.wait)}
                      </span>
                    </div>

                    <h3 className="mt-0.5 truncate text-[15px] font-extrabold leading-snug text-[#1F1B2C]">
                      {r.dept}
                    </h3>
                    <p className="truncate text-xs leading-snug text-[#7A748A]">{r.adm}</p>
                  </div>
                </div>

                {/* Strictly Separated 2 Neutral Blocks */}
                <div className="mt-3 grid grid-cols-2 gap-2 tabular-nums">
                  <div className="rounded-2xl bg-[#F6F5FA] p-2.5 ring-1 ring-[#EAE8F2]">
                    <div className="text-[10px] font-bold text-[#5F5A70]">
                      대학환산점수 {r.sMax ? `(만점 ${r.sMax})` : ''}
                    </div>
                    <div className="mt-1 flex items-baseline justify-between text-xs">
                      <span className="text-[#7A748A]">50%컷</span>
                      <span className="font-bold text-[#494459]">{fmt(r.s50)}</span>
                    </div>
                    <div className="flex items-baseline justify-between text-xs">
                      <span className="text-[#5F5A70]">70%컷</span>
                      <span className="font-extrabold text-[#1F1B2C]">{fmt(r.s70)}</span>
                    </div>
                  </div>

                  <div className="rounded-2xl bg-[#F6F5FA] p-2.5 ring-1 ring-[#EAE8F2]">
                    <div className="flex items-center justify-between text-[10px] font-bold text-[#5F5A70]">
                      <span>국수탐 백분위</span>
                      <span>영어(9등급) {fmt(subEng, 1)}</span>
                    </div>
                    <div className="mt-1 flex items-baseline justify-between text-xs">
                      <span className="text-[#7A748A]">
                        {r.p50 === null && r.offAvg !== null && r.p70 !== null ? '입학처 80%평균' : '50%컷'}
                      </span>
                      <span className="font-bold text-[#22746A]">
                        {r.p50 !== null
                          ? fmt(r.p50)
                          : r.offAvg !== null && r.p70 !== null
                            ? fmt(r.offAvg)
                            : '-'}
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between text-xs">
                      {r.p70 !== null ? (
                        <>
                          <span className="text-[#5F5A70]">70%컷</span>
                          <span className="font-extrabold text-[#D45D92]">{fmt(r.p70)}</span>
                        </>
                      ) : r.offAvg !== null ? (
                        <>
                          <span className="rounded bg-[#E6F5F2] px-1 py-0.5 text-[10px] font-bold text-[#1E6F64]">
                            입학처 80%평균
                          </span>
                          <span className="font-extrabold text-[#1E6F64]">{fmt(r.offAvg)}</span>
                        </>
                      ) : (
                        <>
                          <span className="text-[#5F5A70]">70%컷</span>
                          <span className="font-extrabold text-[#D45D92]">-</span>
                        </>
                      )}
                    </div>
                    {r.p70 !== null && r.p50 !== null && r.offAvg !== null && (
                      <div className="mt-0.5 flex items-baseline justify-between text-[10.5px] text-[#1E6F64]">
                        <span>입학처 80%평균</span>
                        <span className="font-bold">{fmt(r.offAvg)}</span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Subject-level Percentile Mini Strip */}
                {(hasOffSub || has70Sub || r.offStd !== null) && (
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-1 rounded-xl bg-[#FAF9FC] px-2.5 py-1.5 text-[11px] ring-1 ring-[#EAE8F2] tabular-nums">
                    <div className="flex flex-wrap items-center gap-1.5 text-[#494459]">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                          hasOffSub
                            ? 'bg-[#E6F5F2] text-[#1E6F64]'
                            : 'bg-[#EFEFF4] text-[#5F5A70]'
                        }`}
                      >
                        {hasOffSub ? '입학처 80%평균' : '어디가 70%컷'}
                      </span>
                      <span>
                        국 <strong className="text-[#1F1B2C]">{fmt(subK, 1)}</strong> · 수{' '}
                        <strong className="text-[#1F1B2C]">{fmt(subM, 1)}</strong> · 탐{' '}
                        <strong className="text-[#1F1B2C]">{fmt(subT, 1)}</strong>
                      </span>
                    </div>
                    {r.offStd !== null && (
                      <span className="rounded bg-[#F3F2F7] px-1.5 py-0.5 text-[10px] font-bold text-[#494459]">
                        표준편차 ±{r.offStd.toFixed(2)}
                      </span>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="glass-card overflow-x-auto rounded-[22px] ring-1 ring-[#E6E4EE]">
          <table className="w-full min-w-[980px] text-xs tabular-nums border-collapse">
            <thead>
              <tr className="bg-[#F3F2F7] text-[#494459] border-b border-[#E6E4EE]">
                <th className="py-2.5 px-2 text-center font-extrabold">연도</th>
                <th className="py-2.5 px-2 text-center font-extrabold">대학</th>
                <th className="py-2.5 px-1.5 text-center font-extrabold">군</th>
                <th className="py-2.5 px-2.5 text-left font-extrabold">모집단위</th>
                <th className="py-2.5 px-2 text-right font-extrabold">모집</th>
                <th className="py-2.5 px-2 text-right font-extrabold">경쟁률</th>
                <th className="py-2.5 px-2 text-right font-extrabold">환산70%</th>
                <th className="py-2.5 px-2 text-right font-extrabold text-[#22746A]">백분위50%</th>
                <th className="py-2.5 px-2 text-right font-extrabold text-[#D45D92]">백분위70%</th>
                <th className="py-2.5 px-2 text-right font-extrabold text-[#1E6F64]">80%평균(표편)</th>
                <th className="py-2.5 px-2 text-center font-extrabold">국·수·탐</th>
                <th className="py-2.5 px-2 text-right font-extrabold">영어</th>
                <th className="py-2.5 px-2 text-center font-extrabold">출처</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFEFF4]">
              {filtered.slice(0, visibleCount).map((r) => {
                const hasOffSub = r.offK !== null || r.offM !== null || r.offT !== null;
                const sk = hasOffSub ? r.offK : r.k70;
                const sm = hasOffSub ? r.offM : r.m70;
                const st = hasOffSub ? r.offT : r.t70;
                return (
                  <tr
                    key={r.id}
                    onClick={() =>
                      onSelectDetail({
                        mode: 'jeongsi',
                        univ: r.u,
                        gun: r.gun,
                        adm: r.adm,
                        stdDept: r.stdDept,
                        track: r.tr,
                      })
                    }
                    className="cursor-pointer hover:bg-[#F6F5FA]"
                  >
                    <td className="py-2 px-2 text-center font-bold text-[#494459]">{r.yr}</td>
                    <td className="py-2 px-2 text-center font-bold text-[#1F1B2C]">{r.u}</td>
                    <td className="py-2 px-1.5 text-center font-semibold text-[#5F5A70]">{r.gun}</td>
                    <td className="py-2 px-2.5 font-bold text-[#1F1B2C]">{r.dept}</td>
                    <td className="py-2 px-2 text-right text-[#494459]">{fmtInt(r.quota)}</td>
                    <td className="py-2 px-2 text-right text-[#494459]">{fmt(r.rate)}</td>
                    <td className="py-2 px-2 text-right font-bold text-[#1F1B2C]">{fmt(r.s70)}</td>
                    <td className="py-2 px-2 text-right font-semibold text-[#22746A]">{fmt(r.p50)}</td>
                    <td className="py-2 px-2 text-right font-extrabold text-[#D45D92]">
                      {r.p70 !== null ? fmt(r.p70) : '-'}
                    </td>
                    <td className="py-2 px-2 text-right font-bold text-[#1E6F64]">
                      {r.offAvg !== null ? fmt(r.offAvg) : '-'}
                      {r.offStd !== null ? ` (±${r.offStd.toFixed(2)})` : ''}
                    </td>
                    <td className="py-2 px-2 text-center text-[11px] text-[#494459]">
                      {sk !== null || sm !== null || st !== null
                        ? `${fmt(sk, 0)} / ${fmt(sm, 0)} / ${fmt(st, 0)}`
                        : '-'}
                    </td>
                    <td className="py-2 px-2 text-right text-[#494459]">{fmt(r.offEng ?? r.eng, 1)}</td>
                    <td className="py-2 px-2 text-center">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                          r.src.includes('입학처')
                            ? 'bg-[#E6F5F2] text-[#1E6F64]'
                            : 'bg-[#F3F2F7] text-[#7A748A]'
                        }`}
                      >
                        {r.src}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {filtered.length > visibleCount && (
        <button
          type="button"
          onClick={() => setVisibleCount((c) => c + 60)}
          className="glass-card w-full rounded-2xl py-3.5 text-xs font-extrabold text-[#1F1B2C] ring-1 ring-[#E6E4EE] transition hover:bg-[#F3F2F7]"
        >
          더 보기 ({visibleCount.toLocaleString()} / {filtered.length.toLocaleString()})
        </button>
      )}
    </div>
  );
};
