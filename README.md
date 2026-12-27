# EE4266 – Nhóm G03: Gateway IoT dịch giao thức CoAP ↔ MQTT

## Tổng quan hệ thống
Hệ thống 3 tầng theo sơ đồ địa chỉ chuẩn Phụ lục A.1 (cáp Ethernet giữa Gateway và Server):

- **Thiết bị (1× ESP32-S3, `esp32-1`)**: dùng ESP-IDF (không Arduino), chạy cảm biến nhiệt độ giả lập (1 mẫu/giây) và LED trạng thái tại GPIO `2`. Hỗ trợ hợp nhất cả 3 luồng:
  - **Luồng A**: CoAP client `POST coap://10.42.0.1:5683/telemetry` (`A-CON`, `A-NON`).
  - **Luồng B**: MQTT client trực tiếp tới `mqtt://192.168.100.2:1883` (`B-Q0`, `B-Q1`, `B-Q2`, Keep Alive cấu hình được, `Clean Session = 0`, LWT `offline` + status `online` retained).
  - **Luồng C**: CoAP server `PUT /actuator/led` (CON, kiểm tra `cmd_id` 32 lệnh gần nhất, `ver`, `ttl_ms`, trả `applied | duplicate | stale | expired`).
  - Endpoint hỗ trợ đo đạc: `GET /time` (đồng bộ giờ Mục 6.7), `GET /stats` (bộ đếm F2), `POST /control` (điều khiển `run_id`, chế độ, warm-up, số mẫu).
- **Gateway (Raspberry Pi Linux)**: Hotspot Wi-Fi `wlan0` = `10.42.0.1/24` (NAT + `chrony` làm nguồn thời gian NTP), Ethernet `eth0` = `192.168.100.1/24`. Chạy `bridge.py` (CoAP ↔ MQTT, FIFO 500 mẫu, store-and-forward, chuyển lệnh tuần tự) và script tự động thí nghiệm (`tc netem` 2 chiều qua `ifb`, `ethtool -K`, `tcpdump`).
- **Server (Laptop Windows)**: Ethernet tĩnh `192.168.100.2/24`, chạy Mosquitto 2.x (cổng `1883`, mở firewall), `logger.py` (F7), `send_cmd.py` (luồng C / E6).

## Cấu trúc repo (chuẩn Mục 5.4)
- `firmware/` – mã nguồn ESP32-S3 hợp nhất (`firmware/esp32_node/`) và `idf_node.bat`.
- `gateway/` – `bridge.py`, `run_exp.py` (tự động F8 cho E1–E6, `tc netem` 2 chiều qua `ifb`), `run_e1.py` (wrapper chạy nhanh E1).
- `server/` – `mosquitto.conf`, `logger.py`, `send_cmd.py`, `check_clock.py` (đo đồng hồ Server Windows qua SNTP ×10).
- `experiments/` – thư mục các lượt chạy (`run.json`, log nguồn, log bridge, log thô logger, pcap hai giao diện, lệnh `netem`).
  - `experiments/archive_old_E1/E1-20261212_200251/` – **dữ liệu cũ lưu nguyên trạng** trước khi sửa code (chưa đạt chuẩn).
- `analysis/` – `analyze.py` (loại trùng ra tập riêng theo F7, tính chỉ số Mục 6.6, đọc overhead tầng IP trực tiếp từ `.pcap`), `test_logic_offline.py` (unit test offline).
- `docs/` – tài liệu thiết kế và báo cáo các mốc.
  - `docs/m1_archive/` – **dữ liệu thô M1 cũ lưu nguyên trạng** (`m1_eth0.pcap`, `m1_wlan0.pcap`, `m1_raw_logger.csv`).

## Phiên bản phần mềm và công cụ
| Thành phần | Phiên bản |
|---|---|
| ESP-IDF | `v5.3.5` (target `esp32s3`) |
| `espressif/coap` (`libcoap`) | `4.3.5~8` |
| `esp-mqtt` | Tích hợp trong `ESP-IDF v5.3.5` |
| Python (Gateway / Server) | Gateway `3.13.5` / Server `3.14.6` |
| `aiocoap` (Gateway) | `0.4.17` |
| `paho-mqtt` (Gateway / Server) | `2.2.0` |
| Mosquitto (Server Windows) | `2.1.4` (`C:\Program Files\mosquitto\mosquitto.exe`) |
| `chrony` (Gateway) | `4.6.1` |
| `tshark` / Wireshark | `<Chưa cài trên Pi — cài bằng: sudo apt install -y tshark>` |

