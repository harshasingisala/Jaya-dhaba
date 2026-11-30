import { useState } from "react";
import { Link } from "react-router-dom";
import { Phone, Navigation, UtensilsCrossed, ChevronRight, ChevronDown } from "lucide-react";
import PageMeta from "../components/SEO/PageMeta";
import Footer from "../components/Footer";

/**
 * JAYA DHABA - BIRYANI IN MARREDPALLY
 * Copy per 13-FULL-SITE-COPY.md
 */

const FAQS = [
  {
    q: "Is the biryani halal?",
    a: "Yes, 100% halal.",
  },
  {
    q: "Do you have veg biryani?",
    a: "Yes, veg, paneer, mushroom and kaju.",
  },
  {
    q: "Do you deliver biryani?",
    a: "Yes, free above ₹300 nearby and on Swiggy and Zomato.",
  },
  {
    q: "What is the cheapest biryani?",
    a: "Veg biryani single from ₹120, then chicken biryani mini from ₹140.",
  },
];

export default function BiryaniPage() {
  const [openFaq, setOpenFaq] = useState(null);

  return (
    <div className="min-h-screen bg-[var(--bg-primary)] text-[#2d241e]">
      <PageMeta
        title="Biryani in Marredpally | Halal Biryani at Jaya Dhaba"
        description="Halal biryani in East Marredpally from ₹120. Veg, paneer, chicken, fish and prawns biryani. Dine in, takeaway or free delivery above ₹300."
        url="/biryani-marredpally"
      />

      <main className="pt-24 pb-16 px-4 sm:px-6 md:px-10 max-w-5xl mx-auto space-y-12">
        {/* Breadcrumb */}
        <nav aria-label="Breadcrumb" className="text-xs text-stone-600 flex items-center gap-1.5 pt-2">
          <Link to="/" className="hover:text-[#8a2b0e] underline">Home</Link>
          <ChevronRight size={12} />
          <Link to="/menu" className="hover:text-[#8a2b0e] underline">Menu</Link>
          <ChevronRight size={12} />
          <span className="font-semibold text-stone-900">Biryani in Marredpally</span>
        </nav>

        {/* Hero Header */}
        <header className="space-y-4 max-w-3xl">
          <h1 className="text-3xl sm:text-5xl font-serif font-bold text-[#8a2b0e] leading-tight">
            Biryani in Marredpally, Secunderabad
          </h1>
          <p className="text-base sm:text-lg text-stone-800 leading-relaxed">
            Biryani is why many people first find Jaya Dhaba. We cook it in handis and serve it hot with raita, with a menu that works for vegetarians, chicken lovers and seafood fans alike. If you are searching for biryani near me around Teachers Colony, Deccan Club or West Marredpally, we are the dhaba next to Deccan Club.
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

        {/* Main Content Sections */}
        <div className="space-y-8">
          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Veg biryani
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              Veg biryani, paneer biryani, mushroom biryani and kaju biryani. A single veg biryani starts at ₹120, which makes it one of the best value meals in the area.
            </p>
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Chicken biryani
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              Chicken biryani mini, handi biryani, chicken 65 biryani, special fry piece biryani, boneless chicken biryani and lollipop biryani.
            </p>
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Fish and prawns biryani
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              Fish biryani and prawns biryani for seafood fans.
            </p>
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-white/70 border border-[#8a2b0e]/15 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Single or Full?
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              A Single suits one person. A Full is good for two or for a hungry one.
            </p>
            {/* TODO owner: confirm portion guidance. */}
          </section>

          <section className="p-6 sm:p-8 rounded-2xl bg-[#fff8eb] border border-[#8a2b0e]/20 space-y-3">
            <h2 className="text-2xl font-serif font-bold text-[#8a2b0e]">
              Family packs
            </h2>
            <p className="text-stone-700 leading-relaxed text-sm sm:text-base">
              Our chicken family pack and jumbo pack come with a free starter. See the family pack page.
            </p>
            <div className="pt-2">
              <Link
                to="/biryani-family-pack-marredpally"
                className="text-xs font-bold text-[#8a2b0e] underline hover:opacity-80"
              >
                Go to Family Pack Biryani Page →
              </Link>
            </div>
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
