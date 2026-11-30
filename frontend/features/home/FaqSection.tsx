import Link from 'next/link';
import { Plus } from 'lucide-react';
import { Container } from '@/components/layout/Container';
import { SectionHeading } from '@/components/shared/SectionHeading';

const questions = [
  [
    'How do I request a repair?',
    'Choose a service guide, then select Request this service. Sign in to submit your address, describe the problem and share a preferred visit window. That window is a preference, not a confirmed appointment.',
  ],
  [
    'Can repair work start without my approval?',
    'Paid repair work requires approval of the current PriceLock quote. Review the itemised scope, amount and expiry before deciding. If the technician revises the quote, the new version needs a new decision.',
  ],
  [
    'What does technician approval mean?',
    'FixNear operations reviews technician applications and saved service information. Approval is a platform review, not government certification. Service-area results do not promise live availability.',
  ],
  [
    'What stays in my HomePassport?',
    'HomePassport holds the appliance details, service records, warranty records and private documents you add to your account. Warranty coverage depends on the saved terms and verification status; uploading a document does not validate a claim.',
  ],
  [
    'How do I get help after a repair?',
    'Use account-linked support to open a ticket and link the relevant booking. Keep service notes and warranty information in HomePassport for reference. A support review does not automatically approve a warranty claim or refund.',
  ],
  [
    'Does FixNear process payments here?',
    'The current payment foundation is simulated. It does not establish that money was paid, execute a real payment or issue a refund. Refund requests are manual-review preparation only.',
  ],
] as const;

export function FaqSection() {
  return (
    <section
      id="faq"
      aria-labelledby="faq-title"
      className="scroll-mt-24 border-t border-midnight/10 bg-white py-16 sm:py-20"
    >
      <Container className="grid gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
        <div>
          <SectionHeading
            id="faq-title"
            eyebrow="Before you book"
            title="Clear answers. Fewer surprises."
            description="Know what happens before, during and after your service request."
          />
          <Link
            href="/dashboard/support"
            className="mt-6 inline-flex min-h-11 items-center rounded-lg text-sm font-semibold underline underline-offset-4"
          >
            Open account support →
          </Link>
        </div>
        <div className="divide-y divide-midnight/10 border-y border-midnight/10">
          {questions.map(([question, answer]) => (
            <details key={question} className="group py-2">
              <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 rounded-lg py-3 text-sm font-semibold sm:text-base [&::-webkit-details-marker]:hidden">
                {question}
                <Plus
                  size={18}
                  aria-hidden="true"
                  className="shrink-0 transition-transform duration-200 group-open:rotate-45 motion-reduce:transition-none"
                />
              </summary>
              <p className="max-w-2xl pb-5 pr-6 text-sm leading-7 text-muted">{answer}</p>
            </details>
          ))}
        </div>
      </Container>
    </section>
  );
}
