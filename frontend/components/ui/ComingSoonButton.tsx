'use client';

import { buttonBase, buttonSizes, buttonVariants } from './styles';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { useId, useState, type PropsWithChildren } from 'react';

type ComingSoonButtonProps = PropsWithChildren<{
  message: string;
  variant?: 'primary' | 'secondary' | 'lime' | 'light';
  size?: 'small' | 'medium' | 'large';
  className?: string;
}>;

export function ComingSoonButton({
  children,
  message,
  variant = 'secondary',
  size = 'medium',
  className = '',
}: ComingSoonButtonProps) {
  const [noticeVisible, setNoticeVisible] = useState(false);
  const reducedMotion = useReducedMotion();
  const noticeId = `notice-${useId().replaceAll(':', '')}`;

  return (
    <div className={`flex flex-col items-start gap-2 ${className}`}>
      <motion.button
        type="button"
        tabIndex={0}
        aria-expanded={noticeVisible}
        aria-controls={noticeVisible ? noticeId : undefined}
        onClick={() => setNoticeVisible((visible) => !visible)}
        whileHover={reducedMotion ? undefined : { y: -1 }}
        whileTap={reducedMotion ? undefined : { scale: 0.98 }}
        transition={{ duration: 0.18 }}
        className={`${buttonBase} ${buttonVariants[variant]} ${buttonSizes[size]}`}
      >
        {children}
        <span className="rounded-md bg-current/10 px-1.5 py-0.5 text-[0.62rem] font-semibold uppercase tracking-[0.08em] opacity-75">
          Soon
        </span>
      </motion.button>
      <AnimatePresence initial={false}>
        {noticeVisible && (
          <motion.p
            id={noticeId}
            role="status"
            initial={reducedMotion ? false : { opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: reducedMotion ? 0 : 0.18 }}
            className="max-w-xs text-xs leading-5 text-midnight/70"
          >
            {message}
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
}
