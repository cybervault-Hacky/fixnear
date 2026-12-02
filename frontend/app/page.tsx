import type { Metadata } from 'next';
import { Container } from '@/components/layout/Container';
import { FaqSection } from '@/features/home/FaqSection';
import { Footer } from '@/components/layout/Footer';
import { Navbar } from '@/components/navigation/Navbar';
import { FinalCtaSection } from '@/features/home/FinalCtaSection';
import { HomePassportSection } from '@/features/home/HomePassportSection';
import { HowItWorksSection } from '@/features/home/HowItWorksSection';
import { PriceLockSection } from '@/features/home/PriceLockSection';
import { ServiceExplorer } from '@/features/home/ServiceExplorer';
import { TechnicianSection } from '@/features/home/TechnicianSection';
import { TrustSection } from '@/features/home/TrustSection';

export const metadata: Metadata = {
  title: { absolute: 'FixNear — Home Repairs Without the Guesswork' },
  description:
    'Discover home services, review transparent quotes and organize your home maintenance with FixNear.',
  openGraph: {
    title: 'FixNear — Home Repairs Without the Guesswork',
    description:
      'Discover home services, review transparent quotes and organize your home maintenance with FixNear.',
    type: 'website',
    locale: 'en_IN',
  },
};

export default function HomePage() {
  return (
    <div className="public-home">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <Navbar />
      <main id="main-content">
        <ServiceExplorer />
        <section
          id="about"
          aria-labelledby="about-title"
          className="scroll-mt-24 border-y border-[var(--home-border)] bg-white py-14"
        >
          <Container className="grid gap-5 md:grid-cols-2 md:gap-16">
            <p className="home-eyebrow">BUILT AROUND YOUR HOME</p>
            <div>
              <h2 id="about-title" className="home-section-title">
                Better decisions start with a clearer picture.
              </h2>
              <p className="mt-4 text-sm leading-7 text-muted">
                FixNear is a Pune-first home-services and home-management platform. Discover a
                service, request help and keep the repair conversation connected to your home’s
                history—without promises of instant availability or guaranteed outcomes.
              </p>
            </div>
          </Container>
        </section>
        <TrustSection />
        <PriceLockSection />
        <HomePassportSection />
        <HowItWorksSection />
        <TechnicianSection />
        <FaqSection />
        <FinalCtaSection />
      </main>
      <Footer />
    </div>
  );
}
