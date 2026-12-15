# Deploy Guide: `https://demo.prescriba.net` (Render + Cloudflare DNS)

This repository includes `render.yaml`, `Procfile`, and `Dockerfile` preconfigured for an isolated, zero-database-cost live demo.

## 1. Deploy on Render (2 minutes)
1. Go to **Render Dashboard → New → Blueprint** (or **Web Service**).
2. Connect the public repository **`Freddy-Rioboo/Prescriba.net-Case-Study`**.
3. Render automatically reads `render.yaml`:
   - **Start Command:** `gunicorn -w 1 -k gthread --threads 4 --timeout 120 --preload wsgi:app`
   - **Health Check Path:** `/health`
   - **Database:** Isolated internal SQLite WAL (`instance/demo_sandbox.db`), auto-seeded on boot and auto-reset every 4 hours.
4. Confirm the service boots and `https://<your-render-url>.onrender.com/health` returns `{"status": "ok"}`.

## 2. Connect Subdomain `demo.prescriba.net` in Cloudflare DNS
1. In **Render → Settings → Custom Domains**, click **Add Custom Domain** and enter `demo.prescriba.net`.
2. In **Cloudflare DNS** for `prescriba.net`, add a `CNAME` record:
   - **Type:** `CNAME`
   - **Name:** `demo`
   - **Target:** `<your-render-service>.onrender.com`
   - **Proxy status:** Proxied (or DNS only while Render issues the TLS certificate, then Proxied with SSL/TLS mode **Full (strict)**).
3. Verify `https://demo.prescriba.net/health` and `https://demo.prescriba.net/robots.txt` (`Disallow: /` protects `www.prescriba.net` SEO).
