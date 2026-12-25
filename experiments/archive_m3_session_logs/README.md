# Lưu trữ nguyên trạng log phiên đo M3 (25–26/12/2026)

Thư mục này lưu **bản sao nguyên trạng** toàn bộ log phiên đo M3 (không chỉnh sửa, không lọc trùng, tuân thủ Mục 9.1):

- `m3_raw_logger.csv` — toàn bộ bản tin MQTT thô mà Logger F7 (`logger-g03`, `SUBACK Granted QoS=2`) ghi nhận trong suốt phiên đo E1–E6.
- `m3_logger_status.json`, `m3_logger_events.csv` — trạng thái kết nối và `SUBACK` của Logger.
- `m3_esp32_serial.log` — log UART `COM3` đầy đủ của đợt `E2-L10` (mốc `t_gen`, `t_start`, `t_done` phục vụ Câu 6.9.2).
- `mosquitto.log` — log Mosquitto Broker (chứa mốc thời gian phát hiện mất kết nối cho `E5a`/`E5b`, Câu 6.9.4).
- `m3_overnight.log` — nhật ký chạy tự động 37 lượt qua đêm (`E2-L20`, `E3-L10`, `E4-D50`, `E5a`, `E5b`).
- `e6_L0_cmd_ack.csv`, `e6_L10_cmd_ack.csv` — kết quả ACK của thí nghiệm Luồng C (`E6`).
- `m3_e1_r1_server_clock.json`, `m3_server_clock_after_e2l10.json`, `m3_server_clock_final.json` — bằng chứng kiểm tra đồng hồ Laptop Server ↔ Raspberry Pi (`valid: true` ở cả 3 mốc).

## Trạng thái 69 lượt M3
- **68 / 69 lượt hợp lệ 100%** (`clock_valid=true`, `boot_changed=false`, `offload_ok=true`, đủ `wlan0.pcap`, `eth0.pcap`, `bridge_log.csv`, `esp32_stats.json`, `raw_logger.csv`).
- **1 lượt cần chạy bù (~4 phút):** `E2-L20-A-NON-r1-20261225_200953` có `clock_before conservative_err_ms = 18.833 ms` (> 15 ms).
