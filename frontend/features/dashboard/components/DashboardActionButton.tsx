import type { ButtonHTMLAttributes, PropsWithChildren } from 'react';
import { buttonBase, buttonSizes, buttonVariants } from '@/components/ui/styles';

type DashboardActionButtonProps = PropsWithChildren<
  ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'quiet' | 'danger';
  }
>;

export function DashboardActionButton({
  children,
  variant = 'secondary',
  className = '',
  type = 'button',
  ...props
}: DashboardActionButtonProps) {
  return (
    <button
      type={type}
      className={`${buttonBase} ${buttonSizes.small} ${buttonVariants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
