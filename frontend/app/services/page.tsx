import type { Metadata } from 'next';

import { Footer } from '@/components/layout/Footer';
import { Navbar } from '@/components/navigation/Navbar';
import { ServiceCatalog } from '@/features/services/components/ServiceCatalog';

export const metadata: Metadata = {
  title: 'Home Repair Service Guides',
  openGraph: {
    title: 'Find the right service for your home — FixNear',
    description:
      'Explore home repair services and understand professional inspection, quotes and booking requests.',
    type: 'website',
  },
  description:
    'Explore home-repair guides, search by service or common problem, and learn what a clear repair estimate may include.',
};

export default function ServicesPage() {
  return (
    <div className="public-home public-services">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <Navbar />
      <ServiceCatalog />
      <Footer />
    </div>
  );
}
