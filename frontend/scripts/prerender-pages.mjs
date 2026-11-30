import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const siteUrl = 'https://www.jayadhaba.online';

// Read clean menuData
const menuDataPath = path.resolve(__dirname, '../src/data/menu.json');
const menuData = JSON.parse(fs.readFileSync(menuDataPath, 'utf8'));

// Common Header Navigation HTML per 13-FULL-SITE-COPY.md:
// Nav: Home, Our Story, Menu, Gallery, Order, Visit Us
const headerNavHtml = `
<header class="site-header" style="background:#fffaf0;border-bottom:1px solid rgba(138,43,14,0.12);position:sticky;top:0;z-index:90;box-shadow:0 1px 3px rgba(0,0,0,0.04);">
  <div style="max-width:1100px;margin:0 auto;display:flex;justify-content:space-between;align-items:center;padding:14px 20px;">
    <a href="/" style="font-family:'Playfair Display',serif;font-size:24px;font-weight:700;color:#8a2b0e;text-decoration:none;">
      Jaya Dhaba <span style="font-size:12px;color:#2d241e;font-weight:normal;font-family:sans-serif;">Marredpally</span>
    </a>
    <nav style="display:flex;gap:18px;align-items:center;" aria-label="Main Navigation">
      <a href="/" style="color:#2d241e;text-decoration:none;font-weight:600;font-size:14px;">Home</a>
      <a href="/#owner" style="color:#2d241e;text-decoration:none;font-weight:600;font-size:14px;">Our Story</a>
      <a href="/menu" style="color:#2d241e;text-decoration:none;font-weight:600;font-size:14px;">Menu</a>
      <a href="/#gallery" style="color:#2d241e;text-decoration:none;font-weight:600;font-size:14px;">Gallery</a>
      <a href="/#platforms" style="color:#2d241e;text-decoration:none;font-weight:600;font-size:14px;">Order</a>
      <a href="/location" style="color:#2d241e;text-decoration:none;font-weight:600;font-size:14px;">Visit Us</a>
    </nav>
  </div>
</header>
`;

// Common Sticky Mobile Action Dock HTML: Call, Directions, Menu, Order
const mobileDockHtml = `
<nav class="mobile-action-bar" style="position:fixed;bottom:0;left:0;right:0;z-index:99;background:rgba(255,250,240,0.96);border-top:1px solid rgba(138,43,14,0.2);padding:6px;box-shadow:0 -4px 20px rgba(0,0,0,0.12);backdrop-filter:blur(8px);" aria-label="Mobile quick actions">
  <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px;max-width:500px;margin:0 auto;text-align:center;">
    <a href="tel:+917386185823" data-event="click_call" style="min-height:50px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#8a2b0e;text-decoration:none;font-weight:bold;font-size:11px;border-radius:10px;">
      <span style="font-size:16px;">📞</span><span>Call</span>
    </a>
    <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" data-event="click_directions" style="min-height:50px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#8a2b0e;text-decoration:none;font-weight:bold;font-size:11px;border-radius:10px;">
      <span style="font-size:16px;">📍</span><span>Directions</span>
    </a>
    <a href="/menu" data-event="view_menu" style="min-height:50px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#8a2b0e;text-decoration:none;font-weight:bold;font-size:11px;border-radius:10px;">
      <span style="font-size:16px;">🍽️</span><span>Menu</span>
    </a>
    <a href="tel:+917386185823" data-event="click_order_modal" style="min-height:50px;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#8a2b0e;color:#fff;border-radius:10px;text-decoration:none;font-weight:bold;font-size:11px;">
      <span style="font-size:16px;">🛵</span><span>Order</span>
    </a>
  </div>
</nav>
`;

// Common Footer with exact NAP HTML per 13-FULL-SITE-COPY.md
const footerHtml = `
<footer class="site-footer" style="background:#fffaf0;border-top:1px solid rgba(45,36,30,0.1);padding:48px 20px 84px 20px;color:#2d241e;font-size:14px;line-height:1.6;">
  <div style="max-width:1100px;margin:0 auto;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:32px;">
    <div>
      <div style="font-family:'Playfair Display',serif;font-size:24px;font-weight:bold;color:#8a2b0e;margin-bottom:6px;">Jaya Dhaba</div>
      <p style="font-size:11px;font-weight:bold;text-transform:uppercase;letter-spacing:0.15em;color:#8a2b0e;margin-bottom:8px;">Taste of Marredpally, Dhaba Style.</p>
      <p style="color:#555;font-size:13px;margin:0 0 10px 0;">Serving East Marredpally since 2016. Halal dhaba and restaurant right next to Deccan Club in Teachers Colony.</p>
      <div style="display:inline-block;padding:3px 8px;background:rgba(34,197,94,0.1);border:1px solid rgba(34,197,94,0.3);border-radius:6px;font-size:10px;font-weight:bold;color:#15803d;text-transform:uppercase;letter-spacing:0.1em;">
        100% Halal
      </div>
    </div>
    <div>
      <h4 style="font-size:12px;font-weight:bold;text-transform:uppercase;letter-spacing:0.15em;color:#2d241e;margin-bottom:12px;">Navigation</h4>
      <ul style="list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:6px;font-size:13px;">
        <li><a href="/menu" style="color:#555;text-decoration:none;">Menu</a></li>
        <li><a href="/#owner" style="color:#555;text-decoration:none;">Our Story</a></li>
        <li><a href="/#platforms" style="color:#555;text-decoration:none;">Order</a></li>
        <li><a href="/location" style="color:#555;text-decoration:none;">Visit Us</a></li>
        <li><a href="/biryani-marredpally" style="color:#555;text-decoration:none;">Biryani in Marredpally</a></li>
        <li><a href="/chicken-65-marredpally" style="color:#555;text-decoration:none;">Chicken 65</a></li>
        <li><a href="/dhaba-in-marredpally" style="color:#555;text-decoration:none;">Dhaba Favourites</a></li>
        <li><a href="/biryani-family-pack-marredpally" style="color:#555;text-decoration:none;">Family Packs</a></li>
      </ul>
    </div>
    <div>
      <h4 style="font-size:12px;font-weight:bold;text-transform:uppercase;letter-spacing:0.15em;color:#2d241e;margin-bottom:12px;">Hours and Delivery</h4>
      <p style="margin:0 0 6px 0;"><strong>Every day:</strong> 11 AM to 11 PM</p>
      <p style="margin:0 0 6px 0;color:#8a2b0e;font-weight:bold;">Free delivery above ₹300 nearby.</p>
      <p style="margin:0 0 8px 0;font-size:12px;color:#666;">Most meals cost ₹200 to ₹400 per person</p>
      <p style="margin:6px 0 0 0;"><a href="https://www.instagram.com/jaya_dhaba/" target="_blank" rel="noopener noreferrer" style="color:#8a2b0e;text-decoration:none;font-weight:600;">@jaya_dhaba on Instagram</a></p>
      <p style="margin:4px 0 0 0;font-size:12px;"><a href="https://www.zomato.com/hyderabad/jaya-dhaba-marredpally-secunderabad" target="_blank" rel="noopener noreferrer" style="color:#555;">Order on Zomato</a> · <a href="https://www.swiggy.com/city/hyderabad/jaya-dhaba-secunderabad-rest1207238" target="_blank" rel="noopener noreferrer" style="color:#555;">Order on Swiggy</a></p>
    </div>
    <div>
      <h4 style="font-size:12px;font-weight:bold;text-transform:uppercase;letter-spacing:0.15em;color:#2d241e;margin-bottom:12px;">Location and Contact (NAP)</h4>
      <address style="font-style:normal;line-height:1.5;color:#444;font-size:13px;margin-bottom:10px;">
        <strong>Jaya Dhaba</strong><br>
        10-3-152, Next to Deccan Club,<br>
        East Nehru Nagar, Teachers Colony,<br>
        East Marredpally, Secunderabad,<br>
        Telangana 500026
      </address>
      <p style="margin:0 0 8px 0;"><a href="tel:+917386185823" data-event="click_call" style="color:#8a2b0e;font-weight:bold;font-size:15px;text-decoration:none;">+91 73861 85823</a></p>
      <p style="margin:0;"><a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" data-event="click_directions" style="color:#8a2b0e;font-weight:bold;font-size:12px;text-transform:uppercase;letter-spacing:0.05em;">Get directions on Google Maps →</a></p>
    </div>
  </div>
  <div style="max-width:1100px;margin:32px auto 0 auto;padding-top:20px;border-top:1px solid rgba(45,36,30,0.1);text-align:center;">
    <p lang="te" style="font-size:14px;color:#8a2b0e;font-weight:500;margin-bottom:10px;">సికింద్రాబాద్ మారేడ్‌పల్లిలో హలాల్ దాబా, జయ దాబా.</p>
    <p style="font-size:12px;color:#777;margin:0;">© 2026 Jaya Dhaba. Website by Sunil Behera.</p>
    <p style="font-size:11px;color:#888;margin:6px 0 0 0;"><a href="/menu" style="color:#666;">Menu</a> · <a href="/#owner" style="color:#666;">Our Story</a> · <a href="/#platforms" style="color:#666;">Order</a> · <a href="/location" style="color:#666;">Visit Us</a> · <a href="/terms" style="color:#666;">Terms</a> · <a href="/privacy" style="color:#666;">Privacy</a></p>
  </div>
</footer>
`;

