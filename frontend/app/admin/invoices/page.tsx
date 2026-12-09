import { AdminShell } from '@/features/admin/components/AdminShell';
import { AdminInvoicesPage } from '@/features/admin/components/AdminInvoicesPage';

export default function AdminInvoicesRoute() {
  return (
    <AdminShell>
      <AdminInvoicesPage />
    </AdminShell>
  );
}
