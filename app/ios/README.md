# Neko Aurora: iOS shell (Capacitor 8)

A Capacitor app for iPhone. The USB build opens a local setup screen. Enter your Aurora HTTPS address once. On subsequent launches it reopens the saved workspace in an in-app Safari view. Close that view to change servers. The phone stores the address locally. A reachable Aurora server is needed for chat.

## Cài lên iPhone từ Windows

1. Tải **NekoAurora-iPhone-USB** trong [GitHub Actions](https://github.com/meiiie/neko-aurora/actions/workflows/ios-ipa.yml) rồi giải nén toàn bộ vào cùng một thư mục. Gói gồm IPA cho iPhone thật, mã SHA-256 và trình khởi chạy.
2. Chuẩn bị một lần trên Windows với trình điều khiển USB của Apple (Apple Devices hoặc iTunes) và [iPASide từ nhà phát triển](https://github.com/pwnapplehat/iPASide/releases/latest). Trình khởi chạy dùng luôn Python đi kèm iPASide. Cắm cáp truyền dữ liệu, mở khoá iPhone và chọn **Tin cậy** khi được hỏi.
3. Bấm đúp **Cai-Aurora.cmd**. Công cụ kiểm tra đúng ứng dụng và mã SHA-256, tìm thiết bị USB và mở iPASide khi cần đăng nhập Apple ID. Nhập tài khoản và xác nhận hai yếu tố ở cửa sổ trình ký. Nếu cắm nhiều thiết bị, bạn chọn máy cần cài.
4. Mở **Neko Aurora** trên điện thoại. Nếu iOS yêu cầu, bật **Chế độ nhà phát triển** trong **Cài đặt → Quyền riêng tư & Bảo mật**, khởi động lại rồi xác nhận. Tài khoản Personal Team miễn phí cần ký lại sau 7 ngày. [Hướng dẫn Apple](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device) · [Giới hạn Personal Team](https://developer.apple.com/help/account/basics/about-your-developer-account/)

Để chỉ kiểm tra gói, chạy `Cai-Aurora.cmd verify` trong thư mục giải nén. Nếu đang dùng AltServer trên Windows, giữ Shift khi bấm biểu tượng AltServer rồi chọn **Sideload .ipa…** và mở cùng file `NekoAurora.ipa`. [Tài liệu AltServer](https://faq.altstore.io/release-notes/altserver)

## Native features of a host-specific build

When a host is pinned at build time, the Capacitor webview loads that owner host with the native bridge and its App-Bound Domain. In the portable build the chosen site opens through Apple's SafariServices. The web app runs with the browser's permissions in that view. [Capacitor Browser](https://capacitorjs.com/docs/apis/browser) · [WebKit App-Bound Domains](https://webkit.org/blog/10882/app-bound-domains/)

- **APNs push**: when a bot needs approval or finishes a long task, a notification reaches the lock screen even when the app is closed. Web Push on iOS only works after "Add to Home Screen".
- **Native Taptic haptics**: Safari has no `navigator.vibrate`, so `app.js` uses `@capacitor/haptics` when running in the shell.
- **Offline screen** (`www/offline.html`, `errorPath`) shows when the host can't be reached; the in-app pill shows when the connection drops.
- **App-Bound Domains**: the webview can navigate only to the Aurora host (`WKAppBoundDomains`).

## Build (needs a Mac)
```sh
cd app/ios && npm ci
npm run sync        # portable by default in a clean checkout
# For a pinned owner host, replace the example with your actual HTTPS origin:
AURORA_IOS_URL=https://aurora.your-domain.org/app/ npm run sync
npm run assets      # optional brand regeneration from the original Git revision, using Pillow
npm run open        # Xcode 26+: pick Team, then Product → Archive
```
`cap add ios` has already been run. The project uses Swift Package Manager (no CocoaPods); iOS 15+, iPhone only, portrait.

To return to the portable configuration, run `node scripts/set-url.mjs --portable` then `npm run sync`. To build the USB kit on a Mac with Xcode 26+, run `bash scripts/build-iphone.sh` from this directory. The default output is `dist/iphone/`. The kit uses the arm64 device SDK, omits signing and push entitlements at build time and includes a verifier for the bundle identity, platform and packaged resources. For signed Xcode distribution, configure your Apple team and its supported capabilities separately.

The USB workflow borrows Poki's explicit device selection and owner confirmation, and NekoHub's separation of IPA production from installation. Aurora delegates the ordinary signing and USB transfer to the installed companion. Its server and Vault receive no Apple credentials or pairing records from the launcher. [Poki Setup](https://github.com/JosssphZhou/poki/blob/e76bb234fb63b1cc18f78b2376f5a66e5a7a562a/desktop/README.md) · [NekoHub installer](https://github.com/meiiie/neko-hub/blob/1964b895c6111bba7d5f4a9e4d904f5a88a6da93/crates/gravity-server/src/ios_installer.rs) · [iPASide engine v1.2.18](https://github.com/pwnapplehat/iPASide/tree/v1.2.18)

## APNs plan
1. The JS shell asks for permission after login → `PushNotifications.register()` → the token goes to `POST /app/api/push/apns`. The server stores it in the encrypted vault as `APNS_DEVICE_TOKEN` (done, tested).
2. **Still needed (requires an Apple Developer account):** create an APNs Auth Key (.p8), then set `AURORA_APNS_KEY_ID`, `AURORA_APNS_TEAM_ID`, `AURORA_APNS_TOPIC=online.holilihu.nekoaurora` and the .p8 in the vault (never in env/logs). The server signs an ES256 JWT and POSTs to `api.push.apple.com/3/device/<token>`, with the same triggers as the current Web Push `notify()`.
3. Switch `App.entitlements` `aps-environment` from `development` → `production` for TestFlight/App Store.

## App Store checklist
| Item | Status |
|---|---|
| Native value beyond a website (4.2): APNs, haptics, offline, app-bound | ✅ code, ⏳ APNs sender needs .p8 |
| Privacy manifest `PrivacyInfo.xcprivacy` (UserDefaults CA92.1, no tracking) | ✅ |
| Privacy policy URL `/app/privacy.html`, Terms `/app/terms.html` (public, vi+en) | ✅ |
| Usage strings: microphone, speech recognition | ✅ |
| Export compliance `ITSAppUsesNonExemptEncryption=false` (only HTTPS/standard crypto) | ✅ (re-check when filing) |
| Screenshots | ✅ `screenshots/` 6.9" 1320×2868 and 6.5" 1284×2778, seeded content (see screenshots/README.md) |
| Account deletion (5.1.1(v)) | ✅ Settings → "Xoá tài khoản & dữ liệu": typed XOÁ/DELETE confirmation, `POST /app/api/account/delete` wipes ledger, vault (+key), connections and backups, then the server restarts empty |
| Sign in for review: demo host + owner code for App Review notes | ⏳ needs a deploy host |
| Icon 1024 opaque, no alpha | Wiii mascot in Aurora blue and white, exported by `app/scripts/make_icon.py` |
| Screenshots 6.9" + 6.5" | ⏳ take from the simulator after deploy |
| Apple Developer Program ($99/yr), bundle id `online.holilihu.nekoaurora`, signing | ⏳ Darren |
| Age rating, category Productivity, support URL | ⏳ in App Store Connect |
