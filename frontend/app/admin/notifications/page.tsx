import { AdminShell } from '@/features/admin/components/AdminShell';
import { NotificationCenter } from '@/features/notifications/components/NotificationCenter';

export default function AdminNotificationsPage() {
  return (
    <AdminShell>
      <NotificationCenter />
    </AdminShell>
  );
}
