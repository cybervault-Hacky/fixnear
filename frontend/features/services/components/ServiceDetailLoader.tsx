'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

import { Footer } from '@/components/layout/Footer';
import { Navbar } from '@/components/navigation/Navbar';
import { ServiceDetailPage } from '@/features/services/components/ServiceDetailPage';
import { mapApiServiceToDefinition } from '@/features/services/data/service-api-mapper';
import { FixNearApiError } from '@/lib/api/client';
import { getPublicService, listPublicServices } from '@/lib/api/service-catalog';
import type { ServiceDefinition } from '@/features/services/types/service';

type ServiceDetailLoaderProps = {
  slug: string;
};

type LoaderState = {
  service: ServiceDefinition | null;
  catalog: readonly ServiceDefinition[];
  source: 'api' | 'preview';
  loading: boolean;
  unavailable: boolean;
};

function GuideMessage({
  title,
  description,
  onRetry,
}: {
  title: string;
  description: string;
  onRetry?: () => void;
}) {
  return (
    <>
      <main
        id="main-content"
        className="mx-auto min-h-[60vh] w-full max-w-3xl px-4 py-20 text-midnight sm:px-6"
      >
        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">
          Service guide
        </p>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-3 text-sm leading-6 text-midnight/65">{description}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-6 mr-3 min-h-11 rounded-xl bg-midnight px-4 text-white"
          >
            Retry guide
          </button>
        )}
        <Link
          href="/services"
          className="mt-6 inline-flex min-h-11 items-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight"
        >
          Browse service guides
        </Link>
      </main>
    </>
  );
}

export function ServiceDetailLoader({ slug }: ServiceDetailLoaderProps) {
  return (
    <div className="public-home public-services">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <Navbar />
      <GuideContent slug={slug} />
      <Footer />
    </div>
  );
}

function GuideContent({ slug }: ServiceDetailLoaderProps) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoaderState>(() => ({
    service: null,
    catalog: [],
    source: 'preview',
    loading: true,
    unavailable: false,
  }));

  useEffect(() => {
    let active = true;
    setState({ service: null, catalog: [], source: 'api', loading: true, unavailable: false });
    const load = async () => {
      try {
        const apiService = await getPublicService(slug);
        const mappedService = mapApiServiceToDefinition(apiService);
        let mappedCatalog: ServiceDefinition[] = [mappedService];
        try {
          mappedCatalog = (await listPublicServices()).map(mapApiServiceToDefinition);
        } catch {
          // Keep the guide response useful if the list endpoint is temporarily unavailable.
        }
        if (!active) return;
        setState({
          service: mappedService,
          catalog: mappedCatalog,
          source: 'api',
          loading: false,
          unavailable: false,
        });
      } catch (error) {
        if (!active) return;
        if (error instanceof FixNearApiError && error.status === 404) {
          setState({
            service: null,
            catalog: [],
            source: 'preview',
            loading: false,
            unavailable: false,
          });
          return;
        }
        setState((current) => ({
          ...current,
          loading: false,
          unavailable: !current.service,
        }));
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [slug, attempt]);

  if (state.service) {
    return (
      <>
        <ServiceDetailPage
          service={state.service}
          catalogServices={state.catalog}
          catalogSource={state.source}
        />
      </>
    );
  }
  if (state.loading) {
    return (
      <GuideMessage
        title="Loading service guide…"
        description="Checking the published service catalog."
      />
    );
  }
  if (state.unavailable) {
    return (
      <GuideMessage
        title="Service catalog unavailable"
        onRetry={() => setAttempt((value) => value + 1)}
        description="The published service guide could not be loaded. Please retry; no local guide is substituted."
      />
    );
  }
  return (
    <GuideMessage
      title="Service guide not found"
      description="This service guide is not currently published in the active FixNear catalog."
    />
  );
}
