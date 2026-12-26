# Dàn Slide nháp M3 — Thời lượng trình bày ~7 phút (10 Slide)

> Toàn bộ biểu đồ đặt tại `analysis/plots/`, số liệu gốc tại [M3_phan_tich_ket_qua.md](./M3_phan_tich_ket_qua.md) và [m3_grouped_summary.csv](../analysis/m3_grouped_summary.csv).

---

### Slide 1 — Giới thiệu & Kiến trúc hệ thống 3 tầng `[0:40]`
- **Tiêu đề:** Đánh giá Gateway chuyển đổi CoAP ↔ MQTT dưới mạng suy giảm (EE4266 – Nhóm G03)
- **Nội dung chính:**
  - `ESP32-S3` (`10.42.0.99`, ESP-IDF v5.3.5) → `Raspberry Pi Gateway` (`10.42.0.1` / `192.168.100.1`, Bridge FIFO 500 mẫu + `tc netem` + `tcpdump`) → `Laptop Server` (`192.168.100.2`, Mosquitto `2.1.4` + Logger F7 `QoS 2`).
  - 3 luồng: **A** (`CoAP CON/NON → MQTT QoS 1`), **B** (`MQTT QoS 0/1/2` trực tiếp qua NAT), **C** (điều khiển LED idempotent + `ttl_ms`).

### Slide 2 — Phương pháp đo & Kiểm chứng tính hợp lệ `[0:40]`
- **Nội dung chính:**
  - Hoàn thành đủ ma trận **69 / 69 lượt** (`E1–E6`), mỗi lượt 200 mẫu (`1 mẫu/s`) + 10 s warm-up + 30 s tail, xáo trộn seed.
  - **68 / 69 lượt hợp lệ 100%** (`clock_valid ≤ 15 ms`, `boot_consistent`, tắt offload `GRO/GSO/TSO`, khung `≤ 1514 B`, `dup_after_dedup = 0`).
  - Minh bạch 1 lượt `E2-L20-A-NON-r1` (`clock_before = 18.833 ms`) giữ nguyên thô nhưng loại khỏi thống kê độ trễ.

### Slide 3 — E1 (Nền 0% mất gói) & Thời gian qua Gateway `[0:40]`
- **Chèn biểu đồ:** `analysis/plots/fig1_e1_latency_cdf.png`
- **Ý nói chính:**
  - Cả 5 chế độ đạt **0% mất**, độ trễ sát nhau (`p50 = 29–42 ms`, `p95 = 66–71 ms`).
  - Thời gian xử lý qua Bridge (Luồng A) rất nhỏ: `p50 ≈ 9–10 ms`, `p95 ≈ 18–27 ms`.

### Slide 4 — E2 (Mất gói Wi-Fi) vs E3 (Mất gói Uplink) `[0:50]`
- **Chèn biểu đồ:** `analysis/plots/fig2_e2_e3_loss_and_cdf.png`
- **Ý nói chính:**
  - **`E3-L10` (mất ở `eth0`):** cả 5 chế độ (kể cả `A-NON`!) đều đạt **`200/200 (0% mất)`** nhờ Bridge bảo vệ uplink bằng MQTT QoS 1/TCP.
  - **`E2-L10` (mất ở `wlan0`):** `B-Q1/B-Q2` 0% mất, `A-NON` mất `9.2%`, `A-CON` nghẽn nhẹ (r2 có 63 mẫu sang `tail`).
  - **`E2-L20`:** `B-Q1` giữ `99%`, còn `A-CON` bão hòa hàng đợi nguồn `64` mẫu (`dropped_src = 49–79`).

### Slide 5 — Giải thích cơ chế: TCP vs MQTT `DUP` & CoAP `NSTART=1` `[1:00]`
- **Chèn biểu đồ:** `analysis/plots/fig3_q2_acon_decomposition.png`
- **Ý nói chính:**
  - **Câu 6.9.1 (Luồng B):** `tcp_retrans = 25–63 lần/lượt` chữa phần lớn mất gói ở tầng 4; `MQTT DUP=1` (`0–12 lần`, cách đúng `10 s`) chỉ xuất hiện khi trễ vượt `message_retransmit_timeout = 10 s` (minh chứng Frame `#48/#74` vs `#62/#104/#174` trong `E2-L10-B-Q1-r1/wlan0.pcap`).
  - **Câu 6.9.2 (`A-CON`):** Có rõ các bậc truyền lại `~T (2–3 s), ~3T (6–9 s), ~7T (14–21 s)`, nhưng **73.7% – 95.6% tổng độ trễ** là do **chờ trong hàng đợi nguồn** vì `NSTART = 1`!

