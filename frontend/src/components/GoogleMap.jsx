import React, { useEffect, useRef, useState } from 'react';
import { MapPin, Navigation, ExternalLink, RotateCcw, Copy, Check, Sparkles } from 'lucide-react';
import { RESTAURANT } from './SEO/seoConfig';

const MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY || '';

const DHABA_COORDS = {
  lat: RESTAURANT?.geo?.latitude || 17.4437611,
  lng: RESTAURANT?.geo?.longitude || 78.5074877,
};

const MAPS_SHARE_URL = RESTAURANT?.mapUrl || 'https://share.google/6efBsQaOasTY9Tnvt';
const DIRECTIONS_URL = `https://www.google.com/maps/dir/?api=1&destination=${DHABA_COORDS.lat},${DHABA_COORDS.lng}`;

// Warm heritage map style tailored for Jaya Dhaba aesthetic
const HERITAGE_MAP_STYLES = [
  {
    featureType: 'all',
    elementType: 'geometry.fill',
    stylers: [{ weight: '2.02' }],
  },
  {
    featureType: 'all',
    elementType: 'geometry.stroke',
    stylers: [{ color: '#9c9c9c' }],
  },
  {
    featureType: 'all',
    elementType: 'labels.text',
    stylers: [{ visibility: 'on' }],
  },
  {
    featureType: 'landscape',
    elementType: 'all',
    stylers: [{ color: '#f5f1ea' }],
  },
  {
    featureType: 'landscape.man_made',
    elementType: 'geometry.fill',
    stylers: [{ color: '#efe9df' }],
  },
  {
    featureType: 'poi',
    elementType: 'all',
    stylers: [{ visibility: 'on' }],
  },
  {
    featureType: 'poi',
    elementType: 'labels.text',
    stylers: [{ visibility: 'simplified' }],
  },
  {
    featureType: 'poi.park',
    elementType: 'geometry.fill',
    stylers: [{ color: '#dde6d5' }],
  },
  {
    featureType: 'road',
    elementType: 'all',
    stylers: [{ saturation: -40 }, { lightness: 20 }],
  },
  {
    featureType: 'road.highway',
    elementType: 'geometry.fill',
    stylers: [{ color: '#d8c29d' }],
  },
  {
    featureType: 'road.arterial',
    elementType: 'geometry.fill',
    stylers: [{ color: '#ffffff' }],
  },
  {
    featureType: 'road.local',
    elementType: 'geometry.fill',
    stylers: [{ color: '#ffffff' }],
  },
  {
    featureType: 'transit',
    elementType: 'all',
    stylers: [{ visibility: 'simplified' }],
  },
  {
    featureType: 'water',
    elementType: 'all',
    stylers: [{ color: '#cbdad5' }, { visibility: 'on' }],
  },
];

let googleMapsScriptPromise = null;

function loadGoogleMapsScript(apiKey) {
  if (typeof window === 'undefined') return Promise.reject(new Error('Window not available'));
  if (window.google && window.google.maps) {
    return Promise.resolve(window.google.maps);
  }

  if (googleMapsScriptPromise) {
    return googleMapsScriptPromise;
  }

  googleMapsScriptPromise = new Promise((resolve, reject) => {
    // Check if script tag already exists
    const existingScript = document.querySelector('script[src*="maps.googleapis.com/maps/api/js"]');
    if (existingScript) {
      existingScript.addEventListener('load', () => resolve(window.google.maps));
      existingScript.addEventListener('error', (err) => reject(err));
      return;
    }

    const script = document.createElement('script');
    script.type = 'text/javascript';
    script.src = `https://maps.googleapis.com/maps/api/js?key=${apiKey}&libraries=places`;
    script.async = true;
    script.defer = true;

    script.onload = () => {
      if (window.google && window.google.maps) {
        resolve(window.google.maps);
      } else {
        reject(new Error('Google Maps SDK loaded but window.google.maps missing'));
      }
    };

    script.onerror = (err) => {
      reject(err);
    };

    // Catch Google Maps authentication failures
    window.gm_authFailure = () => {
      console.warn('Google Maps authentication failure encountered.');
    };

    document.head.appendChild(script);
  });

  return googleMapsScriptPromise;
}

