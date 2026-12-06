import React from 'react';
import { X, Info, Download, ShieldCheck, Sparkles } from 'lucide-react';
import { EXCEL_DOWNLOAD_FILENAME, EXCEL_DOWNLOAD_URL } from '../lib/simulatorEngine';

interface DedicationModalProps {
  open: boolean;
  onClose: () => void;
}

export const DedicationModal: React.FC<DedicationModalProps> = ({ open, onClose }) => {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#1F1B2C]/35 p-0 sm:p-4 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="glass-sheet w-full max-w-md rounded-t-[28px] sm:rounded-[28px] p-6 ring-1 ring-[#E6E4EE] animate-sheet-up"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mx-auto mb-3 h-1.5 w-11 rounded-full bg-[#D6D3E0] sm:hidden" />

        <div className="flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F3F2F7] px-3 py-1 text-xs font-bold text-[#494459]">
            <Info className="h-3.5 w-3.5 text-[#5F5A70]" />
            적용 대상 및 데이터 안내
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="rounded-full bg-[#F3F2F7] p-1.5 text-[#5F5A70] hover:bg-[#EAE8F2]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-3">
          <h3 className="text-xl font-extrabold tracking-tight text-[#1F1B2C]">
            현 고1(2029학년도 입학 예정) 맞춤 시뮬레이터
          </h3>
          <div className="rounded-2xl bg-[#F6F5FA] p-4 text-[13.5px] leading-relaxed text-[#494459] ring-1 ring-[#E8E6F0] space-y-2.5">
            <p>
              본 서비스는 <strong>2028 대입개편(내신 5등급제 · 통합형 수능)</strong>이 처음 전면 적용되는 <strong>현 고등학교 1학년 학생(2029학년도 대학 입학 예정)</strong>을 기준으로 설계되었습니다.
            </p>
            <p>
              과거 9등급제 입결(2024~2026학년도)을 <strong>상위 누적 백분위(%)</strong> 기준으로 5등급제와 연결하여 대략적인 지원 권역(안정·적정·소신·상향)을 가늠하는 참고 도구입니다.
            </p>
          </div>
        </div>

        {/* Verified Data Info */}
        <div className="mt-4 rounded-2xl bg-[#F6F5FA] p-3.5 text-xs text-[#5F5A70] ring-1 ring-[#E8E6F0] space-y-1.5">
          <div className="flex items-center gap-1.5 font-bold text-[#1F1B2C]">
            <ShieldCheck className="h-4 w-4 text-[#5F5A70]" />
            수록 데이터 기준 및 원본 엑셀 안내
          </div>
          <p className="leading-relaxed">
            전국 주요 42개교(수도권 22개교 · 지방 거점국립대 9개교 · 전국 교대 10개교 · 한국교원대) 본캠퍼스 정원 내 일반·지역인재전형 기준, 각 대학 입학처 공식 자료(1순위) 및 대입정보포털 어디가(adiga.kr, 2순위 보완)의 2024~2026학년도 수시·정시 공식 입결과 대학별 고유 심화 DB, 2028 시행계획을 한데 담았습니다.
          </p>
        </div>

        <div className="mt-4 flex flex-col gap-2">
          <a
            href={EXCEL_DOWNLOAD_URL}
            download={EXCEL_DOWNLOAD_FILENAME}
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-[#1F1B2C] py-3.5 text-sm font-bold text-white transition hover:bg-[#312B44] active:scale-[0.99]"
          >
            <Download className="h-4 w-4" />
            원본 7시트 통합 엑셀(.xlsx) 내려받기
          </a>
          <button
            type="button"
            onClick={onClose}
            className="flex w-full items-center justify-center gap-1.5 rounded-2xl bg-[#F3F2F7] py-3 text-xs font-bold text-[#494459] ring-1 ring-[#E4E2EC] hover:bg-[#EAE8F2]"
          >
            <Sparkles className="h-3.5 w-3.5 text-[#D45D92]" />
            시뮬레이터로 돌아가기
          </button>
        </div>
      </div>
    </div>
  );
};
