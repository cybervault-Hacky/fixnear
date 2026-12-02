import { apiRequest } from '@/lib/api/client';
import type {
  TechnicianAvailability,
  TechnicianSkill,
  TechnicianVerificationStatus,
} from './technician-management';

export type TechnicianDashboard = {
  display_name: string;
  professional_description: string;
  years_experience: number | null;
  verification_status: TechnicianVerificationStatus;
  missing_requirements: string[];
  skills: (TechnicianSkill & { category_title: string })[];
  coverage: { area_name: string; city: string; state: string; is_active: boolean }[];
  schedule_saved: boolean;
  availability: TechnicianAvailability;
};
const object = (x: unknown): x is Record<string, unknown> =>
  !!x && typeof x === 'object' && !Array.isArray(x);
const text = (x: unknown): x is string => typeof x === 'string';
const years = (x: unknown) =>
  x === null || (typeof x === 'number' && Number.isInteger(x) && x >= 0 && x <= 60);
export const technicianWeekdays = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
] as const;
export async function getTechnicianDashboard(signal?: AbortSignal): Promise<TechnicianDashboard> {
  const x = await apiRequest<unknown>('technician/dashboard', { signal });
  if (
    !object(x) ||
    !text(x.display_name) ||
    !text(x.professional_description) ||
    !years(x.years_experience) ||
    !['not_submitted', 'pending_review', 'approved', 'rejected'].includes(
      String(x.verification_status),
    ) ||
    !Array.isArray(x.missing_requirements) ||
    x.missing_requirements.length > 10 ||
    !x.missing_requirements.every(text) ||
    !Array.isArray(x.skills) ||
    x.skills.length > 100 ||
    !x.skills.every(
      (s) =>
        object(s) &&
        text(s.service_id) &&
        text(s.service_slug) &&
        text(s.title) &&
        text(s.category_title) &&
        typeof s.is_active === 'boolean' &&
        years(s.years_experience),
    ) ||
    !Array.isArray(x.coverage) ||
    x.coverage.length > 30 ||
    !x.coverage.every(
      (a) =>
        object(a) &&
        text(a.area_name) &&
        text(a.city) &&
        text(a.state) &&
        typeof a.is_active === 'boolean',
    ) ||
    typeof x.schedule_saved !== 'boolean' ||
    !object(x.availability) ||
    !text(x.availability.timezone_name) ||
    !object(x.availability.weekly_schedule)
  )
    throw new Error('Invalid technician dashboard response');
  const schedule = x.availability.weekly_schedule;
  for (const day of technicianWeekdays) {
    const value = schedule[day];
    if (
      !object(value) ||
      typeof value.available !== 'boolean' ||
      ![value.start, value.end].every(
        (t) => t === null || (text(t) && /^([01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$/.test(t)),
      ) ||
      (value.available && (!text(value.start) || !text(value.end) || value.start >= value.end))
    )
      throw new Error('Invalid schedule');
  }
  return x as TechnicianDashboard;
}
