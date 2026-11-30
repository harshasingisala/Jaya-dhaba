import path from 'node:path';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs/promises';
import { createReadStream, createWriteStream } from 'node:fs';
import { pipeline } from 'node:stream/promises';
import { createBrotliCompress, createGzip } from 'node:zlib';
import react from '@vitejs/plugin-react';
import { build, loadEnv } from 'vite';
import { publicPages } from './prerender-pages.mjs';

const root = path.resolve(fileURLToPath(new URL('..', import.meta.url)));
const mode = process.env.NODE_ENV === 'development' ? 'development' : 'production';
const env = loadEnv(mode, root, '');
const apiProxyTarget = env.VITE_API_URL;
const ga4Id = env.VITE_GA4_ID || 'G-PLACEHOLDER';
const siteUrl = 'https://www.jayadhaba.online';

console.log('⚡ Building client assets with Vite...');
await build({
  configFile: false,
  root,
  base: '/',
  mode,
  plugins: [react()],
  build: {
    outDir: 'dist',
    target: 'es2020',
    cssCodeSplit: true,
    assetsInlineLimit: 2048,
    modulePreload: {
      polyfill: false,
      resolveDependencies: (_url, deps) => deps.filter((dep) => !/(motion|charts|supabaseClient|ScrollTrigger)/.test(dep)),
    },
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          router: ['react-router-dom'],
          motion: ['framer-motion'],
          charts: ['recharts'],
          realtime: ['socket.io-client'],
        },
      },
    },
  },
  esbuild: {
    drop: ['console', 'debugger'],
  },
  optimizeDeps: {
    include: [
      'react',
      'react-dom',
      'react-router-dom',
      'lucide-react',
      'framer-motion',
      'recharts',
      'socket.io-client',
    ],
  },
  server: {
    host: true,
    port: 5174,
    strictPort: true,
    hmr: {
      overlay: false,
    },
    proxy: apiProxyTarget
      ? {
          '/api': {
            target: apiProxyTarget,
            changeOrigin: true,
          },
        }
      : undefined,
  },
});

console.log('⚡ Prerendering static HTML for SEO pages...');
const outputRoot = path.join(root, 'dist');
const baseHtml = await fs.readFile(path.join(outputRoot, 'index.html'), 'utf8');

// Shell for client-only routes (see public/_redirects). No canonical: each page sets its own.
await fs.writeFile(path.join(outputRoot, 'app-shell.html'), baseHtml.replace(/\s*<link rel="canonical"[^>]*>/i, ''), 'utf8');

// Extract scripts, stylesheets, and modulepreloads emitted by Vite
const assetScriptsMatch = baseHtml.match(/<script type="module" crossorigin src="\/assets\/[^"]+"><\/script>/i);
const assetScripts = assetScriptsMatch ? assetScriptsMatch[0] : '';

const assetStylesMatch = baseHtml.match(/<link rel="stylesheet" crossorigin href="\/assets\/[^"]+">/i);
const assetStyles = assetStylesMatch ? assetStylesMatch[0] : '';

const modulePreloads = [...baseHtml.matchAll(/<link rel="modulepreload"[^>]+>/g)]
  .map((m) => m[0])
  .join('\n    ');

