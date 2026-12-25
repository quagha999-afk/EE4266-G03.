# Minh chứng nghiệm thu phần cứng M1 & M2 (nguyên trạng)

Thư mục này lưu giữ nguyên trạng toàn bộ bằng chứng nghiệm thu thật trên phần cứng sau khi tái cấu trúc và sửa code M1/M2 (trước khi chạy ma trận M3):

- **M1 (`m1_check_raw.csv`, `m1_check_status.json`, `m1_check_events.csv`):**
  - Logger `SUBACK Granted QoS = [2]` (`suback_ok: true`).
  - Luồng B đủ 3 mức: `B-Q0`, `B-Q1`, `B-Q2` (5 mẫu/mức trên logger; 15 mẫu/mức trên ESP32 `send_ok=15, send_fail=0`).
  - `status=online` (`retain=1`) và LWT `status=offline` sau khi rút nguồn đột ngột ở `Keep Alive = 10 s`.
- **M2 – Luồng A & RFC 7252 (`M2-step3-ACON-L20/`):**
  - `A-CON` 20 mẫu dưới `tc netem loss 20%` hai chiều (`wlan0` + `ifb0`): nhận đủ `20/20`, `0` trùng tại Server.
  - `wlan0.pcap` ghi lại rõ các lần truyền lại CoAP CON chuẩn RFC 7252 (`[2.581 s, 5.14 s]`, `[2.700 s, 5.39 s]`).
  - `bridge_log.csv` ghi đủ `t_accept -> t_pub_submit -> t_puback`.
- **M2 – Luồng lệnh C (`m2_step4_cmd_ack.csv`):**
  - Kiểm chứng đủ 4 trạng thái hợp đồng Mục 5.3: `applied` (2), `duplicate` (1, giữ nguyên `t_applied`, không ghi lại LED), `stale` (1), `expired` (1), `max_applied_ver=3`, `expected_final_led=0`.
- **M2 – Store-and-forward 30 s (`M2-step4-SF30/`):**
  - Cắt uplink `eth0` `30,2 s` (`CUT_ETH0 -> RESTORE_ETH0`), ESP32 gửi `60/60`, `bridge_events.csv` ghi rõ `MQTT_DISCONNECT` và `MQTT_CONNECT (session_present=True, q_len=51)`, Server nhận đủ `60/60` đúng thứ tự FIFO `seq=1..60`.

*(Lượt **E1 chuẩn 200 mẫu** đạt đủ `clock_valid=true`, `boot_consistent=true`, `offload_ok=true`, `dup_after_app_dedup=0` nằm tại `experiments/E1-A-CON-r1-20261225_152531/`.)*
