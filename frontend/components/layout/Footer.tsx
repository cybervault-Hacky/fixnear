import { ArrowUpRight } from 'lucide-react';
import Link from 'next/link';

import { Container } from '@/components/layout/Container';
import { Brand } from '@/components/shared/Brand';
import { Button } from '@/components/ui/Button';

const customerLinks = [
  { label: 'Explore services', href: '/services' },
  { label: 'How it works', href: '/#how-it-works' },
  { label: 'PriceLock', href: '/#pricelock' },
  { label: 'HomePassport', href: '/#homepassport' },
];

const serviceLinks = [
  { label: 'AC Repair', href: '/services/ac-repair' },
  { label: 'Refrigerator Repair', href: '/services/refrigerator-repair' },
  { label: 'Washing Machine Repair', href: '/services/washing-machine-repair' },
  { label: 'RO Repair', href: '/services/ro-repair' },
  { label: 'Electrical', href: '/services/electrical' },
  { label: 'Plumbing', href: '/services/plumbing' },
];

const technicianLinks = [
  { label: 'Technician application', href: '/signup/technician' },
  { label: 'How it works', href: '/#how-it-works' },
  { label: 'About FixNear', href: '/#about' },
  { label: 'Help and answers', href: '/#faq' },
];

export function Footer() {
  return (
    <footer className="bg-midnight text-white">
      <Container className="py-14 sm:py-16 lg:py-20">
        <div className="grid gap-12 border-b border-white/12 pb-12 sm:grid-cols-2 lg:grid-cols-[1.45fr_1fr_1fr_1fr] lg:gap-10">
          <div className="max-w-sm">
            <Brand tone="light" />
            <p className="mt-5 max-w-xs text-sm leading-6 text-white/65">
              A clearer way to plan home repairs, understand proposed work, and keep service records
              in one place.
            </p>
            <p className="mt-4 text-xs font-medium uppercase tracking-[0.12em] text-white/70">
              Starting in Pune, India
            </p>
          </div>

          <FooterLinkGroup title="Customers" links={customerLinks} />
          <FooterLinkGroup title="Service guides" links={serviceLinks} />

          <div>
            <h2 className="text-sm font-semibold text-white">Account & legal</h2>
            <div className="mt-4">
              <Button href="/login" variant="light" size="small">
                Log in
              </Button>
            </div>
            <Link
              href="/dashboard/support"
              className="mt-5 inline-flex min-h-11 items-center text-sm text-white/80 hover:text-white"
            >
              Account support
            </Link>
            <div className="mt-3 grid">
              {technicianLinks.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  className="inline-flex min-h-11 items-center text-sm text-white/80"
                >
                  {link.label}
                </Link>
              ))}
            </div>
            <p className="mt-3 text-xs leading-5 text-white/70">
              Privacy and terms pages are not yet published.
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-4 pt-6 text-xs text-white/70 sm:flex-row sm:items-end sm:justify-between">
          <p>© {new Date().getFullYear()} FixNear. Home repairs. Without the guesswork.</p>
          <p id="legal-note" className="max-w-xl leading-5">
            Legal pages are not yet published. Account and booking actions require the configured
            FixNear service. Online payments and refunds are not available.
          </p>
          <Link
            href="/#home"
            aria-label="Back to top"
            className="inline-flex min-h-10 items-center gap-2 rounded-lg px-2 font-medium text-white/75 transition hover:text-white focus-visible:outline-2 focus-visible:outline-lime"
          >
            Back to top <ArrowUpRight aria-hidden="true" size={15} />
          </Link>
        </div>
      </Container>
    </footer>
  );
}

type FooterLinkGroupProps = {
  title: string;
  links: readonly { label: string; href: string }[];
};

function FooterLinkGroup({ title, links }: FooterLinkGroupProps) {
  return (
    <div>
      <h2 className="text-sm font-semibold text-white">{title}</h2>
      <ul className="mt-4 grid gap-3">
        {links.map(({ label, href }) => (
          <li key={`${title}-${href}`}>
            <Link
              href={href}
              className="inline-flex min-h-11 items-center text-sm text-white/65 transition hover:text-white focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-lime"
            >
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
