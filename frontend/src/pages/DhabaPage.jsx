import { useState } from "react";
import { Link } from "react-router-dom";
import { Phone, Navigation, UtensilsCrossed, ChevronRight, ChevronDown } from "lucide-react";
import PageMeta from "../components/SEO/PageMeta";
import Footer from "../components/Footer";

/**
 * JAYA DHABA - DHABA IN MARREDPALLY
 * Copy per 13-FULL-SITE-COPY.md
 */

const FAQS = [
  {
    q: "Is Jaya Dhaba a veg or non veg dhaba?",
    a: "Both.",
  },
  {
    q: "Is it halal?",
    a: "Yes.",
  },
  {
    q: "What are your hours?",
    a: "11 AM to 11 PM daily.",
  },
];

export default function DhabaPage() {
  const [openFaq, setOpenFaq] = useState(null);

  return (
    <div className="min-h-screen bg-[var(--bg-primary)] text-[#2d241e]">
      <PageMeta
        title="Dhaba in Marredpally, Secunderabad | Jaya Dhaba"
        description="Looking for a dhaba in Marredpally? Jaya Dhaba serves halal chicken 65, butter chicken, biryani, rotis and fried rice. Open daily 11 AM to 11 PM."
        url="/dhaba-in-marredpally"
      />

      <main className="pt-24 pb-16 px-4 sm:px-6 md:px-10 max-w-5xl mx-auto space-y-12">
        {/* Breadcrumb */}
        <nav aria-label="Breadcrumb" className="text-xs text-stone-600 flex items-center gap-1.5 pt-2">
          <Link to="/" className="hover:text-[#8a2b0e] underline">Home</Link>
          <ChevronRight size={12} />
          <span className="font-semibold text-stone-900">Dhaba in Marredpally</span>
        </nav>

        {/* Hero Header */}
        <header className="space-y-4 max-w-3xl">
          <h1 className="text-3xl sm:text-5xl font-serif font-bold text-[#8a2b0e] leading-tight">
            Dhaba in Marredpally, Secunderabad
          </h1>
          <p className="text-base sm:text-lg text-stone-800 leading-relaxed">
            Jaya Dhaba brings dhaba style food to East Marredpally: hot starters, rich curries, fresh rotis and big plates of rice. It is a relaxed place for families, friends and office teams, with meals that usually cost ₹200 to ₹400 per person and food that is 100% halal.
          </p>

          <div className="flex flex-wrap gap-3 pt-2">
            <a
              href="tel:+917386185823"
              data-event="click_call"
              className="inline-flex items-center gap-2 min-h-[48px] px-6 py-3 rounded-full bg-[#8a2b0e] text-white text-xs font-bold uppercase tracking-wider shadow hover:bg-[#72230b] transition"
            >
              <Phone size={14} /> Call 73861 85823
            </a>
            <a
              href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4"
              target="_blank"
              rel="noopener noreferrer"
              data-event="click_directions"
              className="inline-flex items-center gap-2 min-h-[48px] px-6 py-3 rounded-full border border-stone-300 bg-white text-xs font-bold uppercase tracking-wider text-stone-800 hover:bg-stone-50 transition"
            >
              <Navigation size={14} /> Get Directions
            </a>
            <Link
              to="/menu"
              className="inline-flex items-center gap-2 min-h-[48px] px-6 py-3 rounded-full border border-amber-600 text-amber-800 bg-amber-50 text-xs font-bold uppercase tracking-wider hover:bg-amber-100 transition"
            >
              <UtensilsCrossed size={14} /> View Menu
            </Link>
          </div>
        </header>

        {/* Content Sections */}
        <div className="space-y-8">
          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Curries and rotis
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              Butter chicken, kadai chicken, chicken curry, paneer butter masala, kadai paneer and dal tadka, served with phulka, tawa roti, butter roti or ghee roti.
            </p>
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Starters
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              Chicken 65, chilli chicken, drumstick, lollipop, gobi 65 and chilli paneer.
            </p>
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Veg and non veg
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              A full veg menu and a full non veg menu, all halal.
            </p>
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-[#fff8eb] border border-[#8a2b0e]/20 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Easy to find
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              We are next to Deccan Club in Teachers Colony, a short ride from West Marredpally, Sainikpuri and Kompally.
            </p>
          </section>
        </div>

        {/* FAQs */}
        <section className="space-y-4">
          <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
            Frequently Asked Questions
          </h2>
          <div className="space-y-3">
            {FAQS.map((faq, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div key={faq.q} className="rounded-xl border border-stone-200 bg-white/80 overflow-hidden">
                  <button
                    type="button"
                    onClick={() => setOpenFaq(isOpen ? null : idx)}
                    className="w-full text-left px-5 py-4 flex justify-between items-center gap-4 text-stone-900 font-semibold text-sm hover:bg-stone-50 transition"
                  >
                    <span>{faq.q}</span>
                    <ChevronDown size={18} className={`text-[#8a2b0e] transition-transform ${isOpen ? "rotate-180" : ""}`} />
                  </button>
                  {isOpen && (
                    <div className="px-5 pb-4 text-xs sm:text-sm text-stone-700 leading-relaxed border-t border-stone-100 pt-3">
                      {faq.a}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