export default function GoogleMap({ className = '', height = '500px' }) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markerInstanceRef = useRef(null);
  const infoWindowRef = useRef(null);

  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let isMounted = true;
    const container = mapContainerRef.current;
    if (!container) return;

    let observer = null;

    const startLoad = () => {
      loadGoogleMapsScript(MAPS_API_KEY)
        .then((maps) => {
          if (!isMounted || !mapContainerRef.current) return;

        // Custom pin SVG icon
        const pinSvg = `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(`
          <svg xmlns="http://www.w3.org/2000/svg" width="46" height="56" viewBox="0 0 46 56">
            <defs>
              <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
                <feDropShadow dx="0" dy="4" stdDeviation="3" flood-color="#2D241E" flood-opacity="0.35"/>
              </filter>
            </defs>
            <path d="M23 0C10.297 0 0 10.297 0 23c0 15.65 20.35 31.42 21.22 32.09a1.26 1.26 0 0 0 1.56 0C23.65 54.42 44 38.65 44 23 44 10.297 33.703 0 23 0z" fill="#2D241E" filter="url(#shadow)"/>
            <circle cx="23" cy="23" r="17" fill="#C5A059" />
            <circle cx="23" cy="23" r="14" fill="#2D241E" />
            <path d="M19 18h8v2h-8zm0 4h8v2h-8zm0 4h5v2h-5z" fill="#FBF8F3"/>
          </svg>
        `)}`;

        const mapOptions = {
          center: DHABA_COORDS,
          zoom: 16,
          styles: HERITAGE_MAP_STYLES,
          disableDefaultUI: false,
          zoomControl: true,
          mapTypeControl: true,
          scaleControl: true,
          streetViewControl: true,
          rotateControl: true,
          fullscreenControl: true,
          gestureHandling: 'cooperative',
          mapTypeControlOptions: {
            style: maps.MapTypeControlStyle?.DROPDOWN_MENU || 1,
            position: maps.ControlPosition?.TOP_RIGHT || 2,
          },
        };

        const map = new maps.Map(mapContainerRef.current, mapOptions);
        mapInstanceRef.current = map;

        // Custom Marker
        const marker = new maps.Marker({
          position: DHABA_COORDS,
          map,
          title: 'Jaya Dhaba - East Marredpally',
          animation: maps.Animation?.DROP,
          icon: {
            url: pinSvg,
            scaledSize: new maps.Size(46, 56),
            anchor: new maps.Point(23, 56),
          },
        });
        markerInstanceRef.current = marker;

        // Info Window content
        const infoContent = `
          <div style="font-family: 'Playfair Display', Georgia, serif; padding: 14px 10px; max-width: 270px; color: #2D241E;">
            <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 4px;">
              <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #C5A059;"></span>
              <span style="font-size: 9px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.15em; color: #C5A059; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">Secunderabad Flagship</span>
            </div>
            <h4 style="font-size: 20px; font-weight: 700; margin: 0 0 6px 0; line-height: 1.1; font-style: italic;">Jaya Dhaba</h4>
            <p style="font-size: 11px; margin: 0 0 8px 0; color: #6e5e54; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.4;">
              10-3-152, Next to Deccan Club, East Marredpally, Secunderabad, Telangana 500026
            </p>
            <div style="display: inline-block; background: #f4ede4; color: #2D241E; font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 999px; margin-bottom: 12px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
              Open Daily • 11:00 AM to 11:00 PM
            </div>
            <div style="display: flex; gap: 8px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
              <a href="${DIRECTIONS_URL}" target="_blank" rel="noopener noreferrer" style="flex: 1; text-align: center; background: #2D241E; color: #ffffff; padding: 8px 12px; border-radius: 9999px; font-size: 10px; font-weight: 800; text-decoration: none; text-transform: uppercase; letter-spacing: 0.08em;">
                Directions
              </a>
              <a href="${MAPS_SHARE_URL}" target="_blank" rel="noopener noreferrer" style="flex: 1; text-align: center; border: 1.5px solid #2D241E; color: #2D241E; padding: 7px 12px; border-radius: 9999px; font-size: 10px; font-weight: 800; text-decoration: none; text-transform: uppercase; letter-spacing: 0.08em;">
                View Details
              </a>
            </div>
          </div>
        `;

        const infoWindow = new maps.InfoWindow({
          content: infoContent,
          maxWidth: 320,
        });
        infoWindowRef.current = infoWindow;

        marker.addListener('click', () => {
          infoWindow.open(map, marker);
        });

        // Automatically open the info window after drop
        setTimeout(() => {
          if (isMounted && mapInstanceRef.current && markerInstanceRef.current) {
            infoWindow.open(map, marker);
          }
        }, 1200);

        setIsLoading(false);
      })
      .catch((err) => {
        if (!isMounted) return;
        console.warn('Google Maps JS API loading notice:', err);
        setLoadError(err);
        setIsLoading(false);
      });

    };

    startLoad();

    return () => {
      isMounted = false;
      observer?.disconnect();
    };
  }, []);

  const handleRecenter = () => {
    if (mapInstanceRef.current) {
      mapInstanceRef.current.panTo(DHABA_COORDS);
      mapInstanceRef.current.setZoom(16);
      if (infoWindowRef.current && markerInstanceRef.current) {
        infoWindowRef.current.open(mapInstanceRef.current, markerInstanceRef.current);
      }
    }
  };

  const handleCopyAddress = () => {
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText('Jaya Dhaba, 10-3-152, Next to Deccan Club, East Marredpally, Secunderabad, Telangana 500026');
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    }
  };

  return (
    <div
      className={`relative w-full rounded-[3.5rem] overflow-hidden shadow-2xl border border-heritage-espresso/10 bg-[#f7f4ee] flex flex-col justify-between ${className}`}
      style={{ minHeight: height }}
    >
      {/* Map DOM Container */}
      <div
        ref={mapContainerRef}
        aria-label="Google Map showing Jaya Dhaba at East Marredpally, Secunderabad"
        className="absolute inset-0 w-full h-full z-0"
      />

      {/* Loading Skeleton */}
      {isLoading && (
        <div className="absolute inset-0 z-10 bg-[#f5f1ea] flex flex-col items-center justify-center p-8 text-center space-y-4 animate-pulse">
          <div className="w-16 h-16 rounded-full bg-heritage-espresso/10 flex items-center justify-center text-heritage-gold">
            <MapPin size={28} className="animate-bounce" />
          </div>
          <div>
            <h4 className="text-xl font-serif italic text-heritage-espresso">Connecting to Google Maps</h4>
            <p className="text-[10px] font-black uppercase tracking-[0.25em] text-heritage-espresso/60 mt-1">
              Locating East Marredpally Space...
            </p>
          </div>
        </div>
      )}

      {/* Fallback View if Maps API is blocked by browser adblock or offline */}
      {loadError && (
        <div className="absolute inset-0 z-10 bg-heritage-espresso text-white flex flex-col items-center justify-center p-8 md:p-12 text-center space-y-6">
          <div className="w-16 h-16 rounded-full bg-heritage-gold/20 flex items-center justify-center text-heritage-gold">
            <MapPin size={32} />
          </div>
          <div className="max-w-md space-y-2">
            <span className="text-xs font-bold uppercase tracking-wider text-heritage-gold">Direct Navigation</span>
            <h3 className="text-3xl md:text-4xl font-serif italic">East Marredpally, Secunderabad</h3>
            <p className="text-xs text-white/75 font-sans leading-relaxed">
              Find Jaya Dhaba on Google Maps for real-time live traffic, navigation, and parking information.
            </p>
          </div>
          <div className="flex flex-wrap gap-4 justify-center">
            <a
              href={DIRECTIONS_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 px-8 py-3.5 bg-heritage-gold text-heritage-espresso rounded-full text-xs font-bold uppercase tracking-wider shadow-lg hover:bg-white transition-all"
            >
              <Navigation size={14} /> Get Directions
            </a>
            <a
              href={MAPS_SHARE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 px-8 py-3.5 border border-white/30 text-white rounded-full text-xs font-bold uppercase tracking-wider hover:bg-white/10 transition-all"
            >
              <ExternalLink size={14} /> Open Google Maps
            </a>
          </div>
        </div>
      )}

      {/* Floating Glassmorphic Top Controls */}
      <div className="relative z-10 m-4 md:m-6 flex flex-wrap items-center justify-between gap-3 pointer-events-none">
        <div className="pointer-events-auto bg-white/90 backdrop-blur-md px-4 py-2.5 rounded-2xl border border-heritage-espresso/10 shadow-lg flex items-center gap-3">
          <div className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-heritage-espresso/80">Live Google Maps</p>
            <p className="text-xs font-bold text-heritage-espresso">Jaya Dhaba, Secunderabad</p>
          </div>
        </div>

        <div className="pointer-events-auto flex items-center gap-2">
          <button
            type="button"
            onClick={handleRecenter}
            title="Recenter on Jaya Dhaba"
            aria-label="Recenter on Jaya Dhaba"
            className="w-10 h-10 rounded-2xl bg-white/90 backdrop-blur-md border border-heritage-espresso/10 shadow-lg text-heritage-espresso flex items-center justify-center hover:bg-heritage-gold hover:text-white transition-all active:scale-95"
          >
            <RotateCcw size={16} />
          </button>
          <button
            type="button"
            onClick={handleCopyAddress}
            title="Copy address"
            aria-label="Copy address"
            className="h-10 px-3.5 rounded-2xl bg-white/90 backdrop-blur-md border border-heritage-espresso/10 shadow-lg text-heritage-espresso flex items-center gap-1.5 text-[9px] font-black uppercase tracking-widest hover:bg-heritage-espresso hover:text-white transition-all active:scale-95"
          >
            {copied ? (
              <>
                <Check size={14} className="text-emerald-500" /> Copied
              </>
            ) : (
              <>
                <Copy size={13} /> Copy
              </>
            )}
          </button>
        </div>
      </div>

      {/* Floating Glassmorphic Bottom Action Bar */}
      <div className="relative z-10 m-4 md:m-6 pointer-events-none">
        <div className="pointer-events-auto bg-white/90 backdrop-blur-xl p-3.5 md:p-4 rounded-3xl border border-heritage-espresso/10 shadow-xl flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-3 text-left w-full sm:w-auto">
            <div className="w-10 h-10 rounded-2xl bg-heritage-espresso text-heritage-gold flex items-center justify-center shrink-0 shadow-md">
              <MapPin size={18} />
            </div>
            <div>
              <p className="text-[9px] font-black uppercase tracking-widest text-heritage-espresso/60">Coordinates</p>
              <p className="text-xs font-bold text-heritage-espresso font-mono">17.4438° N, 78.5075° E</p>
            </div>
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto">
            <a
              href={DIRECTIONS_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-heritage-espresso text-white rounded-full text-[9px] font-black uppercase tracking-widest shadow-md hover:bg-heritage-gold transition-all active:scale-95"
            >
              <Navigation size={13} /> Directions
            </a>
            <a
              href={MAPS_SHARE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 border border-heritage-espresso/20 text-heritage-espresso rounded-full text-[9px] font-black uppercase tracking-widest hover:bg-heritage-espresso hover:text-white transition-all active:scale-95"
              title="Open in Google Maps App"
            >
              <ExternalLink size={13} /> Maps
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
