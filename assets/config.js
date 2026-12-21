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

  // Google tag ID from Google Analytics (Admin > Data streams > the web stream > tag instructions).
  // GTM-K4NC923T is the Kaulto stream's tag; it sends to Measurement ID G-L3DJXR09S2.
  // Empty switches analytics off. It runs without a cookie question; visitors can switch it off
  // with the link in the Privacy section of the Important information page.
  analyticsId: "GTM-K4NC923T",

  // Newsletter sign-ups are emailed to this address by FormSubmit (formsubmit.co), one email each.
  // A new address has to be activated once: FormSubmit emails it a link after the first sign-up.
  signups: "g@kaulto.com"
};
