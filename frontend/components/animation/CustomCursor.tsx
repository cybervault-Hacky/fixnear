'use client';

import { motion, useMotionValue } from 'motion/react';
import { useEffect, useState } from 'react';

/** Optional link affordance only. Never hides or replaces the native cursor. */
export function CustomCursor() {
  const [enabled, setEnabled] = useState(false);
  const x = useMotionValue(-100);
  const y = useMotionValue(-100);
  const opacity = useMotionValue(0);
  useEffect(() => {
    const query = matchMedia(
      '(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)',
    );
    const update = () => setEnabled(query.matches);
    update();
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);
  useEffect(() => {
    if (!enabled) return;
    let selecting = false;
    const hide = () => opacity.set(0);
    const move = (event: PointerEvent) => {
      x.set(event.clientX);
      y.set(event.clientY);
      const target = event.target instanceof Element ? event.target : null;
      const link = target?.closest('a[href], button:not(:disabled)');
      const editing = target?.closest('input, textarea, select, [contenteditable], label');
      opacity.set(!selecting && event.pointerType !== 'touch' && link && !editing ? 1 : 0);
    };
    const down = () => {
      selecting = true;
      hide();
    };
    const up = () => {
      selecting = false;
    };
    window.addEventListener('pointermove', move, { passive: true });
    window.addEventListener('pointerdown', down, { passive: true });
    window.addEventListener('pointerup', up, { passive: true });
    window.addEventListener('blur', hide);
    document.documentElement.addEventListener('pointerleave', hide);
    return () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerdown', down);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('blur', hide);
      document.documentElement.removeEventListener('pointerleave', hide);
      opacity.set(0);
    };
  }, [enabled, x, y, opacity]);
  return enabled ? (
    <motion.span aria-hidden="true" className="custom-cursor-ring" style={{ x, y, opacity }} />
  ) : null;
}
