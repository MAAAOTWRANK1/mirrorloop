# MirrorLoop Chrome Extension (MV3, TypeScript)

Privacy-first laptop sensor tracking **only** tab-switch velocity, coarse app category, active duration, night flag, and incognito boolean flag.

## Privacy Guarantee
- Hostnames are mapped to one of 7 coarse categories **in memory** inside `src/categorizer.ts`.
- Raw URLs, hostnames, query strings, and page titles are **never stored** in `chrome.storage` and **never sent** to the backend.

## Build & Load in Chrome
```powershell
cd c:\Users\nugiz\Downloads\MPPL\mirrorloop\extension
npm install
npm run build
```
1. Open `chrome://extensions`
2. Enable **Developer mode**
3. Click **Load unpacked** → select `c:\Users\nugiz\Downloads\MPPL\mirrorloop\extension`
4. Optional: enable **Allow in Incognito** if you want the boolean `is_incognito_session` flag tracked (still zero URLs/titles!).
