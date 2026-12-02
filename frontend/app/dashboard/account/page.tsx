'use client';
import Link from 'next/link';
import { CustomerAccount } from '@/features/dashboard/components/DashboardOverview';
export default function CustomerAccountPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-semibold tracking-tight text-midnight">Account settings</h1>
      <p className="max-w-2xl text-sm leading-7 text-muted">
        Your profile information comes from your authenticated account. Profile editing and language
        preferences are not available in this workspace yet; no settings are changed here.
      </p>
      <CustomerAccount />
      <section className="customer-record-section">
        <h2 className="text-xl font-semibold text-midnight">Account security</h2>
        <p className="mt-3 text-sm leading-7 text-muted">
          Use the established recovery flow if you need to reset your password. It will explain
          whether email delivery is available.
        </p>
        <Link className="customer-text-link mt-4" href="/forgot-password">
          Password recovery
        </Link>
      </section>
    </div>
  );
}
