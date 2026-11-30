import { useState } from "react";
import { Link } from "react-router-dom";
import { Phone, Navigation, UtensilsCrossed, ChevronRight, ChevronDown } from "lucide-react";
import PageMeta from "../components/SEO/PageMeta";
import Footer from "../components/Footer";

/**
 * JAYA DHABA - VEGETARIAN FOOD IN MARREDPALLY
 * Copy per 13-FULL-SITE-COPY.md
 */

const FAQS = [
  {
    q: "Do you have veg biryani?",
    a: "Yes, veg, paneer, mushroom and kaju biryani.",
  },
  {
    q: "What veg starters are available?",
    a: "Gobi 65, chilli paneer, paneer manchurian, mushroom 65, chilli mushroom.",
  },
  {
    q: "What rotis and dals do you serve?",
    a: "Phulka, chapati, tawa roti, butter roti, ghee roti, paneer paratha, dal fry and dal tadka.",
  },
];

export default function VegRestaurantPage() {
  const [openFaq, setOpenFaq] = useState(null);

  return (
    <div className="min-h-screen bg-[var(--bg-primary)] text-[#2d241e]">
      <PageMeta
        title="Veg Food and Veg Biryani in Marredpally | Jaya Dhaba"
        description="Veg biryani from ₹120, paneer biryani, paneer butter masala, dal tadka, gobi 65 and more at Jaya Dhaba, East Marredpally. Open 11 AM to 11 PM."
        url="/veg-restaurant-marredpally"
      />

      <main className="pt-24 pb-16 px-4 sm:px-6 md:px-10 max-w-5xl mx-auto space-y-12">
        {/* Breadcrumb */}
        <nav aria-label="Breadcrumb" className="text-xs text-stone-600 flex items-center gap-1.5 pt-2">
          <Link to="/" className="hover:text-[#8a2b0e] underline">Home</Link>
          <ChevronRight size={12} />
          <Link to="/menu" className="hover:text-[#8a2b0e] underline">Menu</Link>
          <ChevronRight size={12} />
          <span className="font-semibold text-stone-900">Vegetarian Food</span>
        </nav>

        {/* Hero Header */}
        <header className="space-y-4 max-w-3xl">
          <h1 className="text-3xl sm:text-5xl font-serif font-bold text-[#8a2b0e] leading-tight">
            Vegetarian Food in Marredpally
          </h1>
          <p className="text-base sm:text-lg text-stone-800 leading-relaxed">
            Plenty to eat if you are vegetarian: veg, paneer, mushroom and kaju biryani, paneer butter masala, kadai paneer, mixed veg curry, dal tadka, gobi 65, chilli paneer, veg fried rice and noodles, plus rotis and ice cream.
          </p>
          {/* TODO: [Owner confirmation needed: kitchen cross-contamination policy and whether veg and non-veg dishes are prepared using dedicated utensils or separate sections] */}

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
