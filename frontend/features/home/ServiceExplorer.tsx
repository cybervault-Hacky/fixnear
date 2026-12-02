'use client';

import { ArrowRight, MapPin, Search, RotateCcw } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useId, useState, type FormEvent } from 'react';

import { Container } from '@/components/layout/Container';
import { Button } from '@/components/ui/Button';
import { HeroVisual } from '@/features/home/HeroVisual';
import { ServiceCategoryCard } from '@/features/home/ServiceCategoryCard';
import { listPublicServices, type ServiceGuide } from '@/lib/api/service-catalog';

type CatalogState =
  { kind: 'loading' } | { kind: 'error' } | { kind: 'ready'; services: ServiceGuide[] };

export function ServiceExplorer() {
  const [input, setInput] = useState('');
  const [query, setQuery] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const [state, setState] = useState<CatalogState>({ kind: 'loading' });
  const id = useId();

  useEffect(() => {
    const sync = () => {
      const value = (new URLSearchParams(window.location.search).get('q') ?? '').slice(0, 100);
      setInput(value);
      setQuery(value.trim());
    };
    sync();
    window.addEventListener('popstate', sync);
    return () => window.removeEventListener('popstate', sync);
  }, []);

  useEffect(() => {
    if (query === null) return;
    const controller = new AbortController();
    setState({ kind: 'loading' });
    void listPublicServices({ q: query || undefined }, { signal: controller.signal })
      .then((services) => {
        if (!controller.signal.aborted) setState({ kind: 'ready', services });
      })
      .catch(() => {
        if (!controller.signal.aborted) setState({ kind: 'error' });
      });
    return () => controller.abort();
  }, [query, retry]);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = input.trim();
    if (value === query) return;
    const url = new URL(window.location.href);
    if (value) url.searchParams.set('q', value);
    else url.searchParams.delete('q');
    window.history.pushState(null, '', `${url.pathname}${url.search}#services`);
    setQuery(value);
  }

  function clear() {
    setInput('');
    const url = new URL(window.location.href);
    url.searchParams.delete('q');
    window.history.pushState(null, '', `${url.pathname}${url.search}#services`);
    setQuery('');
  }

  return (
    <>
      <section id="home" aria-labelledby="hero-title" className="home-hero scroll-mt-24">
        <Container className="grid items-center gap-12 py-12 sm:py-20 lg:grid-cols-[1.12fr_0.88fr] lg:gap-14 lg:py-24">
          <div className="hero-copy hero-critical min-w-0">
            <p className="home-eyebrow">
              <MapPin size={14} aria-hidden="true" /> PUNE FIRST. HOME FIRST.
            </p>
            <h1
              id="hero-title"
              className="mt-6 text-balance text-[clamp(2.65rem,5.6vw,5.4rem)] font-semibold leading-[1.06] tracking-[-0.065em] text-midnight"
            >
              Home repairs.
              <br />
              Without the <span className="home-indigo">guesswork.</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-7 text-muted sm:text-lg sm:leading-8">
              Find reliable home-service professionals, understand pricing before booking, and keep
              your home maintenance organized with FixNear.
            </p>
            <p className="mt-3 max-w-xl text-xs leading-5 text-muted">
              Submit a request, then review an itemized quote before approving repair work.
              Requested times are not confirmed appointments.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Button href="/bookings/new" className="home-primary">
                Book a Service <ArrowRight size={17} aria-hidden="true" />
              </Button>
              <Button href="#services" variant="secondary">
                Explore Services
              </Button>
            </div>
            <form
              onSubmit={search}
              role="search"
              aria-label="Find a home service"
              className="home-search mt-8"
            >
              <label htmlFor={id} className="mb-2 block text-xs font-semibold text-midnight">
                What needs fixing?
              </label>
              <div className="flex min-w-0 flex-wrap gap-2">
                <div className="flex min-w-0 flex-[1_1_180px] items-center gap-2 rounded-xl border border-[var(--home-border)] px-3 focus-within:ring-2 focus-within:ring-[var(--home-indigo)]">
                  <Search size={18} aria-hidden="true" className="shrink-0 text-muted" />
                  <input
                    id={id}
                    type="search"
                    name="q"
                    maxLength={100}
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    placeholder="Search services or symptoms"
                    className="min-h-12 min-w-0 w-full bg-transparent text-base outline-none"
                    aria-describedby={`${id}-note`}
                  />
                </div>
                <button
                  type="submit"
                  disabled={state.kind === 'loading'}
                  className="home-primary min-h-12 rounded-xl px-5 text-sm font-semibold text-white disabled:cursor-wait disabled:opacity-60"
                >
                  Search
                </button>
              </div>
              <p id={`${id}-note`} className="mt-2 text-xs leading-5 text-muted">
                Search the published catalog. Technician availability is checked separately.
              </p>
            </form>
          </div>
          <HeroVisual />
        </Container>
        <Container className="border-t border-[var(--home-border)] py-5">
          <ul className="flex flex-wrap gap-x-8 gap-y-3 text-xs font-medium text-muted">
            <li>Itemized quotes</li>
            <li>Customer-approved scope</li>
            <li>Account-linked service records</li>
          </ul>
        </Container>
      </section>

      <section
        id="services"
        aria-labelledby="services-title"
        className="scroll-mt-24 bg-white py-16 sm:py-20"
      >
        <Container>
          <div className="flex flex-wrap items-end justify-between gap-5">
            <div>
              <p className="home-eyebrow">A LITTLE HELP. A LOT LESS HASSLE.</p>
              <h2 id="services-title" className="home-section-title mt-3">
                What can we help you with?
              </h2>
              <p className="mt-3 max-w-xl text-sm leading-6 text-muted">
                Explore published service guides. Learn what to look for before requesting a repair.
              </p>
            </div>
            <Link href="/services" className="home-text-link">
              Service directory <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>
          <div className="mt-7" aria-live="polite" aria-atomic="true" role="status">
            {state.kind === 'loading' && (
              <p className="home-catalog-notice">Loading active service categories…</p>
            )}
            {state.kind === 'error' && (
              <div className="home-catalog-notice">
                <p className="font-semibold">The service catalog is unavailable.</p>
                <p className="mt-2 text-sm text-muted">
                  We couldn’t load published services. No availability is being shown.
                </p>
                <button
                  type="button"
                  onClick={() => setRetry((value) => value + 1)}
                  className="home-text-link mt-3"
                >
                  <RotateCcw size={15} aria-hidden="true" /> Retry catalog
                </button>
              </div>
            )}
            {state.kind === 'ready' && state.services.length === 0 && (
              <div className="home-catalog-notice">
                <p className="font-semibold">
                  {query ? 'No matching services' : 'No active services are published yet'}
                </p>
                <p className="mt-2 text-sm text-muted">
                  {query
                    ? 'Try a different service name or symptom.'
                    : 'Please check back when the catalog is published.'}
                </p>
              </div>
            )}
            {state.kind === 'ready' && query && (
              <p className="mb-4 text-sm text-muted">
                {state.services.length} results for “{query}”.{' '}
                <button
                  type="button"
                  onClick={clear}
                  className="min-h-11 font-semibold underline underline-offset-4"
                >
                  Show all services
                </button>
              </p>
            )}
          </div>
          {state.kind === 'ready' && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {state.services.map((service) => (
                <ServiceCategoryCard key={service.id} service={service} />
              ))}
            </div>
          )}
        </Container>
      </section>

      <section
        id="resources"
        aria-labelledby="resources-title"
        className="border-y border-[var(--home-border)] bg-[var(--home-background)] py-16 sm:py-20"
      >
        <Container>
          <p className="home-eyebrow">A MORE INFORMED START</p>
          <h2 id="resources-title" className="home-section-title mt-3">
            A little knowledge goes a long way.
          </h2>
          <p className="mt-3 text-sm leading-6 text-muted">
            Symptoms, inspection scope and useful questions—from the published catalog.
          </p>
          {state.kind === 'ready' && state.services.length > 0 ? (
            <div className="mt-8 grid gap-4 md:grid-cols-3">
              {state.services.map((service) => (
                <Link
                  key={service.id}
                  href={`/services/${encodeURIComponent(service.slug)}`}
                  className="home-guide group"
                >
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted">
                    Service guide
                  </span>
                  <h3 className="mt-4 text-lg font-semibold text-midnight">{service.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-muted">{service.listing_description}</p>
                  <span className="home-text-link mt-5">
                    Read guide <ArrowRight size={16} aria-hidden="true" />
                  </span>
                </Link>
              ))}
            </div>
          ) : (
            <p className="mt-6 text-sm text-muted">
              {state.kind === 'loading'
                ? 'Loading service guides…'
                : state.kind === 'error'
                  ? 'Guides will appear when the catalog is available.'
                  : 'There are no guides for this selection.'}
            </p>
          )}
        </Container>
      </section>
    </>
  );
}
