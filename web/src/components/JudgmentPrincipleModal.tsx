import React from 'react';
import {
  X,
  BookOpenCheck,
  AlertTriangle,
  Scale,
  Layers,
  CheckCircle2,
  ShieldCheck,
} from 'lucide-react';

interface JudgmentPrincipleModalProps {
  open: boolean;
  onClose: () => void;
}

export const JudgmentPrincipleModal: React.FC<JudgmentPrincipleModalProps> = ({
  open,
  onClose,
}) => {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#1F1B2C]/45 p-0 sm:p-4 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="glass-sheet flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-t-[28px] sm:rounded-[28px] ring-1 ring-[#E6E4EE] animate-sheet-up"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#EFEFF4] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#E4DBFA] text-[#4A3B82]">
              <BookOpenCheck className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-[15px] font-extrabold text-[#1F1B2C]">
                수시·정시 판정 원칙 및 설계 배경
              </h2>
              <p className="text-[11px] font-medium text-[#7A748A]">
                왜 ‘수시·교과 / 수시·종합 / 정시’를 나누고, 학종에는 ‘적정’을 붙이지 않았을까요?
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#F3F2F7] text-[#5F5A70] hover:bg-[#EAE8F2] hover:text-[#1F1B2C]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 space-y-5 overflow-y-auto soft-scrollbar px-5 py-4 text-xs leading-relaxed text-[#494459]">
          {/* Section 1: Problem Discovery */}
          <section className="rounded-2xl bg-[#FDF5E4] p-4 ring-1 ring-[#F2D7A4]">
            <div className="flex items-center gap-1.5 text-[13px] font-extrabold text-[#7D4F09]">
              <AlertTriangle className="h-4 w-4 shrink-0 text-[#C9851C]" />
              1. 우리가 발견한 ‘단순 내신 판정’의 모순
            </div>
            <p className="mt-2 text-[#5D4316]">
              초기 버전에서는 과거 9등급제 70%컷을 상위 누적(%)으로 바꾼 뒤, 모든 수시 전형에 일괄적으로{' '}
              <strong>‘안정 · 적정 · 소신 · 상향’</strong>을 붙였습니다. 그러자{' '}
              <strong>상위 12.6%(2.54등급)</strong> 기준으로{' '}
              <strong>연세대 중어중문학과(학생부종합 · 활동우수형)</strong>와{' '}
              <strong>건국대 문화콘텐츠학과(학생부종합 · KU자기추천)</strong>가 똑같이{' '}
              <strong>‘적정(0.0%p)’</strong>으로 나란히 뜨는 심각한 착시가 발생했습니다.
            </p>
            <p className="mt-1.5 text-[#5D4316]">
              정시(전국 상위 12.6%)로는 연세대 진학이 불가능한데, 수시 화면만 보고 일반고 수험생·학부모가
              “연세대가 적정”이라고 오해할 위험이 크다고 판단해, 대교협 ‘어디가’ 가이드와 주요 대학
              학생부종합전형 공동연구 안내서를 검토한 뒤 판정 구조를 전면 개편했습니다.
            </p>
          </section>

          {/* Section 2: 3 Structural Reasons */}
          <section className="space-y-2.5">
            <div className="flex items-center gap-1.5 text-[13px] font-extrabold text-[#1F1B2C]">
              <Scale className="h-4 w-4 text-[#6350A8]" />
              2. 한국 수시 입시의 3가지 특수성과 반영 원칙
            </div>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
                <div className="text-[11.5px] font-extrabold text-[#1F1B2C]">
                  ① 모집단·지역 자격이 다릅니다
                </div>
                <p className="mt-1 text-[11px] text-[#5F5A70]">
                  정시 백분위는 <strong>전국 응시자</strong> 기준이지만, 수시 내신 상위 %는{' '}
                  <strong>소속 고교 1개교 내부</strong> 석차입니다. 또한 지방대육성법상 <strong>고교 소재 17개 시·도</strong>가 맞지 않는 타 권역 지역인재전형과 특수자격 전형은 자동 제외합니다.
                </p>
              </div>
              <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
                <div className="text-[11.5px] font-extrabold text-[#1F1B2C]">
                  ② 교과도 정량 vs 정성혼합 분리
                </div>
                <p className="mt-1 text-[11px] text-[#5F5A70]">
                  2028 개편으로 교과전형도 한양대(40%)·서울시립대(40%) 등 서류평가 반영 대학이 급증했습니다. 순수 정량(서류 0%)과 교과+서류 혼합형, <strong>2028 수능최저 충족 여부</strong>를 분리 반영합니다.
                </p>
              </div>
              <div className="rounded-2xl bg-[#F6F5FA] p-3 ring-1 ring-[#E8E6F0]">
                <div className="text-[11.5px] font-extrabold text-[#1F1B2C]">
                  ③ 정시 백분위 ≠ 단순 상위 %
                </div>
                <p className="mt-1 text-[11px] text-[#5F5A70]">
                  수능 백분위는 동점자 중간 순위로 산출되어 구간 밀집도가 다릅니다. <strong>표준점수(+변표) vs 백분위 대학</strong>, 영역별 반영비율, 영어 감점, 2028 정시 학생부 반영을 통합 환산합니다.
                </p>
              </div>
            </div>
          </section>

          {/* Section 3: Exact Criteria Table */}
          <section className="space-y-2.5">
            <div className="flex items-center gap-1.5 text-[13px] font-extrabold text-[#1F1B2C]">
              <Layers className="h-4 w-4 text-[#D45D92]" />
              3. 전형별 판정·분류 기준이 산출되는 과정
            </div>

            <div className="overflow-hidden rounded-2xl ring-1 ring-[#E6E4EE]">
              <table className="w-full text-left text-[11px]">
                <thead className="bg-[#F2F1F7] text-[#1F1B2C]">
                  <tr>
                    <th className="px-3 py-2 font-extrabold">모드 구분</th>
                    <th className="px-3 py-2 font-extrabold">사용 라벨</th>
                    <th className="px-3 py-2 font-extrabold">산출 기준 및 안전장치</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFEFF4] bg-white">
                  <tr>
                    <td className="px-3 py-2.5 font-extrabold text-[#C23B76] whitespace-nowrap">
                      수시 · 교과
                    </td>
                    <td className="px-3 py-2.5 font-bold text-[#1F1B2C]">
                      안정 · 적정 · 소신
                      <div className="text-[10px] font-medium text-[#7A748A]">+ 단년도 참고 (상향 제외)</div>
                    </td>
                    <td className="px-3 py-2.5 text-[#5F5A70]">
                      교내 추정 상위% 대비 70%컷 차이 + <strong>학과별 동적 판정폭</strong>
                      <br />
                      • 최상위권(상위 4.5%↓)은 촘촘한 폭(0.65배), 중위·고충원 학과는 실측 분포 반영
                      <br />
                      • <strong>교과+서류 혼합(10~40%)</strong>은 고교유형/학업수준·수능학력 보완 반영, <strong>수능최저 미달 위험</strong> 시 안정 배제
                      <br />• <strong>상향</strong>은 과다 추천 방지를 위해 제외, <strong>1개년 표본</strong>은 <code>단년도 참고</code>로 분리
                    </td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2.5 font-extrabold text-[#5A4896] whitespace-nowrap">
                      수시 · 종합
                      <div className="text-[10px] font-medium text-[#7A748A]">(학종)</div>
                    </td>
                    <td className="px-3 py-2.5 font-bold text-[#1F1B2C]">
                      내신 여유 구간 · 70%컷 부근
                      <div className="text-[10px] font-semibold text-[#A23567]">
                        ※ 안정·적정 라벨 미사용 (내신 열세 구간 제외)
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-[#5F5A70]">
                      내신 숫자만으로 합격을 단정하지 않고 <strong>고교유형 4분류 + 학업수준 맞춤 해석</strong> 제공
                      <br />• <strong>3중 실증 보정(일반고):</strong> 대학알리미 실측 자사·특목·영재 비율과 50↔70컷 분포폭에 따라 <strong>0 / -1.5 / -3.0 / -4.5%p</strong> 차등(학력우수 일반고는 35% 완화)
                      <br />• <strong>자사고·외고·과고:</strong> 원수치 + <strong>2028 서울대 지균 지원배제·외고 자연계 교차·과고 의약학 주의</strong> 안내
                    </td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2.5 font-extrabold text-[#0E7D70] whitespace-nowrap">
                      정시
                    </td>
                    <td className="px-3 py-2.5 font-bold text-[#1F1B2C]">
                      안정 · 적정 · 소신
                      <div className="text-[10px] font-medium text-[#7A748A]">(대학별 가중 환산 · 상향 제외)</div>
                    </td>
                    <td className="px-3 py-2.5 text-[#5F5A70]">
                      대학·계열별 <strong>국·수·탐 가중 백분위 + 영어 감점 + 표점/백분위 유불리 + 2028 정시 학생부%</strong> 반영
                      <br />• <strong>표점 비선형 환산 · 보수 판정:</strong> 표준점수 대학은 z-score 공간 비선형 환산 + 단일연도 +0.4p 마진 적용. 95.0↑ 최상위권은 적정(+0.3~+1.3p, 70%컷 동점은 소신), 92~95(+0.1~+1.4p), 85~92(-0.2~+1.6p), 85↓(-0.5~+1.8p)
                      <br />• <strong>표점(+변표) vs 백분위:</strong> 불수능 고득점은 표점 대학이, 동점자 방어는 백분위 대학이 유리
                    </td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2.5 font-extrabold text-[#7A748A] whitespace-nowrap">
                      논술전형
                    </td>
                    <td className="px-3 py-2.5 font-bold text-[#7A748A]">비교 탭 제외</td>
                    <td className="px-3 py-2.5 text-[#5F5A70]">
                      내신 70%컷으로 논술 합불을 판정하는 것은 무의미하므로 비교 탭에서 제외하고{' '}
                      <strong>수시 DB</strong> 탭에서만 원천 입결을 조회합니다.
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          {/* Section 4: Data Normalization Log */}
          <section className="rounded-2xl bg-[#E8F6F1] p-3.5 ring-1 ring-[#BEE4D7]">
            <div className="flex items-center gap-1.5 text-[12.5px] font-extrabold text-[#1D6E5C]">
              <ShieldCheck className="h-4 w-4 shrink-0 text-[#2E9982]" />
              4. 데이터 신뢰도 검증 및 정규화 이력
            </div>
            <ul className="mt-1.5 space-y-1 text-[11px] text-[#24594C]">
              <li className="flex items-start gap-1.5">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2E9982]" />
                <span>
                  <strong>연도별 전형명 표기 정규화 (엑셀·웹 공통):</strong> 고려대(<code>-</code> vs <code>:</code>), 중앙대(<code>전형</code> 접미사), 한국외대(중복 괄호), 서울과기대(<code>학생부교과/종합</code> 접두사)의 연도별 표기 차이를 통합해 끊겨 있던 3개년 추적을 복구하고, 다운로드용 엑셀 파일에도 동일하게 반영했습니다.
                </span>
              </li>
              <li className="flex items-start gap-1.5">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2E9982]" />
                <span>
                  <strong>실제 표본 연도 수 투명 공개:</strong> 3개년이 모두 없는 신설·개편 전형은 ‘3개년 평균’ 대신 <code>2개년 평균</code> / <code>단년도 70%컷</code>으로 있는 그대로 표기합니다.
                </span>
              </li>
            </ul>
          </section>
        </div>

        {/* Footer */}
        <div className="border-t border-[#EFEFF4] px-5 py-3 flex flex-wrap items-center justify-between gap-2">
          <a
            href={`${import.meta.env.BASE_URL}logic.html`}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#EFEBFB] px-3.5 py-2 text-xs font-extrabold text-[#4A3B82] ring-1 ring-[#D8CEEF] transition hover:bg-[#E4DBFA]"
          >
            <BookOpenCheck className="h-3.5 w-3.5 text-[#6350A8]" />
            전체 수식 · 대학별 기준 · 실시간 판정 절차 웹페이지 열기 →
          </a>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl bg-[#1F1B2C] px-5 py-2 text-xs font-extrabold text-white transition hover:bg-[#312B44] active:scale-95"
          >
            확인했어요
          </button>
        </div>
      </div>
    </div>
  );
};
