import { AdminShell } from '@/features/admin/components/AdminShell';
import { AdminPricingPage } from '@/features/admin/components/AdminPricingPage';

export default function AdminPricingRoute() {
  return (
    <AdminShell>
      <AdminPricingPage />
    </AdminShell>
  );
}
