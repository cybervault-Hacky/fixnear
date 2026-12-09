'use client';

import { useCallback, useEffect, useState } from 'react';
import type { SyntheticEvent } from 'react';
import { ReceiptText, ScrollText, Store } from 'lucide-react';

import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { DashboardPageHeader } from '@/features/dashboard/components/DashboardPageHeader';
import { formatDateTime, adminErrorMessage } from './admin-errors';
import { getPricingOverview, updatePricingRule, updateServiceBasePrice } from '@/lib/api/pricing';
import type { PricingOverview, PricingRuleKey } from '@/lib/api/pricing';
import { newIdempotencyKey } from '@/lib/api/bookings';
import { listPublicServices } from '@/lib/api/service-catalog';
import type { ServiceGuide } from '@/lib/api/service-catalog';

const field =
  'min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55';
const button =
  'min-h-11 rounded-xl border border-midnight/20 px-4 text-sm font-semibold disabled:opacity-40';

const ruleLabels: Record<PricingRuleKey, string> = {
  platform_fee: 'FixNear platform fee',
  tax: 'Configurable tax policy',
  discount: 'Discounts and wallet credits (reserved · Phase 49)',
};

type RuleDraft = {
  enabled: boolean;
  amountRupees: string;
  ratePercent: string;
  legalBasisNote: string;
  reason: string;
};

function emptyRuleDraft(): RuleDraft {
  return {
    enabled: false,
    amountRupees: '',
    ratePercent: '',
    legalBasisNote: '',
    reason: '',
  };
}

function parseRupees(value: string): number | null {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const paise = BigInt(match[1]) * 100n + BigInt((match[2] ?? '').padEnd(2, '0'));
  return Number(paise);
}

function parsePercentToBps(value: string): number | null {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const bps = BigInt(match[1]) * 100n + BigInt((match[2] ?? '').padEnd(2, '0'));
  return Number(bps);
}

