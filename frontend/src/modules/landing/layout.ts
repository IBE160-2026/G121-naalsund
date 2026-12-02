// Shared landing layout classes: 20px phone gutter, 32px tablet, 80px outer margin from 1024px;
// sections 120px apart on desktop (half the gap above and below each band), 64px on the phone.
export const BAND_INNER = "mx-auto w-full max-w-[1440px] px-gutter-mobile md:px-7 lg:px-[80px]";
export const BAND_PADDING = "py-7 lg:py-[calc(var(--spacing-section-gap-landing)/2)]";
export const SECTION_TITLE = "type-screen-headline-mobile text-ink md:type-display-section";
export const SECTION_BODY = "type-body-lg text-ink-2";
// Landing CTA links: wrap instead of overflowing at 200% text; 56px (52px from 768px) at 100%.
export const LANDING_CTA = "h-auto min-h-14 py-3 text-center whitespace-normal md:h-auto md:min-h-13";
