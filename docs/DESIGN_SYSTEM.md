# FixNear interface contracts

Phase18 builds on the existing frontend rather than replacing its architecture. Product rules, authentication and authorization are not design tokens.

## Foundations

Tailwind v4 is configured in `frontend/app/globals.css` with `@theme inline` (there is no separate Tailwind JS configuration). Geist is locally bundled through the existing `geist` package. Icons are Lucide; motion uses the existing Motion for React dependency.

| Token                           | Use                                                |
| ------------------------------- | -------------------------------------------------- |
| `midnight` / `#101827`          | Primary text, navigation selection, primary action |
| white / `#FFFFFF`               | Content surfaces                                   |
| `lime` / `#B8E986`              | Accent backgrounds with navy text, not white text  |
| `slate` / `#8995A7`             | Brand/decorative color, not small text on white    |
| `muted` / `#536174`             | Secondary text that needs readable contrast        |
| `paper` / `#F8FAF7`             | Workspace background                               |
| `danger`, `danger-soft`         | Error/destructive semantic pairing                 |
| `text-page`, `text-section`     | Fluid, bounded heading scales                      |
| `shadow-card`, `shadow-popover` | Restrained surface elevation                       |

Spacing follows Tailwind's existing 4px unit. Controls use 12px radii; cards 16px; modal surfaces 24px. Avoid stacking unnecessary shadows. Shared field borders use slate (3.03:1 against white); muted text is 6.31:1 against white. Keep text inputs at 16px to avoid mobile browser zoom and cramped form text. Do not use text opacity below readable contrast merely to de-emphasize information.

## Existing components, consolidated

- `components/ui/styles.ts`: shared button variants, sizes and interaction states. Link `Button` and native `DashboardActionButton` share this contract. Use a link for navigation and a button for actions; never substitute clickable divs.
- `ui-field`: shared input/select/textarea class. `DashboardFields`, authentication form constants, HomePassport form constants and marketplace filters use this contract. Preserve `id`/label, `aria-describedby`, required and error attributes when migrating a field.
- `DashboardCard`: common named section with optional action and icon, now based on `ui-card`. Content containers remain server-compatible where possible.
- `DashboardPageHeader` and `SectionHeading`: hierarchy for workspaces and marketing sections. Avoid using homepage-scale headings throughout data-dense tools.
- `BookingStatusPill` uses shared `Badge`. Color supplements explicit status text; it never communicates status alone.
- `Feedback.tsx`: `LoadingState`/`Skeleton`, `EmptyState`, `ErrorState`. Loading placeholders are hidden from assistive technology while the real loading label is announced. Error retry must perform a real reload.
- Existing booking `Notice` remains an inline live error/success message. It is not replaced by a disappearing global toast; important transactional feedback stays readable. Notification changes also use the persistent, dismissible `Toast` component after API confirmation.

## Interaction patterns

- **Dialog / confirmation:** `components/ui/Dialog.tsx`, used for marketplace coverage changes and audited delivery retry. Native `showModal()` supplies top-layer background isolation. Title/description are connected, Tab and Shift+Tab are contained, Escape closes unless a request is busy, and focus returns to the invoking control. Do not launch financial actions from this component. Keep reasons and business validation in the caller.
- **Navigation drawers:** existing Motion drawers retain their layouts. `useDrawerFocus` contains keyboard focus, locks document scrolling, restores trigger focus and works with the inert background. Admin/mobile homepage navigation are nonmodal disclosures rather than pretend dialogs; Escape restores the trigger.
- **Dropdowns:** prefer native `<select>` for choices. It already supports keyboard operation and platform accessibility. Navigation disclosures retain `aria-expanded` and `aria-controls`.
- **Tabs / segmented views:** marketplace view switches remain native buttons with `aria-pressed`. Do not add `role="tab"` without implementing its full arrow-key/tab-panel contract.
- **Tables:** retain semantic table elements and existing overflow containers. Shared workspace cell padding and header styling improve scanning; never hide audit columns merely to fit mobile.
- **Tooltip:** supplementary help only, focus/hover/click accessible and Escape dismissible. Essential instructions remain inline. Never put a form or critical decision inside a tooltip.
- **FAQ:** server-rendered native `<details>/<summary>`, keyboard operable without client state. Answers state real capabilities and limitations.
- **Feedback/toasts:** keep existing persisted inline live feedback for sensitive workflows; the notification-center `Toast` is dismissible and never timed away. Do not report success before the backend confirms it.

## Motion

Micro interactions are 180–200ms; workspace entrance is 240ms; section reveal is 480ms. Prefer opacity and transforms. `PageEntrance` animates a workspace mount, not a full-screen route exit. Motion never disables controls or delays a mutation.

Reduced motion disables transforms/transitions/animations through both component decisions and CSS. Scroll reveals and entrances use stable SSR initial attributes plus a reduced-motion CSS visibility override, preventing server/client hydration mismatches and making content visible immediately. Forced smooth document scrolling and the endlessly floating hero card were removed. Explicit search-result scrolling retains its existing user-triggered behavior with a reduced-motion alternative.

The existing custom cursor is now only a direct-positioned, pointer-events-none link/button halo. It never hides the native cursor, does not use a spring/lag, disappears during pointer-down selection and on form fields, and is absent on touch/coarse pointers or reduced motion.

## Truthful interface copy

Keep demo/session-only and disconnected states visible. A preferred appointment window is not confirmed availability. Platform technician review is not government certification. Warranty upload is not coverage validation. Payment screens remain simulations and refund requests remain manual-review preparation only. Homepage calls to action link to implemented login/application routes; they do not imply the live identity service is configured.

## Testing and remaining scope

`e2e/phase18-design.spec.ts` covers responsive layouts, automated WCAG scans, keyboard drawers/disclosures, FAQ, native modal confirmation and cursor/reduced-motion behavior. Accessibility scans cover representative disconnected/demo states; they are not a screen-reader audit or proof that every authenticated record state is accessible. See `PHASE18_FINAL_REPORT.md` for exact results, baseline failures, performance measurements and limitations.
