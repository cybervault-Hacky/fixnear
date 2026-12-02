'use client';
import { BookingPreview, ServiceActivity } from '@/features/dashboard/components/DashboardOverview';
import { useCustomerDashboard } from '@/features/dashboard/components/CustomerWorkspace';
export default function CustomerHistoryPage() {
  const data = useCustomerDashboard();
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-semibold tracking-tight text-midnight">Your service history</h1>
      <p className="text-sm leading-7 text-muted">
        The latest three completed bookings and five history entries for active appliances. Open all
        bookings or HomePassport for your full records. Customer-reported entries are identified
        separately.
      </p>
      <BookingPreview title="Recently completed" bookings={data.completed} />
      <ServiceActivity />
    </div>
  );
}