export function AdminPricingPage() {
  const [overview, setOverview] = useState<PricingOverview | null>(null);
  const [services, setServices] = useState<ServiceGuide[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [ruleDrafts, setRuleDrafts] = useState<Record<string, RuleDraft>>({});
  const [basePriceDrafts, setBasePriceDrafts] = useState<
    Record<string, { amountRupees: string; reason: string }>
  >({});

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [result, catalog] = await Promise.all([
        getPricingOverview({ limit: 50 }),
        listPublicServices(),
      ]);
      setOverview(result);
      setServices(catalog);
    } catch (caught) {
      setError(adminErrorMessage(caught, 'The pricing overview could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const saveRule = async (ruleKey: PricingRuleKey, event: SyntheticEvent) => {
    event.preventDefault();
    const draft = ruleDrafts[ruleKey] ?? emptyRuleDraft();
    const reason = draft.reason.trim();
    if (reason.length < 10) {
      setError('Every pricing-rule change requires a reason of at least 10 characters.');
      return;
    }
    const body: {
      is_enabled: boolean;
      reason: string;
      amount_paise?: number | null;
      rate_bps?: number | null;
      legal_basis_note?: string | null;
    } = { is_enabled: draft.enabled, reason };
    if (ruleKey === 'platform_fee') {
      const amount = draft.enabled ? parseRupees(draft.amountRupees) : null;
      if (draft.enabled && (amount === null || amount <= 0)) {
        setError('Enter the enabled platform fee in rupees, for example 79.00.');
        return;
      }
      body.amount_paise = amount;
    }
    if (ruleKey === 'tax') {
      const rate = draft.enabled ? parsePercentToBps(draft.ratePercent) : null;
      if (draft.enabled && (rate === null || rate <= 0)) {
        setError('Enter the configured tax rate as a percentage, for example 18.');
        return;
      }
      const note = draft.legalBasisNote.trim();
      if (draft.enabled && note.length < 20) {
        setError(
          'Enabling the tax policy requires a recorded legal-basis note of at least 20 characters. Phase 15 makes no GST compliance claim.',
        );
        return;
      }
      body.rate_bps = rate;
      body.legal_basis_note = draft.enabled ? note : draft.legalBasisNote.trim() || null;
    }
    setBusyKey(ruleKey);
    setError('');
    setFeedback('');
    try {
      await updatePricingRule(ruleKey, body, newIdempotencyKey());
      setFeedback(
        `The ${ruleLabels[ruleKey]} policy change was saved and recorded in the pricing audit history.`,
      );
      setRuleDrafts((drafts) => ({ ...drafts, [ruleKey]: emptyRuleDraft() }));
      await load();
    } catch (caught) {
      setError(adminErrorMessage(caught));
    } finally {
      setBusyKey(null);
    }
  };

  const saveBasePrice = async (serviceId: string, event: SyntheticEvent, deactivate: boolean) => {
    event.preventDefault();
    const draft = basePriceDrafts[serviceId] ?? { amountRupees: '', reason: '' };
    const reason = draft.reason.trim();
    if (reason.length < 10) {
      setError('Every base-price change requires a reason of at least 10 characters.');
      return;
    }
    const basePricePaise = deactivate ? null : parseRupees(draft.amountRupees);
    if (!deactivate && (basePricePaise === null || basePricePaise <= 0)) {
      setError('Enter the reference base price in rupees, for example 1,499.00.');
      return;
    }
    const body = deactivate
      ? { is_active: false, reason }
      : { base_price_paise: basePricePaise, reason };
    setBusyKey(`base:${serviceId}`);
    setError('');
    setFeedback('');
    try {
      await updateServiceBasePrice(serviceId, body, newIdempotencyKey());
      setFeedback(
        deactivate
          ? 'The reference base price was withdrawn. It remains in the audit history.'
          : 'The reference base price was saved. It is an estimate only; accepted quotes stay authoritative.',
      );
      await load();
    } catch (caught) {
      setError(adminErrorMessage(caught));
    } finally {
      setBusyKey(null);
    }
  };

  if (loading) {
    return (
      <div>
        <DashboardPageHeader
          eyebrow="Admin · pricing"
          title="Pricing rules and reference prices"
          description="Loading the Phase 15 pricing configuration…"
        />
        <p className="text-sm text-midnight/65">Loading…</p>
      </div>
    );
  }

  const basePricesByService = new Map(
    (overview?.service_base_prices ?? []).map((entry) => [entry.service_id, entry]),
  );

  return (
    <div className="grid gap-5">
      <DashboardPageHeader
        eyebrow="Admin · pricing"
        title="Pricing rules and reference prices"
        description="Configurable platform pricing policies, per-service reference base prices, and the append-only audit history behind every change. Every rule change requires a reason and is recorded with actor and timestamp. Accepted customer quotes and issued invoices are never modified."
      />

      {error ? (
        <p className="rounded-xl border border-[#d99b93] bg-[#fff3f1] p-3 text-sm leading-6 text-[#8d3028]">
          {error}
        </p>
      ) : null}
      {feedback ? (
        <p className="rounded-xl border border-[#cbe7ae] bg-[#eef7e5] p-3 text-sm leading-6 text-[#3e5c22]">
          {feedback}
        </p>
      ) : null}

      <DashboardCard
        title="Platform pricing rules"
        description="Phase 15 ships every policy disabled. Enabling a policy only affects quotes issued after the change; previously accepted quotes keep their recorded lines."
        icon={ReceiptText}
      >
        <div className="grid gap-4">
          {(overview?.rules ?? []).map((rule) => {
            const draft = ruleDrafts[rule.rule_key] ?? emptyRuleDraft();
            const reserved = rule.rule_key === 'discount';
            return (
              <form
                key={rule.id}
                onSubmit={(event) => void saveRule(rule.rule_key, event)}
                className="grid gap-3 rounded-xl border border-midnight/10 bg-[#fbfcfa] p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-midnight">{ruleLabels[rule.rule_key]}</p>
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-semibold ${
                      rule.is_enabled
                        ? 'bg-[#eef7e5] text-[#3e5c22]'
                        : 'bg-[#f1f3f5] text-midnight/60'
                    }`}
                  >
                    {rule.is_enabled ? 'Enabled' : 'Disabled'}
                  </span>
                </div>
                <p className="text-xs leading-5 text-muted">
                  {rule.rule_key === 'platform_fee'
                    ? 'Fixed platform fee added as an explicit, itemized line on new quotes when enabled.'
                    : rule.rule_key === 'tax'
                      ? 'Configurable percentage tax line. Enabling requires a recorded legal-basis note; no GST or tax-compliance claim is made.'
                      : 'Reserved for the Phase 49 referral/coupon decision. Activation is blocked in the API and the database; wallet credits stay non-cash.'}
                </p>
                {reserved ? (
                  <p className="rounded-xl border border-midnight/10 bg-white p-3 text-xs leading-5 text-midnight/65">
                    This policy cannot be enabled in Phase 15. Any attempt is rejected with
                    <code className="mx-1">discount_rule_reserved</code> and recorded here for audit
                    visibility.
                  </p>
                ) : (
                  <div className="grid gap-3 sm:grid-cols-2">
                    <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                      Policy state
                      <select
                        value={draft.enabled ? 'enabled' : 'disabled'}
                        onChange={(event) =>
                          setRuleDrafts((drafts) => ({
                            ...drafts,
                            [rule.rule_key]: {
                              ...draft,
                              enabled: event.currentTarget.value === 'enabled',
                            },
                          }))
                        }
                        className={field}
                      >
                        <option value="disabled">Disabled</option>
                        <option value="enabled">Enabled</option>
                      </select>
                    </label>
                    {rule.rule_key === 'platform_fee' ? (
                      <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                        Fee amount · INR
                        <input
                          inputMode="decimal"
                          maxLength={12}
                          value={draft.amountRupees}
                          onChange={(event) =>
                            setRuleDrafts((drafts) => ({
                              ...drafts,
                              [rule.rule_key]: {
                                ...draft,
                                amountRupees: event.currentTarget.value,
                              },
                            }))
                          }
                          placeholder="e.g. 79.00"
                          className={field}
                        />
                      </label>
                    ) : null}
                    {rule.rule_key === 'tax' ? (
                      <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                        Tax rate · percent
                        <input
                          inputMode="decimal"
                          maxLength={8}
                          value={draft.ratePercent}
                          onChange={(event) =>
                            setRuleDrafts((drafts) => ({
                              ...drafts,
                              [rule.rule_key]: {
                                ...draft,
                                ratePercent: event.currentTarget.value,
                              },
                            }))
                          }
                          placeholder="e.g. 18"
                          className={field}
                        />
                      </label>
                    ) : null}
                    {rule.rule_key === 'tax' ? (
                      <label className="grid gap-1.5 text-xs font-semibold text-midnight/75 sm:col-span-2">
                        Legal-basis note · required to enable · minimum 20 characters
                        <textarea
                          rows={2}
                          maxLength={500}
                          value={draft.legalBasisNote}
                          onChange={(event) =>
                            setRuleDrafts((drafts) => ({
                              ...drafts,
                              [rule.rule_key]: {
                                ...draft,
                                legalBasisNote: event.currentTarget.value,
                              },
                            }))
                          }
                          placeholder="Record what verified legal basis supports this configured rate. No GST compliance claim."
                          className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3 py-2.5 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                        />
                      </label>
                    ) : null}
                    <label className="grid gap-1.5 text-xs font-semibold text-midnight/75 sm:col-span-2">
                      Reason for this change · required · minimum 10 characters
                      <textarea
                        rows={2}
                        required
                        minLength={10}
                        maxLength={500}
                        value={draft.reason}
                        onChange={(event) =>
                          setRuleDrafts((drafts) => ({
                            ...drafts,
                            [rule.rule_key]: { ...draft, reason: event.currentTarget.value },
                          }))
                        }
                        className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3 py-2.5 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                      />
                    </label>
                  </div>
                )}
                {!reserved ? (
                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={busyKey === rule.rule_key}
                      className={`${button} border-midnight bg-midnight text-white disabled:cursor-wait`}
                    >
                      {busyKey === rule.rule_key ? 'Saving…' : 'Save policy change'}
                    </button>
                  </div>
                ) : null}
              </form>
            );
          })}
        </div>
      </DashboardCard>

      <DashboardCard
        title="Service reference base prices"
        description="Informational catalog reference prices shown before a technician quote exists. They are estimates only; the customer-accepted quote is always authoritative. FixNear does not manufacture, buy, own, stock, or sell parts or services."
        icon={Store}
      >
        <div className="grid gap-3">
          {services.map((service) => {
            const entry = basePricesByService.get(service.id) ?? null;
            const draft = basePriceDrafts[service.id] ?? {
              amountRupees: entry ? (entry.base_price_paise / 100).toFixed(2) : '',
              reason: '',
            };
            return (
              <form
                key={service.id}
                onSubmit={(event) => void saveBasePrice(service.id, event, false)}
                className="grid gap-3 rounded-xl border border-midnight/10 bg-[#fbfcfa] p-4 sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-end"
              >
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-midnight">{service.title}</p>
                  <p className="mt-0.5 text-xs text-muted">
                    {entry
                      ? `Currently published: ₹${(entry.base_price_paise / 100).toFixed(2)} · ${
                          entry.is_active ? 'active' : 'withdrawn'
                        }`
                      : 'No reference price published yet.'}
                  </p>
                </div>
                <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                  Reference price · INR
                  <input
                    inputMode="decimal"
                    maxLength={12}
                    value={draft.amountRupees}
                    onChange={(event) =>
                      setBasePriceDrafts((drafts) => ({
                        ...drafts,
                        [service.id]: {
                          ...draft,
                          amountRupees: event.currentTarget.value,
                        },
                      }))
                    }
                    placeholder="e.g. 1499.00"
                    className={field}
                  />
                </label>
                <div className="grid gap-2">
                  <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                    Reason · required
                    <input
                      required
                      minLength={10}
                      maxLength={500}
                      value={draft.reason}
                      onChange={(event) =>
                        setBasePriceDrafts((drafts) => ({
                          ...drafts,
                          [service.id]: { ...draft, reason: event.currentTarget.value },
                        }))
                      }
                      placeholder="Why this price changed"
                      className={field}
                    />
                  </label>
                  <div className="flex gap-2">
                    <button
                      type="submit"
                      disabled={busyKey === `base:${service.id}`}
                      className={`${button} border-midnight bg-midnight text-white`}
                    >
                      {busyKey === `base:${service.id}` ? 'Saving…' : 'Save'}
                    </button>
                    {entry ? (
                      <button
                        type="button"
                        disabled={busyKey === `base:${service.id}`}
                        onClick={(event) => void saveBasePrice(service.id, event, true)}
                        className={`${button} border-[#d99b93] text-[#8d3028]`}
                      >
                        Withdraw
                      </button>
                    ) : null}
                  </div>
                </div>
              </form>
            );
          })}
          {!services.length ? (
            <p className="rounded-xl border border-dashed border-midnight/15 bg-[#f8faf7] p-4 text-sm text-midnight/60">
              No catalog services are available yet.
            </p>
          ) : null}
        </div>
      </DashboardCard>

      <DashboardCard
        title="Pricing audit history"
        description="Append-only record of every pricing-rule and base-price change with actor, reason, before/after state, and timestamp. Nothing here can be edited or deleted."
        icon={ScrollText}
      >
        {overview?.audit_events.length ? (
          <ul className="grid gap-2">
            {overview.audit_events.map((event) => (
              <li
                key={event.id}
                className="rounded-xl border border-midnight/8 bg-white p-3 text-xs leading-5"
              >
                <p className="font-semibold text-midnight">
                  {event.entity_type === 'pricing_rule'
                    ? (ruleLabels[event.entity_key as PricingRuleKey] ?? event.entity_key)
                    : event.entity_key}{' '}
                  · {event.action}
                </p>
                <p className="mt-1 text-midnight/70">Reason: {event.reason}</p>
                <p className="mt-1 text-muted">
                  {event.actor_user_id ? `Actor ${event.actor_user_id}` : 'System'} ·{' '}
                  {formatDateTime(event.created_at)}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-xl border border-dashed border-midnight/15 bg-[#f8faf7] p-4 text-sm text-midnight/60">
            No pricing-rule or base-price changes have been recorded yet.{' '}
            {overview ? `${overview.audit_total} audit events in total.` : ''}
          </p>
        )}
      </DashboardCard>
    </div>
  );
}
