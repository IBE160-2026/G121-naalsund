// Sign-up copy (Story 1.4 ACs; approved as written, D1).
export const COPY = {
  title: "Create your account",
  subtitle: "Email, password and one consent.",
  email: "Email",
  password: "Password",
  submit: "Create account",
  consentHint: "Tick the box to create your account.",
  stored: "AIcoach stores your swing clips, results, key frames and coach chats.",
  deletable: "You can delete your account and every swing from the Account page at any time.",
  rightHanded: "AIcoach reads right-handed swings for now.",
  haveAccount: "Have an account?",
  signIn: "Sign in",
  emailInvalid: "Enter a valid email address.",
  passwordInvalid: "Use a password of 8 to 72 characters.",
  emailTaken: "An account with this email already exists.",
  signInInstead: "Sign in instead?",
  consentRequired: "Tick the box to create your account.",
  consentOutdated: "The consent text has changed. Read it and tick the box again.",
  network: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.",
  failed: "Couldn't create your account. Try again.",
  loadFailed: "Couldn't load this.",
  tryAgain: "Try again.",
  consentLoading: "Library consent (loading)",
} as const;

// Sign-in copy (Story 1.5 ACs; approved as written, D1). Lines the AC does not give are the
// conservative choices recorded in the spec's Design Notes.
export const SIGNIN_COPY = {
  title: "Welcome back",
  subtitle: "Sign in to see your swings.",
  email: "Email",
  password: "Password",
  submit: "Sign in",
  createAccount: "Create an account",
  mismatch: "That email and password don't match.",
  emailInvalid: "Enter a valid email address.",
  network: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.",
  failed: "Couldn't sign you in. Try again.",
} as const;
