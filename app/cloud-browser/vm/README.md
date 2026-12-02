# Thay máy của Aurora và giữ hồ sơ trình duyệt

Một service riêng chạy máy ảo Linux x86-64 bằng QEMU TCG. Chromium chạy trong guest với sandbox bật và người dùng UID 10001. Hệ điều hành chỉ đọc. Ổ ext4 `/data/aurora-browser.ext4` trên volume của service giữ toàn bộ hồ sơ Chromium, nhật ký thao tác và trạng thái xóa. Khi thay máy, guest mới gắn lại đúng ổ này và nhận cùng định danh thiết bị. Zalo vẫn có thể hết hạn hoặc thu hồi phiên và yêu cầu chủ tài khoản xác nhận lại.

## Chuẩn bị service trên Railway

1. Dùng service riêng `aurora-browser-worker`, Linux amd64, một replica, source root `app/cloud-browser`, Dockerfile và `railway.json` trong thư mục này. Gắn **volume của worker** tại `/data`. Giữ volume ứng dụng trên service `neko-aurora`. Worker chỉ cần mạng riêng của dự án. [Railway volumes](https://docs.railway.com/volumes).
2. Áp dụng các biến bên dưới cho worker. Bỏ start command của keeper cũ khi chuyển sang image mới. Image dùng 1 GiB RAM cho guest và cần thêm bộ nhớ cho QEMU. TCG chạy được với quyền container mặc định, cả khi host không cấp KVM. Kiểm tra thời gian mở Chromium và mức tài nguyên thực tế trên gói Railway trước khi đăng nhập tài khoản thật.

| Biến của worker | Giá trị |
|---|---|
| `AURORA_BROWSER_IMAGE` | `volume-vm`, chọn stage khi build Dockerfile |
| `AURORA_BROWSER_DISK_UUID` | Tạo một UUID chữ thường bằng `uuidgen` một lần và giữ giá trị này cho các lần deploy sau |
| `AURORA_BROWSER_DISK_MIB` | Dung lượng cấp trước khi khởi tạo ổ. Mặc định 384 MiB. Chọn theo dung lượng trống của volume và nhu cầu hồ sơ |
| `AURORA_CLOUD_BROWSER_KEY` | Tham chiếu `${{neko-aurora.AURORA_CLOUD_BROWSER_KEY}}`. Giữ nguyên khóa để nhận đúng namespace và giải mã dữ liệu đã niêm phong |
| `PORT` | `8080` trên mạng riêng |
| `RAILWAY_DEPLOYMENT_DRAINING_SECONDS` | `45` để Chromium đóng và guest ghi hết dữ liệu trước khi dừng |

3. Lần đầu, trên **volume worker trống**, dùng start command `/usr/local/bin/aurora-volume-vm init-and-run`. Sau khi `/healthz` trả 200, xóa start command tùy chỉnh để các lần sau dùng mặc định `run`. Lệnh khởi tạo từ chối volume đang có dữ liệu khác và giữ nguyên ổ đã khởi tạo đúng UUID. Chế độ `run` dừng ngay nếu thiếu mount, sai UUID hoặc có máy khác đang ghi. Giữ thời gian dừng cho cả các lần thay máy. [Vòng đời deployment Railway](https://docs.railway.com/deployments/deployment-lifecycle).
4. Trên controller, đặt `AURORA_CLOUD_BROWSER_URL=http://aurora-browser-worker.railway.internal:8080`. Giữ nguyên cấu hình hosted, khóa Vault, khóa ký worker và danh sách chủ tài khoản pilot. Worker chỉ nhận khóa ký của nó. Cấu hình mới thay chức năng keeper và dùng volume trực tiếp, nên có thể bỏ biến tham chiếu Railway API token **của keeper**.
5. Kiểm tra `/healthz` nội bộ, sau đó mở bảng **Trình duyệt đám mây** trong Aurora bằng tài khoản pilot. Nếu Zalo yêu cầu đăng nhập, chủ tài khoản quét QR bằng điện thoại. Sau khi thay máy, owner kiểm tra trạng thái trên màn hình trước khi giao quyền điều khiển lại cho agent.

## Thay máy

Giữ volume, UUID và khóa worker. Đặt trình duyệt ở trạng thái tạm dừng, rồi redeploy service. Máy cũ nhận SIGTERM, đóng worker, đồng bộ và tháo ổ. Máy mới lấy khóa ghi độc quyền trên volume và mở lại hồ sơ. Nếu máy cũ mất điện, ext4 khôi phục dữ liệu đã ghi. SQLite giữ biên nhận và đánh dấu thao tác đang dở là chưa rõ kết quả. Các tệp đang chờ Chromium ghi có thể mất trong sự cố mất điện.

Nếu máy mới báo sai UUID hoặc thiếu ổ, kiểm tra mount hiện tại. Giữ service ở chế độ `run` khi đang tìm lại volume. Xóa volume sẽ xóa nơi lưu phiên. Dùng lại volume hiện hành cũng giữ dấu xóa của từng tài khoản. Việc phục hồi một bản chụp toàn volume cũ cần quy trình đối chiếu những tài khoản đã xóa.

## Kiểm thử trước khi deploy

Chạy từ `app/cloud-browser` trên Docker Linux amd64, với `curl` trong image và `openssl` trên máy chạy bài kiểm thử.

```sh
docker build --target vm-pack -t aurora-vm-pack:test .
docker build --build-arg AURORA_BROWSER_IMAGE=volume-vm -t aurora-volume-vm:test .
sh tests/volume-vm.sh
```

Bài kiểm thử tạo volume mới, kiểm tra API ký lệnh trên guest production rồi dùng guest thử nghiệm có trang đăng nhập nội bộ. Mỗi lần khởi chạy dùng kernel mới. Bài thử cắt điện sau khi phiên mẫu đã ghi xuống ổ, kiểm tra cookie, localStorage, IndexedDB, chống phát lại lệnh và xóa hồ sơ qua lần thay máy tiếp theo. Các máy thử chỉ có mạng loopback.
