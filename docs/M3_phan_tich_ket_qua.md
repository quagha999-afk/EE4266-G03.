# Báo cáo phân tích kết quả thực nghiệm M3 — EE4266 (Nhóm G03)

> **Tuân thủ Mục 9.1:** Toàn bộ số liệu, bảng và đồ thị trong báo cáo này được trích xuất trực tiếp từ dữ liệu thô đo trên phần cứng thật (ESP32-S3, Raspberry Pi Gateway, Laptop Windows Server) lưu trong thư mục `experiments/`.

---

## 1. Tổng quan bộ dữ liệu & kiểm chứng tính hợp lệ (Mục 6.2, 6.7)

- **Kiến trúc & sơ đồ địa chỉ (Phụ lục A.1):**
  - Thiết bị nguồn/điều khiển: `1 × ESP32-S3` (`esp32-1`, `10.42.0.99`, ESP-IDF v5.3.5, `espressif/coap 4.3.5~8`, Wi-Fi `WIFI_PS_NONE`, `max_tx_power = 11 dBm`).
  - Gateway: Raspberry Pi Linux (`wlan0 = 10.42.0.1/24`, `eth0 = 192.168.100.1/24`, `chrony 4.6.1`, `aiocoap 0.4.17`, `paho-mqtt 2.2.0`, tắt offload `GRO/GSO/TSO`).
  - Server: Laptop Windows (`Ethernet 2 = 192.168.100.2/24`, Mosquitto `2.1.4`, Logger F7 `SUBACK Granted QoS = 2`, `Clean Session = 0`).
- **Quy mô ma trận đã hoàn thành:** **69 / 69 lượt** (`15 E1`, `15 E2-L10`, `15 E2-L20`, `5 E3-L10`, `5 E4-D50`, `6 E5a`, `6 E5b`, `2 E6`).
- **Tính hợp lệ:**
  - `68 / 69` lượt đạt trọn vẹn cả 4 điều kiện: `clock_valid = true` (cả trước & sau lượt đều có `RTT_min <= 20 ms`, sai số bảo thủ `<= 15 ms`, không nhảy đồng hồ SNTP trong lượt), `boot_consistent = true`, `offload_ok = true`, `max_frame_len <= 1514 B`.
  - Toàn bộ 69 lượt có **`dup_after_app_dedup = 0`** sau bước lọc trùng khóa `(run, dev, boot, seq)`.
  - Đồng hồ Laptop Server ↔ Raspberry Pi hợp lệ ở cả 3 mốc kiểm tra (`m3_e1_r1_server_clock.json`, `m3_server_clock_after_e2l10.json`, `m3_server_clock_final.json`; `err = 5.51–8.17 ms <= 15 ms`).
  - **Ghi chú minh bạch (Mục 6.7):** Lượt `E2-L20-A-NON-r1-20261225_200953` có `clock_before conservative_err_ms = 18.833 ms` (> 15 ms; `clock_after = 14.761 ms`). Dữ liệu thô vẫn được giữ nguyên trong `experiments/` nhưng **loại khỏi thống kê độ trễ** (chỉ tính `p50/p95/max` của `E2-L20 A-NON` trên 2 lượt hợp lệ `r2, r3`).

---

## 2. Bảng tổng hợp kết quả thực nghiệm (Mục 6.6)

Bảng đầy đủ xuất tự động tại [m3_grouped_summary.csv](../analysis/m3_grouped_summary.csv) và chi tiết từng lượt tại [summary_table.csv](../analysis/summary_table.csv).

