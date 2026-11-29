import { expect, test } from '@playwright/test';

test.describe('critical content does not wait for hydration', () => {
  test.use({ javaScriptEnabled: false });

  for (const width of [390, 1440]) {
    test(`homepage hero is opaque without JavaScript at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto('/');
      const title = page.locator('#hero-title');
      await expect(title).toContainText('Home repairs.');
      await expect(title.locator('..')).toHaveCSS('opacity', '1');
      await expect(page.locator('[aria-labelledby="hero-visual-title"]')).toHaveCSS('opacity', '1');
      await expect(page.getByRole('link', { name: 'Skip to content' })).toHaveAttribute(
        'href',
        '#main-content',
      );
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(1);
    });
  }
});
