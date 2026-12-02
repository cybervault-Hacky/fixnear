import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import { TechnicianProWorkspace } from '@/features/technician/components/TechnicianProWorkspace';

export const metadata: Metadata = {
  title: {
    default: 'Technician overview',
    template: '%s | FixNear Pro',
  },
  robots: { index: false, follow: false },
  description: 'FixNear Pro professional account and technician workspace.',
};

type TechnicianLayoutProps = Readonly<{
  children: ReactNode;
}>;

export default function TechnicianLayout({ children }: TechnicianLayoutProps) {
  return <TechnicianProWorkspace>{children}</TechnicianProWorkspace>;
}
