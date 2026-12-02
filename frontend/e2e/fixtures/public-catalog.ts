import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { ServiceGuide } from '../../lib/api/service-catalog';

// Existing approved migration content, isolated to automated test fixtures.
const seed = JSON.parse(
  readFileSync(
    resolve(__dirname, '../../../backend/migrations/versions/service_catalog_seed.json'),
    'utf8',
  ),
) as Omit<ServiceGuide, 'id' | 'category'>[];
export const publicCatalog: ServiceGuide[] = seed.map((service, index) => ({
  ...service,
  id: `00000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
  category: {
    id: '00000000-0000-4000-8000-000000000020',
    slug: 'appliance-repair',
    title: 'Appliance repair',
    description: 'Test catalog category',
    display_order: 0,
  },
}));
