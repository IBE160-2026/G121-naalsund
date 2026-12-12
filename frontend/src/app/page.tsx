// `/` (Story 1.7): the static landing for everyone; a signed-in visitor is sent on to `/swing/new`
// by a client island once `/api/me` answers, so a signed-out visitor never sees signed-in content.
import { RedirectIfSignedIn } from "@/modules/identity";
import { LandingPage } from "@/modules/landing";

export default function Home() {
  return (
    <>
      <RedirectIfSignedIn />
      <LandingPage />
    </>
  );
}