## Cách chạy lại
### 1. Firmware ESP32-S3 (`firmware/esp32_node/`)
1. Sao chép `firmware/esp32_node/main/wifi_secrets.h.example` thành `firmware/esp32_node/main/wifi_secrets.h` và điền `WIFI_SSID`, `WIFI_PASS` thật (file này đã nằm trong `.gitignore`, **không commit mật khẩu**).
2. Mở terminal ESP-IDF (hoặc chạy `firmware\idf_node.bat`), sau đó:
   ```powershell
   idf.py set-target esp32s3
   idf.py build
   idf.py -p COMx flash monitor
   ```
   *(Thay `COMx` bằng cổng nối tiếp thực tế.)*

### 2. Server (Laptop Windows – `192.168.100.2`)
1. Mở firewall cổng `1883/tcp` (và cấu hình đồng bộ NTP với Gateway `192.168.100.1`).
2. Chạy Mosquitto 2.x với cấu hình của nhóm:
   ```powershell
   mosquitto -c server\mosquitto.conf -v
   ```
3. Chạy logger ghi log thô (F7):
   ```powershell
   python server\logger.py
   ```
4. Thử luồng lệnh điều khiển LED (luồng C):
   ```powershell
   python server\send_cmd.py
   ```

### 3. Gateway (Raspberry Pi Linux – `10.42.0.1` / `192.168.100.1`)
1. Đảm bảo Hotspot Wi-Fi `wlan0` (`10.42.0.1/24`), Ethernet `eth0` (`192.168.100.1/24`) và `chrony` đang hoạt động.
2. Chạy bridge:
   ```bash
   python3 gateway/bridge.py
   ```
3. Chạy thí nghiệm từ `gateway/`:
   ```bash
   # 1 lượt hoặc 1 lô chế độ (E1–E6, tự động 8 bước + netem 2 chiều ifb0/ifb1)
   python3 gateway/run_exp.py --exp E1 --modes A-CON,A-NON,B-Q0,B-Q1,B-Q2 --shuffle --seed 101 --rep 1
   # Chạy tự động qua đêm phần còn lại M3
   sudo nohup bash gateway/run_overnight_m3.sh 10.42.0.99 > ~/ee4266/overnight.log 2>&1 &
   ```

## Phân tích & Tái lập đồ thị M3
Chạy lại toàn bộ bảng số liệu và 6 đồ thị trực tiếp từ dữ liệu thô trong `experiments/`:
```powershell
cd d:\IoT_1\EE4266-G03
python analysis\analyze.py --all experiments --out analysis\summary_table.csv
python analysis\generate_m3_charts.py
```
- Báo cáo phân tích chi tiết (bảng tổng hợp + 6 câu hỏi Mục 6.9 + chọn cấu hình U1–U3): [docs/M3_phan_tich_ket_qua.md](docs/M3_phan_tich_ket_qua.md)
- Dàn slide nháp 7 phút (10 slide): [docs/M3_slide_nhap.md](docs/M3_slide_nhap.md)
- Bảng tổng hợp theo `(exp, mode)`: [analysis/m3_grouped_summary.csv](analysis/m3_grouped_summary.csv) | Đồ thị: `analysis/plots/fig1..fig6.png`

## Nguồn tham khảo
- OASIS MQTT Version 3.1.1; RFC 7252 (CoAP).
- Tài liệu chính thức ESP-IDF (`esp-mqtt`, `espressif/coap`, `lwIP SNTP`, NVS, FreeRTOS), Eclipse Mosquitto, `aiocoap`, `paho-mqtt`, `chrony`, `tc-netem(8)`, `ethtool`, Wireshark/`tshark`.
- Đề bài dự án EE4266 (`DeBai_DuAn_EE4266 (1).pdf`).

## Sử dụng AI
- Sử dụng trợ lý AI để kiểm toán, tái cấu trúc repo, hỗ trợ viết/sửa mã nguồn (`firmware/`, `gateway/`, `server/`, `analysis/`) và hướng dẫn kiểm tra log/gói tin.
- Toàn bộ dữ liệu thực nghiệm (`.pcap`, `.csv`, `.log`, `run.json`) đều do nhóm thu trực tiếp trên phần cứng thật; không tạo giả hay chỉnh sửa dữ liệu đo.
