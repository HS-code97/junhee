import React from 'react';
import { Compass, Download, Info, HelpCircle } from 'lucide-react';
import { EXCEL_DOWNLOAD_FILENAME, EXCEL_DOWNLOAD_URL } from '../lib/simulatorEngine';

export type ActiveTab = 'sim' | 'susi' | 'jeongsi' | 'reform';

interface HeaderProps {
  activeTab: ActiveTab;
  onSelectTab: (tab: ActiveTab) => void;
  onOpenGuide: () => void;
  onOpenDedication: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  activeTab,
  onSelectTab,
  onOpenGuide,
  onOpenDedication,
}) => {
  const navItems: Array<{ id: ActiveTab; label: string }> = [
    { id: 'sim', label: '2029 맞춤판정' },
    { id: 'susi', label: '수시 DB' },
    { id: 'jeongsi', label: '정시 DB' },
    { id: 'reform', label: '대학별 가이드' },
  ];

  return (
    <header className="glass-bar sticky top-0 z-30 border-b border-[#E6E4EE] pt-safe">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-2.5">
        {/* Brand */}
        <button
          type="button"
          onClick={() => onSelectTab('sim')}
          className="flex min-w-0 items-center gap-2.5 text-left group"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#E4DBFA] text-[#1F1B2C] transition group-active:scale-95">
            <Compass className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="truncate text-[15px] font-extrabold tracking-tight text-[#1F1B2C] whitespace-nowrap">
                2029 대입 나침반
              </span>
              <span className="hidden sm:inline-block rounded-full bg-[#F3F2F7] px-2 py-0.5 text-[10px] font-bold text-[#5F5A70] whitespace-nowrap">
                현 고1·2029 입학
              </span>
            </div>
            <p className="truncate text-[11px] font-medium text-[#7A748A] whitespace-nowrap">
              수도권 22개교 · 5등급제·통합수능 맞춤 DB
            </p>
          </div>
        </button>

        {/* Desktop Center Tabs — High-contrast solid active tab */}
        <nav className="hidden md:flex items-center gap-1 rounded-2xl bg-[#F2F1F7] p-1">
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectTab(item.id)}
              className={`rounded-xl px-3.5 py-1.5 text-xs font-bold transition ${
                activeTab === item.id
                  ? 'bg-[#1F1B2C] text-white shadow-xs'
                  : 'text-[#5F5A70] hover:text-[#1F1B2C]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>

        {/* Right Actions — Restrained clean neutral pills */}
        <div className="flex shrink-0 items-center gap-1.5">
          <a
            href={EXCEL_DOWNLOAD_URL}
            download={EXCEL_DOWNLOAD_FILENAME}
            title="7시트 완성형 원본 엑셀(.xlsx) 내려받기"
            className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-[#E6F5F2] px-2.5 py-1.5 text-xs font-bold text-[#1E6F64] whitespace-nowrap ring-1 ring-[#C3E6DF] transition hover:bg-[#D6EFEA] active:scale-95"
          >
            <Download className="h-3.5 w-3.5 shrink-0 text-[#22746A]" />
            <span className="hidden sm:inline">원본 엑셀</span>
            <span className="sm:hidden">엑셀</span>
          </a>

          <button
            type="button"
            onClick={onOpenDedication}
            title="적용 대상 및 데이터 기준 안내"
            aria-label="적용 대상 및 데이터 기준 안내 열기"
            className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[#F3F2F7] text-[#5F5A70] ring-1 ring-[#E4E2EC] transition hover:bg-[#EAE8F2] hover:text-[#1F1B2C] active:scale-95"
          >
            <Info className="h-4 w-4" />
          </button>

          <button
            type="button"
            onClick={onOpenGuide}
            title="사용법 가이드 다시 보기"
            className="inline-flex items-center gap-1 rounded-xl bg-[#F3F2F7] px-2.5 py-1.5 text-xs font-bold text-[#494459] ring-1 ring-[#E4E2EC] transition hover:bg-[#EAE8F2] active:scale-95"
          >
            <HelpCircle className="h-3.5 w-3.5 text-[#5F5A70]" />
            <span className="hidden sm:inline">사용법</span>
          </button>
        </div>
      </div>
    </header>
  );
};