| Kịch bản | Chế độ | N (hợp lệ) | Nhận TB / 200 | Mất (%) | Trễ muộn (tổng) | Trùng Logger | Dropped src | Max Q | p50 (ms) | p95 (ms) | Max (ms) | Overhead `wlan0` | Overhead `eth0` | Goodput (B/s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **E1** | `A-CON` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 37.3 | 71.0 | 250.7 | 1.86 | 2.61 | 103.46 |
| **E1** | `A-NON` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 42.3 | 68.3 | 106.0 | 1.87 | 2.61 | 103.46 |
| **E1** | `B-Q0` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 29.0 | 66.3 | 239.7 | 2.22 | 2.26 | 102.46 |
| **E1** | `B-Q1` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 33.0 | 68.7 | 137.0 | 2.64 | 2.69 | 102.46 |
| **E1** | `B-Q2` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 42.3 | 68.7 | 254.0 | 3.51 | 3.55 | 102.46 |
| **E2-L10** | `A-CON` | 3 (3/3) | 179.0 | 10.50* | 63 | 0 | 0.0 | 63 | 6321.7 | 14142.7 | 18458.3 | 2.26 | 2.60 | 96.12 |
| **E2-L10** | `A-NON` | 3 (3/3) | 181.7 | 9.17 | 0 | 0 | 0.0 | 1 | 36.3 | 70.3 | 176.0 | 1.95 | 2.55 | 97.62 |
| **E2-L10** | `B-Q0` | 3 (3/3) | 185.0 | 7.50 | 0 | 0 | 0.0 | 1 | 46.7 | 4563.0 | 7971.0 | 2.46 | 2.33 | 98.48 |
| **E2-L10** | `B-Q1` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 73.7 | 20661.7 | 25319.7 | 2.81 | 2.68 | 106.46 |
| **E2-L10** | `B-Q2` | 3 (3/3) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 188.0 | 3684.3 | 7502.0 | 3.54 | 3.45 | 106.46 |
| **E2-L20** | `A-CON` | 3 (3/3) | 76.3 | 61.83* | 181 | 0 | 63.0 | 64 | 47096.7 | 110187.7 | 119017.3 | 3.44 | 2.81 | 40.79 |
| **E2-L20** | `A-NON` | 3 (2/3) | 157.7 | 21.17 | 0 | 0 | 0.0 | 1 | 35.5 | 66.0 | 155.0 | 2.11 | 2.56 | 84.72 |
| **E2-L20** | `B-Q0` | 3 (3/3) | 144.0 | 28.00 | 5 | 0 | 0.0 | 11 | 1356.7 | 11060.7 | 16034.7 | 2.85 | 2.55 | 76.60 |
| **E2-L20** | `B-Q1` | 3 (3/3) | 198.0 | 1.00 | 4 | 5 | 0.0 | 4 | 788.7 | 20133.3 | 63079.0 | 2.79 | 2.43 | 105.40 |
| **E2-L20** | `B-Q2` | 3 (3/3) | 188.0 | 6.00 | 3 | 0 | 0.0 | 5 | 1731.3 | 28909.7 | 55160.3 | 3.56 | 3.29 | 100.09 |
| **E3-L10** | `A-CON` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 44.0 | 272.0 | 1777.0 | 1.84 | 2.87 | 107.46 |
| **E3-L10** | `A-NON` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 42.0 | 2094.0 | 11778.0 | 1.84 | 2.76 | 107.46 |
| **E3-L10** | `B-Q0` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 51.0 | 6610.0 | 16556.0 | 2.37 | 2.22 | 106.46 |
| **E3-L10** | `B-Q1` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 44.0 | 3554.0 | 10558.0 | 2.73 | 2.60 | 106.46 |
| **E3-L10** | `B-Q2` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 64.0 | 4617.0 | 11580.0 | 3.53 | 3.45 | 106.46 |
| **E4-D50** | `A-CON` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 88.0 | 120.0 | 184.0 | 1.81 | 2.55 | 107.46 |
| **E4-D50** | `A-NON` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 90.0 | 122.0 | 190.0 | 1.81 | 2.55 | 107.46 |
| **E4-D50** | `B-Q0` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 83.0 | 123.0 | 178.0 | 2.16 | 2.20 | 106.46 |
| **E4-D50** | `B-Q1` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 83.0 | 114.0 | 157.0 | 2.58 | 2.62 | 106.46 |
| **E4-D50** | `B-Q2` | 1 (1/1) | 200.0 | 0.00 | 0 | 0 | 0.0 | 1 | 205.0 | 266.0 | 661.0 | 3.42 | 3.47 | 106.46 |
| **E5a** | `A-CON` | 3 (3/3) | 200.0 | 0.00 | 0 | 6 | 0.0 | 1 | 56.7 | 69725.3 | 79558.0 | 1.84 | 2.47 | 104.46 |
| **E5a** | `B-Q1` | 3 (3/3) | 200.0 | 0.00 | 0 | 1 | 0.0 | 10 | 51.7 | 153673.3 | 244903.7 | 2.67 | 2.64 | 103.46 |
| **E5b** | `A-CON` | 3 (3/3) | 200.0 | 0.00 | 0 | 6 | 0.0 | 1 | 50.7 | 53785.0 | 63608.7 | 1.84 | 2.53 | 104.46 |
| **E5b** | `B-Q1` | 3 (3/3) | 199.7 | 0.17 | 0 | 2 | 0.0 | 10 | 46.3 | 144205.7 | 232373.3 | 2.72 | 2.71 | 103.29 |

*\*Ở `E2-L10 A-CON`, `r2` có `137` mẫu trong cửa sổ + `63` mẫu đến muộn ở bước `tail` (`r1` và `r3` đều đạt `200/200` trong cửa sổ); theo Mục 6.3 mẫu đến muộn được tính vào tỉ lệ mất cửa sổ nhưng báo riêng. Ở `E2-L20 A-CON`, hàng đợi nguồn `64` mẫu bị đầy tràn (`dropped_src = 49, 61, 79`).*

- **Thời gian qua Gateway ở E1** (`bridge_proc_ms` của Luồng A):
  - `E1 A-CON`: `p50 = 10.3 ms`, `p95 = 26.7 ms`
  - `E1 A-NON`: `p50 = 9.0 ms`, `p95 = 18.0 ms`

![E1 CDF](../analysis/plots/fig1_e1_latency_cdf.png)

![E2 vs E3](../analysis/plots/fig2_e2_e3_loss_and_cdf.png)

---

## 3. Trả lời 6 câu hỏi bắt buộc (Mục 6.9)

### Câu 6.9.1 — Độ trễ của B khi mất gói: TCP retransmission vs MQTT retransmission (`DUP = 1`)?

Phân tích trực tiếp các file `wlan0.pcap` trong cửa sổ đo:

| Lượt chạy | Gói dữ liệu TCP (`→1883`) | **TCP retransmission** | Gói MQTT `PUBLISH` | **MQTT `DUP=1`** | Trùng tới Logger |
|---|---:|---:|---:|---:|---:|
| `E2-L10-B-Q1-r1-20261225_183945` | 229 | **25** | 218 | **12** | 0 |
| `E2-L10-B-Q2-r1-20261225_184354` | 400 | **36** | 185 | **0** | 0 |
| `E2-L20-B-Q1-r1-20261225_200538` | 175 | **40** | 168 | **0** | 1 |
| `E2-L20-B-Q1-r3-20261225_203502` | 181 | **48** | 169 | **9** | 3 |
| `E2-L20-B-Q2-r1-20261225_195708` | 366 | **63** | 158 | **0** | 0 |

- **Cơ chế & minh chứng gói tin cụ thể:**
  - Phần lớn độ trễ khi mất gói ở Luồng B do **TCP retransmission ở tầng 4** (25–63 lần/lượt): ví dụ tại `E2-L10-B-Q1-r1-20261225_183945/wlan0.pcap` các frame `#48`, `#74` (phát lại cùng `TCP seq` khi thiếu TCP ACK); tại `E2-L20-B-Q1-r3-20261225_203502/wlan0.pcap` các frame `#30`, `#36`, `#69`.
  - **`MQTT DUP=1`** chỉ xuất hiện khi TCP bị nghẽn/trễ **vượt ngưỡng `message_retransmit_timeout = 10000 ms`** của `esp-mqtt`: ví dụ frame `#62` → `#104` (cách đúng `10.000 s`) → `#174` trong `E2-L10-B-Q1-r1`, và frame `#157`, `#256`, `#373` trong `E2-L20-B-Q1-r3`.
  - **Liên hệ cấu hình `esp-mqtt`:** `message_retransmit_timeout = 10000 ms` là ngưỡng phát lại tầng ứng dụng khá bảo thủ nên **TCP tự chữa hầu hết các lần mất gói lẻ**; nhưng khi `DUP=1` kích hoạt (hoặc mất gói kéo dài làm rớt `PINGRESP`), độ trễ đuôi vọt lên `p95 = 20–29 s`. Đáng chú ý ở `E2-L20-B-Q1-r3`, có `3` bản trùng tới Logger nhưng `DUP=0` (do phát sinh từ ranh giới mất `PUBACK` khi nối lại TCP/session).

---

### Câu 6.9.2 — Độ trễ của `A-CON` có các bậc quanh `T, 3T, 7T` không? Bao nhiêu phần do chờ hàng đợi (`NSTART=1`)?

Phân rã `t_gen`, `t_send_start`, `t_done` từ `esp32_serial.log` của cả 3 lượt `E2-L10-A-CON`:

| Lượt chạy | `n` | Tỉ trọng **Chờ hàng đợi** `(t_start − t_gen)` | Tỉ trọng **Truyền CoAP** `(t_done − t_start)` | `wait_p50` (ms) | `tx_p50` (ms) | `tx_max` (ms) | Phân bố bậc `t_done − t_start` |
|---|---:|---:|---:|---:|---:|---:|---|
| `E2-L10-A-CON-r1` | 200 | **93.3%** | 6.7% | 12411 | 9 | 20826 | `0-retry: 160`, `~T: 26`, `~3T: 13`, `~7T: 1` |
| `E2-L10-A-CON-r2` | 200 | **95.6%** | 4.4% | 8042 | 9 | 69829 | `0-retry: 173`, `~T: 21`, `~3T: 4`, `~7T: 1`, `≥4: 1` |
| `E2-L10-A-CON-r3` | 200 | **73.7%** | 26.3% | 51 | 9 | 8008 | `0-retry: 167`, `~T: 30`, `~3T: 3` |

- **Có xuất hiện rõ các bậc truyền lại RFC 7252 quanh `T` (2–3 s), `3T` (6–9 s), `7T` (14–21 s)** (gộp 600 mẫu: `500` mẫu không retry, `77` mẫu 1 retry, `20` mẫu 2 retry, `2` mẫu 3 retry, `1` mẫu ≥4 retry).
- **Nhưng thủ phạm lớn nhất làm phình độ trễ lại là hàng đợi nguồn do `NSTART = 1` (Head-of-Line blocking):** chiếm tới **73.7% – 95.6%** tổng độ trễ tại ESP32! Mỗi khi 1 mẫu bị mất phải backoff `6–21 s`, toàn bộ mẫu sinh ra phía sau ở chu kỳ `1 mẫu/s` đều bị chặn cứng trong hàng đợi `64` ô.
- Khi mất gói tăng lên **20% (`E2-L20`)**, tốc độ phục vụ trung bình rơi xuống dưới `1 mẫu/s` (hàng đợi bất ổn định, $\rho > 1$), khiến `max_q_len` chạm trần `64` ở cả 3/3 lượt và `dropped_src = 49, 61, 79`.

![Q6.9.2 A-CON decomposition](../analysis/plots/fig3_q2_acon_decomposition.png)

---

### Câu 6.9.3 — Overhead từng đoạn của QoS 0/1/2 so với NON/CON

![Overhead by segment](../analysis/plots/fig4_overhead_by_segment.png)

- **Chặng Wi-Fi (`wlan0` — đoạn đắt nhất về năng lượng/băng thông):**
  - Ở `E1` (nền sạch): `A-CON (1.86)` ≈ `A-NON (1.87)` **thấp hơn rõ rệt** so với `B-Q0 (2.22)`, `B-Q1 (2.64)` và `B-Q2 (3.51)` — tiết kiệm **16% – 47%** byte IP nhờ CoAP/UDP gọn hơn MQTT/TCP (nhất là `B-Q2` phải bắt tay 4 gói `PUBLISH/PUBREC/PUBREL/PUBCOMP`).
  - Ở `E2-L10`: `A-NON (1.95)` và `A-CON (2.26)` vẫn thấp hơn `B-Q0 (2.46)`, `B-Q1 (2.81)`, `B-Q2 (3.54)`.
  - Ở `E2-L20`: `A-CON` tăng vọt lên **`3.44`** do phải truyền lại nhiều và mẫu số (byte payload duy nhất nhận trong cửa sổ) bị tụt mạnh xuống còn `~76` mẫu!
- **Chặng Uplink (`eth0`):**
  - Luồng A (`2.55–2.87`) có Overhead **gần bằng `B-Q1` (`2.60–2.69`)** ở mọi kịch bản vì Bridge đều dùng **MQTT QoS 1 trên TCP** cho đoạn `eth0`.

---

### Câu 6.9.4 — E5a vs E5b: Thời điểm phát hiện mất kết nối, vai trò Keep Alive / lỗi TCP & xả bù

| Lượt (đại diện `r1–r3`) | Broker phát hiện đứt (sau `t_outage`) | Bridge phát hiện đứt (sau `t_outage`) | Mẫu đầu tiên tới Server (sau khôi phục) | Xả xong tồn đọng `≤125` (sau khôi phục) | Thứ tự (`in_order`) | Trùng Logger |
|---|---|---|---|---|---|---:|
| **`E5a A-CON`** (`eth0 down`) | **`+0.1 – 0.4 s`** (`connection closed`) | `+34.1 – 57.1 s` (`Keep alive timeout`) | `+18.0 – 25.1 s` | **`+19.0 – 26.0 s`** | **True (3/3)** | 6 (2/lượt) |
| **`E5a B-Q1`** (`eth0 down`) | **`-0.4 – 0.4 s`** (`connection closed`) | — | `+17.5 – 20.3 s` | **`+185.2 – 212.6 s`** | **False (3/3)** | 1 |
| **`E5b A-CON`** (`loss 100%`) | `+18.1 – 44.7 s` (TCP/Keep Alive) | `+31.1 – 56.1 s` (`Keep alive timeout`) | **`+1.4 – 8.8 s`** | **`+4.8 – 9.6 s`** | **True (3/3)** | 6 (2/lượt) |
| **`E5b B-Q1`** (`loss 100%`) | `+18.8 – 44.3 s` (TCP/Keep Alive) | — | **`+0.2 – 1.9 s`** | **`+184.1 – 196.2 s`** | **False (3/3)** | 2 |

- **Vai trò của lỗi TCP vs Keep Alive (`30 s`):**
  - Ở **`E5a` (`eth0 down`)**, Laptop Server phát hiện **tức thì** (`~0.1–0.4 s`) do mất carrier cáp Ethernet đóng socket; nhưng tại **`E5b` (`loss 100%`)**, Broker phải chờ TCP lỗi hoặc Keep Alive `1.5 × 30 s = 45 s` (`exceeded timeout` ở `+44.3 s` / `+44.7 s`).
  - **Không phải cách (a) luôn nhanh hơn ở mọi điểm:** trên chính Gateway Linux, cả `E5a` lẫn `E5b` đều phát hiện qua `Keep alive timeout` trong khoảng `+31.1–57.1 s`. Và khi khôi phục, **`E5b` lại phục hồi nhanh hơn `E5a` tới ~16 s** (do `ip link set eth0 up` phải thương lượng lại link vật lý Ethernet).
- **Khác biệt lớn nhất khi xả bù:**
  - **`A-CON` (Bridge FIFO 500 mẫu):** giữ đủ **200/200** ở cả 6/6 lượt, **đúng thứ tự `in_order = True`**, xả xong toàn bộ tồn đọng chỉ trong **`~1–5 s`** sau khi kết nối lại; `2` bản trùng/lượt ở ranh giới QoS 1 đều về **`0`** sau lọc trùng.
  - **`B-Q1` (Outbox `esp-mqtt` trên ESP32):** **`in_order = False` ở 6/6 lượt** (mẫu mới đi trước, mẫu tồn đọng kẹt phía sau), kéo dài **`184–212 s`** mới xả xong (`max = 225–254 s`), và mất 1 mẫu ở `E5b-r3`.

![E5a vs E5b](../analysis/plots/fig5_e5_outage_comparison.png)

---

### Câu 6.9.5 — Kết luận ở mức hệ thống A/B & giới hạn của phép so sánh (Mục 6.1)

> **Giới hạn phép so sánh (bắt buộc nêu theo Mục 6.1):** E1–E5 so sánh **hai kiến trúc hệ thống** (Luồng A: CoAP/UDP tách TCP tại Bridge + hàng đợi FIFO 500 mẫu; Luồng B: MQTT/TCP trực tiếp từ ESP32 xuyên NAT), **không** đủ để kết luận tổng quát "CoAP tốt hơn MQTT".

1. **Khi mất gói nằm ở Uplink (`E3-L10`):** Nhờ Bridge **tách TCP** và bảo vệ chặng `eth0` bằng MQTT QoS 1, **cả `A-NON` lẫn `A-CON` đều đạt `200/200 (0% mất)`** (trong khi ở `E2-L10`, `A-NON` mất `9.17%`).
2. **Khi mất gói nặng trên Wi-Fi (`E2-L20`):** Cơ chế **sliding window / pipelining của TCP** giúp `B-Q1` giữ được `99%` mẫu trong cửa sổ (`198/200`), trong khi **`A-CON` bị tắc nghẽn `NSTART = 1`** làm hàng đợi nguồn 64 mẫu đầy tràn (`dropped_src = 63`).
3. **Khi đứt uplink 60 s (`E5a/E5b`):** **Hàng đợi FIFO trên Bridge của Luồng A** thắng tuyệt đối về tốc độ xả bù (`< 10 s` sau nối lại) và giữ đúng thứ tự thời gian (`in_order = True`), trong khi outbox của Luồng B xả lộn xộn mất > 3 phút.
4. **Về băng thông chặng Wi-Fi (`wlan0`):** UDP+CoAP gọn hơn TCP+MQTT rõ rệt khi mạng sạch hoặc mất nhẹ (≤ 10%).

---

### Câu 6.9.6 — Chọn cấu hình cho 3 hồ sơ ứng dụng U1, U2, U3 (Mục 6.8)

![E6 Command CDF](../analysis/plots/fig6_e6_command_cdf.png)

| Hồ sơ | Yêu cầu | Kết luận chọn cấu hình | Lý do & đánh đổi (từ số liệu thực) |
|---|---|---|---|
| **U1 — Giám sát định kỳ** | 1 mẫu/s; mất ≤ 5%; ưu tiên overhead thấp | **`A-NON`** (mạng sạch/ổn định); **`A-CON`** (nếu Wi-Fi có thể mất tới 10%) | Trên `E1/E4`, `A-NON` có overhead Wi-Fi thấp nhất (**`1.81–1.87`**), `0%` mất, `p95 ~ 68–122 ms`. Khi mất gói Wi-Fi 10% (`E2-L10`), `A-NON` mất `9.17% > 5%` và `B-Q0` mất `7.50% > 5%`, nên phải chuyển sang `A-CON` (`ov_w = 2.26`, thực nhận 200/200 nếu đủ drain). Đánh đổi: `A-CON` suy giảm nhanh khi mất gói chạm 20%. |
| **U2 — Cảnh báo quan trọng** | 0 mất mẫu; `p95 ≤ 3 s` @ loss 10%; chịu mất uplink 60 s | **Không cấu hình tham chiếu nào đạt trọn nếu mất 10% trên Wi-Fi**; nếu mất 10% trên uplink + đứt uplink 60 s → **`A-CON`** | Tại `E2-L10`, cả 3 chế độ 0% mất đều vượt `p95 = 3 s` (`A-CON: 14.1 s`, `B-Q1: 20.7 s`, `B-Q2: 3.68 s`). Tuy nhiên tại `E3-L10` (`p95 = 272 ms ≤ 3 s`, 0% mất) và `E5a/E5b` (`200/200`, đúng thứ tự FIFO, xả trong vài giây), **`A-CON`** là lựa chọn tốt nhất — cần hạ `ACK_TIMEOUT` / tăng `NSTART` để đạt thêm trường hợp Wi-Fi xấu. |
| **U3 — Điều khiển (E6)** | `p95 ≤ 1 s` @ loss 10%; lệnh lặp không gây sai | **Đạt tính an toàn 100%, NHƯNG mặc định RFC 7252 KHÔNG ĐẠT `p95 ≤ 1 s` ở E6-L10** | Hợp đồng lệnh `PUT CON` đảm bảo an toàn tuyệt đối (`E6-L0: 100/100, p50=58 ms, p95=87 ms`; `E6-L10: 84 applied, 7 duplicate, 8 expired`, trạng thái cuối `ver=300, led=0`). Ở mất gói 10% 2 chiều, xác suất ít nhất 1 chiều rơi gói là `1 − 0.9² = 19% > 5%`, chỉ 1 lần backoff `2–3 s` đã vượt `1 s` → `p95 = 6388 ms`. Khuyến nghị giảm `ACK_TIMEOUT` xuống `0.3–0.5 s` (hoặc dùng thêm kênh dự phòng) trong mạng LAN. |

---

## 4. Tái lập kết quả ngay tại lớp (Mục 7.2)

Từ thư mục gốc repo `EE4266-G03`, chỉ cần chạy 2 lệnh:

```powershell
python analysis\analyze.py --all experiments --out analysis\summary_table.csv
python analysis\generate_m3_charts.py
```

Kết quả sẽ tái tạo chính xác bảng [summary_table.csv](../analysis/summary_table.csv), [m3_grouped_summary.csv](../analysis/m3_grouped_summary.csv) và cả 6 đồ thị trong `analysis/plots/`.
