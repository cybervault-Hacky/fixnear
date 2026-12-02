import type { Page } from '@playwright/test';
import type { CustomerDashboard } from '../../lib/api/customer-dashboard';

// Isolated automated-test response only. Never imported by application code.
export const emptyCustomerDashboard: CustomerDashboard = {
  as_of: '2026-11-30',
  profile: { display_name: 'Test Customer', verified_email: null },
  counts: { upcoming: 0, active: 0, completed: 0, appliances: 0, warranties: 0 },
  upcoming: [],
  active: [],
  completed: [],
  appliances: [],
  warranties: [],
  history: [],
};
export async function authorizeTestWorkspace(page: Page) {
  await page.route('**/api/backend/v1/customer/dashboard', (route) =>
    route.fulfill({ json: emptyCustomerDashboard }),
  );
}
