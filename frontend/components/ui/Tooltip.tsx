'use client';

import { useId, useState } from 'react';
import { Info } from 'lucide-react';

/** Supplementary information only; essential instructions remain inline. */
export function Tooltip({ label, children }: { label: string; children: string }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  return (
    <span
      className="relative inline-flex"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={() => setOpen(!open)}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            event.stopPropagation();
            setOpen(false);
          }
        }}
        className="grid size-11 place-items-center rounded-xl text-muted hover:bg-paper"
      >
        <Info aria-hidden="true" size={17} />
      </button>
      {open ? (
        <span
          id={id}
          role="tooltip"
          className="absolute bottom-full right-0 z-20 mb-2 w-56 rounded-xl bg-midnight p-3 text-xs font-normal leading-5 text-white shadow-popover"
        >
          {children}
        </span>
      ) : null}
    </span>
  );
}
