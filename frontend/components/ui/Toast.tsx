'use client';

import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { CheckCircle2, X } from 'lucide-react';

/** Persistent, dismissible confirmation. Never timed away while a user is reading. */
export function Toast({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  const reduced = useReducedMotion();
  return (
    <AnimatePresence initial={false}>
      {message ? (
        <motion.div
          role="status"
          aria-live="polite"
          initial={reduced ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={reduced ? { opacity: 0 } : { opacity: 0, y: -4 }}
          transition={{ duration: reduced ? 0 : 0.2 }}
          className="flex items-center gap-3 rounded-xl border border-[#bcd79e] bg-[#eef7e5] p-3 text-sm text-midnight"
        >
          <CheckCircle2 size={18} aria-hidden="true" className="shrink-0" />
          <p className="flex-1 leading-6">{message}</p>
          <button
            type="button"
            aria-label="Dismiss confirmation"
            onClick={onDismiss}
            className="grid size-11 shrink-0 place-items-center rounded-lg hover:bg-white/70"
          >
            <X size={17} aria-hidden="true" />
          </button>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
