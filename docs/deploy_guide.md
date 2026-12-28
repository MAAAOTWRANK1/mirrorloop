# Deployment Guide (Free-Tier Friendly)

## 1. Frontend Dashboard → Vercel
1. Push `mirrorloop/` to GitHub.
2. Import the repo in Vercel and set **Root Directory** to `dashboard`.
3. Add environment variable (optional for static demo):
   - `NEXT_PUBLIC_API_URL=https://<your-api-domain>`
4. Deploy — the dashboard defaults cleanly to **Synthetic Demo Mode** even if the API sleeps.

## 2. Backend API + Agent Harness → Render / Railway
1. Set **Root Directory** to `backend` (or deploy via `backend/Dockerfile`).
2. Start command:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```
3. Recommended environment variables:
   - `APP_ENV=production`
   - `CORS_ORIGINS=https://<your-vercel-app>.vercel.app`
   - `MIRROR_API_KEY=<generate-long-random-secret>`
   - `MIRROR_RATE_LIMIT_PER_MIN=60`
   - `MIRROR_COOLDOWN_MINUTES=45`
   - `MIRROR_MAX_ALERTS_PER_DAY=4`
4. Verify `GET /health` returns `"privacy_mode": "strict_no_urls"`.

## 3. Android Companion (Physical Phone)
```powershell
cd c:\Users\nugiz\Downloads\MPPL\mirrorloop\android_app
flutter create --platforms=android .
flutter pub get
flutter build apk --release
```
Grant **Usage Access** inside Android Settings when prompted; update `baseUrl` in `MirrorSyncService` to your deployed API URL or local LAN IP.
