// Kaulto site settings. Edit and commit — no rebuild needed.
window.KAULTO = {
  // Stripe Payment Link for Kaulto Signals (£8/month). In Stripe, turn on
  // "Collect customers' phone numbers" so subscribers can get texts.
  // While this is empty, the Signals page shows a waitlist form instead.
  signalsCheckout: "",

  // Public contact email, shown in the footer and on the Important information page.
  email: "",

  // Investor portal sign-in.
  portal: "https://2413003.github.io/kaulto-investor-portal/",

  // Every form saves to the "leads" collection of this Firebase project.
  // Add the rule in firebase/leads.rules to the project's Firestore rules first.
  firebase: {
    projectId: "kaulto-investor-dashboard",
    apiKey: "AIzaSyAJioajokVOh_a0DH9vldeCAz2jzTTzMG8"
  }
};
