import { AdminShell } from '@/features/admin/components/AdminShell';
import { MarketplaceOperationsPage } from '@/features/admin/components/MarketplaceOperationsPage';

export default function MarketplaceOperationsRoute() {
  return (
    <AdminShell>
      <MarketplaceOperationsPage />
    </AdminShell>
  );
}
