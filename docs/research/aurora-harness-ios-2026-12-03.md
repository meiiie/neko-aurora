# Harness Aurora và bộ cài iPhone qua USB

Ngày 3 tháng 12 năm 2026. Nhánh kiểm thử là `codex/aurora-iphone-harness`. Mã ứng dụng và bộ cài Windows trong lần dựng này ở [acb604dc](https://github.com/meiiie/neko-aurora/commit/acb604dc04c7a91a71e1befbf13d72e11e429ebe).

## Một lượt trò chuyện đi qua đâu?

| Thành phần | Công việc và giới hạn |
| --- | --- |
| Giao diện Aurora | Gửi yêu cầu cho bot đã chọn, hiển thị diễn tiến, câu hỏi, thẻ phê duyệt và kết quả tải về. Web, desktop và iPhone truy cập cùng máy chủ Aurora. |
| Go control plane | Gắn công việc với bot, lượt chạy và workspace. Nhận yêu cầu bổ sung, giữ nhật ký và quyền của chủ. Chọn đường chạy từ cấu hình đã lưu cho lượt đó. |
| Neko Core trên Bun | Với kết nối nhanh `core-*`, `Agent.runResilient` gọi model, chọn bước tiếp theo, quản lý ngữ cảnh và gửi yêu cầu dùng công cụ cho Go qua JSON Lines. Các cấu hình `direct-http` cũ có đường xử lý riêng. |
| Công cụ của Aurora | Core chỉ thấy cổng `mcp__aurora__execute`. Go kiểm quyền trước khi đọc/ghi tệp, chạy lệnh được phép, lưu bộ nhớ, tạo lịch hoặc gửi việc giữa các bot. Công cụ thực tế còn tùy backend và quyền của bot. |
| Chủ tài khoản | Xác nhận thao tác đang chờ, trả lời câu hỏi hoặc cấp thông tin qua luồng tương ứng. iPhone là giao diện của chủ. Việc ký ứng dụng sử dụng trình ký trên Windows. |

Theo dõi thứ tự thực thi tại [điểm chọn đường chạy](../../app/native/internal/aurora/turn.go), [vòng lặp Core](../../core/src/adapters/aurora-agent.ts) và [cổng công cụ Go](../../app/native/internal/aurora/core_turn.go).

Trước một thao tác có tác dụng bên ngoài, hệ thống lưu checkpoint và định danh thao tác. Nếu kết quả đã được ghi, lượt phục hồi dùng lại biên nhận. Nếu chỉ biết thao tác đã bắt đầu, kết quả được ghi nhận là chưa rõ. Một yêu cầu bổ sung được xác nhận sau khi nội dung và ID đã nằm trong ngữ cảnh đã lưu. Khi bàn giao, trạng thái công việc có thể là `ready`, `waiting` hoặc `incomplete`. [Thiết kế và các điều kiện phục hồi](../core-aurora-harness.md)

## Lỗi bàn giao đã tái hiện

Một tệp 4 MiB + 1 byte tải về được nhưng trước đây bị báo chưa kiểm tra. HTTP đã tạo một bản sao có giới hạn dung lượng, kiểm tra nguồn thay đổi và tính SHA-256. Harness lại đọc bản sao đó với ngưỡng 4 MiB riêng. Hiện hai đường dùng cùng kích thước và digest. Link chứa `workspaceId` cũng được kiểm đúng workspace, kể cả khi tên tệp có khoảng trắng hoặc ký tự `&`. Bài hồi quy kiểm cả tệp rỗng, sai workspace và tham số workspace lặp. [Snapshot tải xuống](../../app/native/internal/computer/download.go) · [Bài hồi quy](../../app/native/internal/aurora/core_turn_test.go)

Hai adapter GLM và ChatGPT đã chạy qua tiến trình Core thật với transport mô phỏng để tạo, xem trước và tải tệp. Điều này kiểm chứng việc nối các thành phần. Đánh giá chất lượng câu trả lời cần bộ nhiệm vụ và kết quả chấm với model thật. Job nền kéo dài qua lần khởi động lại vẫn cần cơ chế giám sát riêng. Tệp có digest xác nhận được nội dung byte tại lúc bàn giao. Kiểm tra giao diện và thiết bị vẫn cần chạy tương tác thực tế.

## Quyết định cho iPhone

| Nguồn đã đọc | Áp dụng cho Aurora |
| --- | --- |
| [Poki Setup](https://github.com/JosssphZhou/poki/blob/e76bb234fb63b1cc18f78b2376f5a66e5a7a562a/desktop/README.md) | Tách các lúc chủ phải tương tác với điện thoại hoặc Apple ID. Bộ cài tự tiếp tục khi nhận thiết bị và khi trình ký đã xác thực. |
| [Cách NekoHub xây IPA](https://github.com/meiiie/neko-hub/blob/1964b895c6111bba7d5f4a9e4d904f5a88a6da93/.github/workflows/ios-ipa.yml) và [cài lên máy](https://github.com/meiiie/neko-hub/blob/1964b895c6111bba7d5f4a9e4d904f5a88a6da93/crates/gravity-server/src/ios_installer.rs) | Tạo gói chạy trên thiết bị ở macOS. Windows kiểm danh tính và checksum của gói, chỉ chọn thiết bị USB, giao việc ký và cài cho trình ký cục bộ. |
| [Apple Personal Team](https://developer.apple.com/help/account/basics/about-your-developer-account/) và [Developer Mode](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device) | Chủ giữ quyền xác nhận tin cậy và xác thực hai yếu tố. Với Personal Team miễn phí, profile có hạn 7 ngày. |
| [Capacitor Browser](https://capacitorjs.com/docs/apis/browser) và [App-Bound Domains](https://webkit.org/blog/10882/app-bound-domains/) | IPA dùng chung mở địa chỉ HTTPS đã chọn bằng SafariServices trong ứng dụng. Bản dựng ghim một máy chủ có thể dùng cầu nối native với đúng máy chủ đó. |

Poki biểu diễn riêng trạng thái đang đợi người dùng và đang đợi mã xác thực. NekoHub theo dõi từng bước từ phát hiện USB, Developer Mode, xác thực, ký đến kiểm tra app sau khi cài. Với Aurora, đối chiếu SHA-256 của IPA, ký bằng tài khoản Apple và nhận xác nhận cài từ thiết bị là ba mốc khác nhau. Trình khởi chạy kiểm gói trước khi mở giao diện Apple ID. Nếu thấy hai iPhone qua cáp, nó yêu cầu chọn máy. Thiết bị Wi-Fi được lọc khỏi danh sách. [CLI Poki](https://github.com/JosssphZhou/poki/blob/e76bb234fb63b1cc18f78b2376f5a66e5a7a562a/desktop/cli/src/main.rs) · [Bước cài của NekoHub](https://github.com/meiiie/neko-hub/blob/1964b895c6111bba7d5f4a9e4d904f5a88a6da93/crates/gravity-server/src/ios_installer.rs)

Bản cài giữ Bundle ID `online.holilihu.nekoaurora`. Bước kiểm tra đọc cả `Info.plist` lẫn platform của Mach-O để phân biệt binary arm64 cho iPhone và arm64 cho Simulator. Bản USB không cần khoá phân phối hay khoá APNs ở CI. Tài khoản Apple và bản ghi ghép đôi do trình ký trên Windows quản lý. [Quy trình GitHub](../../.github/workflows/ios-ipa.yml) · [Cài trên Windows](../../app/ios/README.md)

Với chế độ App-Bound Domains, WebKit cần cho phép hostname nội bộ của Capacitor để mở màn hình cục bộ và trang thử lại. Bản dùng chung khai báo `localhost`. Bản ghim máy chủ thêm hostname của chủ vào danh sách đó. Địa chỉ Railway cũ trong tài liệu trả về HTTP 404 cho `/app/` ngày 3 tháng 12. Để trò chuyện từ điện thoại cần một máy chủ Aurora HTTPS đang hoạt động. [Cấu hình Capacitor](https://capacitorjs.com/docs/v8/config)

Ở hai lần chạy Simulator đầu, lệnh khởi động đều trả về PID. Một ảnh chụp chỉ hiện nền, ảnh khác đã hiện biểu mẫu dù cùng mã giao diện. Vì vậy CI hiện chụp lại trong lúc khởi động và dùng Apple Vision đọc tiêu đề lẫn một điều khiển của biểu mẫu. Actions chỉ cho tải bộ cài dùng chung sau khi phép thử này thành công. [Phép thử màn hình](../../app/ios/scripts/check-launch.swift)

## Bằng chứng có thể kiểm tra lại

| Môi trường và lệnh | Kết quả |
| --- | --- |
| Ubuntu, Go 1.27.3 · `go test -count=1 ./...`, `go vet ./...`, `go build -trimpath ./cmd/neko-aurora` trong `app/native` | PASS. Có bao gồm test giới hạn bridge, huỷ lượt, xử lý kết quả thiếu và kiểm chứng tệp. |
| Ubuntu, Bun 1.4.0 · `bun test test/aurora-agent.test.ts` trong `core` | PASS, 15 test dùng provider mô phỏng. |
| Node 24 · `node --test app/ios/scripts/host.test.mjs` | PASS, đồng bộ URL, App-Bound Domain, địa chỉ thử lại và chuyển về chế độ chọn máy chủ trên iPhone. |
| Windows · `py -3 app/ios/scripts/test_iphone.py`, sau đó `Cai-Aurora.cmd verify` trong gói tải từ GitHub | PASS cho chọn đúng USB, tiếp tục khi xác thực xong bằng fixture, và kiểm tra IPA thật bằng trình khởi chạy. |
| Chromium 158 và WebKit 27.2 · 320, 390, 1280 px | PASS cho màn hình nhập địa chỉ, báo lỗi, nhớ máy chủ và liên kết thử lại. Chế độ native Browser được mô phỏng trong phép thử này. |
| macOS, `924d2410` · `xcodebuild -destination 'generic/platform=iOS' -arch arm64` | FAIL. Xcode báo destination đã xác định kiến trúc. Bản sửa để destination chọn kiến trúc rồi đọc Mach-O để xác minh arm64. [Log lần dựng đầu](https://github.com/meiiie/neko-aurora/actions/runs/47057193359) |
| macOS trên GitHub Actions · `bash app/ios/scripts/build-iphone.sh` | PASS. Xcode 26.6 tạo bản 1.0 cho iPhoneOS 26.5, arm64, deployment target iOS 15. Windows kiểm lại SHA-256 của [bộ cài acb604dc](https://github.com/meiiie/neko-aurora/actions/runs/47060211557/artifacts/15696743950). |
| iPhone 17 Pro Simulator · `xcrun simctl launch`, `xcrun simctl io screenshot` và `check-launch.swift` | PASS. Apple Vision đọc được tiêu đề và biểu mẫu chọn máy chủ. Ảnh hiển thị linh vật, ô địa chỉ và nút Mở Aurora. [Lần chạy](https://github.com/meiiie/neko-aurora/actions/runs/47060211557) · [Ảnh Simulator](https://github.com/meiiie/neko-aurora/actions/runs/47060211557/artifacts/15696703975) |
| Windows · `ipaside_engine devices --json` | BLOCKED cho kiểm thử trên iPhone vật lý. Dịch vụ USB trả danh sách rỗng tại thời điểm chuẩn bị. Cài, mở app, đăng nhập workspace và gia hạn trên điện thoại còn chờ chủ thiết bị. |

SHA-256 của riêng `NekoAurora.ipa` trong lần dựng này là `439e6081289937df0deef23ccde5df66f0f3a5cd71c13720b4017ded499a1a88`. Mã của toàn bộ ZIP tải từ GitHub là `93cc3b7e29ae86e5df6bad91fec200f71cc6dd49840f71119e69c44d9f7ee5bd`.