const baseRestaurantSchema = {
  "@context": "https://schema.org",
  "@type": "Restaurant",
  "@id": "https://www.jayadhaba.online/#restaurant",
  "name": "Jaya Dhaba",
  "alternateName": "Jaya Dhaba Marredpally",
  "slogan": "Taste of Marredpally, Dhaba Style.",
  "foundingDate": "2016",
  "description": "Halal dhaba and restaurant in East Marredpally, Secunderabad since 2016. Chicken 65, biryani, butter chicken, fish and more. Open 11 AM to 11 PM. Call 73861 85823.",
  "url": "https://www.jayadhaba.online/",
  "hasMenu": "https://www.jayadhaba.online/menu",
  "image": ["https://www.jayadhaba.online/og-image.jpg"],
  "telephone": "+917386185823",
  "priceRange": "₹200 to ₹400",
  "servesCuisine": ["Dhaba", "North Indian", "Andhra", "Biryani", "Mughlai", "Seafood", "Indo-Chinese"],
  "currenciesAccepted": "INR",
  "paymentAccepted": "Cash, Credit Card, UPI",
  "acceptsReservations": false,
  "hasMap": "https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "10-3-152, Next to Deccan Club, East Nehru Nagar, Teachers Colony",
    "addressLocality": "East Marredpally, Secunderabad",
    "addressRegion": "Telangana",
    "postalCode": "500026",
    "addressCountry": "IN"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": 17.4437611,
    "longitude": 78.5074877
  },
  "openingHoursSpecification": [{
    "@type": "OpeningHoursSpecification",
    "dayOfWeek": ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"],
    "opens": "11:00",
    "closes": "23:00"
  }],
  "areaServed": ["East Marredpally", "West Marredpally", "Teachers Colony", "Secunderabad"],
  "sameAs": [
    "https://www.instagram.com/jaya_dhaba/",
    "https://www.zomato.com/hyderabad/jaya-dhaba-marredpally-secunderabad",
    "https://www.swiggy.com/city/hyderabad/jaya-dhaba-secunderabad-rest1207238"
  ]
};

