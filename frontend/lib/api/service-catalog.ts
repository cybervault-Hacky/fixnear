import { apiRequest, jsonRequest } from '@/lib/api/client';

export type ServiceProblem = {
  title: string;
  description: string;
};

export type ServiceQuestion = {
  question: string;
  answer: string;
};

export type ServiceCategory = {
  id: string;
  slug: string;
  title: string;
  description: string;
  display_order: number;
};

export type AdminServiceCategory = ServiceCategory & {
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type ServiceGuide = {
  id: string;
  slug: string;
  title: string;
  home_title: string;
  home_description: string;
  description: string;
  listing_description: string;
  category: ServiceCategory;
  keywords: string[];
  common_problems: ServiceProblem[];
  inspection_scope: string[];
  questions: ServiceQuestion[];
  related_service_slugs: string[];
  display_order: number;
};

export type AdminServiceGuide = ServiceGuide & {
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type ServiceCategoryCreate = {
  slug: string;
  title: string;
  description: string;
  display_order: number;
  is_active?: boolean;
};

export type ServiceCategoryUpdate = Partial<ServiceCategoryCreate>;

export type ServiceCreate = {
  category_slug: string;
  slug: string;
  title: string;
  home_title: string;
  home_description: string;
  description: string;
  listing_description: string;
  keywords: string[];
  common_problems: ServiceProblem[];
  inspection_scope: string[];
  questions: ServiceQuestion[];
  related_service_slugs: string[];
  display_order: number;
  is_active?: boolean;
};

export type ServiceUpdate = Partial<ServiceCreate>;

// Preserve the existing array contract while fetching bounded backend pages.
// Abort propagates and a failed later page never becomes a partial-success catalog.
async function catalogPages<T>(path: string, signal?: AbortSignal): Promise<T[]> {
  const result: T[] = [];
  for (let offset = 0; offset <= 100000; offset += 100) {
    const separator = path.includes('?') ? '&' : '?';
    const page = await apiRequest<T[]>(
      offset === 0 ? path : `${path}${separator}limit=100&offset=${offset}`,
      { signal },
    );
    result.push(...page);
    if (page.length < 100) return result;
  }
  throw new Error('The catalog is too large to load. Please narrow the search.');
}

export async function listPublicServiceCategories(): Promise<ServiceCategory[]> {
  return catalogPages<ServiceCategory>('services/categories');
}

export async function listPublicServices(
  filters: { category?: string; q?: string } = {},
  options: { signal?: AbortSignal } = {},
) {
  const search = new URLSearchParams();
  if (filters.category) search.set('category', filters.category);
  if (filters.q) search.set('q', filters.q);
  const suffix = search.size > 0 ? `?${search.toString()}` : '';
  return catalogPages<ServiceGuide>(`services${suffix}`, options.signal);
}

export async function getPublicService(slug: string) {
  return apiRequest<ServiceGuide>(`services/${encodeURIComponent(slug)}`);
}

export async function listAdminServiceCategories() {
  return catalogPages<AdminServiceCategory>('admin/service-catalog/categories');
}

export async function createServiceCategory(body: ServiceCategoryCreate) {
  return apiRequest<AdminServiceCategory>(
    'admin/service-catalog/categories',
    jsonRequest('POST', body),
  );
}

export async function updateServiceCategory(id: string, body: ServiceCategoryUpdate) {
  return apiRequest<AdminServiceCategory>(
    `admin/service-catalog/categories/${encodeURIComponent(id)}`,
    jsonRequest('PATCH', body),
  );
}

export async function deactivateServiceCategory(id: string) {
  return apiRequest<void>(`admin/service-catalog/categories/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
}

export async function listAdminServices() {
  return catalogPages<AdminServiceGuide>('admin/service-catalog/services');
}

export async function createService(body: ServiceCreate) {
  return apiRequest<AdminServiceGuide>('admin/service-catalog/services', jsonRequest('POST', body));
}

export async function updateService(id: string, body: ServiceUpdate) {
  return apiRequest<AdminServiceGuide>(
    `admin/service-catalog/services/${encodeURIComponent(id)}`,
    jsonRequest('PATCH', body),
  );
}

export async function deactivateService(id: string) {
  return apiRequest<void>(`admin/service-catalog/services/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
}
