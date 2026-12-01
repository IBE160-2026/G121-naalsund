"""The one library consent (AR-22, AR-24, UX-DR36). Defined here and nowhere else.

Changing the text means a new version: sign-ups that accepted an older version get
`422 consent_outdated` and the form shows the new text.
"""

from dataclasses import dataclass

CONSENT_VERSION = "2026-11-25"
CONSENT_TEXT = (
    "I understand that every swing clip I send is stored in my swing library on the AIcoach server "
    "until I delete it."
)


@dataclass(frozen=True)
class Consent:
    version: str
    text: str


CURRENT_CONSENT = Consent(version=CONSENT_VERSION, text=CONSENT_TEXT)