export const publicPages = [
  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 1. HOME ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/',
    title: 'Jaya Dhaba Marredpally | Halal Dhaba in Secunderabad',
    description: 'Halal dhaba and restaurant in East Marredpally, Secunderabad since 2016. Biryani, chicken 65, butter chicken and fish. Open 11 AM to 11 PM. Call 73861 85823.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@graph": [
          {
            "@type": "WebSite",
            "@id": "https://www.jayadhaba.online/#website",
            "url": "https://www.jayadhaba.online/",
            "name": "Jaya Dhaba",
            "inLanguage": "en-IN",
            "publisher": {"@id": "https://www.jayadhaba.online/#restaurant"}
          },
          {
            "@type": "WebPage",
            "@id": "https://www.jayadhaba.online/#webpage",
            "url": "https://www.jayadhaba.online/",
            "name": "Jaya Dhaba Marredpally | Halal Dhaba in Secunderabad",
            "isPartOf": {"@id": "https://www.jayadhaba.online/#website"},
            "about": {"@id": "https://www.jayadhaba.online/#restaurant"},
            "inLanguage": "en-IN"
          }
        ]
      },
      baseRestaurantSchema,
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Where is Jaya Dhaba in Marredpally?","acceptedAnswer":{"@type":"Answer","text":"Next to Deccan Club in Teachers Colony, East Marredpally, Secunderabad 500026."}},
          {"@type":"Question","name":"What time do you open and close?","acceptedAnswer":{"@type":"Answer","text":"Every day from 11 AM to 11 PM."}},
          {"@type":"Question","name":"Is the food halal?","acceptedAnswer":{"@type":"Answer","text":"Yes, Jaya Dhaba is 100% halal."}},
          {"@type":"Question","name":"Do you deliver?","acceptedAnswer":{"@type":"Answer","text":"Yes. Delivery is free above ₹300 in nearby areas, and you can also order on Zomato and Swiggy."}},
          {"@type":"Question","name":"How much does a meal cost?","acceptedAnswer":{"@type":"Answer","text":"Most guests spend ₹200 to ₹400 per person."}},
          {"@type":"Question","name":"What should I try first?","acceptedAnswer":{"@type":"Answer","text":"Chicken 65, a biryani, and butter chicken with butter roti."}},
          {"@type":"Question","name":"Do you have vegetarian food?","acceptedAnswer":{"@type":"Answer","text":"Yes. Veg biryani, paneer biryani, paneer curries, dal, gobi 65, fried rice and noodles."}},
          {"@type":"Question","name":"What do Single and Full mean on the menu?","acceptedAnswer":{"@type":"Answer","text":"Many dishes come in a Single and a Full portion. Items with one price come in one portion."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:40px 0 24px 0;max-width:850px;">
    <p style="font-size:12px;font-weight:bold;text-transform:uppercase;letter-spacing:0.2em;color:#8a2b0e;margin-bottom:8px;">
      Serving East Marredpally since 2016
    </p>
    <h1 style="font-family:'Playfair Display',serif;font-size:38px;line-height:1.2;color:#8a2b0e;margin:0 0 12px 0;">
      Jaya Dhaba Marredpally: Halal Dhaba and Restaurant in Secunderabad
    </h1>
    <p style="font-family:'Playfair Display',serif;font-style:italic;font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">
      Taste of Marredpally, Dhaba Style.
    </p>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Biryani, chicken 65 and dhaba favourites, next to Deccan Club.
    </p>
    <div style="display:flex;flex-wrap:wrap;gap:12px;margin-bottom:32px;">
      <a href="/#platforms" style="display:inline-block;padding:12px 24px;background:#e58e26;color:#fff;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">
        Order Now
      </a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" data-event="click_directions" style="display:inline-block;padding:12px 24px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">
        Get Directions to Marredpally
      </a>
      <a href="tel:+917386185823" data-event="click_call" style="display:inline-block;padding:12px 24px;background:#8a2b0e;color:#fff;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">
        Call 73861 85823
      </a>
    </div>
  </section>

  <section style="margin:40px 0;padding:28px;background:#fff;border:1px solid rgba(138,43,14,0.15);border-radius:20px;">
    <h2 style="font-family:'Playfair Display',serif;font-size:28px;color:#8a2b0e;margin-bottom:16px;">
      Where Marredpally Comes to Eat
    </h2>
    <p style="font-size:16px;line-height:1.7;color:#333;margin:0;">
      Jaya Dhaba is a neighbourhood dhaba and restaurant in East Marredpally, right next to Deccan Club in Teachers Colony. Families come for Sunday biryani, college friends come for chicken 65 and fried rice, and office teams order a quick lunch. Most meals cost ₹200 to ₹400 per person, the food is 100% halal, and we have been cooking for Marredpally since 2016.
    </p>
  </section>

  <section style="margin:40px 0;">
    <h2 style="font-family:'Playfair Display',serif;font-size:28px;color:#8a2b0e;margin-bottom:20px;">
      Order like a local
    </h2>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:20px;">
      <div style="padding:20px;border:1px solid #eee;border-radius:16px;background:#fff;">
        <h3 style="font-size:18px;color:#8a2b0e;margin:0 0 8px 0;">Biryani in Marredpally</h3>
        <p style="font-size:14px;color:#555;margin:0 0 12px 0;">Veg, paneer, chicken and fish biryani, from ₹120 for a single veg biryani.</p>
        <a href="/biryani-marredpally" style="color:#8a2b0e;font-weight:bold;font-size:13px;text-decoration:underline;">See biryani →</a>
      </div>
      <div style="padding:20px;border:1px solid #eee;border-radius:16px;background:#fff;">
        <h3 style="font-size:18px;color:#8a2b0e;margin:0 0 8px 0;">Chicken 65 and starters</h3>
        <p style="font-size:14px;color:#555;margin:0 0 12px 0;">Crisp, spicy and hot off the kadai.</p>
        <a href="/chicken-65-marredpally" style="color:#8a2b0e;font-weight:bold;font-size:13px;text-decoration:underline;">See starters →</a>
      </div>
      <div style="padding:20px;border:1px solid #eee;border-radius:16px;background:#fff;">
        <h3 style="font-size:18px;color:#8a2b0e;margin:0 0 8px 0;">Dhaba favourites</h3>
        <p style="font-size:14px;color:#555;margin:0 0 12px 0;">Butter chicken, kadai chicken, dal tadka and fresh rotis.</p>
        <a href="/dhaba-in-marredpally" style="color:#8a2b0e;font-weight:bold;font-size:13px;text-decoration:underline;">See the dhaba menu →</a>
      </div>
      <div style="padding:20px;border:1px solid #eee;border-radius:16px;background:#fff;">
        <h3 style="font-size:18px;color:#8a2b0e;margin:0 0 8px 0;">Family packs</h3>
        <p style="font-size:14px;color:#555;margin:0 0 12px 0;">Chicken biryani packs with a free starter, made for sharing.</p>
        <a href="/biryani-family-pack-marredpally" style="color:#8a2b0e;font-weight:bold;font-size:13px;text-decoration:underline;">See family packs →</a>
      </div>
    </div>
  </section>

  <section style="margin:40px 0;padding:28px;background:#fff8eb;border:1px solid rgba(138,43,14,0.2);border-radius:20px;">
    <h2 style="font-family:'Playfair Display',serif;font-size:28px;color:#8a2b0e;margin-bottom:12px;">
      What our guests say
    </h2>
    <p style="font-size:14px;font-weight:bold;color:#444;margin:0 0 20px 0;">
      Rated 4.2 on Google from 37 reviews (checked November 2026).
    </p>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:20px;margin-bottom:24px;">
      <div style="padding:16px;background:#fff;border-radius:12px;border:1px solid #eee;">
        <p style="font-style:italic;font-size:14px;line-height:1.6;color:#333;margin:0 0 10px 0;">
          "They serve the best chicken 65 and best biryani I have tasted in a long time. The friendly staff took great care of us, and the clean environment made the entire experience wonderful."
        </p>
        <p style="font-size:12px;font-weight:bold;color:#8a2b0e;margin:0;">Raju Potharaju, Google review</p>
      </div>
      <div style="padding:16px;background:#fff;border-radius:12px;border:1px solid #eee;">
        <p style="font-style:italic;font-size:14px;line-height:1.6;color:#333;margin:0 0 10px 0;">
          "Reasonable price with quality of food."
        </p>
        <p style="font-size:12px;font-weight:bold;color:#8a2b0e;margin:0;">Hari Prasad Gunda, Google review</p>
      </div>
      <div style="padding:16px;background:#fff;border-radius:12px;border:1px solid #eee;">
        <p style="font-style:italic;font-size:14px;line-height:1.6;color:#333;margin:0 0 10px 0;">
          "The owner is very kind. Good service to customers."
        </p>
        <p style="font-size:12px;font-weight:bold;color:#8a2b0e;margin:0;">Ajjeet DXB, Google review</p>
      </div>
    </div>
    <div>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="color:#8a2b0e;font-weight:bold;text-decoration:none;margin-right:20px;">[Read all reviews on Google]</a>
      <a href="https://search.google.com/local/writereview?placeid=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="color:#8a2b0e;font-weight:bold;text-decoration:none;">[Leave a review]</a>
    </div>
  </section>

  <section style="margin:40px 0;padding:24px;background:#fff;border:1px solid #eee;border-radius:16px;">
    <h2 style="font-family:'Playfair Display',serif;font-size:24px;color:#8a2b0e;margin-bottom:12px;">
      Our kitchen, in short
    </h2>
    <!-- TODO owner: confirm 'fried to order' and 'handis'. -->
    <p style="font-size:15px;line-height:1.6;color:#444;margin:0;">
      Biryani cooked in handis, starters fried to order, curries with fresh rotis, and Indo-Chinese rice and noodles for everyone who wants something quick. Veg and non veg, all halal.
    </p>
  </section>

  <section style="margin:40px 0;">
    <h2 style="font-family:'Playfair Display',serif;font-size:28px;color:#8a2b0e;margin-bottom:12px;">
      Find us in Marredpally
    </h2>
    <p style="font-size:15px;color:#444;margin:0 0 6px 0;">
      10-3-152, next to Deccan Club, East Nehru Nagar, Teachers Colony, East Marredpally, Secunderabad 500026.
    </p>
    <p style="font-size:15px;color:#444;margin:0 0 16px 0;">
      Open every day, 11 AM to 11 PM. Call 73861 85823. Easy to reach from West Marredpally, Sainikpuri, Kompally and Secunderabad.
    </p>
    <p style="margin:0;"><a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="color:#8a2b0e;font-weight:bold;text-decoration:underline;">[Open Google Maps]</a></p>
  </section>

  <section style="margin:40px 0;padding-top:24px;border-top:1px solid #eee;">
    <h2 style="font-family:'Playfair Display',serif;font-size:28px;color:#8a2b0e;margin-bottom:20px;">
      Frequently asked questions
    </h2>
    <div style="display:flex;flex-direction:column;gap:14px;">
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">Where is Jaya Dhaba in Marredpally?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Next to Deccan Club in Teachers Colony, East Marredpally, Secunderabad 500026.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">What time do you open and close?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Every day from 11 AM to 11 PM.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">Is the food halal?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Yes, Jaya Dhaba is 100% halal.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">Do you deliver?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Yes. Delivery is free above ₹300 in nearby areas, and you can also order on Zomato and Swiggy.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">How much does a meal cost?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Most guests spend ₹200 to ₹400 per person.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">What should I try first?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Chicken 65, a biryani, and butter chicken with butter roti.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">Do you have vegetarian food?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Yes. Veg biryani, paneer biryani, paneer curries, dal, gobi 65, fried rice and noodles.</p>
      </div>
      <div>
        <h3 style="font-size:16px;color:#8a2b0e;margin:0 0 4px 0;">What do Single and Full mean on the menu?</h3>
        <p style="font-size:14px;color:#444;margin:0;">Many dishes come in a Single and a Full portion. Items with one price come in one portion.</p>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 2. MENU ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/menu',
    title: 'Jaya Dhaba Menu and Prices | Marredpally, Secunderabad',
    description: 'Full Jaya Dhaba menu with prices: biryani from ₹120, curries, fish and prawns, fried rice, noodles, soups and desserts. East Marredpally, Secunderabad.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "Menu",
        "name": "Jaya Dhaba Menu and Prices, Marredpally",
        "url": "https://www.jayadhaba.online/menu",
        "hasMenuSection": menuData
          .filter(cat => !cat.isMuttonOrPakoda)
          .map(cat => ({
            "@type": "MenuSection",
            "name": cat.name,
            "hasMenuItem": cat.items
              .filter(item => !item.isMuttonOrPakoda)
              .map(item => ({
                "@type": "MenuItem",
                "name": item.name,
                "offers": {
                  "@type": "Offer",
                  "price": String(item.p1 || item.p2 || 0),
                  "priceCurrency": "INR"
                }
              }))
          }))
      },
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu and Prices", "item": "https://www.jayadhaba.online/menu"}
        ]
      }
    ],
    renderBodyHtml: () => {
      const menuSectionsHtml = menuData
        .filter(cat => !cat.isMuttonOrPakoda)
        .map(cat => `
        <div style="margin-bottom:32px;">
          <h2 style="font-family:'Playfair Display',serif;font-size:22px;color:#8a2b0e;border-bottom:2px solid rgba(138,43,14,0.3);padding-bottom:8px;margin-bottom:16px;">
            ${cat.name}
          </h2>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;">
            ${cat.items
              .filter(item => !item.isMuttonOrPakoda)
              .map(item => `
              <div style="padding:12px;background:#fff;border:1px solid #eee;border-radius:10px;display:flex;justify-content:space-between;align-items:center;">
                <div>
                  <div style="font-weight:600;font-size:14px;color:#2d241e;">${item.name}</div>
                  ${item.p2 ? '<div style="font-size:11px;color:#666;">Single and Full available</div>' : ''}
                </div>
                <div style="text-align:right;">
                  ${item.p2 ? `<span style="font-size:12px;color:#8a2b0e;font-weight:bold;">Single ₹${item.p1} / Full ₹${item.p2}</span>` : `<span style="font-size:14px;color:#8a2b0e;font-weight:bold;">₹${item.p1}</span>`}
                </div>
              </div>
            `).join('')}
          </div>
        </div>
      `).join('');

      return `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 12px 0;">
      Jaya Dhaba Menu and Prices, Marredpally
    </h1>
    <p style="font-size:15px;line-height:1.6;color:#444;margin:0 0 8px 0;">
      Browse biryani, chicken 65, curries, fish and prawns, fried rice, noodles, soups and desserts. Prices are in rupees. Many dishes come in Single and Full portions. Items with one price come in one portion. Prices exclude GST.
    </p>
    <!-- TODO owner: confirm GST line, and confirm menu version. -->
    <p style="font-size:13px;color:#666;font-style:italic;margin:0 0 24px 0;">
      Orders cannot be cancelled once placed. Food is usually ready in 15 to 20 minutes. All items are subject to availability.
    </p>

    <!-- Offers Box -->
    <div style="padding:20px;background:#fff8eb;border:1px solid rgba(138,43,14,0.25);border-radius:16px;margin-bottom:32px;">
      <h3 style="font-size:16px;font-weight:bold;color:#8a2b0e;margin:0 0 8px 0;">Offers</h3>
      <p style="font-size:14px;color:#333;margin:0 0 4px 0;">Chicken family pack and jumbo pack with a free starter. Paneer butter masala with 2 free phulkas. Butter chicken with 2 free phulkas. Free delivery above ₹300.</p>
      <!-- TODO: Use the pack prices the owner confirms. -->
    </div>

    <!-- Menu Sections -->
    ${menuSectionsHtml}

    <!-- CTA under menu -->
    <div style="text-align:center;padding:32px 0;border-top:1px solid #eee;margin-top:40px;">
      <div style="display:flex;justify-content:center;flex-wrap:wrap;gap:12px;">
        <a href="/#platforms" style="display:inline-block;padding:12px 24px;background:#8a2b0e;color:#fff;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">Order now</a>
        <a href="tel:+917386185823" style="display:inline-block;padding:12px 24px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">Call 73861 85823</a>
        <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:12px 24px;border:1px solid #888;color:#444;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">Get directions</a>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`;
    }
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 3. BIRYANI ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/biryani-marredpally',
    title: 'Biryani in Marredpally | Halal Biryani at Jaya Dhaba',
    description: 'Halal biryani in East Marredpally from ₹120. Veg, paneer, chicken, fish and prawns biryani. Dine in, takeaway or free delivery above ₹300.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu", "item": "https://www.jayadhaba.online/menu"},
          {"@type": "ListItem", "position": 3, "name": "Biryani in Marredpally", "item": "https://www.jayadhaba.online/biryani-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Is the biryani halal?","acceptedAnswer":{"@type":"Answer","text":"Yes, 100% halal."}},
          {"@type":"Question","name":"Do you have veg biryani?","acceptedAnswer":{"@type":"Answer","text":"Yes, veg, paneer, mushroom and kaju."}},
          {"@type":"Question","name":"Do you deliver biryani?","acceptedAnswer":{"@type":"Answer","text":"Yes, free above ₹300 nearby and on Swiggy and Zomato."}},
          {"@type":"Question","name":"What is the cheapest biryani?","acceptedAnswer":{"@type":"Answer","text":"Veg biryani single from ₹120, then chicken biryani mini from ₹140."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Biryani in Marredpally, Secunderabad
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Biryani is why many people first find Jaya Dhaba. We cook it in handis and serve it hot with raita, with a menu that works for vegetarians, chicken lovers and seafood fans alike. If you are searching for biryani near me around Teachers Colony, Deccan Club or West Marredpally, we are the dhaba next to Deccan Club.
    </p>

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="display:flex;flex-direction:column;gap:20px;margin-bottom:32px;">
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Veg biryani</h2>
        <p style="font-size:14px;color:#444;margin:0;">Veg biryani, paneer biryani, mushroom biryani and kaju biryani. A single veg biryani starts at ₹120, which makes it one of the best value meals in the area.</p>
      </div>
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Chicken biryani</h2>
        <p style="font-size:14px;color:#444;margin:0;">Chicken biryani mini, handi biryani, chicken 65 biryani, special fry piece biryani, boneless chicken biryani and lollipop biryani.</p>
      </div>
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Fish and prawns biryani</h2>
        <p style="font-size:14px;color:#444;margin:0;">Fish biryani and prawns biryani for seafood fans.</p>
      </div>
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Single or Full?</h2>
        <p style="font-size:14px;color:#444;margin:0;">A Single suits one person. A Full is good for two or for a hungry one.</p>
        <!-- TODO owner: confirm portion guidance. -->
      </div>
      <div style="padding:20px;background:#fff8eb;border:1px solid rgba(138,43,14,0.2);border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Family packs</h2>
        <p style="font-size:14px;color:#444;margin:0 0 8px 0;">Our chicken family pack and jumbo pack come with a free starter. See the family pack page.</p>
        <a href="/biryani-family-pack-marredpally" style="color:#8a2b0e;font-weight:bold;text-decoration:underline;font-size:13px;">View Family Packs →</a>
      </div>
    </div>

    <!-- FAQs -->
    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is the biryani halal?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, 100% halal.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Do you have veg biryani?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, veg, paneer, mushroom and kaju.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Do you deliver biryani?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, free above ₹300 nearby and on Swiggy and Zomato.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">What is the cheapest biryani?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Veg biryani single from ₹120, then chicken biryani mini from ₹140.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 4. FAMILY PACK ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/biryani-family-pack-marredpally',
    title: 'Family Pack Biryani in Marredpally | Jaya Dhaba',
    description: 'Chicken biryani family pack and jumbo pack with a free starter at Jaya Dhaba, East Marredpally. Free delivery above ₹300.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu", "item": "https://www.jayadhaba.online/menu"},
          {"@type": "ListItem", "position": 3, "name": "Family Pack Biryani", "item": "https://www.jayadhaba.online/biryani-family-pack-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"How many people does a family pack serve?","acceptedAnswer":{"@type":"Answer","text":"A family pack serves 3 to 4 people, and a jumbo pack serves 5 to 6 people."}},
          {"@type":"Question","name":"Can I pre order?","acceptedAnswer":{"@type":"Answer","text":"Yes, you can call us in advance to order for pickup or delivery."}},
          {"@type":"Question","name":"Is delivery free?","acceptedAnswer":{"@type":"Answer","text":"Yes above ₹300 nearby."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Family Pack and Jumbo Pack Biryani in Marredpally
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Feeding the whole family on a weekend? Our chicken biryani family pack and jumbo pack come with a free starter, so one order covers dinner for the table. Pick it up from our dhaba next to Deccan Club or have it delivered.
    </p>
    <!-- TODO owner: pack prices, how many people each serves, advance notice. -->

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">How many people does a family pack serve?</h4>
          <p style="font-size:14px;color:#444;margin:0;">A family pack serves 3 to 4 people, and a jumbo pack serves 5 to 6 people.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Can I pre order?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, you can call us in advance to order for pickup or delivery.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is delivery free?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes above ₹300 nearby.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 5. DHABA IN MARREDPALLY ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/dhaba-in-marredpally',
    title: 'Dhaba in Marredpally, Secunderabad | Jaya Dhaba',
    description: 'Looking for a dhaba in Marredpally? Jaya Dhaba serves halal chicken 65, butter chicken, biryani, rotis and fried rice. Open daily 11 AM to 11 PM.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Dhaba in Marredpally", "item": "https://www.jayadhaba.online/dhaba-in-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Is Jaya Dhaba a veg or non veg dhaba?","acceptedAnswer":{"@type":"Answer","text":"Both."}},
          {"@type":"Question","name":"Is it halal?","acceptedAnswer":{"@type":"Answer","text":"Yes."}},
          {"@type":"Question","name":"What are your hours?","acceptedAnswer":{"@type":"Answer","text":"11 AM to 11 PM daily."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Dhaba in Marredpally, Secunderabad
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Jaya Dhaba brings dhaba style food to East Marredpally: hot starters, rich curries, fresh rotis and big plates of rice. It is a relaxed place for families, friends and office teams, with meals that usually cost ₹200 to ₹400 per person and food that is 100% halal.
    </p>

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="display:flex;flex-direction:column;gap:18px;margin-bottom:32px;">
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Curries and rotis</h2>
        <p style="font-size:14px;color:#444;margin:0;">Butter chicken, kadai chicken, chicken curry, paneer butter masala, kadai paneer and dal tadka, served with phulka, tawa roti, butter roti or ghee roti.</p>
      </div>
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Starters</h2>
        <p style="font-size:14px;color:#444;margin:0;">Chicken 65, chilli chicken, drumstick, lollipop, gobi 65 and chilli paneer.</p>
      </div>
      <div style="padding:20px;background:#fff;border:1px solid #eee;border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Veg and non veg</h2>
        <p style="font-size:14px;color:#444;margin:0;">A full veg menu and a full non veg menu, all halal.</p>
      </div>
      <div style="padding:20px;background:#fff8eb;border:1px solid rgba(138,43,14,0.2);border-radius:14px;">
        <h2 style="font-size:20px;color:#8a2b0e;margin:0 0 8px 0;">Easy to find</h2>
        <p style="font-size:14px;color:#444;margin:0;">We are next to Deccan Club in Teachers Colony, a short ride from West Marredpally, Sainikpuri and Kompally.</p>
      </div>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is Jaya Dhaba a veg or non veg dhaba?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Both.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is it halal?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">What are your hours?</h4>
          <p style="font-size:14px;color:#444;margin:0;">11 AM to 11 PM daily.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 6. CHICKEN 65 ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/chicken-65-marredpally',
    title: 'Chicken 65 in Marredpally | Jaya Dhaba, Secunderabad',
    description: 'Crispy halal chicken 65, chilli chicken, lollipop and drumstick at Jaya Dhaba, East Marredpally. Dine in, takeaway or delivery.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu", "item": "https://www.jayadhaba.online/menu"},
          {"@type": "ListItem", "position": 3, "name": "Chicken 65 in Marredpally", "item": "https://www.jayadhaba.online/chicken-65-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Is it spicy?","acceptedAnswer":{"@type":"Answer","text":"Medium to hot. Ask us to adjust."}},
          {"@type":"Question","name":"Is it halal?","acceptedAnswer":{"@type":"Answer","text":"Yes."}},
          {"@type":"Question","name":"Can I get it delivered?","acceptedAnswer":{"@type":"Answer","text":"Yes."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Chicken 65 in Marredpally
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 16px 0;">
      Our chicken 65 is the dish guests mention most. One reviewer called it the best chicken 65 and biryani they had tasted in a long time. Order it as a starter, or as a chicken 65 biryani if you want both in one plate.
    </p>
    <p style="font-size:15px;line-height:1.6;color:#444;margin:0 0 24px 0;">
      Also on the starter list: chilli chicken, chicken manchuria, drumstick, lollipop, egg 65 and crispy chicken.
    </p>
    <!-- Add prices only after the owner confirms the current menu. -->

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is it spicy?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Medium to hot. Ask us to adjust.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is it halal?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Can I get it delivered?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 7. SEAFOOD ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/seafood-fish-prawns-marredpally',
    title: 'Fish and Prawns in Marredpally | Jaya Dhaba',
    description: 'Fish fry from ₹70, fish curry, apollo fish, fish 65, prawns 65 and prawns biryani at Jaya Dhaba, East Marredpally. Halal. Open 11 AM to 11 PM.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu", "item": "https://www.jayadhaba.online/menu"},
          {"@type": "ListItem", "position": 3, "name": "Fish and Prawns", "item": "https://www.jayadhaba.online/seafood-fish-prawns-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"What is the cheapest seafood item?","acceptedAnswer":{"@type":"Answer","text":"Fish fry from ₹70."}},
          {"@type":"Question","name":"Do you have prawns biryani?","acceptedAnswer":{"@type":"Answer","text":"Yes."}},
          {"@type":"Question","name":"Can I order seafood for delivery?","acceptedAnswer":{"@type":"Answer","text":"Yes."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Fish, Prawns and Seafood in Marredpally
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Craving fish in Secunderabad? Start with a fish fry from ₹70, then try fish curry, fish masala, apollo fish, chilli fish or fish 65. Prawn lovers can choose prawns 65, chilli prawns, prawns curry or a prawns biryani. Everything is halal and served hot.
    </p>

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">What is the cheapest seafood item?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Fish fry from ₹70.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Do you have prawns biryani?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Can I order seafood for delivery?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 8. FRIED RICE & NOODLES ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/fried-rice-noodles-marredpally',
    title: 'Fried Rice and Noodles in Marredpally from ₹80 | Jaya Dhaba',
    description: 'Veg, egg, chicken, Schezwan and mixed fried rice and noodles from ₹80, plus soups. Jaya Dhaba, East Marredpally. Free delivery above ₹300.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu", "item": "https://www.jayadhaba.online/menu"},
          {"@type": "ListItem", "position": 3, "name": "Fried Rice and Noodles", "item": "https://www.jayadhaba.online/fried-rice-noodles-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Do you have Schezwan fried rice?","acceptedAnswer":{"@type":"Answer","text":"Yes, veg and chicken."}},
          {"@type":"Question","name":"Is there a Single portion?","acceptedAnswer":{"@type":"Answer","text":"Yes on most items."}},
          {"@type":"Question","name":"Do you have noodles?","acceptedAnswer":{"@type":"Answer","text":"Yes, veg and non veg."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Fried Rice and Noodles in Marredpally
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Quick, filling and easy on the pocket. Choose veg, egg, chicken, Schezwan, Singapore, Manchurian or mixed non veg, in a Single or Full portion. Veg fried rice starts at ₹80 for a single. Add a hot soup, a Manchow or a hot and sour, on the side.
    </p>

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Do you have Schezwan fried rice?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, veg and chicken.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is there a Single portion?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes on most items.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Do you have noodles?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, veg and non veg.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 9. VEG RESTAURANT ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/veg-restaurant-marredpally',
    title: 'Veg Food and Veg Biryani in Marredpally | Jaya Dhaba',
    description: 'Veg biryani from ₹120, paneer biryani, paneer butter masala, dal tadka, gobi 65 and more at Jaya Dhaba, East Marredpally. Open 11 AM to 11 PM.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Menu", "item": "https://www.jayadhaba.online/menu"},
          {"@type": "ListItem", "position": 3, "name": "Vegetarian Food", "item": "https://www.jayadhaba.online/veg-restaurant-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Do you have veg biryani?","acceptedAnswer":{"@type":"Answer","text":"Yes, veg, paneer, mushroom and kaju biryani."}},
          {"@type":"Question","name":"What veg starters are available?","acceptedAnswer":{"@type":"Answer","text":"Gobi 65, chilli paneer, paneer manchurian, mushroom 65, chilli mushroom."}},
          {"@type":"Question","name":"What rotis and dals do you serve?","acceptedAnswer":{"@type":"Answer","text":"Phulka, chapati, tawa roti, butter roti, ghee roti, paneer paratha, dal fry and dal tadka."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Vegetarian Food in Marredpally
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Plenty to eat if you are vegetarian: veg, paneer, mushroom and kaju biryani, paneer butter masala, kadai paneer, mixed veg curry, dal tadka, gobi 65, chilli paneer, veg fried rice and noodles, plus rotis and ice cream.
    </p>
    <!-- TODO owner: say honestly whether veg and non veg are cooked separately. -->

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Do you have veg biryani?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Yes, veg, paneer, mushroom and kaju biryani.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">What veg starters are available?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Gobi 65, chilli paneer, paneer manchurian, mushroom 65, chilli mushroom.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">What rotis and dals do you serve?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Phulka, chapati, tawa roti, butter roti, ghee roti, paneer paratha, dal fry and dal tadka.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 10. NEAR DECCAN CLUB ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/restaurants-near-deccan-club-marredpally',
    title: 'Restaurant Near Deccan Club, Marredpally | Jaya Dhaba',
    description: 'Restaurant next to Deccan Club in Teachers Colony, East Marredpally. Halal biryani, chicken 65 and dhaba food. Open 11 AM to 11 PM. 73861 85823.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Restaurants Near Deccan Club", "item": "https://www.jayadhaba.online/restaurants-near-deccan-club-marredpally"}
        ]
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
          {"@type":"Question","name":"Where is Jaya Dhaba located near Deccan Club?","acceptedAnswer":{"@type":"Answer","text":"Right next to Deccan Club in Teachers Colony, East Marredpally, Secunderabad 500026."}},
          {"@type":"Question","name":"What are your hours?","acceptedAnswer":{"@type":"Answer","text":"Open daily 11 AM to 11 PM."}}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Restaurant Near Deccan Club, Teachers Colony and Marredpally
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      We are Where Marredpally Comes to Eat, located in Teachers Colony, East Marredpally, right next to Deccan Club. Open daily 11 AM to 11 PM, with dine in, takeaway and delivery.
    </p>
    <!-- TODO: [Owner confirmation needed: specific parking arrangements, transit times, and confirmed delivery areas] -->

    <div style="display:flex;gap:12px;margin-bottom:32px;flex-wrap:wrap;">
      <a href="tel:+917386185823" style="padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Call 73861 85823</a>
      <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="padding:10px 20px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Get Directions</a>
      <a href="/menu" style="padding:10px 20px;border:1px solid #888;color:#444;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">View Menu</a>
    </div>

    <div style="margin-top:32px;padding-top:24px;border-top:1px solid #eee;">
      <h3 style="font-size:22px;color:#8a2b0e;margin:0 0 16px 0;">Frequently Asked Questions</h3>
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Where is Jaya Dhaba located near Deccan Club?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Right next to Deccan Club in Teachers Colony, East Marredpally, Secunderabad 500026.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">What are your hours?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Open daily 11 AM to 11 PM.</p>
        </div>
        <div>
          <h4 style="font-size:15px;color:#8a2b0e;margin:0 0 4px 0;">Is parking available?</h4>
          <p style="font-size:14px;color:#444;margin:0;">Street parking is available nearby.</p>
        </div>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 11. LOCATION ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/location',
    title: 'Jaya Dhaba Address and Phone | Next to Deccan Club',
    description: '10-3-152, next to Deccan Club, East Nehru Nagar, Teachers Colony, Marredpally, Secunderabad 500026. Call 73861 85823. Open daily 11 AM to 11 PM.',
    schemas: [
      baseRestaurantSchema,
      {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
          {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://www.jayadhaba.online/"},
          {"@type": "ListItem", "position": 2, "name": "Location & Directions", "item": "https://www.jayadhaba.online/location"}
        ]
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:1100px;margin:0 auto;padding:24px 20px;">
  <section style="padding:24px 0;">
    <h1 style="font-family:'Playfair Display',serif;font-size:36px;color:#8a2b0e;margin:0 0 16px 0;">
      Jaya Dhaba Address, Phone and Directions
    </h1>
    <p style="font-size:16px;line-height:1.6;color:#333;margin:0 0 24px 0;">
      Where Marredpally Comes to Eat: find us right next to Deccan Club in Teachers Colony, East Marredpally.
    </p>

    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:24px;margin-bottom:32px;">
      <div style="padding:24px;background:#fff;border:1px solid #eee;border-radius:16px;">
        <h2 style="font-size:18px;color:#8a2b0e;margin:0 0 10px 0;">Address</h2>
        <address style="font-style:normal;line-height:1.6;color:#444;font-size:14px;margin-bottom:12px;">
          <strong>Jaya Dhaba</strong><br>
          10-3-152, Next to Deccan Club,<br>
          East Nehru Nagar, Teachers Colony,<br>
          East Marredpally, Secunderabad,<br>
          Telangana 500026
        </address>
        <p style="margin:0 0 8px 0;"><a href="tel:+917386185823" style="color:#8a2b0e;font-weight:bold;font-size:16px;text-decoration:none;">+91 73861 85823</a></p>
        <p style="margin:0 0 12px 0;font-size:13px;color:#666;">Open daily, 11 AM to 11 PM</p>
        <a href="https://www.google.com/maps/search/?api=1&query=Jaya+Dhaba+Marredpally&query_place_id=ChIJn51hewCbyzsRIpjBM5ItOS4" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:10px 20px;background:#8a2b0e;color:#fff;border-radius:24px;text-decoration:none;font-weight:bold;font-size:13px;">Open in Google Maps →</a>
      </div>
      <div style="padding:24px;background:#fff;border:1px solid #eee;border-radius:16px;">
        <h2 style="font-size:18px;color:#8a2b0e;margin:0 0 10px 0;">Directions &amp; Landmarks</h2>
        <ul style="padding-left:20px;margin:0;color:#555;font-size:14px;line-height:1.7;">
          <li>Right next to Deccan Club in East Marredpally</li>
          <li>Inside Teachers Colony / East Nehru Nagar</li>
          <!-- TODO: [Owner confirmation needed: transit times, parking details, and distant areas] -->
        </ul>
      </div>
    </div>
  </section>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 12. 404 NOT FOUND ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/404',
    title: 'Page Not Found | Jaya Dhaba Marredpally',
    robots: 'noindex, follow',
    description: 'The requested page could not be found. Visit Jaya Dhaba Marredpally for authentic biryani, chicken 65 and dhaba food.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "Page Not Found | Jaya Dhaba Marredpally"
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:800px;margin:60px auto;padding:40px 20px;text-align:center;">
  <h1 style="font-family:'Playfair Display',serif;font-size:42px;color:#8a2b0e;margin:0 0 12px 0;">
    Page Not Found
  </h1>
  <p style="font-size:16px;color:#555;margin:0 0 24px 0;">
    The page you are looking for does not exist or has been moved. Explore our dhaba menu or head home.
  </p>
  <div style="display:flex;justify-content:center;gap:12px;">
    <a href="/" style="padding:12px 24px;background:#8a2b0e;color:#fff;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">Go to Home</a>
    <a href="/menu" style="padding:12px 24px;border:1px solid #8a2b0e;color:#8a2b0e;border-radius:30px;font-weight:bold;text-decoration:none;font-size:14px;">View Menu</a>
  </div>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 13. PRIVACY POLICY ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/privacy',
    title: 'Privacy Policy | Jaya Dhaba Marredpally',
    description: 'Privacy Policy for Jaya Dhaba, East Marredpally, Secunderabad.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "Privacy Policy | Jaya Dhaba Marredpally"
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:800px;margin:40px auto;padding:20px;">
  <h1 style="font-family:'Playfair Display',serif;font-size:32px;color:#8a2b0e;margin-bottom:16px;">Privacy Policy</h1>
  <p style="color:#555;line-height:1.6;">At Jaya Dhaba Marredpally, we respect your privacy. Any personal information collected through our contact form or phone calls is used solely to fulfill your order or answer inquiries. We do not sell or share your information with third parties.</p>
</main>
${footerHtml}
${mobileDockHtml}
`
  },

  // ━━━━━━━━━━━━━━━━━━━━━━━━━ 14. TERMS OF SERVICE ━━━━━━━━━━━━━━━━━━━━━━━━━
  {
    path: '/terms',
    title: 'Terms of Service | Jaya Dhaba Marredpally',
    description: 'Terms of Service for Jaya Dhaba, East Marredpally, Secunderabad.',
    schemas: [
      {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "Terms of Service | Jaya Dhaba Marredpally"
      }
    ],
    renderBodyHtml: () => `
${headerNavHtml}
<main style="max-width:800px;margin:40px auto;padding:20px;">
  <h1 style="font-family:'Playfair Display',serif;font-size:32px;color:#8a2b0e;margin-bottom:16px;">Terms of Service</h1>
  <p style="color:#555;line-height:1.6;">All food orders placed with Jaya Dhaba Marredpally are subject to kitchen availability. Prices exclude GST unless otherwise specified. Direct home delivery is complimentary on orders above ₹300 in our local delivery radius.</p>
</main>
${footerHtml}
${mobileDockHtml}
`
  }
];

// One shared business entity (same @id) on every indexable landing page.
for (const page of publicPages) {
  if (['/404', '/privacy', '/terms'].includes(page.path)) continue;
  if (!page.schemas.includes(baseRestaurantSchema) && page.path !== '/location') page.schemas.push(baseRestaurantSchema);
}

export async function prerenderPages(distDir) {
  const indexHtmlPath = path.join(distDir, 'index.html');
  if (!fs.existsSync(indexHtmlPath)) {
    throw new Error(`dist/index.html not found at ${indexHtmlPath}. Run vite build first.`);
  }

  const templateHtml = fs.readFileSync(indexHtmlPath, 'utf8');

  for (const page of publicPages) {
    const canonicalUrl = `${siteUrl}${page.path === '/' ? '/' : page.path}`;
    
    // Inject Title
    let pageHtml = templateHtml.replace(
      /<title>[\s\S]*?<\/title>/i,
      `<title>${page.title}</title>`
    );

    // Inject Meta Description
    if (pageHtml.includes('name="description"')) {
      pageHtml = pageHtml.replace(
        /<meta\s+name="description"\s+content="[^"]*"\s*\/?>/i,
        `<meta name="description" content="${page.description}" />`
      );
    } else {
      pageHtml = pageHtml.replace(
        '</head>',
        `  <meta name="description" content="${page.description}" />\n</head>`
      );
    }

    // Inject Canonical
    if (pageHtml.includes('rel="canonical"')) {
      pageHtml = pageHtml.replace(
        /<link\s+rel="canonical"\s+href="[^"]*"\s*\/?>/i,
        `<link rel="canonical" href="${canonicalUrl}" />`
      );
    } else {
      pageHtml = pageHtml.replace(
        '</head>',
        `  <link rel="canonical" href="${canonicalUrl}" />\n</head>`
      );
    }

    // Inject OpenGraph / Twitter title & description
    pageHtml = pageHtml.replace(
      /<meta\s+property="og:title"\s+content="[^"]*"\s*\/?>/i,
      `<meta property="og:title" content="${page.title}" />`
    );
    pageHtml = pageHtml.replace(
      /<meta\s+property="og:description"\s+content="[^"]*"\s*\/?>/i,
      `<meta property="og:description" content="${page.description}" />`
    );
    pageHtml = pageHtml.replace(
      /<meta\s+property="og:url"\s+content="[^"]*"\s*\/?>/i,
      `<meta property="og:url" content="${canonicalUrl}" />`
    );

    // Replace JSON-LD in head
    const schemasHtml = page.schemas.map(s => 
      `<script type="application/ld+json">\n${JSON.stringify(s, null, 2)}\n</script>`
    ).join('\n  ');

    if (pageHtml.includes('application/ld+json')) {
      pageHtml = pageHtml.replace(/<script type="application\/ld\+json">[\s\S]*?<\/script>/i, schemasHtml);
    } else {
      pageHtml = pageHtml.replace('</head>', `  ${schemasHtml}\n</head>`);
    }

    // Inject prerendered body into <div id="root"></div>
    const bodyContent = page.renderBodyHtml();
    pageHtml = pageHtml.replace(
      '<div id="root"></div>',
      `<div id="root">${bodyContent}</div>`
    );

    // Write to destination
    if (page.path === '/') {
      fs.writeFileSync(indexHtmlPath, pageHtml, 'utf8');
    } else if (page.path === '/404') {
      fs.writeFileSync(path.join(distDir, '404.html'), pageHtml, 'utf8');
    } else {
      const cleanRoute = page.path.replace(/^\//, '');
      const routeDir = path.join(distDir, cleanRoute);
      if (!fs.existsSync(routeDir)) {
        fs.mkdirSync(routeDir, { recursive: true });
      }
      // Write both clean directory index.html AND clean file.html for Vercel
      fs.writeFileSync(path.join(routeDir, 'index.html'), pageHtml, 'utf8');
      fs.writeFileSync(path.join(distDir, `${cleanRoute}.html`), pageHtml, 'utf8');
    }
  }

  console.log(`Prerendered ${publicPages.length} SEO pages with real HTML text, H1, NAP & JSON-LD!`);
}