### Slide 6 — Overhead từng đoạn: `wlan0` vs `eth0` `[0:40]`
- **Chèn biểu đồ:** `analysis/plots/fig4_overhead_by_segment.png`
- **Ý nói chính:**
  - Trên **`wlan0`**, `A-CON / A-NON` (`1.86–1.87`) **nhẹ hơn `16%–47%`** so với `B-Q0 (2.22)`, `B-Q1 (2.64)`, `B-Q2 (3.51)`.
  - Ở `E2-L20`, `A-CON` vọt lên `3.44` do truyền lại nhiều và số mẫu nhận trong cửa sổ giảm.
  - Trên **`eth0`**, Luồng A (`2.55–2.87`) tương đương `B-Q1` (`2.60–2.69`).

### Slide 7 — E5a vs E5b: Đứt Uplink 60 s & Store-and-Forward `[0:50]`
- **Chèn biểu đồ:** `analysis/plots/fig5_e5_outage_comparison.png`
- **Ý nói chính:**
  - Broker phát hiện `E5a` (`eth0 down`) tức thì (`0.1–0.4 s`), còn `E5b` (`loss 100%`) chờ TCP / Keep Alive (`18–45 s`). Ngược lại `E5b` phục hồi nhanh hơn ~16 s (không chờ auto-neg vật lý).
  - **`A-CON` (Bridge FIFO)** giữ `200/200`, **đúng thứ tự (`in_order = True`)**, xả sạch trong `< 10 s` sau nối lại.
  - **`B-Q1` (Outbox ESP32)** xả **sai thứ tự (`in_order = False` 6/6 lượt)**, mất `184–212 s` mới xả xong.

### Slide 8 — E6: Độ tin cậy Luồng lệnh C (`PUT CON`) `[0:40]`
- **Chèn biểu đồ:** `analysis/plots/fig6_e6_command_cdf.png`
- **Ý nói chính:**
  - `E6-L0`: **`100/100 applied`**, `p50 = 58 ms`, `p95 = 87 ms`, trạng thái cuối khớp `ver = 100, led = 0`.
  - `E6-L10`: `84 applied`, **`7 duplicate`**, **`8 expired`**, trạng thái cuối khớp `ver = 300, led = 0` — an toàn 100% nhưng `p95 = 6388 ms > 1 s` do `ACK_TIMEOUT = 2 s` mặc định của RFC 7252.

### Slide 9 — Kết luận mức hệ thống, Giới hạn so sánh & Đề xuất U1–U3 `[0:50]`
- **Giới hạn phép so sánh (Mục 6.1):** So sánh 2 kiến trúc hệ thống (tách TCP + Bridge FIFO vs TCP xuyên NAT), không kết luận chung "CoAP tốt hơn MQTT".
- **Chọn cấu hình (Mục 6.8):**
  - **U1 (Giám sát định kỳ):** **`A-NON`** (mạng sạch) / **`A-CON`** (nếu Wi-Fi mất tới 10%).
  - **U2 (Cảnh báo quan trọng):** Không cấu hình tham chiếu nào đạt trọn `p95 ≤ 3 s` @ Wi-Fi loss 10%; riêng uplink xấu & đứt 60 s thì **`A-CON` vượt trội tuyệt đối**.
  - **U3 (Điều khiển):** Hợp đồng lệnh đạt an toàn 100%; cần giảm `ACK_TIMEOUT` xuống `0.3–0.5 s` để đạt `p95 ≤ 1 s` ở loss 10%.

### Slide 10 — Demo tái lập kết quả tại lớp & Hỏi đáp `[0:10]`
- Chạy trực tiếp 2 lệnh từ dữ liệu thô trên Git:
  ```powershell
  python analysis\analyze.py --all experiments --out analysis\summary_table.csv
  python analysis\generate_m3_charts.py
  ```
- Sẵn sàng trả lời câu hỏi & demo `tc netem` theo yêu cầu giảng viên.
