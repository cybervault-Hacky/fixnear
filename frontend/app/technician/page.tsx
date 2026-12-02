import type { Metadata } from 'next';

import { TechnicianProOverview } from '@/features/technician/components/TechnicianProWorkspace';

export const metadata: Metadata = {
  title: { absolute: 'Technician Overview | FixNear Pro' },
};

export default function TechnicianPage() {
  return <TechnicianProOverview />;
}
