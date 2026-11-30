# Moving the website from Vercel to Cloudflare Pages

The website moves to Cloudflare Pages. The Flask API stays on Render
(`api.jayadhaba.online`): Pages serves static files and cannot run Flask.

> **Using a Workers project instead of Pages?** `frontend/wrangler.jsonc` configures it.
> Set Root directory `frontend`, leave Build command empty (wrangler runs it), Deploy
> command `npx wrangler deploy`, and add the variables below as **build** variables.
> Skip the "Create the Pages project" table.

## 1. Create the Pages project
Cloudflare dashboard > Workers & Pages > Create > Pages > Connect to Git >
`harshasingisala/Jaya-dhaba`.

| Setting | Value |
|---|---|
| Production branch | main |
| Root directory | frontend |
| Build command | npm run build |
| Build output directory | dist |

Environment variables (Production and Preview):

| Name | Value |
|---|---|
| NODE_VERSION | 20 |
| VITE_API_URL | https://api.jayadhaba.online |
| VITE_SITE_URL | https://www.jayadhaba.online |
| VITE_GOOGLE_MAPS_API_KEY | copy from Vercel |
| VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_SOCKET_URL | copy from Vercel if set there |

Never put server secrets in a `VITE_` variable: they are visible to visitors.

## 2. Test on the pages.dev address
Pages load, `/checkout` and `/admin/login` open on refresh, a made-up address
shows the 404 page. Ordering calls to the API are blocked by CORS until the
exact pages.dev origin is added to `CORS_ORIGINS` on Render (keep the existing values).

## 3. Switch the domain
1. Pages project > Custom domains > add `www.jayadhaba.online`. DNS is already
   on Cloudflare; accept the record change. Leave the `api` record alone.
2. Add `jayadhaba.online` too, then Rules > Redirect Rules: if hostname equals
   `jayadhaba.online`, 301 to `https://www.jayadhaba.online` keeping path and query.
3. Place a test order, check payment, reservation and admin login.
4. Keep the Vercel project for a week as a fallback (restore the old `www`
   record to roll back), then delete it.

## 4. Stop the API sleeping
Render's free web services spin down after 15 idle minutes (about a minute to wake).
Check your Render plan.
- Reliable: use a paid Render instance.
- Free workaround, no guarantee: deploy the cron Worker:
  `cd ops/keepalive && npx wrangler login && npx wrangler deploy`
  One always-awake service uses about 744 of Render's 750 free monthly hours,
  so keep no other free service in the same workspace.
