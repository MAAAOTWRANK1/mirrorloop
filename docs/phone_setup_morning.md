# 5-Minute Morning Setup — Deploy MirrorLoop to Your Android Phone

## Step 1: Find Your Laptop's Wi-Fi IP Address
```powershell
ipconfig
```
Look for **IPv4 Address** under your Wi-Fi adapter (e.g., `192.168.1.15`).

## Step 2: Start the API Accessible on Your Local Wi-Fi
```powershell
cd c:\Users\nugiz\Downloads\MPPL\mirrorloop\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000
```
*(Keep your phone and laptop on the same Wi-Fi. Windows Firewall may ask to allow Python on Private networks — click **Allow**.)*

## Step 3: Build & Install on Your Phone
Connect your Android phone with USB debugging enabled:
```powershell
cd c:\Users\nugiz\Downloads\MPPL\mirrorloop\android_app
flutter create --platforms=android .
flutter pub get
flutter run --release
```

## Step 4: Point the App at Your Laptop (Zero Code Edits!)
1. Open **MirrorLoop** on your phone.
2. Tap the **Settings gear icon** in the top bar.
3. Enter `http://<your-laptop-ip>:8000` (e.g., `http://192.168.1.15:8000`) and tap **Save**.
4. Tap **Enable Usage** → turn on **Usage Access** for MirrorLoop.
5. Done! MirrorLoop now **automatically syncs every 15 minutes** in the background via Android `JobScheduler` (plus on app open/resume) and queues offline events persistently in `SharedPreferences` — **zero manual tapping required** and **zero raw URLs or app titles** ever leave your phone.

## Step 5: Dogfooding Rule
- Don't change anything for 7–14 days—just use the 1-tap mood buttons and `One Small Win` card.
- After 1 week, run `python ml/train_eval.py` against your exported private JSONL (never commit personal logs to Git!).
