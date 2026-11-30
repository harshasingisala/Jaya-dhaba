import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { Phone, Navigation, Search, Tag, ChevronRight, ShoppingBag } from "lucide-react";
import menuData from "../data/menu.json";
import PageMeta from "../components/SEO/PageMeta";
import Footer from "../components/Footer";

// Flag: Until confirmed by owner, mutton & pakoda are hidden from display & SEO
const SHOW_MUTTON_AND_PAKODA = false;

const SECTION_BLURBS = {
  "Soups: Veg": "Hot and light, veg and chicken. Manchow, hot and sour, sweet corn, clear and lemon coriander.",
  "Soups: Non-Veg": "Hot and light, veg and chicken. Manchow, hot and sour, sweet corn, clear and lemon coriander.",
  "Starters: Veg": "Gobi 65, chilli paneer, paneer manchurian, mushroom 65 and more.",
  "Starters: Non-Veg": "Chicken 65, chilli chicken, lollipop, drumstick, fish and egg starters.",
  "Basmati Fried Rice": "Fragrant basmati rice tossed with spices, vegetables and meats.",
  "Biryani: Veg": "Veg, paneer, mushroom and kaju biryani. Veg biryani starts at ₹120 for a single.",
  "Biryani: Non-Veg": "Chicken, fry piece, chicken 65, fish and prawns biryani. Chicken biryani mini from ₹140.",
  "Biryani: Family Packs": "Chicken family pack and jumbo pack with a free starter, made for sharing.",
  "Curries: Veg": "Paneer butter masala, kadai paneer, dal tadka and more.",
  "Curries: Non-Veg": "Butter chicken, kadai chicken and rich dhaba gravies.",
  "Egg Dishes": "Boiled egg, omelette, egg curry and egg bhurji.",
  "Indian Breads": "Phulka, chapati, tawa roti, butter roti, ghee roti, paneer paratha, dal fry and dal tadka.",
  "Seafood": "Fish fry from ₹70, fish curry, apollo fish, prawns 65 and chilli prawns.",
  "Fried Rice: Veg": "Veg, egg, chicken, Schezwan and mixed, from ₹80 for a single veg fried rice.",
  "Fried Rice: Non-Veg": "Veg, egg, chicken, Schezwan and mixed, from ₹80 for a single veg fried rice.",
  "Extras / Add-Ons": "Extra raita, salan and accompaniments.",
  "Noodles: Veg": "Quick, filling noodles in Schezwan, Singapore and Manchurian styles.",
  "Noodles: Non-Veg": "Quick, filling noodles in Schezwan, Singapore and Manchurian styles.",
  "Ice Creams & Desserts": "Vanilla, butterscotch, chocolate, mango and gulab jamun.",
  "Catering / Special Offers": "Special family combos and value packs.",
  "Snacks and Maggie": "French fries and Maggie in plain, masala, egg and chicken."
};

