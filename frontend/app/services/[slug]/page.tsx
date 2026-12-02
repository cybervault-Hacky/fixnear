import type { Metadata } from 'next';

import { notFound } from 'next/navigation';
import { ServiceDetailLoader } from '@/features/services/components/ServiceDetailLoader';
import { getServiceBySlug, services } from '@/features/services/data/services';

type ServiceRouteProps = {
  params: Promise<{ slug: string }>;
};

// Keep the six established service routes statically discoverable while allowing
// newly published catalog slugs to be served by the database-backed detail API.
export const dynamicParams = true;

export function generateStaticParams() {
  return services.map(({ slug }) => ({ slug }));
}

export async function generateMetadata({ params }: ServiceRouteProps): Promise<Metadata> {
  const { slug } = await params;
  const service = getServiceBySlug(slug);

  if (!service) {
    return {
      title: 'FixNear Service Guide',
      description: 'Browse active home service guides from the FixNear service catalog.',
    };
  }

  return {
    title: `${service.title} Guide`,
    description: service.description,
    openGraph: {
      title: `${service.title} — FixNear`,
      description: service.description,
      type: 'website',
    },
  };
}

export default async function ServicePage({ params }: ServiceRouteProps) {
  const { slug } = await params;
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug) || slug.length > 80) notFound();
  return <ServiceDetailLoader slug={slug} />;
}
