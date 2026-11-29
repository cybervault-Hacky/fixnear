import type { PropsWithChildren } from 'react';

const tones = {
  neutral: 'border-midnight/15 bg-paper text-muted',
  positive: 'border-[#bcd79e] bg-[#eef7e5] text-[#304b1c]',
  attention: 'border-[#dcc78e] bg-[#fff4d8] text-[#72510b]',
  info: 'border-[#b8cbe0] bg-[#e9f2ff] text-[#224b7a]',
} as const;
export function Badge({
  children,
  tone = 'neutral',
}: PropsWithChildren<{ tone?: keyof typeof tones }>) {
  return (
    <span
      className={`inline-flex min-h-7 w-fit items-center rounded-full border px-3 py-1 text-xs font-semibold ${tones[tone]}`}
    >
      {children}
    </span>
  );
}
