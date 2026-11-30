import { Link } from "react-router-dom";
import { Phone, Navigation, MapPin, Clock } from "lucide-react";
import PageMeta from "../components/SEO/PageMeta";
import Footer from "../components/Footer";
import GoogleMap from "../components/GoogleMap";

/**
 * JAYA DHABA - LOCATION & DIRECTIONS
 * Copy per 13-FULL-SITE-COPY.md
 */

export default function LocationPage() {
  return (
    <div className="min-h-screen bg-[var(--bg-primary)] text-[#2d241e]">
      <PageMeta
        title="Jaya Dhaba Address and Phone | Next to Deccan Club"
        description="10-3-152, next to Deccan Club, East Nehru Nagar, Teachers Colony, Marredpally, Secunderabad 500026. Call 73861 85823. Open daily 11 AM to 11 PM."
        url="/location"
      />

      <main className="pt-24 pb-16 px-4 sm:px-6 md:px-10 max-w-5xl mx-auto space-y-12">
        {/* Header */}
        <header className="space-y-4 max-w-3xl">
          <h1 className="text-3xl sm:text-5xl font-serif font-bold text-[#8a2b0e] leading-tight">
            Jaya Dhaba Address, Phone and Directions
          </h1>
          <p className="text-base sm:text-lg text-stone-800 leading-relaxed">
            Where Marredpally Comes to Eat: find us right next to Deccan Club in Teachers Colony, East Marredpally.
          </p>
        </header>

        {/* Location & Details Card */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-stretch">
          <div className="p-8 rounded-3xl bg-white border border-[#8a2b0e]/15 shadow-sm space-y-6 flex flex-col justify-between">
            <div className="space-y-6">
              <div className="flex items-start gap-3">
                <MapPin size={22} className="text-[#8a2b0e] flex-shrink-0 mt-1" />
                <div>
                  <h2 className="text-xs font-bold uppercase tracking-wider text-[#8a2b0e] mb-1">
                    Address
                  </h2>
                  <address className="not-italic text-stone-800 leading-relaxed font-medium">
                    <strong>Jaya Dhaba</strong><br />
                    10-3-152, Next to Deccan Club,<br />
                    East Nehru Nagar, Teachers Colony,<br />
                    East Marredpally, Secunderabad,<br />
                    Telangana 500026
                  </address>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <Phone size={20} className="text-[#8a2b0e] flex-shrink-0 mt-0.5" />
                <div>
                  <h2 className="text-xs font-bold uppercase tracking-wider text-[#8a2b0e] mb-1">
                    Phone
                  </h2>
                  <p className="text-base font-bold text-stone-900">
                    <a href="tel:+917386185823" className="text-[#8a2b0e] hover:underline">+91 73861 85823</a>
                  </p>
                  <p className="text-xs text-stone-500 mt-0.5">Direct phone for pickup and delivery</p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <Clock size={20} className="text-[#8a2b0e] flex-shrink-0 mt-0.5" />
                <div>
                  <h2 className="text-xs font-bold uppercase tracking-wider text-[#8a2b0e] mb-1">
                    Hours
                  </h2>
                  <p className="text-stone-800 font-semibold text-sm">Open daily, 11 AM to 11 PM</p>
                  <p className="text-xs text-stone-500 mt-0.5">Free delivery above ₹300 nearby</p>
                </div>
              </div>
            </div>

            <div className="pt-4 flex flex-wrap gap-3">
              <a
                href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4"
                target="_blank"
                rel="noopener noreferrer"
                data-event="click_directions"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-full bg-[#8a2b0e] text-white text-xs font-bold uppercase tracking-wider shadow hover:bg-[#72230b] transition"
              >
                <Navigation size={14} /> Open in Google Maps
              </a>
              <a
                href="tel:+917386185823"
                data-event="click_call"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-full border border-[#8a2b0e] text-[#8a2b0e] text-xs font-bold uppercase tracking-wider hover:bg-[#8a2b0e]/5 transition"
              >
                <Phone size={14} /> Call 73861 85823
              </a>
            </div>
          </div>

          <div className="rounded-3xl overflow-hidden border border-[#8a2b0e]/20 shadow-sm min-h-[360px]">
            <GoogleMap height="100%" />
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
