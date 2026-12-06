import React, { useState } from 'react';
import {
  Landmark,
  CheckCircle2,
  ExternalLink,
  Sparkles,
  Database,
  Download,
  BarChart2,
  FileText,
  School,
} from 'lucide-react';
import type {
  CollectionLogPayload,
  DashboardUnivRow,
  HsTypeSummaryPayload,
  Reform2028Item,
  UnivExtraPayload,
} from '../types';
import {
  EXCEL_DOWNLOAD_FILENAME,
  EXCEL_DOWNLOAD_URL,
  matchesUnivSelection,
} from '../lib/simulatorEngine';
import { UnivLogo } from './UnivLogo';

interface Reform2028TabProps {
  universities: string[];
  reform2028: Reform2028Item[];
  dashboard: DashboardUnivRow[];
  collectionLog: CollectionLogPayload | null;
  univExtra: UnivExtraPayload | null;
  hsStats?: HsTypeSummaryPayload;
  totalSusi?: number;
  totalJeongsi?: number;
  totalExtra?: number;
}

export const Reform2028Tab: React.FC<Reform2028TabProps> = ({
  universities,
  reform2028,
  dashboard,
  collectionLog,
  univExtra,
  hsStats,
  totalSusi = 4894,
  totalJeongsi = 2282,
  totalExtra = 1953,
}) => {
  const [subTab, setSubTab] = useState<'reform' | 'extra' | 'hs' | 'coverage'>('reform');
  const [univFilter, setUnivFilter] = useState<string>('전체');
  const [extraSearch, setExtraSearch] = useState<string>('');
  const [hsSortBy, setHsSortBy] = useState<'nonGen' | 'general' | 'jasago' | 'special'>('nonGen');

  const filteredReform =
    univFilter === '전체'
      ? reform2028
      : reform2028.filter((item) => matchesUnivSelection(item.대학명, univFilter));

  const extraUnivList =
    univFilter === '전체'
      ? universities
      : universities.filter((u) => matchesUnivSelection(u, univFilter));

  const hsSortedRows = extraUnivList
    .map((u) => ({ univ: u, stat: hsStats?.byUniv[u] }))
    .filter((x): x is { univ: string; stat: NonNullable<typeof x.stat> } => Boolean(x.stat))
    .sort((a, b) => {
      if (hsSortBy === 'general') return b.stat.generalPct - a.stat.generalPct;
      if (hsSortBy === 'jasago') return b.stat.jasagoPct - a.stat.jasagoPct;
      if (hsSortBy === 'special') {
        return (
          b.stat.sciencePct +
          b.stat.foreignPct +
          b.stat.giftedPct -
          (a.stat.sciencePct + a.stat.foreignPct + a.stat.giftedPct)
        );
      }
      return b.stat.nonGenCorePct - a.stat.nonGenCorePct;
    });

  return (
    <div className="space-y-4">
      {/* Sub-mode Toggle — 4 Clean Tabs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-1 rounded-2xl bg-[#EAE8F2] p-1.5">
        <button
          type="button"
          onClick={() => setSubTab('reform')}
          className={`flex items-center justify-center gap-1 rounded-xl py-2.5 px-1.5 text-[11.5px] sm:text-xs font-extrabold transition ${
            subTab === 'reform'
              ? 'bg-[#1F1B2C] text-white shadow-xs'
              : 'text-[#5F5A70] hover:text-[#1F1B2C]'
          }`}
        >
          <Landmark className="h-3.5 w-3.5 shrink-0" />
          <span className="truncate">2028 개편(시트5)</span>
        </button>
        <button
          type="button"
          onClick={() => setSubTab('extra')}
          className={`flex items-center justify-center gap-1 rounded-xl py-2.5 px-1.5 text-[11.5px] sm:text-xs font-extrabold transition ${
            subTab === 'extra'
              ? 'bg-[#1F1B2C] text-white shadow-xs'
              : 'text-[#5F5A70] hover:text-[#1F1B2C]'
          }`}
        >
          <BarChart2 className="h-3.5 w-3.5 shrink-0" />
          <span className="truncate">고유 심화(시트7)</span>
        </button>
        <button
          type="button"
          onClick={() => setSubTab('hs')}
          className={`flex items-center justify-center gap-1 rounded-xl py-2.5 px-1.5 text-[11.5px] sm:text-xs font-extrabold transition ${
            subTab === 'hs'
              ? 'bg-[#1F1B2C] text-white shadow-xs'
              : 'text-[#5F5A70] hover:text-[#1F1B2C]'
          }`}
        >
          <School className="h-3.5 w-3.5 shrink-0" />
          <span className="truncate">출신고교 비율(시트8)</span>
        </button>
        <button
          type="button"
          onClick={() => setSubTab('coverage')}
          className={`flex items-center justify-center gap-1 rounded-xl py-2.5 px-1.5 text-[11.5px] sm:text-xs font-extrabold transition ${
            subTab === 'coverage'
              ? 'bg-[#1F1B2C] text-white shadow-xs'
              : 'text-[#5F5A70] hover:text-[#1F1B2C]'
          }`}
        >
          <Database className="h-3.5 w-3.5 shrink-0" />
          <span className="truncate">출처 검증(시트1·6)</span>
        </button>
      </div>

      {subTab === 'reform' ? (
        <>
          {/* Flat Solid Pastel Lavender Header Banner */}
          <div className="rounded-[24px] bg-[#E4DBFA] p-4.5 text-[#1F1B2C]">
            <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-2.5 py-0.5 text-[10.5px] font-bold text-[#494459]">
              <Sparkles className="h-3 w-3 text-[#D45D92]" />
              현 고1(2029학년도 대학 입학 예정) 직접 적용 구조
            </span>
            <h2 className="mt-1.5 text-lg font-extrabold tracking-tight text-[#1F1B2C]">
              전국 주요 41개 대학 2028학년도 전형 시행계획 핵심 변화
            </h2>
            <p className="mt-1 text-xs font-medium text-[#4E4766] leading-relaxed">
              내신 5등급제 전환에 따른 교과 서류평가 확대, 정시 학생부 반영 신설, 통합수능 반영 변화와 현 고1 학생을 위한 대학별 준비 포인트를 정리했어요.
            </p>
          </div>

          {/* Univ Group + Filter Chips — Solid dark active pill */}
          <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-1">
            {[
              { key: '전체', label: '전체 41' },
              { key: 'GROUP:수도권', label: '수도권 22' },
              { key: 'GROUP:거점국립', label: '거점국립 9' },
              { key: 'GROUP:교대·교원', label: '교대·교원 11' },
            ].map((g) => (
              <button
                key={g.key}
                type="button"
                onClick={() => setUnivFilter(g.key)}
                className={`shrink-0 rounded-xl px-3 py-1.5 text-xs font-extrabold transition ${
                  univFilter === g.key
                    ? 'bg-[#4C3F91] text-white'
                    : 'bg-[#EFEBFB] text-[#4C3F91] ring-1 ring-[#DDD6F3] hover:bg-[#E4DBFA]'
                }`}
              >
                {g.label}
              </button>
            ))}
            <span className="mx-0.5 h-4 w-px shrink-0 bg-[#E4E2EC]" />
            {universities.map((u) => (
              <button
                key={u}
                type="button"
                onClick={() => setUnivFilter(u)}
                className={`shrink-0 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                  univFilter === u
                    ? 'bg-[#1F1B2C] text-white'
                    : 'bg-white text-[#5F5A70] ring-1 ring-[#E6E4EE] hover:bg-[#F3F2F7]'
                }`}
              >
                {u}
              </button>
            ))}
          </div>

          {/* 13 Univ Reform Cards */}
          <div className="space-y-3.5">
            {filteredReform.map((item) => {
              const urlMatch = item.출처URL_및_발표시점
                .split('|')
                .map((s) => s.trim())
                .find((s) => s.startsWith('http'));

              return (
                <article
                  key={item.대학명}
                  className="glass-card rounded-[24px] p-5 ring-1 ring-[#E6E4EE] space-y-3.5"
                >
                  <div className="flex items-center justify-between border-b border-[#EFEFF4] pb-3">
                    <div className="flex items-center gap-2.5">
                      <UnivLogo univ={item.대학명} size="md" />
                      <div>
                        <div className="text-sm font-extrabold tracking-tight text-[#1F1B2C]">
                          {item.대학명}
                        </div>
                        <div className="text-[11px] font-semibold text-[#8C879C]">
                          2028 시행계획 공식 발표 기준
                        </div>
                      </div>
                    </div>
                    {urlMatch && (
                      <a
                        href={urlMatch}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-xl bg-[#F3F2F7] px-2.5 py-1 text-[11px] font-bold text-[#494459] ring-1 ring-[#E4E2EC] hover:bg-[#EAE8F2]"
                      >
                        입학처 원문
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>

                  <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 text-xs leading-relaxed">
                    <div className="rounded-2xl bg-[#F6F5FA] p-3">
                      <div className="font-extrabold text-[#1F1B2C]">
                        ① 수시 학생부교과 (5등급제·서류반영)
                      </div>
                      <p className="mt-1 text-[#494459]">
                        {item.수시_교과전형_5등급제반영및정성평가여부}
                      </p>
                    </div>

                    <div className="rounded-2xl bg-[#F6F5FA] p-3">
                      <div className="font-extrabold text-[#1F1B2C]">
                        ② 수시 학종 · 논술 주요 변화
                      </div>
                      <p className="mt-1 text-[#494459]">
                        {item['수시_학종_주요변화(면접/수능최저등)']}
                      </p>
                    </div>

                    <div className="rounded-2xl bg-[#F6F5FA] p-3">
                      <div className="font-extrabold text-[#1F1B2C]">
                        ③ 정시 학생부 반영 여부·비율
                      </div>
                      <p className="mt-1 text-[#494459]">{item.정시_학생부반영여부및비율}</p>
                    </div>

                    <div className="rounded-2xl bg-[#F6F5FA] p-3">
                      <div className="font-extrabold text-[#1F1B2C]">
                        ④ 정시 통합수능 영역별 반영 특징
                      </div>
                      <p className="mt-1 text-[#494459]">{item.정시_통합수능_영역별반영특징}</p>
                    </div>
                  </div>

                  <div className="rounded-2xl bg-[#FCEEF4] p-3.5 ring-1 ring-[#F2C3D8]">
                    <div className="flex items-center gap-1.5 text-xs font-extrabold text-[#B53F74]">
                      <Sparkles className="h-3.5 w-3.5 text-[#D45D92]" />
                      2029학년도(현 고1) 핵심 준비 포인트
                    </div>
                    <p className="mt-1 text-xs font-semibold leading-relaxed text-[#1F1B2C]">
                      {item['2029학년도_현고1_준비포인트']}
                    </p>
                  </div>
                </article>
              );
            })}
          </div>
        </>
      ) : subTab === 'extra' ? (
        <div className="space-y-4">
          <div className="rounded-[24px] bg-[#E6F5F2] p-4.5 text-[#1F1B2C]">
            <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-2.5 py-0.5 text-[10.5px] font-bold text-[#1E6F64]">
              <BarChart2 className="h-3 w-3 text-[#22746A]" />
              엑셀 7번 시트 · 입학처 고유 발표 자료 ({totalExtra.toLocaleString()}건)
            </span>
            <h2 className="mt-1.5 text-lg font-extrabold tracking-tight text-[#1F1B2C]">
              대학별 고유 심화 입결 · 선택과목 비율 · 전형 요약
            </h2>
            <p className="mt-1 text-xs font-medium text-[#2F5953] leading-relaxed">
              대학 입학처 공식 PDF·엑셀에서만 공개되는 수학·탐구 선택과목 비율, 백분위 표준편차, 2027 모집예고, 전형별 선발개요를 대학별로 모아 보여드립니다.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex flex-1 items-center gap-1.5 overflow-x-auto no-scrollbar py-1">
              {['전체', ...universities].map((u) => (
                <button
                  key={u}
                  type="button"
                  onClick={() => setUnivFilter(u)}
                  className={`shrink-0 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                    univFilter === u
                      ? 'bg-[#1F1B2C] text-white'
                      : 'bg-white text-[#5F5A70] ring-1 ring-[#E6E4EE] hover:bg-[#F3F2F7]'
                  }`}
                >
                  {u}
                </button>
              ))}
            </div>
            <input
              type="text"
              value={extraSearch}
              onChange={(e) => setExtraSearch(e.target.value)}
              placeholder="고유 심화 학과명 검색..."
              className="h-9 w-full sm:w-48 rounded-xl bg-white px-3 text-xs font-semibold text-[#1F1B2C] ring-1 ring-[#E6E4EE] focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
            />
          </div>

          {!univExtra ? (
            <div className="glass-card rounded-[24px] py-12 text-center text-xs font-bold text-[#5F5A70] ring-1 ring-[#E6E4EE]">
              대학별 고유 심화 데이터를 불러오는 중...
            </div>
          ) : (
            <div className="space-y-3.5">
              {extraUnivList.map((u) => {
                const entry = univExtra.byUniv[u];
                if (!entry) return null;
                const officialFiles = entry.rawFiles.filter((f) => !f.startsWith('adiga_'));
                const q = extraSearch.trim().toLowerCase();
                const deptNames = Object.keys(entry.deptExtras).filter(
                  (d) => !q || d.toLowerCase().includes(q)
                );

                return (
                  <article
                    key={u}
                    className="glass-card rounded-[24px] p-4.5 ring-1 ring-[#E6E4EE] space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFEFF4] pb-2.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <UnivLogo univ={u} size="sm" />
                        <span className="text-sm font-extrabold tracking-tight text-[#1F1B2C]">
                          {u}
                        </span>
                        <span className="rounded-lg bg-[#E6F5F2] px-2 py-0.5 text-[11px] font-bold text-[#1E6F64] tabular-nums">
                          입학처 반영 {entry.officialPct.toFixed(1)}%
                        </span>
                        <span className="rounded-lg bg-[#F3F2F7] px-2 py-0.5 text-[11px] font-bold text-[#494459] tabular-nums">
                          과목별 백분위 {entry.subjectPctCount}건
                        </span>
                        {entry.extraCount > 0 && (
                          <span className="rounded-lg bg-[#F0EBFC] px-2 py-0.5 text-[11px] font-bold text-[#553F99] tabular-nums">
                            고유 심화 {entry.extraCount}건
                          </span>
                        )}
                      </div>
                    </div>

                    {officialFiles.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                        <span className="inline-flex items-center gap-1 font-bold text-[#5F5A70]">
                          <FileText className="h-3.5 w-3.5" />
                          보관 공식자료:
                        </span>
                        {officialFiles.map((fname) => (
                          <span
                            key={fname}
                            className="rounded-md bg-[#F6F5FA] px-2 py-0.5 font-medium text-[#494459] ring-1 ring-[#E6E4EE]"
                          >
                            {fname}
                          </span>
                        ))}
                      </div>
                    )}

                    {entry.summaryTables.length > 0 && (
                      <div className="overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
                        <table className="w-full min-w-[520px] text-[11.5px] tabular-nums border-collapse">
                          <thead>
                            <tr className="bg-[#F3F2F7] text-[#494459] border-b border-[#E6E4EE]">
                              <th className="py-2 px-2 text-center font-bold">연도</th>
                              <th className="py-2 px-2 text-left font-bold">구분·전형</th>
                              <th className="py-2 px-2 text-left font-bold">항목</th>
                              <th className="py-2 px-2 text-right font-bold">수치</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#EFEFF4]">
                            {entry.summaryTables.slice(0, 12).map((row, i) => (
                              <tr key={`${row.item}-${i}`} className="hover:bg-[#F6F5FA]">
                                <td className="py-1.5 px-2 text-center font-bold text-[#1F1B2C]">
                                  {row.yr ?? '-'}
                                </td>
                                <td className="py-1.5 px-2 text-[#494459]">
                                  {row.gubun} {row.adm ? `· ${row.adm}` : ''}
                                </td>
                                <td className="py-1.5 px-2 font-semibold text-[#1F1B2C]">
                                  {row.item}
                                </td>
                                <td className="py-1.5 px-2 text-right font-bold text-[#1E6F64]">
                                  {row.val}
                                  {row.unit ? ` ${row.unit}` : ''}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    {deptNames.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between text-[11px] font-bold text-[#5F5A70]">
                          <span>학과별 심화 데이터 보유 ({deptNames.length}개 학과 · DB에서 학과 클릭 시 그래프 확인)</span>
                        </div>
                        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 text-[11px]">
                          {deptNames.slice(0, 8).map((deptName) => {
                            const de = entry.deptExtras[deptName];
                            const mYears = Object.keys(de.mathRatios).sort((a, b) => Number(b) - Number(a));
                            const tYears = Object.keys(de.tamguRatios).sort((a, b) => Number(b) - Number(a));
                            const sYears = Object.keys(de.stdDev).sort((a, b) => Number(b) - Number(a));
                            const firstMath = mYears[0]
                              ? Object.entries(de.mathRatios[mYears[0]])
                                  .map(([k, v]) => `${k} ${v.toFixed(1)}%`)
                                  .join(' · ')
                              : '';
                            const firstTam = tYears[0]
                              ? Object.entries(de.tamguRatios[tYears[0]])
                                  .map(([k, v]) => `${k} ${v.toFixed(1)}%`)
                                  .join(' · ')
                              : '';
                            const firstStd = sYears[0]
                              ? `${sYears[0]}년 표편 ±${de.stdDev[sYears[0]].toFixed(2)}`
                              : '';
                            const firstQ27 = de.quota2027[0]
                              ? `2027예고 ${de.quota2027[0].val}명`
                              : '';
                            return (
                              <div
                                key={deptName}
                                className="rounded-xl bg-[#F6F5FA] px-3 py-2 ring-1 ring-[#EAE8F2]"
                              >
                                <div className="font-extrabold text-[#1F1B2C]">{deptName}</div>
                                <div className="mt-0.5 text-[#5F5A70] truncate">
                                  {[firstMath, firstTam, firstStd, firstQ27]
                                    .filter(Boolean)
                                    .join(' | ')}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {entry.summaryTables.length === 0 && deptNames.length === 0 && (
                      <p className="text-xs text-[#7A748A]">
                        {officialFiles.length > 0
                          ? '공식 입학처 원천 데이터는 수시·정시 DB 메인 표에 직접 병합되어 제공됩니다.'
                          : '현재 어디가(adiga) 기반 수시·정시 원천 데이터를 제공하며 추가 입학처 공시 시 확장됩니다.'}
                      </p>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </div>
      ) : subTab === 'hs' ? (
        <div className="space-y-4">
          <div className="rounded-[24px] bg-[#EFEBFB] p-4.5 text-[#1F1B2C]">
            <span className="inline-flex items-center gap-1 rounded-full bg-white/85 px-2.5 py-0.5 text-[10.5px] font-bold text-[#4A3B82]">
              <School className="h-3 w-3 text-[#6350A8]" />
              엑셀 8번 시트 · {hsStats?.sourceLabel || '대학알리미 4-자 3개년 공시'}
            </span>
            <h2 className="mt-1.5 text-lg font-extrabold tracking-tight text-[#1F1B2C]">
              전국 41개 대학 출신 고등학교 유형별 입학 비율 비교
            </h2>
            <p className="mt-1 text-xs font-medium leading-relaxed text-[#4E4766]">
              일반고 vs 자사고·외고·과고·영재고 실제 신입생 구성을 대학별로 비교해{' '}
              <strong>학종 정성평가·고교유형 편차 해석</strong>의 객관적 근거로 활용할 수 있습니다.
            </p>
          </div>

          {/* Group Filters & Sort */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {[
                { key: '전체', label: `전체 ${universities.length}` },
                { key: 'GROUP:수도권', label: '수도권 22' },
                { key: 'GROUP:거점국립', label: '거점국립 8' },
                { key: 'GROUP:교대·교원', label: '교대·교원 11' },
              ].map((g) => (
                <button
                  key={g.key}
                  type="button"
                  onClick={() => setUnivFilter(g.key)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-extrabold transition ${
                    univFilter === g.key
                      ? 'bg-[#4C3F91] text-white'
                      : 'bg-[#EFEBFB] text-[#4C3F91] ring-1 ring-[#DDD6F3] hover:bg-[#E4DBFA]'
                  }`}
                >
                  {g.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-1">
              {[
                { key: 'nonGen', label: '자사·특목·영재 순' },
                { key: 'general', label: '일반고 순' },
                { key: 'jasago', label: '자사고 순' },
                { key: 'special', label: '과·외·영재 순' },
              ].map((s) => (
                <button
                  key={s.key}
                  type="button"
                  onClick={() => setHsSortBy(s.key as typeof hsSortBy)}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                    hsSortBy === s.key
                      ? 'bg-[#1F1B2C] text-white'
                      : 'bg-white text-[#5F5A70] ring-1 ring-[#E6E4EE] hover:bg-[#F3F2F7]'
                  }`}
                >
                  {s.label}
                </button>
              ))}
            </div>
          </div>

          {/* Legend */}
          <div className="flex flex-wrap items-center gap-3 px-1 text-[11px] font-semibold text-[#5F5A70]">
            <span className="flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#3F84C6]" /> 일반고
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#7B66C9]" /> 자사고(사립)
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#D44685]" /> 외고·국제고
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#148C7E]" /> 과고·영재학교
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-full bg-[#C4C0D2]" /> 자공·특성화·예체·기타
            </span>
          </div>

          {/* Ranking Bars */}
          <div className="space-y-2.5">
            {hsSortedRows.map(({ univ, stat }, idx) => {
              const sciGifted = stat.sciencePct + stat.giftedPct;
              const etc = Math.max(
                0,
                100 - stat.generalPct - stat.jasagoPct - stat.foreignPct - sciGifted
              );
              return (
                <article
                  key={univ}
                  className="glass-card rounded-2xl p-3.5 ring-1 ring-[#E6E4EE] space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-[#F3F2F7] px-1 text-[10.5px] font-extrabold text-[#494459] tabular-nums">
                        {idx + 1}
                      </span>
                      <UnivLogo univ={univ} size="xs" />
                      <span className="text-sm font-extrabold text-[#1F1B2C]">{univ}</span>
                      <span className="rounded-md bg-[#F6F5FA] px-1.5 py-0.5 text-[10px] font-medium text-[#7A748A]">
                        {stat.campusNote}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-xs tabular-nums">
                      <span className="font-bold text-[#245D94]">
                        일반고 {stat.generalPct.toFixed(1)}%
                      </span>
                      <span className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[11px] font-extrabold text-[#5A4896]">
                        자사·과·외·영재 {stat.nonGenCorePct.toFixed(1)}%
                      </span>
                    </div>
                  </div>

                  <div className="flex h-3 w-full overflow-hidden rounded-full bg-[#EAE8F2]">
                    <div className="h-full bg-[#3F84C6]" style={{ width: `${stat.generalPct}%` }} />
                    <div className="h-full bg-[#7B66C9]" style={{ width: `${stat.jasagoPct}%` }} />
                    <div className="h-full bg-[#D44685]" style={{ width: `${stat.foreignPct}%` }} />
                    <div className="h-full bg-[#148C7E]" style={{ width: `${sciGifted}%` }} />
                    <div className="h-full bg-[#C4C0D2]" style={{ width: `${etc}%` }} />
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[10.5px] text-[#686378] tabular-nums">
                    <span>
                      자사고 <strong>{stat.jasagoPct.toFixed(1)}%</strong> · 외고·국제{' '}
                      <strong>{stat.foreignPct.toFixed(1)}%</strong> · 과고{' '}
                      <strong>{stat.sciencePct.toFixed(1)}%</strong> · 영재{' '}
                      <strong>{stat.giftedPct.toFixed(1)}%</strong>
                    </span>
                    {stat.byAdmission.length > 0 && (
                      <span className="font-bold text-[#1E6F64]">
                        ★ 입학처 전형통계 {stat.byAdmission.length}건 보유
                      </span>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          {/* KPI Summary */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className="glass-card rounded-2xl p-3.5 text-center ring-1 ring-[#E6E4EE]">
              <div className="text-[11px] font-semibold text-[#7A748A]">대상 대학</div>
              <div className="mt-1 text-lg font-extrabold text-[#1F1B2C]">{universities.length || 22}개교</div>
            </div>
            <div className="glass-card rounded-2xl p-3.5 text-center ring-1 ring-[#E6E4EE]">
              <div className="text-[11px] font-semibold text-[#7A748A]">수시 3개년 레코드</div>
              <div className="mt-1 text-lg font-extrabold text-[#1F1B2C] tabular-nums">
                {totalSusi.toLocaleString()}건
              </div>
            </div>
            <div className="glass-card rounded-2xl p-3.5 text-center ring-1 ring-[#E6E4EE]">
              <div className="text-[11px] font-semibold text-[#7A748A]">정시 3개년 레코드</div>
              <div className="mt-1 text-lg font-extrabold text-[#1F1B2C] tabular-nums">
                {totalJeongsi.toLocaleString()}건
              </div>
            </div>
            <div className="glass-card rounded-2xl p-3.5 text-center ring-1 ring-[#E6E4EE]">
              <div className="text-[11px] font-semibold text-[#7A748A]">원본 엑셀(.xlsx)</div>
              <a
                href={EXCEL_DOWNLOAD_URL}
                download={EXCEL_DOWNLOAD_FILENAME}
                className="mt-1 inline-flex items-center gap-1 text-xs font-extrabold text-[#22746A] hover:underline"
              >
                <Download className="h-3.5 w-3.5" />
                8시트 다운로드
              </a>
            </div>
          </div>

          {/* Coverage Table */}
          <div className="glass-card overflow-x-auto rounded-[24px] p-4 ring-1 ring-[#E6E4EE]">
            <h3 className="mb-3 text-sm font-extrabold text-[#1F1B2C] flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-[#2E9982]" />
              대학별 3개년(2024~2026) 수시·정시 확보 및 입학처 반영 현황 (시트1)
            </h3>
            <table className="w-full min-w-[760px] text-xs tabular-nums border-collapse">
              <thead>
                <tr className="bg-[#F3F2F7] text-[#494459]">
                  <th className="py-2 px-2 text-center rounded-tl-xl">대학명</th>
                  <th className="py-2 px-2 text-right">수시24</th>
                  <th className="py-2 px-2 text-right">수시25</th>
                  <th className="py-2 px-2 text-right">수시26</th>
                  <th className="py-2 px-2 text-right font-extrabold text-[#1F1B2C]">수시합계</th>
                  <th className="py-2 px-2 text-right">정시24</th>
                  <th className="py-2 px-2 text-right">정시25</th>
                  <th className="py-2 px-2 text-right">정시26</th>
                  <th className="py-2 px-2 text-right font-extrabold text-[#1F1B2C]">정시합계</th>
                  <th className="py-2 px-2 text-right font-extrabold text-[#1E6F64]">입학처(%)</th>
                  <th className="py-2 px-2 text-right font-extrabold text-[#553F99]">과목백분위</th>
                  <th className="py-2 px-2 text-center rounded-tr-xl">상태</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFEFF4]">
                {dashboard.map((d) => (
                  <tr key={d.univ} className="hover:bg-[#F6F5FA]">
                    <td className="py-2 px-2 text-center font-extrabold text-[#1F1B2C]">{d.univ}</td>
                    <td className="py-2 px-2 text-right text-[#5F5A70]">{d.s24}</td>
                    <td className="py-2 px-2 text-right text-[#5F5A70]">{d.s25}</td>
                    <td className="py-2 px-2 text-right text-[#5F5A70]">{d.s26}</td>
                    <td className="py-2 px-2 text-right font-bold text-[#6350A8]">{d.sTotal}</td>
                    <td className="py-2 px-2 text-right text-[#5F5A70]">{d.j24}</td>
                    <td className="py-2 px-2 text-right text-[#5F5A70]">{d.j25}</td>
                    <td className="py-2 px-2 text-right text-[#5F5A70]">{d.j26}</td>
                    <td className="py-2 px-2 text-right font-bold text-[#22746A]">{d.jTotal}</td>
                    <td className="py-2 px-2 text-right font-bold text-[#1E6F64]">
                      {d.officialPct.toFixed(1)}%
                    </td>
                    <td className="py-2 px-2 text-right font-bold text-[#553F99]">
                      {d.subjectPctCount}건
                    </td>
                    <td className="py-2 px-2 text-center">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10.5px] font-bold ${
                          d.status === '완료'
                            ? 'bg-[#E8F6F1] text-[#1D6E5C]'
                            : 'bg-[#FDF5E4] text-[#8F5B10]'
                        }`}
                      >
                        {d.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Dept Mappings (Sheet 6) */}
          {collectionLog && collectionLog.dept_mappings.length > 0 && (
            <div className="glass-card rounded-[24px] p-4 ring-1 ring-[#E6E4EE]">
              <h3 className="mb-2.5 text-sm font-extrabold text-[#1F1B2C]">
                신설 자유전공(무전공) · 학과 통폐합 3개년 추적 매핑 내역 (시트6)
              </h3>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
                {collectionLog.dept_mappings.map((m, idx) => (
                  <div
                    key={`${m.대학명}-${m.원모집단위명}-${idx}`}
                    className="flex items-center justify-between rounded-2xl bg-[#F6F5FA] px-3 py-2"
                  >
                    <div>
                      <span className="font-extrabold text-[#1F1B2C]">{m.대학명}</span>{' '}
                      <span className="font-semibold text-[#494459]">{m.표준모집단위명}</span>
                    </div>
                    <span className="rounded-lg bg-white px-2 py-0.5 text-[10.5px] font-semibold text-[#5F5A70] ring-1 ring-[#E6E4EE]">
                      {m.변동구분}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
