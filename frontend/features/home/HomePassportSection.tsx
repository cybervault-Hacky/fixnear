import { ArrowRight, FileClock, House, ShieldCheck } from 'lucide-react';
import { Container } from '@/components/layout/Container';
import { Button } from '@/components/ui/Button';
import { Reveal } from '@/components/shared/Reveal';
import { SectionHeading } from '@/components/shared/SectionHeading';

export function HomePassportSection() {
  return (
    <section
      id="homepassport"
      aria-labelledby="homepassport-title"
      className="scroll-mt-24 bg-[var(--home-background)] py-16 sm:py-24"
    >
      <Container className="grid items-center gap-12 lg:grid-cols-2 lg:gap-20">
        <Reveal>
          <div className="home-passport-art">
            <House size={68} strokeWidth={1.2} aria-hidden="true" />
            <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em]">HOMEPASSPORT</p>
            <h3 className="mt-4 max-w-xs text-3xl font-medium leading-tight tracking-tight">
              A home is more than its next repair.
            </h3>
            <div className="mt-9 flex flex-wrap gap-3 border-t border-white/20 pt-6">
              <span className="flex items-center gap-2 text-sm">
                <FileClock size={17} aria-hidden="true" /> Service history
              </span>
              <span className="flex items-center gap-2 text-sm">
                <ShieldCheck size={17} aria-hidden="true" /> Warranty details
              </span>
            </div>
          </div>
        </Reveal>
        <Reveal delay={0.08}>
          <SectionHeading
            id="homepassport-title"
            eyebrow="A little more organized"
            title="Your home has a history. Keep it close."
            description="Maintain appliance details, service history and warranty-related information in your account. Keep customer-added records distinct from service records linked to completed work."
          />
          <p className="mt-6 text-sm leading-7 text-muted">
            Warranty coverage depends on recorded terms and verification. Saving a record does not
            guarantee coverage or approve a claim. Private document uploads require configured
            storage.
          </p>
          <Button href="/dashboard/homepassport" className="home-primary mt-7">
            Open HomePassport <ArrowRight size={16} aria-hidden="true" />
          </Button>
        </Reveal>
      </Container>
    </section>
  );
}
