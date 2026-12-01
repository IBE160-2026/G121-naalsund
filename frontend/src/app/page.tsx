// Placeholder home page (Story 1.1, styled in Story 1.3). Story 1.7 replaces it with the landing page.
import { Wordmark } from "@/shared/layout";

import { MockModeLabel } from "./mock-mode-label";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-start gap-2 bg-paper px-gutter-mobile py-7">
      <h1>
        <Wordmark size="signin" />
      </h1>
      <MockModeLabel />
    </main>
  );
}
