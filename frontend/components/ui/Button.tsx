import Link from 'next/link';
import { buttonBase, buttonSizes, buttonVariants } from './styles';
import type { MouseEventHandler, PropsWithChildren } from 'react';

type ButtonProps = PropsWithChildren<{
  href: string;
  variant?: 'primary' | 'secondary' | 'lime' | 'light';
  size?: 'small' | 'medium' | 'large';
  className?: string;
  onClick?: MouseEventHandler<HTMLAnchorElement>;
}>;

export function Button({
  href,
  variant = 'primary',
  size = 'medium',
  className = '',
  onClick,
  children,
}: ButtonProps) {
  return (
    <Link
      href={href}
      onClick={onClick}
      className={`${buttonBase} ${buttonVariants[variant]} ${buttonSizes[size]} ${className}`}
    >
      {children}
    </Link>
  );
}