export default function MenuPage() {
  const [searchTerm, setSearchTerm] = useState("");
  const [activeCategory, setActiveCategory] = useState("all");

  const filteredCategories = useMemo(() => {
    return menuData
      .filter((cat) => {
        if (!SHOW_MUTTON_AND_PAKODA && cat.isMuttonOrPakoda) return false;
        return true;
      })
      .map((cat) => {
        const matchesCategory = activeCategory === "all" || cat.name === activeCategory;
        if (!matchesCategory) return null;

        const filteredItems = cat.items
          .filter((item) => {
            if (!SHOW_MUTTON_AND_PAKODA && item.isMuttonOrPakoda) return false;
            return true;
          })
          .filter((item) =>
            item.name.toLowerCase().includes(searchTerm.toLowerCase().trim())
          );

        if (filteredItems.length === 0) return null;
        return {
          ...cat,
          items: filteredItems,
        };
      })
      .filter(Boolean);
  }, [searchTerm, activeCategory]);

  return (
    <div className="menu-page-root min-h-screen bg-[var(--bg-primary)] text-[#2d241e]">
      <PageMeta
        title="Jaya Dhaba Menu and Prices | Marredpally, Secunderabad"
        description="Full Jaya Dhaba menu with prices: biryani from ₹120, curries, fish and prawns, fried rice, noodles, soups and desserts. East Marredpally, Secunderabad."
        url="/menu"
      />

      <main className="pt-24 pb-16 px-4 sm:px-6 md:px-10 max-w-6xl mx-auto space-y-10">
        {/* Breadcrumb */}
        <nav aria-label="Breadcrumb" className="text-xs text-stone-600 flex items-center gap-1.5 pt-2">
          <Link to="/" className="hover:text-[#8a2b0e] underline">Home</Link>
          <ChevronRight size={12} />
          <span className="font-semibold text-stone-900">Menu and Prices</span>
        </nav>

        {/* Header Section */}
        <header className="space-y-4 max-w-3xl">
          <h1 className="text-3xl sm:text-5xl font-serif font-bold text-[#8a2b0e] leading-tight">
            Jaya Dhaba Menu and Prices, Marredpally
          </h1>
          <p className="text-sm sm:text-base text-stone-700 leading-relaxed">
            Browse biryani, chicken 65, curries, fish and prawns, fried rice, noodles, soups and desserts. Prices are in rupees. Many dishes come in Single and Full portions. Items with one price come in one portion. Prices exclude GST.
          </p>
          {/* TODO owner: confirm GST line, and confirm menu version. */}
          <p className="text-xs text-stone-500 italic">
            Orders cannot be cancelled once placed. Food is usually ready in 15 to 20 minutes. All items are subject to availability.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <a
              href="tel:+917386185823"
              data-event="click_call"
              className="inline-flex items-center gap-1.5 min-h-[48px] px-5 py-2.5 rounded-full bg-[#8a2b0e] text-white text-xs font-bold uppercase tracking-wider shadow hover:bg-[#72230b] transition"
            >
              <Phone size={14} /> Call 73861 85823
            </a>
            <a
              href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4"
              target="_blank"
              rel="noopener noreferrer"
              data-event="click_directions"
              className="inline-flex items-center gap-1.5 min-h-[48px] px-5 py-2.5 rounded-full border border-stone-300 bg-white/80 text-xs font-bold uppercase tracking-wider text-stone-800 hover:bg-stone-50 transition"
            >
              <Navigation size={14} /> Get directions
            </a>
            <span className="text-xs text-stone-500 font-medium">
              Free delivery above ₹300 nearby
            </span>
          </div>

          {/* Popular shortcuts */}
          <div className="pt-2 text-xs text-stone-600 flex flex-wrap items-center gap-2">
            <span className="font-bold text-stone-800">Popular:</span>
            <a href="#biryani-non-veg" className="underline hover:text-[#8a2b0e]">Chicken Biryani</a>
            <span>·</span>
            <a href="#starters-non-veg" className="underline hover:text-[#8a2b0e]">Chicken 65</a>
            <span>·</span>
            <a href="#seafood" className="underline hover:text-[#8a2b0e]">Fish Fry</a>
            <span>·</span>
            <a href="#curries-non-veg" className="underline hover:text-[#8a2b0e]">Butter Chicken</a>
            <span>·</span>
            <a href="#biryani-veg" className="underline hover:text-[#8a2b0e]">Paneer Biryani</a>
          </div>
        </header>

        {/* Offers Box */}
        <section className="p-6 rounded-2xl bg-gradient-to-r from-amber-50 to-[#fff8eb] border border-amber-300 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-amber-900 font-bold text-sm uppercase tracking-wider">
            <Tag size={16} /> Special Offers
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="bg-white/80 p-3 rounded-xl border border-amber-200">
              <div className="font-bold text-stone-900">Chicken Family Pack</div>
              <div className="text-stone-600 text-[11px] mt-1">Free starter included</div>
            </div>
            <div className="bg-white/80 p-3 rounded-xl border border-amber-200">
              <div className="font-bold text-stone-900">Chicken Jumbo Pack</div>
              <div className="text-stone-600 text-[11px] mt-1">Free starter included</div>
            </div>
            <div className="bg-white/80 p-3 rounded-xl border border-amber-200">
              <div className="font-bold text-stone-900">Paneer Butter Masala</div>
              <div className="text-stone-600 text-[11px] mt-1">2 free phulkas</div>
            </div>
            <div className="bg-white/80 p-3 rounded-xl border border-amber-200">
              <div className="font-bold text-stone-900">Butter Chicken</div>
              <div className="text-stone-600 text-[11px] mt-1">2 free phulkas</div>
            </div>
          </div>
          {/* TODO: Use the pack prices the owner confirms. */}
          <div className="text-[11px] text-stone-600 font-medium">
            Free delivery above ₹300 nearby.
          </div>
        </section>

        {/* Search & Filter Bar */}
        <div className="sticky top-16 z-30 bg-[#fffaf0]/95 backdrop-blur-md py-4 border-y border-stone-200 flex flex-col sm:flex-row gap-3 items-center justify-between">
          <div className="relative w-full sm:w-72">
            <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-stone-400" />
            <input
              type="text"
              placeholder="Search dishes (e.g. 65, biryani, paneer)..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-4 py-2.5 text-xs rounded-xl border border-stone-300 bg-white focus:outline-none focus:border-[#8a2b0e]"
            />
          </div>

          <div className="w-full sm:w-auto flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0 text-xs">
            <button
              onClick={() => setActiveCategory("all")}
              className={`px-3 py-1.5 rounded-lg whitespace-nowrap min-h-[36px] font-semibold transition ${
                activeCategory === "all" ? "bg-[#8a2b0e] text-white" : "bg-white text-stone-700 border border-stone-200"
              }`}
            >
              All Categories
            </button>
            <a
              href="#biryani-non-veg"
              className="px-3 py-1.5 rounded-lg whitespace-nowrap min-h-[36px] font-semibold bg-white text-stone-700 border border-stone-200 hover:border-[#8a2b0e]"
            >
              Biryani
            </a>
            <a
              href="#starters-non-veg"
              className="px-3 py-1.5 rounded-lg whitespace-nowrap min-h-[36px] font-semibold bg-white text-stone-700 border border-stone-200 hover:border-[#8a2b0e]"
            >
              Starters
            </a>
            <a
              href="#curries-non-veg"
              className="px-3 py-1.5 rounded-lg whitespace-nowrap min-h-[36px] font-semibold bg-white text-stone-700 border border-stone-200 hover:border-[#8a2b0e]"
            >
              Curries
            </a>
            <a
              href="#seafood"
              className="px-3 py-1.5 rounded-lg whitespace-nowrap min-h-[36px] font-semibold bg-white text-stone-700 border border-stone-200 hover:border-[#8a2b0e]"
            >
              Seafood
            </a>
            <a
              href="#indian-breads"
              className="px-3 py-1.5 rounded-lg whitespace-nowrap min-h-[36px] font-semibold bg-white text-stone-700 border border-stone-200 hover:border-[#8a2b0e]"
            >
              Roti and Dal
            </a>
          </div>
        </div>

        {/* Menu Items List */}
        <div className="space-y-12">
          {filteredCategories.map((cat) => {
            const sectionId = cat.name
              .toLowerCase()
              .replace(/[\s:/]+/g, "-")
              .replace(/[^\w-]/g, "");

            const blurb = SECTION_BLURBS[cat.name];

            return (
              <section
                key={cat.name}
                id={sectionId}
                className="space-y-4 scroll-mt-32"
              >
                <div className="border-b-2 border-[#8a2b0e]/30 pb-2">
                  <div className="flex items-center justify-between">
                    <h2 className="text-xl sm:text-2xl font-serif font-bold text-[#8a2b0e]">
                      {cat.name}
                    </h2>
                    <span className="text-xs text-stone-500 font-medium">
                      {cat.items.length} {cat.items.length === 1 ? "item" : "items"}
                    </span>
                  </div>
                  {blurb && (
                    <p className="text-xs sm:text-sm text-stone-600 mt-1">
                      {blurb}
                    </p>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {cat.items.map((item) => {
                    const hasTwoPrices = item.p2 !== null && item.p2 !== undefined;
                    return (
                      <div
                        key={item.name}
                        className="p-3.5 rounded-xl bg-white/70 border border-stone-200/80 hover:border-[#8a2b0e]/30 flex justify-between items-center gap-3 transition"
                      >
                        <div className="space-y-0.5">
                          <div className="font-semibold text-sm text-stone-900">{item.name}</div>
                          {hasTwoPrices && (
                            <div className="text-[11px] text-stone-500">Available in Single and Full</div>
                          )}
                          {item.note && (
                            <div className="text-[10px] text-stone-500 italic">{item.note}</div>
                          )}
                        </div>

                        <div className="text-right whitespace-nowrap">
                          {hasTwoPrices ? (
                            <div className="space-y-0.5">
                              <span className="inline-block px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-xs font-bold text-[#8a2b0e]">
                                Single ₹{item.p1}
                              </span>{" "}
                              <span className="inline-block px-2 py-0.5 rounded bg-stone-100 text-xs font-bold text-stone-800">
                                Full ₹{item.p2}
                              </span>
                            </div>
                          ) : (
                            <span className="inline-block px-3 py-1 rounded bg-[#8a2b0e]/10 text-sm font-bold text-[#8a2b0e]">
                              ₹{item.p1}
                            </span>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            );
          })}
        </div>

        {/* CTA under menu per 13-FULL-SITE-COPY.md */}
        <section className="text-center py-8 border-t border-stone-200 space-y-4">
          <div className="flex flex-wrap justify-center gap-3">
            <Link
              to="/#platforms"
              className="px-6 py-3 rounded-full bg-[#8a2b0e] text-white text-xs font-bold uppercase tracking-wider hover:bg-[#72230b] transition shadow"
            >
              Order now
            </Link>
            <a
              href="tel:+917386185823"
              data-event="click_call"
              className="px-6 py-3 rounded-full border border-[#8a2b0e] text-[#8a2b0e] text-xs font-bold uppercase tracking-wider hover:bg-[#8a2b0e]/5 transition"
            >
              Call 73861 85823
            </a>
            <a
              href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4"
              target="_blank"
              rel="noopener noreferrer"
              className="px-6 py-3 rounded-full border border-stone-400 text-stone-800 text-xs font-bold uppercase tracking-wider hover:bg-stone-50 transition"
            >
              Get directions
            </a>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
