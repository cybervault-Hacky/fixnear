/** Shared interaction contracts. Native elements retain their own semantics. */
export const buttonVariants = {
  primary: 'bg-midnight text-white hover:bg-[#243249] focus-visible:outline-midnight',
  secondary:
    'border border-midnight/20 bg-white text-midnight hover:border-midnight/40 hover:bg-paper focus-visible:outline-midnight',
  lime: 'bg-lime text-midnight hover:bg-[#c8efa4] focus-visible:outline-midnight',
  light: 'bg-white text-midnight hover:bg-[#f1f4f7] focus-visible:outline-white',
  quiet:
    'bg-transparent text-muted hover:bg-midnight/5 hover:text-midnight focus-visible:outline-midnight',
  danger:
    'border border-danger/25 bg-danger-soft text-danger hover:bg-[#ffe7e3] focus-visible:outline-danger',
} as const;
export const buttonSizes = {
  small: 'min-h-11 px-4 text-sm',
  medium: 'min-h-12 px-5 text-sm sm:text-base',
  large: 'min-h-14 px-6 text-base',
} as const;
export const buttonBase =
  'inline-flex shrink-0 items-center justify-center gap-2 rounded-xl font-semibold transition-[background-color,border-color,transform] duration-200 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-3 disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100 motion-reduce:transform-none motion-reduce:transition-none';
export const fieldClass = 'ui-field';
