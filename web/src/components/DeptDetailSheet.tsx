import React, { useEffect, useState } from 'react';
import { X, Heart, Landmark, Sparkles, ExternalLink, Info, ChevronUp, ChevronDown } from 'lucide-react';
import type {
  HighSchoolType,
  JeongsiRawRow,
  JeongsiSimRow,
  Reform2028Item,
  StudentProfile,
  SusiRawRow,
  SusiSimRow,
  UnivExtraPayload,
  UnivHsTypeStat,
} from '../types';
import {
  HIGH_SCHOOL_LABELS,
  JUDGMENT_STYLES,
  checkRowEligibility,
  evaluateCsatMinStatus,
  evaluateHsStrategyBadge,
  evaluateJeongsiPrecision,
  evaluateSusiPrecision,
  getEffectiveStudentCumPct,
  normalizeHighSchoolType,
  normalizeRegionCode,
} from '../lib/simulatorEngine';
import { UnivLogo } from './UnivLogo';

export type SelectedDetailTarget =
  | {
      mode: 'susi';
      sim?: SusiSimRow;
      univ: string;
      adm: string;
      stdDept: string;
      typeLabel: string;
      track: string;
      judgment?: string;
    }
  | {
      mode: 'jeongsi';
      sim?: JeongsiSimRow;
      univ: string;
      gun: string;
      adm: string;
      stdDept: string;
      track: string;
      judgment?: string;
    };

interface DeptDetailSheetProps {
  target: SelectedDetailTarget | null;
  onClose: () => void;
  susiRaw: SusiRawRow[] | null;
  jeongsiRaw: JeongsiRawRow[] | null;
  rawLoading: boolean;
  reformItem?: Reform2028Item;
  univExtra?: UnivExtraPayload | null;
  hsStat?: UnivHsTypeStat;
  hsType?: HighSchoolType;
  profile?: StudentProfile;
  isFav: boolean;
  onToggleFav: () => void;
}

