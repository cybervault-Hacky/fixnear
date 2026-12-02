import { ArrowRight, Check, ListChecks, LockKeyhole, MessageSquareText } from 'lucide-react';
import { Container } from '@/components/layout/Container';
import { Button } from '@/components/ui/Button';
import { Reveal } from '@/components/shared/Reveal';
import { SectionHeading } from '@/components/shared/SectionHeading';

export function PriceLockSection() {
  return (
    <section
      id="pricelock"
      aria-labelledby="pricelock-title"
      className="scroll-mt-24 bg-white py-16 sm:py-24"
    >
      <Container className="grid items-center gap-12 lg:grid-cols-2 lg:gap-20">
        <Reveal>
          <SectionHeading
            id="pricelock-title"
            eyebrow="PriceLock · clarity before commitment"
            title="No guesswork in the small print."
            description="Review an itemized quotation after inspection. See the scope, line items and expiry before approving applicable repair work. A revised quote needs a new decision."
          />
          <ul className="mt-7 grid gap-3">
            {[
              'Review inspection, labour and parts line items.',
              'Approve the current quote before repair work starts.',
              'Keep previous quote versions in your booking history.',
            ].map((text) => (
              <li key={text} className="flex items-start gap-3 text-sm leading-6 text-muted">
                <Check
                  size={18}
                  aria-hidden="true"
                  className="mt-0.5 shrink-0 text-[var(--home-teal)]"
                />
                {text}
              </li>
            ))}
          </ul>
          <Button href="/bookings" variant="secondary" className="mt-7">
            View your requests <ArrowRight size={16} aria-hidden="true" />
          </Button>
        </Reveal>
        <Reveal delay={0.08}>
          <div className="home-principle-panel">
            <LockKeyhole
              size={42}
              strokeWidth={1.4}
              aria-hidden="true"
              className="text-[var(--home-indigo)]"
            />
            <h3 className="mt-6 text-2xl font-semibold tracking-tight">
              Your approval is the turning point.
            </h3>
            <p className="mt-3 text-sm leading-7 text-muted">
              PriceLock is a quotation and approval workflow—not a published price list, payment
              guarantee or promise of savings.
            </p>
            <div className="mt-7 grid gap-3 border-t border-[var(--home-border)] pt-6">
              <p className="flex items-center gap-3 text-sm font-medium">
                <ListChecks size={18} aria-hidden="true" /> Clear breakdown
              </p>
              <p className="flex items-center gap-3 text-sm font-medium">
                <MessageSquareText size={18} aria-hidden="true" /> Explained changes
              </p>
            </div>
          </div>
        </Reveal>
      </Container>
    </section>
  );
}
