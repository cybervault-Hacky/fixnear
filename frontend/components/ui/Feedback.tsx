import type { ReactNode } from 'react';
import { AlertCircle, Inbox, RefreshCw } from 'lucide-react';
import { buttonBase, buttonSizes, buttonVariants } from './styles';

export function Skeleton({ className = '' }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`ui-skeleton block rounded-lg bg-midnight/8 ${className}`}
    />
  );
}

export function LoadingState({ label = 'Loading records…' }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="ui-card space-y-4 p-6">
      <p className="text-sm font-medium text-muted">{label}</p>
      <div aria-hidden="true" className="space-y-2">
        <Skeleton className="h-3 w-2/3 max-w-80" />
        <Skeleton className="h-3 w-1/2 max-w-64" />
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="ui-card grid justify-items-center gap-3 p-6 text-center sm:p-10">
      <span className="grid size-12 place-items-center rounded-2xl bg-paper text-muted">
        <Inbox size={21} aria-hidden="true" />
      </span>
      <p className="text-sm font-semibold">{title}</p>
      {description ? (
        <div className="max-w-md text-sm leading-6 text-muted">{description}</div>
      ) : null}
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="rounded-2xl border border-danger/25 bg-danger-soft p-5 text-danger"
    >
      <div className="flex items-start gap-3">
        <AlertCircle aria-hidden="true" size={20} className="mt-0.5 shrink-0" />
        <p className="text-sm leading-6">{message}</p>
      </div>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary} mt-4`}
        >
          <RefreshCw aria-hidden="true" size={15} />
          Try again
        </button>
      ) : null}
    </div>
  );
}
