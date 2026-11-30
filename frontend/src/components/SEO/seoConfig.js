const PUBLIC_SITE_URL = 'https://www.jayadhaba.online';

export const SITE_URL = (import.meta.env.VITE_SITE_URL || PUBLIC_SITE_URL).replace(/\/$/, '');

export const RESTAURANT = {
  name: 'Jaya Dhaba',
  tagline: 'Taste of Marredpally, Dhaba Style.',
  description: 'Taste of Marredpally, Dhaba Style. Authentic Indian restaurant in East Marredpally, Secunderabad since 2016.',
  phone: '+917386185823',
  displayPhone: '+91 73861 85823',
  foundingDate: '2016',
  address: {
    streetAddress: '10-3-152, Next to Deccan Club, East Nehru Nagar, Teachers Colony',
    addressLocality: 'East Marredpally, Secunderabad',
    addressRegion: 'Telangana',
    postalCode: '500026',
    addressCountry: 'IN',
  },
  geo: {
    latitude: 17.4437611,
    longitude: 78.5074877,
  },
  mapUrl: 'https://share.google/6efBsQaOasTY9Tnvt',
  cuisine: ['Dhaba', 'North Indian', 'Andhra', 'Biryani', 'Mughlai', 'Seafood', 'Indo-Chinese'],
  openingHours: {
    opens: '11:00',
    closes: '23:00',
  },
  priceRange: '₹200 to ₹400',
  currency: 'INR',
  paymentAccepted: 'Cash, Credit Card, UPI',
};

export function absoluteUrl(path = '/') {
  if (/^https?:\/\//i.test(path)) return path;
  return `${SITE_URL}${path.startsWith('/') ? path : `/${path}`}`;
}
