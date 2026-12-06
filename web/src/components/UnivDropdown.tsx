import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Building2, Check, ChevronDown, Search, X } from 'lucide-react';

interface UnivDropdownProps {
  universities: string[];
  value: string;
  onChange: (univ: string) => void;
  counts?: Record<string, number>;
  totalCount?: number;
  tone?: 'lavender' | 'sky';
}

export const UnivDropdown: React.FC<UnivDropdownProps> = ({
  universities,
  value,
  onChange,
  counts,
  totalCount,
}) => {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const containerRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  const filteredUniversities = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return universities;
    return universities.filter((u) => u.toLowerCase().includes(q));
  }, [universities, search]);

  const isSelected = value !== '전체';
  const displayLabel = !isSelected
    ? '대학교: 전체'
    : value.startsWith('GROUP:')
    ? `${value.replace('GROUP:', '')} 전체`
    : value;

  const handleSelect = (univ: string) => {
    onChange(univ);
    setOpen(false);
    setSearch('');
  };

  return (
    <div ref={containerRef} className="relative inline-block text-left">
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => {
          setOpen((v) => !v);
          setSearch('');
        }}
        className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold ring-1 transition active:scale-[0.98] ${
          isSelected
            ? 'bg-[#1F1B2C] text-white ring-[#1F1B2C]'
            : 'bg-[#F3F2F7] text-[#494459] ring-[#E4E2EC] hover:bg-[#EAE8F2]'
        }`}
      >
        <Building2 className="h-3.5 w-3.5 shrink-0 opacity-85" />
        <span className="max-w-[125px] truncate">
          {displayLabel}
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 shrink-0 transition-transform duration-200 ${
            open ? 'rotate-180' : ''
          }`}
        />
      </button>

      {open && (
        <div
          role="listbox"
          aria-label="대학교 선택"
          className="absolute left-0 z-40 mt-2 w-60 origin-top-left rounded-2xl bg-white p-2 shadow-[0_14px_32px_-10px_rgba(31,27,44,0.22)] ring-1 ring-[#E4E2EC] animate-pop-in"
        >
          {/* Quick filter inside dropdown */}
          <div className="relative mb-1.5">
            <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-[#938DA3]" />
            <input
              ref={inputRef}
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="대학명 빠른 찾기..."
              className="h-8 w-full rounded-xl bg-[#F6F5FA] pr-7 pl-8 text-xs font-semibold text-[#1F1B2C] placeholder:font-normal placeholder:text-[#938DA3] ring-1 ring-[#E6E4EE] focus:bg-white focus:ring-2 focus:ring-[#1F1B2C] focus:outline-none"
            />
            {search && (
              <button
                type="button"
                aria-label="대학 검색어 지우기"
                onClick={() => setSearch('')}
                className="absolute top-1/2 right-2 -translate-y-1/2 text-[#938DA3] hover:text-[#1F1B2C]"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* Quick university group pills */}
          {!search.trim() && (
            <div className="mb-1.5 grid grid-cols-3 gap-1">
              {[
                { key: 'GROUP:수도권', label: '수도권 22' },
                { key: 'GROUP:거점국립', label: '거점국립 10' },
                { key: 'GROUP:교대·교원', label: '교대·교원 11' },
              ].map((g) => (
                <button
                  key={g.key}
                  type="button"
                  onClick={() => handleSelect(g.key)}
                  className={`rounded-lg px-1.5 py-1 text-[10.5px] font-bold transition whitespace-nowrap ${
                    value === g.key
                      ? 'bg-[#1F1B2C] text-white'
                      : 'bg-[#F3F2F7] text-[#494459] hover:bg-[#E7E4F3]'
                  }`}
                >
                  {g.label}
                </button>
              ))}
            </div>
          )}

          {/* Scrollable university list */}
          <div className="max-h-60 overflow-y-auto soft-scrollbar space-y-0.5 pr-0.5">
            {!search.trim() && (
              <button
                type="button"
                role="option"
                aria-selected={value === '전체'}
                onClick={() => handleSelect('전체')}
                className={`flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs font-bold transition ${
                  value === '전체'
                    ? 'bg-[#1F1B2C] text-white'
                    : 'text-[#3F3A4F] hover:bg-[#F3F2F7]'
                }`}
              >
                <span>전체 대학 ({universities.length}개교)</span>
                <span className="flex items-center gap-1.5">
                  {totalCount !== undefined && (
                    <span
                      className={`text-[10.5px] font-semibold tabular-nums ${
                        value === '전체' ? 'text-white/75' : 'text-[#8C879C]'
                      }`}
                    >
                      {totalCount.toLocaleString()}
                    </span>
                  )}
                  {value === '전체' && <Check className="h-3.5 w-3.5 text-white" />}
                </span>
              </button>
            )}

            {filteredUniversities.length === 0 ? (
              <div className="py-5 text-center text-xs text-[#938DA3]">
                일치하는 대학이 없어요
              </div>
            ) : (
              filteredUniversities.map((u) => {
                const selected = value === u;
                const cnt = counts?.[u];
                return (
                  <button
                    key={u}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    onClick={() => handleSelect(u)}
                    className={`flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs font-bold transition ${
                      selected
                        ? 'bg-[#1F1B2C] text-white'
                        : 'text-[#3F3A4F] hover:bg-[#F3F2F7]'
                    }`}
                  >
                    <span className="truncate">{u}</span>
                    <span className="flex items-center gap-1.5 shrink-0">
                      {cnt !== undefined && (
                        <span
                          className={`text-[10.5px] font-semibold tabular-nums ${
                            selected ? 'text-white/75' : 'text-[#8C879C]'
                          }`}
                        >
                          {cnt.toLocaleString()}
                        </span>
                      )}
                      {selected && <Check className="h-3.5 w-3.5 text-white" />}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};