export const DeptDetailSheet: React.FC<DeptDetailSheetProps> = ({
  target,
  onClose,
  susiRaw,
  jeongsiRaw,
  rawLoading,
  reformItem,
  univExtra,
  hsStat,
  hsType = 'general',
  profile,
  isFav,
  onToggleFav,
}) => {
  const [expandedSheet, setExpandedSheet] = useState(false);
  const [dragStartY, setDragStartY] = useState<number | null>(null);
  const [dragOffsetY, setDragOffsetY] = useState<number>(0);
  const [hakjongChecks, setHakjongChecks] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setExpandedSheet(false);
    setDragOffsetY(0);
    setDragStartY(null);
    setHakjongChecks({});
  }, [target]);

  if (!target) return null;

  const jStyle = target.judgment ? JUDGMENT_STYLES[target.judgment] : null;

  const matchedSusiRows =
    target.mode === 'susi' && susiRaw
      ? susiRaw
          .filter(
            (r) => r.u === target.univ && r.adm === target.adm && r.stdDept === target.stdDept
          )
          .sort((a, b) => b.yr - a.yr)
      : [];

  const matchedJeongsiRows =
    target.mode === 'jeongsi' && jeongsiRaw
      ? jeongsiRaw
          .filter(
            (r) =>
              r.u === target.univ &&
              r.gun === target.gun &&
              r.adm === target.adm &&
              r.stdDept === target.stdDept
          )
          .sort((a, b) => b.yr - a.yr)
      : [];

  const fmt = (v: number | null | undefined, d = 2) =>
    v === null || v === undefined ? '-' : v.toFixed(d);
  const fmtInt = (v: number | null | undefined) =>
    v === null || v === undefined ? '-' : v.toLocaleString();

  const univEntry = univExtra?.byUniv[target.univ];
  const fallbackDeptName =
    target.mode === 'susi'
      ? matchedSusiRows[0]?.dept
      : matchedJeongsiRows[0]?.dept;
  const deptExtra =
    univEntry?.deptExtras[target.stdDept] ??
    (fallbackDeptName ? univEntry?.deptExtras[fallbackDeptName] : undefined);

  type SubjectDetailRow = {
    key: string;
    yr: number;
    basis: string;
    badgeCls: string;
    kor: number | null;
    math: number | null;
    tam: number | null;
    avg: number | null;
    eng: number | null;
    stdDev: number | null;
  };

  const subjectRows: SubjectDetailRow[] = [];
  if (target.mode === 'jeongsi') {
    for (const r of matchedJeongsiRows) {
      if (
        r.offK !== null ||
        r.offM !== null ||
        r.offT !== null ||
        r.offAvg !== null ||
        r.offStd !== null
      ) {
        subjectRows.push({
          key: `${r.id}-off`,
          yr: r.yr,
          basis: r.offBasis || '입학처 상위 80% 평균',
          badgeCls: 'bg-[#E6F5F2] text-[#1E6F64]',
          kor: r.offK,
          math: r.offM,
          tam: r.offT,
          avg: r.offAvg,
          eng: r.offEng ?? r.eng,
          stdDev: r.offStd,
        });
      }
      if (r.k70 !== null || r.m70 !== null || r.t70 !== null) {
        subjectRows.push({
          key: `${r.id}-70`,
          yr: r.yr,
          basis: '어디가 70%컷',
          badgeCls: 'bg-[#FCEEF4] text-[#B53F74]',
          kor: r.k70,
          math: r.m70,
          tam: r.t70,
          avg: r.p70,
          eng: r.e70 ?? r.eng,
          stdDev: null,
        });
      }
      if (r.k50 !== null || r.m50 !== null || r.t50 !== null) {
        subjectRows.push({
          key: `${r.id}-50`,
          yr: r.yr,
          basis: '어디가 50%컷',
          badgeCls: 'bg-[#F0EBFC] text-[#553F99]',
          kor: r.k50,
          math: r.m50,
          tam: r.t50,
          avg: r.p50,
          eng: r.e50 ?? r.eng,
          stdDev: null,
        });
      }
    }
  }

  const latestStdRow = matchedJeongsiRows.find((r) => r.offStd !== null);
  const ratioBarColors = ['#1F1B2C', '#3BA395', '#D45D92', '#D9962B'];

  const renderRatioBars = (
    title: string,
    ratiosByYear: Record<string, Record<string, number>> | undefined
  ) => {
    if (!ratiosByYear) return null;
    const years = Object.keys(ratiosByYear).sort((a, b) => Number(b) - Number(a));
    if (years.length === 0) return null;
    return (
      <div className="space-y-2">
        <div className="text-[11px] font-extrabold text-[#494459]">{title}</div>
        {years.map((yr) => {
          const items = Object.entries(ratiosByYear[yr] || {}).filter(([, v]) => v > 0);
          const total = items.reduce((acc, [, v]) => acc + v, 0) || 100;
          return (
            <div key={yr} className="space-y-1">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-bold text-[#1F1B2C]">{yr}학년도</span>
                <div className="flex flex-wrap gap-2 text-[10.5px] font-semibold text-[#5F5A70] tabular-nums">
                  {items.map(([k, v], idx) => (
                    <span key={k} className="inline-flex items-center gap-1">
                      <span
                        className="inline-block h-2 w-2 rounded-full"
                        style={{ backgroundColor: ratioBarColors[idx % ratioBarColors.length] }}
                      />
                      {k} {v.toFixed(1)}%
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-[#EFEFF4]">
                {items.map(([k, v], idx) => (
                  <div
                    key={k}
                    title={`${k} ${v.toFixed(1)}%`}
                    style={{
                      width: `${Math.max(0, (v / total) * 100)}%`,
                      backgroundColor: ratioBarColors[idx % ratioBarColors.length],
                    }}
                  />
                ))}
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  const handleTouchStart = (e: React.TouchEvent) => {
    setDragStartY(e.touches[0].clientY);
    setDragOffsetY(0);
  };

  const handleTouchMove = (e: React.TouchEvent) => {
    if (dragStartY === null) return;
    const dy = e.touches[0].clientY - dragStartY;
    if (dy > 0) {
      setDragOffsetY(Math.min(dy, 260));
    } else {
      setDragOffsetY(Math.max(dy * 0.35, -48));
    }
  };

  const handleTouchEnd = () => {
    if (dragStartY === null) return;
    if (dragOffsetY > 95) {
      if (expandedSheet) {
        setExpandedSheet(false);
      } else {
        onClose();
      }
    } else if (dragOffsetY < -20) {
      setExpandedSheet(true);
    }
    setDragStartY(null);
    setDragOffsetY(0);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#1F1B2C]/35 p-0 sm:p-4 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className={`glass-sheet w-full max-w-2xl overflow-y-auto soft-scrollbar rounded-t-[28px] sm:rounded-[28px] p-5 sm:p-6 ring-1 ring-[#E6E4EE] animate-sheet-up pb-safe transition-all duration-200 ${
          expandedSheet ? 'max-h-[94vh] min-h-[82vh]' : 'max-h-[84vh]'
        }`}
        style={{
          transform: dragOffsetY !== 0 ? `translateY(${dragOffsetY}px)` : undefined,
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Interactive Pull-up / Drag-down Handle Area */}
        <div
          onTouchStart={handleTouchStart}
          onTouchMove={handleTouchMove}
          onTouchEnd={handleTouchEnd}
          onClick={() => setExpandedSheet((v) => !v)}
          role="button"
          tabIndex={0}
          aria-label={expandedSheet ? '바텀시트 기본 높이로 줄이기' : '바텀시트 위로 밀어 크게 보기'}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') setExpandedSheet((v) => !v);
          }}
          className="group -mt-2 mb-3 flex flex-col items-center justify-center py-1.5 cursor-grab active:cursor-grabbing select-none"
        >
          <div className="h-1.5 w-12 rounded-full bg-[#D6D3E0] transition group-hover:bg-[#938DA3]" />
          <span className="mt-1 inline-flex items-center gap-0.5 text-[10px] font-bold text-[#938DA3]">
            {expandedSheet ? (
              <>
                <ChevronDown className="h-3 w-3" />
                아래로 내리면 기본 크기 / 닫기
              </>
            ) : (
              <>
                <ChevronUp className="h-3 w-3" />
                위로 밀어 올려서 더 넓게 보기
              </>
            )}
          </span>
        </div>

        {/* Header */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <UnivLogo univ={target.univ} size="lg" className="mt-0.5" />
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-sm font-extrabold tracking-tight text-[#1F1B2C]">
                  {target.univ}
                </span>
                <span className="rounded-lg bg-[#F6F5FA] px-2 py-0.5 text-xs font-semibold text-[#5F5A70]">
                  {target.mode === 'susi' ? `수시 · ${target.typeLabel}` : `정시 · ${target.gun}군`}
                </span>
                <span className="rounded-lg bg-[#F6F5FA] px-2 py-0.5 text-xs font-medium text-[#686378]">
                  {target.track}
                </span>
                {jStyle && target.judgment && (
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-extrabold ring-1 ${jStyle.bg} ${jStyle.text} ${jStyle.ring}`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${jStyle.dot}`} />
                    {jStyle.shortLabel}
                </span>
              )}
            </div>
            <h3 className="text-xl font-extrabold tracking-tight text-[#1F1B2C]">
              {target.stdDept}
            </h3>
            <p className="text-xs font-medium text-[#7A748A]">{target.adm}</p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={onToggleFav}
              aria-label="관심학과 저장"
              className={`inline-flex h-9 w-9 items-center justify-center rounded-full ring-1 transition active:scale-90 ${
                isFav
                  ? 'bg-[#D45D92] text-white ring-[#D45D92]'
                  : 'bg-[#F3F2F7] text-[#938DA3] ring-[#E4E2EC] hover:text-[#D45D92]'
              }`}
            >
              <Heart className={`h-4.5 w-4.5 ${isFav ? 'fill-white' : ''}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="닫기"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-[#F3F2F7] text-[#5F5A70] hover:bg-[#EAE8F2]"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Simulator Summary Strip — Clean flat neutral box */}
        {target.mode === 'susi' && (() => {
          const activeHs = normalizeHighSchoolType(hsType);
          const simRow = target.sim;
          const stratBadge = simRow
            ? evaluateHsStrategyBadge(
                simRow,
                activeHs,
                target.typeLabel === '종합' ? 'hakjong' : 'gyogwa',
                simRow.reqPct ?? 16
              )
            : null;
          const hsChecklistItems = (() => {
            const hsItemLabel =
              activeHs === 'general'
                ? simRow?.genAdjPct && simRow.genAdjPct > 0
                  ? `고교 유형 감안: 대학알리미 비일반고 비율(${hsStat ? `${hsStat.nonGenCorePct.toFixed(1)}%` : '높음'})로 실증 보수 보정(-${simRow.genAdjPct.toFixed(1)}%p)이 적용되었습니다. 내 세특·수강 이수가 70%컷 이상을 뒷받침하는가?`
                  : '고교 유형 감안: 일반고 합격 비중이 높은 전형입니다. 우리 학교 선배들의 실제 합격선과 내 내신 추이(상승·유지)를 확인했는가?'
                : activeHs === 'jasago'
                  ? simRow?.eligFlag === 'general_only_2028'
                    ? '2028 지원자격 주의: 서울대 지역균형전형은 일반고·자공고 전용으로 자사고 지원이 제한됩니다. 일반전형/타 전형으로 전환했는가?'
                    : '자사고 전략: 70%컷 원수치 대비 세특·심화 선택과목·학업역량으로 내신 불리(최대 0.5~1등급)를 만회할 구체적 탐구 근거가 있는가?'
                  : activeHs === 'foreign'
                    ? target.track === '자연'
                      ? '교차지원 필수 확인: 외고·국제고 출신으로 자연계열 지원 시 수학(미적분·기하)·과학(물·화·생) 필수/권장 이수과목 요건을 충족하는가?'
                      : '외고·국제고 강점: 어문·사회·국제계열에서 원어·전공심화 세특과 탐구 일관성이 일반고 상위권과 차별화되는가?'
                    : '과고·영재고 전략: 이공계 심화 연구·실험(R&E) 역량이 드러나는가? (의약학 계열 지원 불이익·장학금 환수 규정 여부도 확인)';

            return [
              { id: 'hs', label: hsItemLabel },
              {
                id: 'csat',
                label: simRow?.csatMin
                  ? '수능 최저학력기준: 이 전형은 수능 최저가 적용됩니다. 모의고사 기준으로 안정 충족이 가능한가?'
                  : '수능 최저 미적용: 수능 최저가 없어 서류·비교과 경쟁이 더 치열합니다. 내신 외 차별화 강점이 있는가?',
              },
              {
                id: 'setek',
                label:
                  activeHs === 'jasago' || activeHs === 'science'
                    ? '심화 선택과목·세특: 2028 개편 기준 진로·융합선택과목 이수 조합 및 원점수·표준편차 대비 성취가 우수한가?'
                    : '생기부(세특·과목선택): 지원 학과와 연결된 진로·심화 선택과목 이수 및 탐구 기록의 깊이가 충분한가?',
              },
              {
                id: 'interview',
                label: simRow?.interview
                  ? '면접 경쟁력: 제시문 또는 서류 기반 면접이 반영됩니다. 논리적 답변·교과 심화 대비가 가능한가?'
                  : '서류 100% 완성도: 면접 없이 서류만으로 평가됩니다. 3년간의 학업·진로 일관성이 생기부에 잘 드러나는가?',
              },
            ];
          })();

          return (
            <>
              {simRow && (
                <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl bg-[#F6F5FA] p-3 text-center ring-1 ring-[#E8E6F0]">
                  <div>
                    <div className="text-[11px] font-semibold text-[#686378]">
                      {simRow.yrCnt === 3
                        ? '3개년 70%컷 평균'
                        : simRow.yrCnt === 2
                          ? '2개년 70%컷 평균'
                          : '단년도 70%컷'}{' '}
                      (과거 9등급)
                    </div>
                    <div className="mt-0.5 text-base font-extrabold text-[#1F1B2C] tabular-nums">
                      {fmt(simRow.avg)}등급
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] font-semibold text-[#686378]">교내 환산 상위(%)</div>
                    <div className="mt-0.5 text-base font-extrabold text-[#6350A8] tabular-nums">
                      상위 {fmt(simRow.reqPct, 1)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] font-semibold text-[#686378]">현 고1 환산 (5등급제)</div>
                    <div className="mt-0.5 text-sm font-extrabold text-[#D45D92] tabular-nums">
                      {simRow.g5Label || '-'}
                    </div>
                  </div>
                </div>
              )}

              {simRow && profile && (() => {
                const effCum = getEffectiveStudentCumPct(profile.grade5, profile.customCumPct);
                const elig = checkRowEligibility(simRow, profile, true);
                const csatRes = evaluateCsatMinStatus(simRow.csatRule, profile);
                const susiPrec =
                  target.typeLabel === '교과'
                    ? evaluateSusiPrecision(simRow, profile, effCum)
                    : null;
                const docRatio = simRow.docRatio ?? 0;
                const sReg = normalizeRegionCode(profile.region);

                return (
                  <div className="mt-3 rounded-2xl bg-[#FAF9FC] p-3.5 ring-1 ring-[#E4E2EC] space-y-2 text-[11px]">
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="text-xs font-extrabold text-[#1F1B2C]">
                        🎯 내 프로필({sReg} · {HIGH_SCHOOL_LABELS[activeHs].short}) 맞춤 진단
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold ring-1 ${
                          elig.isRegionalMismatch
                            ? 'bg-[#FEE2E2] text-[#991B1B] ring-[#FCA5A5]'
                            : elig.isRegionalMatch
                              ? 'bg-[#E8F6F1] text-[#1D6E5C] ring-[#BEE4D7]'
                              : 'bg-white text-[#494459] ring-[#DFDDE8]'
                        }`}
                      >
                        {elig.isRegionalMismatch
                          ? `지원불가 (허용지역: ${simRow.regAllowed?.join('·')})`
                          : elig.isRegionalMatch
                            ? `${sReg} 지역인재 지원가능`
                            : '전국 단위 지원가능'}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                      <div className="rounded-xl bg-white p-2.5 ring-1 ring-[#E8E6F0]">
                        <div className="font-bold text-[#686378]">전형 평가 방식</div>
                        <div className="mt-0.5 font-extrabold text-[#1F1B2C]">
                          {target.typeLabel === '교과'
                            ? docRatio > 0
                              ? `교과 ${100 - docRatio}% + 서류·정성 ${docRatio}%`
                              : '순수 교과 정량 100% (고교수준 미보정)'
                            : '학생부종합 정성평가 (고교유형·세특 중심)'}
                        </div>
                        {susiPrec && (
                          <div className="mt-0.5 text-[10px] text-[#5F5A70]">{susiPrec.reasonText}</div>
                        )}
                      </div>

                      <div className="rounded-xl bg-white p-2.5 ring-1 ring-[#E8E6F0]">
                        <div className="font-bold text-[#686378]">2028 수능최저 시뮬레이션</div>
                        <div
                          className={`mt-0.5 font-extrabold ${
                            csatRes.status === 'fail_risk'
                              ? 'text-[#991B1B]'
                              : csatRes.status === 'pass_border'
                                ? 'text-[#8F5B10]'
                                : csatRes.status === 'pass_safe'
                                  ? 'text-[#1D6E5C]'
                                  : 'text-[#494459]'
                          }`}
                        >
                          {csatRes.label}
                        </div>
                        <div className="mt-0.5 text-[10px] text-[#5F5A70]">{csatRes.detail}</div>
                      </div>
                    </div>

                    {(simRow.replAvg !== undefined || simRow.minPassAvg !== undefined) && (
                      <div className="flex flex-wrap items-center gap-2 text-[10.5px] font-semibold text-[#5F5A70] tabular-nums">
                        {simRow.replAvg !== undefined && (
                          <span>• 평균 충원율 <strong>{simRow.replAvg.toFixed(1)}%</strong></span>
                        )}
                        {simRow.minPassAvg !== undefined && (
                          <span>• 평균 수능최저 충족률 <strong>{simRow.minPassAvg.toFixed(1)}%</strong></span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })()}

              {/* 50% ↔ 70% Grade Cut Spread & gradeStd */}
              {simRow &&
                ((simRow.cutGap !== null && simRow.cutGap !== undefined) ||
                  (simRow.gradeStd !== null && simRow.gradeStd !== undefined)) && (
                  <div className="mt-3 rounded-2xl bg-[#F6F5FA] px-3.5 py-2.5 ring-1 ring-[#E8E6F0]">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className="font-extrabold text-[#1F1B2C]">
                        📊 학과 내 실측 50%컷 ↔ 70%컷 등급 분포 폭
                      </span>
                      <div className="flex items-center gap-1.5 tabular-nums">
                        {simRow.cutGap !== null && simRow.cutGap !== undefined && (
                          <span
                            className={`rounded-full px-2 py-0.5 font-extrabold ${
                              simRow.cutGap >= 0.45
                                ? 'bg-[#FCEEF4] text-[#A23567] ring-1 ring-[#F2C3D8]'
                                : 'bg-white text-[#494459] ring-1 ring-[#DFDDE8]'
                            }`}
                          >
                            분포폭 {simRow.cutGap.toFixed(2)}등급{' '}
                            {simRow.cutGap >= 0.45 ? '(넓은 스펙트럼)' : '(밀집 구간)'}
                          </span>
                        )}
                        {simRow.gradeStd !== null && simRow.gradeStd !== undefined && (
                          <span className="rounded-full bg-[#EFEBFB] px-2 py-0.5 font-extrabold text-[#5A4896] ring-1 ring-[#D8CEEF]">
                            등급 표준편차 {simRow.gradeStd.toFixed(2)}
                          </span>
                        )}
                      </div>
                    </div>
                    {simRow.cutGap !== null && simRow.cutGap !== undefined && (
                      <div className="mt-2">
                        <div className="h-2 w-full overflow-hidden rounded-full bg-[#E5E2F0]">
                          <div
                            className={`h-full rounded-full ${
                              simRow.cutGap >= 0.45 ? 'bg-[#D44685]' : 'bg-[#6350A8]'
                            }`}
                            style={{
                              width: `${Math.min(100, Math.max(8, (simRow.cutGap / 1.5) * 100))}%`,
                            }}
                          />
                        </div>
                        <p className="mt-1 text-[10px] leading-snug text-[#686378]">
                          합격자 중위(50%컷)와 70%컷 간 실제 등급 차이입니다. 폭이 클수록(0.45↑) 내신 외 정성요소나 고교유형 혼재 영향이 큰 학과입니다.
                        </p>
                      </div>
                    )}
                  </div>
                )}

              {/* High School Type Composition Card (대학알리미 4-자 공식 + Tier 2 입학처 전형통계) */}
              {hsStat && (
                <div className="mt-3 rounded-2xl bg-[#FAFAFD] p-3.5 ring-1 ring-[#E4E2EC]">
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="text-xs font-extrabold text-[#1F1B2C]">
                      🏫 출신고교 유형별 신입생 구성 (대학알리미 3개년 공식)
                    </span>
                    <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-bold text-[#5F5A70] ring-1 ring-[#DFDDE8]">
                      {hsStat.campusNote}
                    </span>
                  </div>

                  {/* 4-segment + etc stacked bar */}
                  <div className="mt-2.5 flex h-3.5 w-full overflow-hidden rounded-full bg-[#EAE8F2]">
                    <div
                      title={`일반고 ${hsStat.generalPct.toFixed(1)}%`}
                      className="h-full bg-[#3F84C6]"
                      style={{ width: `${hsStat.generalPct}%` }}
                    />
                    <div
                      title={`자사고 ${hsStat.jasagoPct.toFixed(1)}%`}
                      className="h-full bg-[#7B66C9]"
                      style={{ width: `${hsStat.jasagoPct}%` }}
                    />
                    <div
                      title={`외고·국제 ${hsStat.foreignPct.toFixed(1)}%`}
                      className="h-full bg-[#D44685]"
                      style={{ width: `${hsStat.foreignPct}%` }}
                    />
                    <div
                      title={`과고·영재 ${(hsStat.sciencePct + hsStat.giftedPct).toFixed(1)}%`}
                      className="h-full bg-[#148C7E]"
                      style={{ width: `${hsStat.sciencePct + hsStat.giftedPct}%` }}
                    />
                    <div
                      title="자공고·특성화·예체·기타"
                      className="h-full bg-[#C4C0D2]"
                      style={{
                        width: `${Math.max(
                          0,
                          100 -
                            hsStat.generalPct -
                            hsStat.jasagoPct -
                            hsStat.foreignPct -
                            hsStat.sciencePct -
                            hsStat.giftedPct
                        )}%`,
                      }}
                    />
                  </div>

                  <div className="mt-2 grid grid-cols-2 gap-1.5 sm:grid-cols-5 text-[10.5px] tabular-nums">
                    {[
                      {
                        key: 'general',
                        label: '일반고',
                        pct: hsStat.generalPct,
                        dot: 'bg-[#3F84C6]',
                      },
                      {
                        key: 'jasago',
                        label: '자사고(사립)',
                        pct: hsStat.jasagoPct,
                        dot: 'bg-[#7B66C9]',
                      },
                      {
                        key: 'foreign',
                        label: '외고·국제',
                        pct: hsStat.foreignPct,
                        dot: 'bg-[#D44685]',
                      },
                      {
                        key: 'science',
                        label: '과고·영재',
                        pct: hsStat.sciencePct + hsStat.giftedPct,
                        dot: 'bg-[#148C7E]',
                      },
                      {
                        key: 'etc',
                        label: '자공·기타',
                        pct: Math.max(
                          0,
                          100 -
                            hsStat.generalPct -
                            hsStat.jasagoPct -
                            hsStat.foreignPct -
                            hsStat.sciencePct -
                            hsStat.giftedPct
                        ),
                        dot: 'bg-[#C4C0D2]',
                      },
                    ].map((seg) => {
                      const isMine = seg.key === activeHs;
                      return (
                        <div
                          key={seg.key}
                          className={`flex items-center justify-between rounded-lg px-2 py-1 ${
                            isMine
                              ? 'bg-[#EFEBFB] font-extrabold text-[#1F1B2C] ring-1 ring-[#7B66C9]'
                              : 'bg-white text-[#5F5A70] ring-1 ring-[#E8E6F0]'
                          }`}
                        >
                          <span className="flex items-center gap-1 truncate">
                            <span className={`h-2 w-2 shrink-0 rounded-full ${seg.dot}`} />
                            <span className="truncate">{seg.label}</span>
                          </span>
                          <span className="ml-1 font-bold text-[#1F1B2C]">
                            {seg.pct.toFixed(1)}%
                          </span>
                        </div>
                      );
                    })}
                  </div>

                  {/* 3-year trend + Tier 2 official admissions stats */}
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[10.5px] text-[#686378] tabular-nums">
                    <span>
                      핵심 비일반고(자사·과·외·영재) 추이:{' '}
                      {hsStat.yearly.map((y, idx) => (
                        <span key={y.year}>
                          {idx > 0 ? ' → ' : ''}
                          {String(y.year).slice(-2)}년{' '}
                          <strong className="text-[#1F1B2C]">{y.nonGenCorePct.toFixed(1)}%</strong>
                        </span>
                      ))}
                    </span>
                    <span>3개년 누적 입학 {hsStat.totalFreshmen3yr.toLocaleString()}명</span>
                  </div>

                  {hsStat.byAdmission && hsStat.byAdmission.length > 0 && (
                    <div className="mt-2.5 rounded-xl bg-white p-2.5 ring-1 ring-[#DFDDE8]">
                      <div className="text-[10.5px] font-extrabold text-[#1E6F64]">
                        ★ {target.univ} 입학처 공식 전형별 고교유형 통계 (1순위 자료)
                      </div>
                      <div className="mt-1.5 space-y-1">
                        {hsStat.byAdmission.map((row, idx) => (
                          <div
                            key={`${row.year}-${row.admission}-${idx}`}
                            className="flex flex-wrap items-center justify-between gap-1 text-[10.5px] text-[#494459] tabular-nums"
                          >
                            <span className="font-bold text-[#1F1B2C]">
                              [{row.year} {row.category}] {row.admission}
                            </span>
                            <span>
                              일반고 <strong>{row.generalPct.toFixed(1)}%</strong> · 자사·특목·영재{' '}
                              <strong className="text-[#6350A8]">
                                {row.nonGenCorePct.toFixed(1)}%
                              </strong>
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {stratBadge && (
                    <div className="mt-2 text-[11px] font-bold text-[#4A3B82]">
                      💡 내 유형({HIGH_SCHOOL_LABELS[activeHs].label}) 적용 안내:{' '}
                      <span className="text-[#1F1B2C]">{stratBadge.label}</span>
                    </div>
                  )}

                  <p className="mt-1.5 text-[10px] leading-snug text-[#8C879C]">
                    ※ 대학알리미 공식 공시(수시·정시 포함 전체 신입생 기준) 참고 지표입니다. 교육부 지침상 학과×고교유형별 분리 70%컷은 공식 미공개이며 임의 추정 수치를 제공하지 않습니다.
                  </p>
                </div>
              )}

              {/* Hakjong Self-Diagnosis Checklist (only for 종합) */}
              {target.typeLabel === '종합' && (
                <div className="mt-4 rounded-2xl bg-[#F6F2FF] p-3.5 ring-1 ring-[#DFD6F7]">
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-xs font-extrabold text-[#3F3563]">
                      📋 {HIGH_SCHOOL_LABELS[activeHs].short} 맞춤형 학종 자가진단 체크리스트
                    </div>
                    <span className="rounded-full bg-white px-2 py-0.5 text-[10.5px] font-extrabold text-[#5A4896] ring-1 ring-[#D8CEEF] tabular-nums">
                      {Object.values(hakjongChecks).filter(Boolean).length} / 4 확인
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] leading-snug text-[#5A4F7A]">
                    학종은 내신 70%컷만으로 적정 여부를 판단할 수 없습니다.{' '}
                    <strong>{HIGH_SCHOOL_LABELS[activeHs].label}</strong> 기준 핵심 점검 4가지를 확인해 보세요.
                  </p>
                  <div className="mt-2.5 space-y-1.5">
                    {hsChecklistItems.map((item) => {
                      const checked = !!hakjongChecks[item.id];
                      return (
                        <label
                          key={item.id}
                          className={`flex cursor-pointer items-start gap-2 rounded-xl px-2.5 py-2 text-[11px] leading-snug transition ${
                            checked
                              ? 'bg-white text-[#1F1B2C] ring-1 ring-[#BFAEEB]'
                              : 'bg-white/65 text-[#4E4668] hover:bg-white'
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setHakjongChecks((prev) => ({ ...prev, [item.id]: !prev[item.id] }))
                            }
                            className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-[#6350A8]"
                          />
                          <span className={checked ? 'font-bold' : 'font-medium'}>{item.label}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              )}
            </>
          );
        })()}

        {target.mode === 'jeongsi' && target.sim && (
          <>
            <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl bg-[#F6F5FA] p-3 text-center ring-1 ring-[#E8E6F0]">
              <div>
                <div className="text-[11px] font-semibold text-[#686378]">
                  {target.sim.basis === '입학처80%평균'
                    ? '입학처 80%평균'
                    : target.sim.basis === '70%컷+80%평균보완'
                      ? '70%컷(+80%보완)'
                      : '국수탐 백분위 70%컷'}
                </div>
                <div className="mt-0.5 text-base font-extrabold text-[#1F1B2C] tabular-nums">
                  {fmt(target.sim.avg, 2)}
                </div>
              </div>
              <div>
                <div className="text-[11px] font-semibold text-[#686378]">3개년 추이</div>
                <div className="mt-0.5 text-sm font-extrabold text-[#1F1B2C] tabular-nums">
                  {target.sim.trend}
                </div>
              </div>
              <div>
                <div className="text-[11px] font-semibold text-[#686378]">26학년도 경쟁률</div>
                <div className="mt-0.5 text-base font-extrabold text-[#1F1B2C] tabular-nums">
                  {target.sim.r26 ? `${target.sim.r26.toFixed(2)}:1` : '-'}
                </div>
              </div>
            </div>

            {profile && (() => {
              const effCum = getEffectiveStudentCumPct(profile.grade5, profile.customCumPct);
              const jPrec = evaluateJeongsiPrecision(target.sim!, profile, effCum);
              return (
                <div className="mt-3 rounded-2xl bg-[#F5FBF9] p-3.5 ring-1 ring-[#C3E6DF] space-y-2 text-[11px]">
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="text-xs font-extrabold text-[#1E6F64]">
                      🧮 이 대학 정시 맞춤 환산 · 유불리 분석
                    </span>
                    <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-extrabold text-[#1F1B2C] ring-1 ring-[#C3E6DF]">
                      {target.sim!.metric ?? '표준점수+변표'} · {target.sim!.weights?.label ?? '균등'}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4 text-center tabular-nums">
                    <div className="rounded-xl bg-white p-2 ring-1 ring-[#DFECE9]">
                      <div className="text-[10px] text-[#686378]">내 단순 평균</div>
                      <div className="font-extrabold text-[#1F1B2C]">{jPrec.baseStudentPct.toFixed(1)}</div>
                    </div>
                    <div className="rounded-xl bg-white p-2 ring-1 ring-[#DFECE9]">
                      <div className="text-[10px] text-[#686378]">반영비율 가중</div>
                      <div className="font-extrabold text-[#0E7D70]">
                        {jPrec.weightedStudentPct.toFixed(1)}{' '}
                        <span className="text-[10px]">
                          ({jPrec.subjectDelta >= 0 ? '+' : ''}
                          {jPrec.subjectDelta.toFixed(1)})
                        </span>
                      </div>
                    </div>
                    <div className="rounded-xl bg-white p-2 ring-1 ring-[#DFECE9]">
                      <div className="text-[10px] text-[#686378]">영어·지표·내신</div>
                      <div className="font-extrabold text-[#494459]">
                        {(jPrec.engDelta + jPrec.metricDelta + jPrec.susiDelta) >= 0 ? '+' : ''}
                        {(jPrec.engDelta + jPrec.metricDelta + jPrec.susiDelta).toFixed(1)}p
                      </div>
                    </div>
                    <div className="rounded-xl bg-white p-2 ring-1 ring-[#DFECE9]">
                      <div className="text-[10px] text-[#686378]">최종 환산 차이</div>
                      <div
                        className={`font-extrabold ${
                          (jPrec.diffPct ?? 0) >= 0 ? 'text-[#1D6E5C]' : 'text-[#B53F74]'
                        }`}
                      >
                        {jPrec.diffPct !== null
                          ? `${jPrec.diffPct >= 0 ? '+' : ''}${jPrec.diffPct.toFixed(1)}p`
                          : '-'}
                      </div>
                    </div>
                  </div>

                  <div className="text-[10.5px] leading-snug text-[#494459]">
                    • <strong>적정 판정 기준(상위권 비선형 밀집 반영):</strong>{' '}
                    {jPrec.thresholds.fit.toFixed(1)}p ~ +{jPrec.thresholds.stable.toFixed(1)}p
                    {target.sim!.susiNote2028 && (
                      <span> · <strong>2028 학생부:</strong> {target.sim!.susiNote2028}</span>
                    )}
                  </div>
                  {(target.sim!.kAvg || target.sim!.mAvg || target.sim!.tAvg) && (
                    <div className="text-[10.5px] font-semibold text-[#1E6F64] tabular-nums">
                      • 학과 과거 과목별 70%컷(80%평균): 국어 {target.sim!.kAvg ?? '-'} · 수학{' '}
                      {target.sim!.mAvg ?? '-'} · 탐구 {target.sim!.tAvg ?? '-'}
                      {target.sim!.eAvg ? ` · 영어 ${target.sim!.eAvg}등급` : ''}
                    </div>
                  )}
                </div>
              );
            })()}
          </>
        )}

        {/* 3-Year Raw Records Table */}
        <div className="mt-5">
          <h4 className="text-xs font-extrabold text-[#1F1B2C] flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 text-[#5F5A70]" />
            {target.mode === 'susi'
              ? '최근 3개년(2024~2026학년도) 공식 원천 입결 · 과거 9등급제 기준'
              : '최근 3개년(2024~2026학년도) 공식 원천 입결 · 환산점수 / 국수탐 백분위'}
          </h4>

          {rawLoading ? (
            <div className="mt-2 rounded-2xl bg-[#F6F5FA] py-8 text-center text-xs font-medium text-[#7A748A]">
              원천 상세 데이터를 불러오는 중입니다...
            </div>
          ) : target.mode === 'susi' ? (
            <div className="mt-2 overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
              <table className="w-full min-w-[660px] text-[11.5px] tabular-nums border-collapse">
                <thead>
                  <tr className="bg-[#F3F2F7] text-[#494459] border-b border-[#E6E4EE] whitespace-nowrap">
                    <th className="py-2 px-1.5 text-center font-bold">연도</th>
                    <th className="py-2 px-1.5 text-right font-bold">모집</th>
                    <th className="py-2 px-1.5 text-right font-bold">경쟁률</th>
                    <th className="py-2 px-1.5 text-right font-bold text-[#1E6F64]">실질경쟁</th>
                    <th className="py-2 px-1.5 text-right font-bold">충원(률)</th>
                    <th className="py-2 px-1.5 text-right font-bold text-[#553F99]">최저충족</th>
                    <th className="py-2 px-1.5 text-right font-bold text-[#6350A8]">50%컷</th>
                    <th className="py-2 px-1.5 text-right font-bold text-[#D45D92]">70%컷</th>
                    <th className="py-2 px-1.5 text-right font-bold">평균/최저</th>
                    <th className="py-2 px-1.5 text-right font-bold">환산70%</th>
                    <th className="py-2 px-1.5 text-center font-bold">출처</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFEFF4] whitespace-nowrap">
                  {matchedSusiRows.length === 0 ? (
                    <tr>
                      <td colSpan={11} className="py-5 text-center text-[#938DA3]">
                        일치하는 원천 레코드가 없습니다.
                      </td>
                    </tr>
                  ) : (
                    matchedSusiRows.map((r) => (
                      <tr key={r.id} className="hover:bg-[#F6F5FA]">
                        <td className="py-2 px-1.5 text-center font-extrabold text-[#1F1B2C]">
                          {r.yr}
                        </td>
                        <td className="py-2 px-1.5 text-right text-[#494459]">{fmtInt(r.quota)}</td>
                        <td className="py-2 px-1.5 text-right text-[#494459]">
                          {r.rate !== null ? `${r.rate.toFixed(1)}:1` : '-'}
                        </td>
                        <td className="py-2 px-1.5 text-right font-semibold text-[#1E6F64]">
                          {r.realRate !== null ? `${r.realRate.toFixed(2)}:1` : '-'}
                        </td>
                        <td className="py-2 px-1.5 text-right text-[#494459]">
                          {fmtInt(r.wait)}
                          {r.replRate !== null ? ` (${r.replRate.toFixed(0)}%)` : ''}
                        </td>
                        <td className="py-2 px-1.5 text-right font-semibold text-[#553F99]">
                          {r.minPassRate !== null ? `${r.minPassRate.toFixed(1)}%` : '-'}
                        </td>
                        <td className="py-2 px-1.5 text-right font-semibold text-[#6350A8]">
                          {fmt(r.c50)}
                        </td>
                        <td className="py-2 px-1.5 text-right font-extrabold text-[#D45D92]">
                          {fmt(r.c70)}
                        </td>
                        <td className="py-2 px-1.5 text-right text-[#494459]">
                          {r.cAvg !== null || r.cMin !== null
                            ? `${fmt(r.cAvg)} / ${fmt(r.cMin)}`
                            : '-'}
                        </td>
                        <td className="py-2 px-1.5 text-right text-[#494459]">
                          {fmt(r.sc70, 1)}
                        </td>
                        <td className="py-2 px-1.5 text-center">
                          <span
                            className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                              r.src.includes('입학처')
                                ? 'bg-[#E6F5F2] text-[#1E6F64]'
                                : 'bg-[#F3F2F7] text-[#5F5A70]'
                            }`}
                          >
                            {r.src}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="mt-2 overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
                <table className="w-full min-w-[640px] text-xs tabular-nums border-collapse">
                  <thead>
                    <tr className="bg-[#F3F2F7] text-[#494459] border-b border-[#E6E4EE] whitespace-nowrap">
                      <th className="py-2.5 px-2 text-center font-bold">학년도</th>
                      <th className="py-2.5 px-2 text-right font-bold">모집</th>
                      <th className="py-2.5 px-2 text-right font-bold">경쟁률</th>
                      <th className="py-2.5 px-2 text-right font-bold">충원</th>
                      <th className="py-2.5 px-2 text-right font-bold">환산70%(만점)</th>
                      <th className="py-2.5 px-2 text-right font-bold text-[#22746A]">백분위50%</th>
                      <th className="py-2.5 px-2 text-right font-bold text-[#D45D92]">백분위70%</th>
                      <th className="py-2.5 px-2 text-right font-bold text-[#1E6F64]">80%평균</th>
                      <th className="py-2.5 px-2 text-right font-bold">영어</th>
                      <th className="py-2.5 px-2 text-center font-bold">출처</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFEFF4] whitespace-nowrap">
                    {matchedJeongsiRows.length === 0 ? (
                      <tr>
                        <td colSpan={10} className="py-5 text-center text-[#938DA3]">
                          일치하는 원천 레코드가 없습니다.
                        </td>
                      </tr>
                    ) : (
                      matchedJeongsiRows.map((r) => (
                        <tr key={r.id} className="hover:bg-[#F6F5FA]">
                          <td className="py-2.5 px-2 text-center font-extrabold text-[#1F1B2C]">
                            {r.yr}
                          </td>
                          <td className="py-2.5 px-2 text-right text-[#494459]">{fmtInt(r.quota)}</td>
                          <td className="py-2.5 px-2 text-right text-[#494459]">
                            {r.rate !== null ? `${r.rate.toFixed(2)}:1` : '-'}
                          </td>
                          <td className="py-2.5 px-2 text-right text-[#494459]">{fmtInt(r.wait)}</td>
                          <td className="py-2.5 px-2 text-right font-semibold text-[#1F1B2C]">
                            {r.s70 !== null
                              ? `${r.s70.toFixed(2)}${r.sMax ? ` / ${r.sMax}` : ''}`
                              : '-'}
                          </td>
                          <td className="py-2.5 px-2 text-right font-semibold text-[#22746A]">
                            {fmt(r.p50)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-extrabold text-[#D45D92]">
                            {fmt(r.p70)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-extrabold text-[#1E6F64]">
                            {fmt(r.offAvg)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-[#494459]">
                            {fmt(r.offEng ?? r.eng)}
                          </td>
                          <td className="py-2.5 px-2 text-center">
                            <span
                              className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                                r.src.includes('입학처')
                                  ? 'bg-[#E6F5F2] text-[#1E6F64]'
                                  : 'bg-[#F3F2F7] text-[#5F5A70]'
                              }`}
                            >
                              {r.src}
                            </span>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {/* Dedicated Subject-Level CSAT Percentile Table */}
              {subjectRows.length > 0 && (
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-1">
                    <h4 className="text-xs font-extrabold text-[#1F1B2C]">
                      과목별 수능 백분위 상세 (국어 · 수학 · 탐구 · 영어 · 표준편차)
                    </h4>
                    <span className="text-[10.5px] font-semibold text-[#7A748A]">
                      기준별(어디가 70%컷 vs 입학처 80%평균) 분리 표기
                    </span>
                  </div>
                  <div className="mt-2 overflow-x-auto rounded-2xl ring-1 ring-[#E6E4EE]">
                    <table className="w-full min-w-[560px] text-[11.5px] tabular-nums border-collapse">
                      <thead>
                        <tr className="bg-[#F3F2F7] text-[#494459] border-b border-[#E6E4EE] whitespace-nowrap">
                          <th className="py-2 px-2 text-center font-bold">학년도</th>
                          <th className="py-2 px-2 text-left font-bold">발표 기준</th>
                          <th className="py-2 px-2 text-right font-bold">국어</th>
                          <th className="py-2 px-2 text-right font-bold">수학</th>
                          <th className="py-2 px-2 text-right font-bold">탐구</th>
                          <th className="py-2 px-2 text-right font-bold text-[#1F1B2C]">평균</th>
                          <th className="py-2 px-2 text-right font-bold">영어(등급)</th>
                          <th className="py-2 px-2 text-right font-bold">표준편차</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#EFEFF4] whitespace-nowrap">
                        {subjectRows.map((sr) => (
                          <tr key={sr.key} className="hover:bg-[#F6F5FA]">
                            <td className="py-2 px-2 text-center font-extrabold text-[#1F1B2C]">
                              {sr.yr}
                            </td>
                            <td className="py-2 px-2">
                              <span
                                className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${sr.badgeCls}`}
                              >
                                {sr.basis}
                              </span>
                            </td>
                            <td className="py-2 px-2 text-right font-semibold text-[#1F1B2C]">
                              {fmt(sr.kor)}
                            </td>
                            <td className="py-2 px-2 text-right font-semibold text-[#1F1B2C]">
                              {fmt(sr.math)}
                            </td>
                            <td className="py-2 px-2 text-right font-semibold text-[#1F1B2C]">
                              {fmt(sr.tam)}
                            </td>
                            <td className="py-2 px-2 text-right font-extrabold text-[#1E6F64]">
                              {fmt(sr.avg)}
                            </td>
                            <td className="py-2 px-2 text-right text-[#494459]">
                              {fmt(sr.eng)}
                            </td>
                            <td className="py-2 px-2 text-right font-semibold text-[#494459]">
                              {sr.stdDev !== null ? `±${sr.stdDev.toFixed(2)}` : '-'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Std Dev Tightness Callout */}
              {latestStdRow && latestStdRow.offStd !== null && (
                <div className="rounded-2xl bg-[#E6F5F2] p-3 text-xs text-[#1E6F64] ring-1 ring-[#C3E6DF]">
                  <span className="font-extrabold">
                    합격자 성적 밀집도 ({latestStdRow.yr}학년도 표준편차 ±
                    {latestStdRow.offStd.toFixed(2)}):{' '}
                  </span>
                  <span className="font-semibold text-[#1F1B2C]">
                    {latestStdRow.offStd <= 1.0
                      ? '합격자 백분위가 매우 촘촘하게 몰려 있어 커트라인 0.5~1점 차이가 합불을 가르는 구간입니다.'
                      : latestStdRow.offStd <= 2.0
                        ? '일반적인 합격 분포입니다. 과목별 유불리(국·수·탐 반영비율) 점검이 유효합니다.'
                        : '합격자 간 점수 편차가 상대적으로 큰 학과로, 반영비율이 유리한 영역이 있다면 소신 지원을 검토할 수 있습니다.'}
                  </span>
                </div>
              )}
            </div>
          )}
        </div>

        {/* University-Specific Deep Extra Data (Sheet 7) */}
        {deptExtra &&
          (Object.keys(deptExtra.mathRatios).length > 0 ||
            Object.keys(deptExtra.tamguRatios).length > 0 ||
            deptExtra.quota2027.length > 0) && (
            <div className="mt-5 rounded-2xl bg-[#FAF9FC] p-4 ring-1 ring-[#E6E4EE] space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-extrabold text-[#1F1B2C]">
                  {target.univ} 고유 심화 통계 (선택과목 응시비율 · 2027 예고)
                </h4>
                <span className="rounded-full bg-[#E6F5F2] px-2 py-0.5 text-[10px] font-bold text-[#1E6F64]">
                  입학처 공식
                </span>
              </div>
              {renderRatioBars('수학 선택과목 비율 (%)', deptExtra.mathRatios)}
              {renderRatioBars('탐구 선택과목 비율 (%)', deptExtra.tamguRatios)}
              {deptExtra.quota2027.length > 0 && (
                <div className="space-y-1.5 pt-1">
                  <div className="text-[11px] font-extrabold text-[#494459]">
                    2027학년도 모집인원 예고
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {deptExtra.quota2027.map((q, idx) => (
                      <span
                        key={`${q.adm}-${idx}`}
                        className="rounded-lg bg-white px-2.5 py-1 text-[11px] font-bold text-[#1F1B2C] ring-1 ring-[#E6E4EE] tabular-nums"
                      >
                        {q.adm || q.gubun}: {q.val}명
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

        {/* Linked 2028 University Reform Highlights — Flat neutral */}
        {reformItem && (
          <div className="mt-5 rounded-2xl bg-[#F6F5FA] p-4 ring-1 ring-[#E6E4EE]">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-extrabold text-[#1F1B2C] flex items-center gap-1.5">
                <Landmark className="h-3.5 w-3.5 text-[#5F5A70]" />
                {target.univ} · 2028 대입개편(현 고1 적용) 핵심 체크!
              </h4>
              <Sparkles className="h-3.5 w-3.5 text-[#D45D92]" />
            </div>

            <div className="mt-2.5 space-y-2 text-xs leading-relaxed text-[#494459]">
              {target.mode === 'susi' ? (
                <>
                  <div>
                    <span className="font-bold text-[#1F1B2C]">• 학생부교과: </span>
                    {reformItem.수시_교과전형_5등급제반영및정성평가여부}
                  </div>
                  <div>
                    <span className="font-bold text-[#1F1B2C]">• 학종·논술 변화: </span>
                    {reformItem['수시_학종_주요변화(면접/수능최저등)']}
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <span className="font-bold text-[#1F1B2C]">• 정시 학생부 반영: </span>
                    {reformItem.정시_학생부반영여부및비율}
                  </div>
                  <div>
                    <span className="font-bold text-[#1F1B2C]">• 통합수능 영역 반영: </span>
                    {reformItem.정시_통합수능_영역별반영특징}
                  </div>
                </>
              )}
              <div className="rounded-xl bg-white p-2.5 ring-1 ring-[#E6E4EE]">
                <span className="font-extrabold text-[#D45D92]">✦ 현 고1(2029학년도 입학) 준비 포인트: </span>
                <span className="font-medium text-[#1F1B2C]">
                  {reformItem['2029학년도_현고1_준비포인트']}
                </span>
              </div>
            </div>

            {reformItem.출처URL_및_발표시점.includes('http') && (
              <div className="mt-2 text-right">
                <a
                  href={
                    reformItem.출처URL_및_발표시점
                      .split('|')
                      .map((s) => s.trim())
                      .find((s) => s.startsWith('http')) || '#'
                  }
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-[#1F1B2C] hover:underline"
                >
                  입학처 공식 공지 바로가기
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
