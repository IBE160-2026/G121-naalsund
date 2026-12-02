import { LandingHeader } from "@/shared/layout";

import { ClosingSection } from "./ClosingSection";
import { FaultsSection } from "./FaultsSection";
import { Hero } from "./Hero";
import { HonestySection } from "./HonestySection";
import { HowItWorksSection } from "./HowItWorksSection";
import { LegendSection } from "./LegendSection";

/**
 * `/` (Story 1.7, UX-DR44): a static, server-rendered landing that says what the coach says, how
 * sure it is and when it refuses to guess. Only the mock-mode label is a client island.
 */
export function LandingPage() {
  return (
    <>
      <LandingHeader className="mx-auto max-w-[1440px]" />
      <main className="flex flex-1 flex-col bg-paper">
        <Hero />
        <LegendSection />
        <HowItWorksSection />
        <FaultsSection />
        <HonestySection />
        <ClosingSection />
      </main>
    </>
  );
}
