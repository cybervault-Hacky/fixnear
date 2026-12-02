import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';

test.use({ baseURL: 'https://localhost:3443', ignoreHTTPSErrors: false });
test.beforeEach(() => {
  test.skip(
    process.env.FIXNEAR_E2E_PHASE9 !== '1',
    'Requires guarded migrated disposable local API',
  );
});

for (const width of [320, 390, 768, 1440]) {
  test(`@phase9 real household appliance seller warranty and private history at ${width}px`, async ({
    page,
    context,
  }) => {
    const tokens = JSON.parse(
      readFileSync(process.env.FIXNEAR_PHASE9_TOKEN_FILE!, 'utf8'),
    ) as Record<string, string>;
    await context.addCookies([
      {
        name: '__Host-fixnear-access',
        value: tokens.phase8_customer,
        url: 'https://localhost:3443',
        secure: true,
        httpOnly: true,
        sameSite: 'Strict',
      },
    ]);
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const audit = async () => {
      await expect(page).toHaveTitle(/FixNear/);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true,
      );
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    };
    await page.goto('/dashboard/homepassport');
    await expect(page.getByLabel('Household name', { exact: true })).toBeVisible();
    await page.getByLabel('Household name', { exact: true }).fill(`Isolated home ${width}`);
    await page
      .getByLabel('Private household notes · optional')
      .fill('Private acceptance notes, not technician information.');
    await page.getByRole('button', { name: 'Save household profile', exact: true }).click();
    await expect(page.getByText('Household profile saved.', { exact: true })).toBeVisible();
    await page.reload();
    await expect(page.getByLabel('Household name', { exact: true })).toHaveValue(
      `Isolated home ${width}`,
    );
    await page.getByRole('button', { name: 'Add appliance', exact: true }).click();
    await page.locator('#appliance-name').fill(`Isolated appliance ${width}`);
    await page.locator('#appliance-category').selectOption('air_conditioner');
    await page.locator('#appliance-brand').fill('Customer-entered brand');
    await page.locator('#appliance-model').fill('Customer-entered model');
    await page.locator('#appliance-serial').fill('Private test serial');
    await audit();
    await page
      .getByRole('form', { name: 'Add appliance', exact: true })
      .getByRole('button', { name: 'Add appliance', exact: true })
      .click();
    await expect(
      page.getByText('Appliance saved to your HomePassport.', { exact: true }),
    ).toBeVisible();
    await page.reload();
    await expect(page.getByText(`Isolated appliance ${width}`, { exact: true })).toBeVisible();
    await audit();
    await page.screenshot({
      path: `../docs/phase9-evidence/household-${width}.png`,
      fullPage: true,
    });
    await page.goto('/dashboard/warranties');
    await page.getByRole('button', { name: 'Add warranty', exact: true }).click();
    await page.locator('#warranty-type').selectOption('seller');
    await page
      .locator('#warranty-appliance')
      .selectOption({ label: `Isolated appliance ${width}` });
    await page.locator('#warranty-provider').fill(`Isolated seller ${width}`);
    await page.locator('#warranty-reference').fill('Customer-entered reference');
    const today = new Date();
    await page
      .locator('#warranty-start')
      .fill(new Date(today.getTime() - 86400000).toISOString().slice(0, 10));
    await page
      .locator('#warranty-end')
      .fill(new Date(today.getTime() + 10 * 86400000).toISOString().slice(0, 10));
    await audit();
    await page.getByRole('button', { name: 'Save warranty', exact: true }).click();
    await expect(
      page.getByText('Warranty saved. Its status comes from the recorded dates.'),
    ).toBeVisible();
    const card = page.locator('article').filter({ hasText: `Isolated seller ${width}` });
    await expect(card.getByText('Expires within 30 days')).toBeVisible();
    await card.getByRole('link').click();
    await expect(page.getByRole('heading', { name: 'Warranty update history' })).toBeVisible();
    await expect(page.getByText('No earlier updates recorded.', { exact: true })).toBeVisible();
    await audit();
    await page.getByRole('button', { name: /Edit/ }).first().click();
    await page.locator('#edit-provider').fill(`Updated isolated seller ${width}`);
    await page.getByRole('button', { name: 'Save changes', exact: true }).click();
    await expect(
      page.getByText(
        'Warranty record updated. Previous terms retained; verification reset to unverified.',
      ),
    ).toBeVisible();
    await expect(page.getByText(`Isolated seller ${width} ·`, { exact: false })).toBeVisible();
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Warranty update history' })).toBeVisible();
    await expect(page.getByText(`Isolated seller ${width} ·`, { exact: false })).toBeVisible();
    await audit();
    await page.screenshot({
      path: `../docs/phase9-evidence/warranty-history-${width}.png`,
      fullPage: true,
    });
  });
}
