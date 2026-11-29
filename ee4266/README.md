# Gateway IoT CoAP–MQTT (EE4266)

## Phiên bản phần mềm và công cụ
- **ESP32 (ESP-IDF):** ESP-IDF v5.5.6, `esp-mqtt` (target `esp32s3`; `espressif/coap` / `libcoap` cho M2)
- **Gateway (Linux):** Python 3.x, `paho-mqtt` (`aiocoap`), `chrony`, `tcpdump`, `Wireshark`, `iproute2`, `ethtool`
- **Server:** Mosquitto 2.x, Python 3.x, `paho-mqtt`

## Nguồn tham khảo
- Tài liệu chính thức ESP-IDF (`esp-mqtt`, NVS, SNTP, FreeRTOS), Eclipse Mosquitto, Paho-MQTT, `aiocoap`, `chrony`, `tcpdump` / Wireshark, và tài liệu môn học.

## Sử dụng AI
- Sử dụng trợ lý AI để hỗ trợ cấu trúc thư mục, gợi ý khung mã nguồn, gỡ lỗi cấu hình mạng/ESP-IDF và phân tích log/gói tin cho dự án.
- Mọi dữ liệu đo (`pcap`, log thô, `run.json`) đều thu thập trực tiếp từ hệ thống của nhóm; cả hai thành viên nắm rõ và giải thích được toàn bộ sản phẩm nộp.

## Cách chạy lại (Mốc M1)
1. **Server (`192.168.100.2`):** Chạy Mosquitto 2.x cổng `1883` và chạy `python server/logger.py` để ghi log thô.
2. **Gateway (`192.168.100.1` / `10.42.0.1`):** Kiểm tra Hotspot Wi-Fi, `chrony` và dùng `ethtool` + `tcpdump` để bắt gói trên `wlan0` và `eth0`.
3. **ESP32-S3:** Kích hoạt môi trường ESP-IDF (`export.bat`), build/flash/monitor dự án trong `firmware/` để chạy luồng MQTT trực tiếp (luồng B).