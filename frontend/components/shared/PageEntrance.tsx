'use client';

import { motion, useReducedMotion } from 'motion/react';
import type { PropsWithChildren } from 'react';

/** One unobtrusive entrance per workspace mount; no exit or interaction blocking. */
export function PageEntrance({ children }: PropsWithChildren) {
  const reduced = useReducedMotion();
  return (
    <motion.div
      className="motion-surface"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduced ? 0 : 0.24, ease: 'easeOut' }}
    >
      {children}
    </motion.div>
  );
}