function buildPageHtml(page) {
  const canonical = `${siteUrl}${page.path === '/' ? '/' : page.path}`;
  const robots = page.robots || 'index, follow, max-image-preview:large';
  const schemasHtml = (page.schemas || [])
    .map((s) => `    <script type="application/ld+json">\n${typeof s === 'string' ? s : JSON.stringify(s, null, 2)}\n    </script>`)
    .join('\n');

  return `<!doctype html>
<html lang="en-IN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0" />
    <title>${page.title}</title>
    
    <meta name="description" content="${page.description}" />
    <link rel="canonical" href="${canonical}" />
    <meta name="robots" content="${robots}" />
    <meta name="geo.region" content="IN-TG" />
    <meta name="geo.placename" content="East Marredpally, Secunderabad" />

    <!-- Open Graph (property="og:...") -->
    <meta property="og:type" content="website" />
    <meta property="og:site_name" content="Jaya Dhaba" />
    <meta property="og:title" content="${page.title}" />
    <meta property="og:description" content="${page.description}" />
    <meta property="og:url" content="${canonical}" />
    <meta property="og:image" content="https://www.jayadhaba.online/og-image.jpg" />
    <meta property="og:locale" content="en_IN" />

    <!-- Twitter Cards (name="twitter:...") -->
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="${page.title}" />
    <meta name="twitter:description" content="${page.description}" />
    <meta name="twitter:image" content="https://www.jayadhaba.online/og-image.jpg" />

    <!-- Preconnect & Preloads -->
    <link rel="preconnect" href="https://www.google.com" />
    <link rel="preload" as="image" href="/assets/optimized/hero-960.webp" imagesrcset="/assets/optimized/hero-320.webp 320w, /assets/optimized/hero-480.webp 480w, /assets/optimized/hero-640.webp 640w, /assets/optimized/hero-960.webp 960w" imagesizes="100vw" fetchpriority="high" />

    <!-- Custom Favicon Manifest -->
    <link rel="icon" type="image/x-icon" href="/favicon.ico" />
    <link rel="icon" type="image/svg+xml" href="/images/logo.svg" />
    <link rel="apple-touch-icon" sizes="180x180" href="/logo.png" />
    <link rel="manifest" href="/manifest.json" />
    <meta name="theme-color" content="#2D241E" />

    <!-- Google Analytics (GA4) + Click Tracking -->
    ${ga4Id && !ga4Id.includes('PLACEHOLDER') ? `<script async src="https://www.googletagmanager.com/gtag/js?id=${ga4Id}"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}
      gtag('js', new Date());
      gtag('config', '${ga4Id}');
      document.addEventListener('click', function (e) {
        var el = e.target.closest('[data-event]');
        if (el && window.gtag) gtag('event', el.getAttribute('data-event'), {page_path: location.pathname});
      });
    </script>` : ''}

    <!-- Structured Data (JSON-LD) -->
${schemasHtml}

    <!-- Compiled Styles & Module Scripts -->
    ${assetScripts}
    ${modulePreloads}
    ${assetStyles}
  </head>
  <body>
    <div id="root">${page.renderBodyHtml ? page.renderBodyHtml() : ''}</div>
  </body>
</html>`;
}

for (const page of publicPages) {
  const pageHtml = buildPageHtml(page);

  if (page.path === '/') {
    await fs.writeFile(path.join(outputRoot, 'index.html'), pageHtml, 'utf8');
  } else if (page.path === '/404') {
    await fs.writeFile(path.join(outputRoot, '404.html'), pageHtml, 'utf8');
    const folder = path.join(outputRoot, '404');
    await fs.mkdir(folder, { recursive: true });
    await fs.writeFile(path.join(folder, 'index.html'), pageHtml, 'utf8');
  } else {
    const slug = page.path.slice(1);
    // Write directory/index.html
    const dirDestination = path.join(outputRoot, slug, 'index.html');
    await fs.mkdir(path.dirname(dirDestination), { recursive: true });
    await fs.writeFile(dirDestination, pageHtml, 'utf8');

    // Write clean slug.html
    const fileDestination = path.join(outputRoot, `${slug}.html`);
    await fs.writeFile(fileDestination, pageHtml, 'utf8');
  }
}

console.log(`✅ Prerendered ${publicPages.length} SEO pages with real HTML text, H1, NAP & JSON-LD!`);

console.log('⚡ Compressing static assets with gzip and brotli...');
const compressibleExtensions = new Set(['.js', '.css', '.html', '.json', '.svg', '.xml', '.txt']);

async function compressAssets(directory) {
  const entries = await fs.readdir(directory, { withFileTypes: true });
  for (const entry of entries) {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) {
      await compressAssets(fullPath);
      continue;
    }
    if (!compressibleExtensions.has(path.extname(entry.name))) continue;
    const stat = await fs.stat(fullPath);
    if (stat.size < 1024) continue;
    await pipeline(createReadStream(fullPath), createGzip({ level: 9 }), createWriteStream(`${fullPath}.gz`));
    await pipeline(createReadStream(fullPath), createBrotliCompress(), createWriteStream(`${fullPath}.br`));
  }
}

await compressAssets(outputRoot);
console.log('✅ Asset compression complete.');
