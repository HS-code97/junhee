import React, { useEffect, useState } from 'react';
import { UNIV_THEMES } from '../lib/simulatorEngine';

export type UnivLogoSize = 'xs' | 'sm' | 'md' | 'lg';

interface UnivLogoProps {
  univ: string;
  size?: UnivLogoSize;
  className?: string;
}

const SIZE_CLASSES: Record<UnivLogoSize, { box: string; pad: string; svg: string; text: string }> = {
  xs: { box: 'h-5 w-5 rounded-md', pad: 'p-0.5', svg: 'h-3.5 w-3.5', text: 'text-[10px]' },
  sm: { box: 'h-7 w-7 rounded-[9px]', pad: 'p-0.5', svg: 'h-4 w-4', text: 'text-[11px]' },
  md: { box: 'h-9 w-9 rounded-[11px]', pad: 'p-1', svg: 'h-[19px] w-[19px]', text: 'text-xs' },
  lg: { box: 'h-11 w-11 rounded-2xl', pad: 'p-1', svg: 'h-6 w-6', text: 'text-sm' },
};

function renderUnivSymbol(univ: string, svgClass: string, shortMark: string, textClass: string) {
  const common = {
    viewBox: '0 0 24 24',
    fill: 'none',
    className: `${svgClass} text-white`,
    'aria-hidden': true as const,
  };

  switch (univ) {
    // 서울대: 정문 '샤' 심볼
    case '서울대':
      return (
        <svg {...common}>
          <path
            d="M4.5 6.5h15M7.5 6.5v11.5M16.5 6.5v11.5M7.5 11.5l9-2.5M5 18h14"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 연세대: 방패 + Y 심볼
    case '연세대':
      return (
        <svg {...common}>
          <path
            d="M12 3.5L5.5 6v5.8c0 4.3 2.8 7.5 6.5 8.7 3.7-1.2 6.5-4.4 6.5-8.7V6L12 3.5z"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinejoin="round"
          />
          <path
            d="M8.8 8.6L12 12.2m3.2-3.6L12 12.2v4.3"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 고려대: 크림슨 방패 + K/호랑이 각진 엠블럼
    case '고려대':
      return (
        <svg {...common}>
          <path
            d="M5.5 5.5h13v6.3c0 4.2-2.7 7.3-6.5 8.7-3.8-1.4-6.5-4.5-6.5-8.7V5.5z"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinejoin="round"
          />
          <path
            d="M9.5 8.5v7M14.8 8.5l-4.3 3.5 4.5 3.5"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 서강대: 알바트로스 날개 + S
    case '서강대':
      return (
        <svg {...common}>
          <path
            d="M4 9.5c2.8-2.5 5.6-2.5 8 0 2.4-2.5 5.2-2.5 8 0"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <path
            d="M15.2 12.5c0-1.2-1.4-2-3.2-2s-3.2.8-3.2 2c0 1.3 1.4 1.8 3.2 2.1 1.8.3 3.2.8 3.2 2.2 0 1.2-1.4 2-3.2 2s-3.2-.8-3.2-2"
            stroke="currentColor"
            strokeWidth="1.95"
            strokeLinecap="round"
          />
        </svg>
      );

    // 성균관대: 은행잎 실루엣
    case '성균관대':
      return (
        <svg {...common}>
          <path
            d="M12 19.5v-4.5M12 15c-5.2 0-7.5-3.4-7.5-7 2.8-.6 5.2.3 7.5 2.4 2.3-2.1 4.7-3 7.5-2.4 0 3.6-2.3 7-7.5 7z"
            fill="currentColor"
            fillOpacity="0.22"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinejoin="round"
          />
          <path
            d="M12 10.4V5.5"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinecap="round"
          />
        </svg>
      );

    // 한양대: 육각 방패 + H 사자 크라운
    case '한양대':
      return (
        <svg {...common}>
          <path
            d="M12 3.5l6.8 3.8v9.4L12 20.5l-6.8-3.8V7.3L12 3.5z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
          <path
            d="M9 8.5v7M15 8.5v7M9 12h6"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
        </svg>
      );

    // 이화여대: 5잎 배꽃 (이화)
    case '이화여대':
      return (
        <svg {...common}>
          <circle cx="12" cy="7" r="2.6" fill="currentColor" fillOpacity="0.88" />
          <circle cx="16.8" cy="10.5" r="2.6" fill="currentColor" fillOpacity="0.88" />
          <circle cx="15" cy="16" r="2.6" fill="currentColor" fillOpacity="0.88" />
          <circle cx="9" cy="16" r="2.6" fill="currentColor" fillOpacity="0.88" />
          <circle cx="7.2" cy="10.5" r="2.6" fill="currentColor" fillOpacity="0.88" />
          <circle cx="12" cy="12" r="2" fill="#00462A" />
        </svg>
      );

    // 중앙대: 지구본 + C 아크
    case '중앙대':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="7.5" stroke="currentColor" strokeWidth="1.8" />
          <path
            d="M15.2 9.2a4.3 4.3 0 100 5.6"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
        </svg>
      );

    // 경희대: 월계관 + 지구
    case '경희대':
      return (
        <svg {...common}>
          <circle cx="12" cy="11.5" r="5" stroke="currentColor" strokeWidth="1.8" />
          <path
            d="M7 11.5h10M12 6.5v10M5 14.5c1.5 3 4 4.5 7 4.5s5.5-1.5 7-4.5"
            stroke="currentColor"
            strokeWidth="1.65"
            strokeLinecap="round"
          />
        </svg>
      );

    // 한국외대: 지구본 경위선 + 날개
    case '한국외대':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="7" stroke="currentColor" strokeWidth="1.8" />
          <ellipse cx="12" cy="12" rx="3.2" ry="7" stroke="currentColor" strokeWidth="1.5" />
          <path d="M5 12h14" stroke="currentColor" strokeWidth="1.6" />
        </svg>
      );

    // 서울시립대: 서울 상징 아치 + U
    case '서울시립대':
      return (
        <svg {...common}>
          <path
            d="M5 16.5L12 5.5l7 11"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M8.8 11.5v3.2a3.2 3.2 0 006.4 0v-3.2"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
      );

    // 건국대: 솟은 뿔/방패 + K
    case '건국대':
      return (
        <svg {...common}>
          <path
            d="M6 7.5c2 2.5 4 3.5 6 3.5s4-1 6-3.5"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
          <path
            d="M12 11v7.5M8.5 14.5l3.5 4 3.5-4"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 동국대: 연꽃 심볼
    case '동국대':
      return (
        <svg {...common}>
          <path
            d="M12 5c2 3 2.8 5.8 0 9.5C9.2 10.8 10 8 12 5z"
            fill="currentColor"
            fillOpacity="0.9"
          />
          <path
            d="M6.2 9.2c3 .8 5 3.2 5.4 6.5-3.2-.6-5.2-2.9-5.4-6.5zM17.8 9.2c-3 .8-5 3.2-5.4 6.5 3.2-.6 5.2-2.9 5.4-6.5z"
            fill="currentColor"
            fillOpacity="0.72"
          />
          <path d="M6.5 18h11" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
        </svg>
      );

    // 홍익대: 건축적 기하학 H
    case '홍익대':
      return (
        <svg {...common}>
          <rect
            x="5"
            y="5"
            width="14"
            height="14"
            rx="2.5"
            stroke="currentColor"
            strokeWidth="1.8"
          />
          <path
            d="M9 8.5v7M15 8.5v7M9 12h6"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
        </svg>
      );

    // 숙명여대: 눈꽃 결정 심볼
    case '숙명여대':
      return (
        <svg {...common}>
          <path
            d="M12 4.5v15M5.5 8.25l13 7.5M18.5 8.25l-13 7.5"
            stroke="currentColor"
            strokeWidth="1.9"
            strokeLinecap="round"
          />
          <circle cx="12" cy="12" r="2.2" fill="currentColor" />
        </svg>
      );

    // 국민대: 팔각 프레임 + K
    case '국민대':
      return (
        <svg {...common}>
          <path
            d="M8.5 4.5h7l4 4v7l-4 4h-7l-4-4v-7l4-4z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
          <path
            d="M9.5 8.5v7M14.5 8.5l-4 3.5 4.2 3.5"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 숭실대: 마름모 십자
    case '숭실대':
      return (
        <svg {...common}>
          <path
            d="M12 4.5l7.5 7.5-7.5 7.5L4.5 12 12 4.5z"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinejoin="round"
          />
          <path
            d="M12 8.2v7.6M8.2 12h7.6"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
      );

    // 세종대: 왕관 모티프
    case '세종대':
      return (
        <svg {...common}>
          <path
            d="M4.5 16.5L6 8.5l4 3.5 2-4.5 2 4.5 4-3.5 1.5 8h-15z"
            fill="currentColor"
            fillOpacity="0.24"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinejoin="round"
          />
          <path d="M5.5 19h13" stroke="currentColor" strokeWidth="1.85" strokeLinecap="round" />
        </svg>
      );

    // 단국대: 방패 + D
    case '단국대':
      return (
        <svg {...common}>
          <path
            d="M8 6.5h4.2a5.5 5.5 0 010 11H8V6.5z"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 서울과기대: 육각 테크 기어/원자
    case '서울과기대':
      return (
        <svg {...common}>
          <path
            d="M12 4.5l6.5 3.75v7.5L12 19.5l-6.5-3.75v-7.5L12 4.5z"
            stroke="currentColor"
            strokeWidth="1.85"
            strokeLinejoin="round"
          />
          <circle cx="12" cy="12" r="2.6" fill="currentColor" />
        </svg>
      );

    // 아주대: 상승 A 날개
    case '아주대':
      return (
        <svg {...common}>
          <path
            d="M6.5 18L12 5.5 17.5 18M8.5 14h7"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    // 인하대: 닻/날개 I 심볼
    case '인하대':
      return (
        <svg {...common}>
          <path
            d="M12 6v11M8.5 6h7M7 14.5a5 5 0 0010 0"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
      );

    default:
      return (
        <span className={`font-black text-white leading-none ${textClass}`}>{shortMark}</span>
      );
  }
}

export const UnivLogo: React.FC<UnivLogoProps> = ({ univ, size = 'md', className = '' }) => {
  const [imgFailed, setImgFailed] = useState(false);
  const theme = UNIV_THEMES[univ];
  const accent = theme?.accent ?? '#5F5A70';
  const shortMark = theme?.shortMark ?? univ.slice(0, 1);
  const logoFile = theme?.logoFile;
  const sz = SIZE_CLASSES[size];

  useEffect(() => {
    setImgFailed(false);
  }, [logoFile]);

  if (logoFile && !imgFailed) {
    return (
      <span
        title={univ}
        className={`inline-flex shrink-0 items-center justify-center overflow-hidden bg-white shadow-xs ring-1 ring-[#E6E4EE] ${sz.box} ${sz.pad} ${className}`}
      >
        <img
          src={`${import.meta.env.BASE_URL}logos/${logoFile}`}
          alt={`${univ} 로고`}
          loading="lazy"
          onError={() => setImgFailed(true)}
          className="h-full w-full object-contain"
        />
      </span>
    );
  }

  return (
    <span
      title={univ}
      style={{ backgroundColor: accent }}
      className={`inline-flex shrink-0 items-center justify-center shadow-xs ring-1 ring-black/10 ${sz.box} ${className}`}
    >
      {renderUnivSymbol(univ, sz.svg, shortMark, sz.text)}
    </span>
  );
};
