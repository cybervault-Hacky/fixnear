import { ArrowUpRight } from 'lucide-react';
import Link from 'next/link';
import { mapApiServiceToDefinition } from '@/features/services/data/service-api-mapper';
import type { ServiceGuide } from '@/lib/api/service-catalog';

export function ServiceCategoryCard({ service }: { service: ServiceGuide }) {
  const Icon = mapApiServiceToDefinition(service).icon;
  return (
    <Link
      href={`/services/${encodeURIComponent(service.slug)}`}
      className="home-service-card group"
    >
      <span className="home-service-icon">
        <Icon size={24} strokeWidth={1.7} aria-hidden="true" />
      </span>
      <span className="mt-6 flex items-start justify-between gap-2 text-sm font-semibold text-midnight">
        {service.title}
        <ArrowUpRight size={15} aria-hidden="true" className="mt-0.5 shrink-0" />
      </span>
      <span className="mt-2 text-xs leading-5 text-muted">{service.home_description}</span>
    </Link>
  );
}
