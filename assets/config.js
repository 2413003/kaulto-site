// Kaulto site settings. Edit and commit — no rebuild needed.
window.KAULTO = {
  // Stripe Payment Link for Kaulto Research (£8/month).
  // The Subscribe buttons on the Research page go nowhere until this is set.
  researchCheckout: "https://buy.stripe.com/aFa4gy0Luf00cux9ue7AI03",

  // Stripe customer portal login link, where subscribers cancel or update their card.
  // The "How do I cancel?" answer appears once this is set.
  researchManage: "https://billing.stripe.com/p/login/6oU3cu9i0dVWcux7m67AI00",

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
