import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import { CustomerWorkspace } from '@/features/dashboard/components/CustomerWorkspace';

export const metadata: Metadata = {
  robots: { index: false, follow: false },
  title: {
    default: 'Customer Dashboard',
    template: '%s | FixNear Dashboard',
  },
  description:
    'Your private FixNear customer home: service requests, appliances, warranties and account information.',
};

type DashboardLayoutProps = Readonly<{
  children: ReactNode;
}>;

export default function DashboardLayout({ children }: DashboardLayoutProps) {
  return <CustomerWorkspace>{children}</CustomerWorkspace>;
}
