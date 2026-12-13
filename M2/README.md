# EE4266 – Nhóm 03 – Milestone 2 (M2)

## Mục tiêu
Xây dựng Gateway IoT dịch giao thức CoAP ↔ MQTT giữa ESP32-S3, Raspberry Pi và Server. M2 tập trung vào luồng telemetry A-CON/A-NON, FIFO store-and-forward, luồng điều khiển LED và thu thập dữ liệu thực nghiệm.

## Kiến trúc
ESP32-S3 (Wi-Fi/CoAP UDP 5683) ↔ Raspberry Pi (10.42.0.1 / 192.168.100.1) ↔ Server (MQTT TCP 1883, 192.168.100.2).

- ESP32 sinh nhiệt độ giả lập 1 mẫu/giây, queue nguồn 50 mẫu, gửi POST /telemetry, cung cấp GET /time và PUT /actuator/led.
- Gateway nhận CoAP, giữ mẫu trong FIFO tối đa 500 mẫu, trả 2.04 sau khi tiếp nhận, publish MQTT QoS 1 và xóa mẫu sau PUBACK. Luồng ngược chuyển lệnh MQTT thành CoAP PUT CON.
- Server chạy Mosquitto, logger lưu log thô và send_cmd.py thử lệnh LED.

## Cấu trúc
- ee4266/firmware/esp32_node/: ESP-IDF 5.5.6, target esp32s3.
- ee4266/server/: logger.py và send_cmd.py.
- gateway/: bridge.py và run_e1.py.
- ee4266/E1-20261212_200251/: bộ minh chứng thực nghiệm gốc gồm run.json, bridge_log.csv, raw_logger.csv, esp32_serial.log, eth0.pcap, wlan0.pcap, netem_commands.txt (cần bổ sung đủ các file gốc nếu chưa có trên GitHub).
- ee4266/analysis/: analyze.py đang để trống.
- ee4266/docs/: PCAP M1 lưu tham khảo, không phải PCAP E1 M2.

## Chạy lại
1. Cấu hình Wi-Fi hotspot trên Pi, địa chỉ IP như sơ đồ, SNTP/chrony và Mosquitto trên Server. Đây là mạng thí nghiệm riêng.
2. ESP32: sửa WIFI_PASS (CHANGE_ME) trong bản sao cục bộ của main/esp32_node.c, không commit mật khẩu. Kiểm tra GPIO LED và địa chỉ IP. Sau khi kích hoạt ESP-IDF: idf.py set-target esp32s3; idf.py build; idf.py -p COMx flash monitor (thay COMx bằng cổng thực). Manifest khai báo espressif/coap 4.3.5~8 theo phiên bản thư viện trong ZIP gốc; cấu hình quản lý dependency này chưa được build kiểm chứng.
3. Pi: cài python3, aiocoap, paho-mqtt (2.x), chrony, tcpdump, iproute2, ethtool. Đặt bridge.py và run_e1.py tại ~/ee4266/gateway/ theo đường dẫn log trong code. Chạy python3 bridge.py trong môi trường Python đã cài thư viện.
4. Server: chạy Mosquitto cổng 1883 rồi python logger.py trong thư mục server. Chạy python send_cmd.py để thử lệnh LED. Kiểm tra cmd_id/version khi chạy lại.
5. Pi: chạy python3 run_e1.py --samples 200 --interval 1 --mode A-CON. Script sử dụng sudo cho tcpdump/tc/ethtool; chỉ chạy trên mạng lab của nhóm. Thu UART và log Server để hoàn thiện thư mục thí nghiệm.

## Kết quả sơ bộ
E1-20261212_200251, A-CON, không áp dụng netem: trong cửa sổ đo khoảng 205 giây, 205 POST CoAP, 205 ACK 2.04, 205 MQTT PUBLISH và 205 PUBACK; Server ghi 206 bản tin, 205 khóa mẫu duy nhất và 1 bản trùng. Đây là kết quả đã phân tích từ ZIP của nhóm, chưa phải lượt chạy mới.

## Hạn chế hiện tại
- Script E1 thu 205 mẫu thay vì điều khiển firmware sinh đúng 200; cần hoàn thiện quy trình run ID, warm-up, drain và thu log.
- Ước lượng offset bằng ping/2 chưa đúng yêu cầu; cần kiểm tra GET /time và chronyc tracking.
- Cần minh chứng đầy đủ thử cắt uplink 30 giây, CoAP retransmission, NON và phân biệt trạng thái duplicate.
- Chưa kiểm chứng build hoặc chạy lại phần cứng sau khi đưa mã lên GitHub.
- Chưa hoàn thành phân tích E2–E6/M3.

## Công cụ và nguồn tham khảo
ESP-IDF, libcoap, RFC 7252, Mosquitto, Paho MQTT, aiocoap, chrony, tcpdump/Wireshark và tài liệu đề bài EE4266.

## Sử dụng AI
AI hỗ trợ tổ chức mã nguồn, soạn README, kiểm tra và phân tích log. Dữ liệu thực nghiệm là dữ liệu gốc do nhóm thu thập; không tạo dữ liệu đo mới.
