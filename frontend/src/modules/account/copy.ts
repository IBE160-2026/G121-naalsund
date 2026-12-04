// Account page copy (UX-DR40, UX-DR41). The sign-out failure line is not given by the AC (conservative wording).

/** "1 analysis" / "n analyses" (`[ASSUMPTION]` singular for a count of 1). */
export function analysesLabel(count: number): string {
  return count === 1 ? "1 analysis" : `${count} analyses`;
}

/** "1 swing clip" / "n swing clips". */
export function clipsLabel(count: number): string {
  return count === 1 ? "1 swing clip" : `${count} swing clips`;
}

export const ACCOUNT_COPY = {
  title: "Account",
  signOut: "Sign out",
  signOutFailed: "Couldn't sign you out. Try again.",
  deleteAccount: "Delete account",
  deleteAccountMeta: "Removes every analysis, result, key frame and swing clip.",
  deleteTitle: "Delete your account?",
  deleteConsequences: (analyses: number, clips: number) =>
    `This removes ${analysesLabel(analyses)} with their results and key frames, and ${clipsLabel(clips)}. ` +
    "It cannot be undone, and you will not be able to sign in again.",
  deleteConfirm: "Delete everything",
  deleteKeep: "Keep my account",
  deleteFailed: "Couldn't delete. Nothing was removed. Try again.",
} as const;
