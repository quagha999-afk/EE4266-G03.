"""EE4266 - Nhom G03 - Xuat So Tay On Tap & Van Dap Toan Tap M3 (PDF).

Tao HTML5 giau hinh anh (8 so do khoi SVG vector + 6 do thi that PNG nhung base64),
kem khung giai thich tat ca thuat ngu ngay duoi tung noi dung, sau do in sang PDF
chuan A4 bang Chrome/Edge headless.

Cach chay:
    python analysis/build_m3_handbook_pdf.py
"""

import base64
import os
import pathlib
import subprocess
import tempfile
from typing import List


def img_to_data_uri(path: str) -> str:
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def find_browser() -> List[str]:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    return [p for p in candidates if os.path.isfile(p)]


def build_html(root_dir: str) -> str:
    plots = os.path.join(root_dir, "analysis", "plots")
    fig1 = img_to_data_uri(os.path.join(plots, "fig1_e1_latency_cdf.png"))
    fig2 = img_to_data_uri(os.path.join(plots, "fig2_e2_e3_loss_and_cdf.png"))
    fig3 = img_to_data_uri(os.path.join(plots, "fig3_q2_acon_decomposition.png"))
    fig4 = img_to_data_uri(os.path.join(plots, "fig4_overhead_by_segment.png"))
    fig5 = img_to_data_uri(os.path.join(plots, "fig5_e5_outage_comparison.png"))
    fig6 = img_to_data_uri(os.path.join(plots, "fig6_e6_command_cdf.png"))

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<title>Sổ tay Ôn tập &amp; Vấn đáp M3 — EE4266 Nhóm G03</title>
<style>
  @page {{
    size: A4;
    margin: 12mm 13mm 14mm 13mm;
    @bottom-center {{
      content: "EE4266 · Nhóm G03 · Sổ tay Ôn tập & Vấn đáp M3  —  Trang " counter(page) " / " counter(pages);
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8.5pt;
      color: #64748b;
    }}
  }}
  @page :first {{
    margin: 0;
    @bottom-center {{ content: none; }}
  }}
  * {{
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}
  body {{
    font-family: 'Segoe UI', Arial, sans-serif;
    color: #1e293b;
    font-size: 9.4pt;
    line-height: 1.42;
    margin: 0;
    padding: 0;
    background: #ffffff;
  }}
  code, .mono {{
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 8.4pt;
    background: #eef2f7;
    color: #0f3d6e;
    padding: 0.5px 3.5px;
    border-radius: 3px;
  }}

  /* COVER PAGE */
  .cover {{
    width: 210mm;
    height: 297mm;
    background: linear-gradient(155deg, #0f2744 0%, #1b3f6e 52%, #0e7490 100%);
    color: #ffffff;
    padding: 24mm 20mm 18mm 20mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
    position: relative;
  }}
  .cover-tag {{
    display: inline-block;
    background: rgba(255,255,255,0.16);
    border: 1px solid rgba(255,255,255,0.32);
    border-radius: 999px;
    padding: 5px 14px;
    font-size: 9.5pt;
    font-weight: 700;
    letter-spacing: 0.8px;
    text-transform: uppercase;
  }}
  .cover h1 {{
    font-size: 29pt;
    line-height: 1.16;
    margin: 16px 0 12px 0;
    font-weight: 800;
    letter-spacing: -0.3px;
  }}
  .cover-sub {{
    font-size: 12.5pt;
    line-height: 1.45;
    color: #dbeafe;
    margin: 0 0 18px 0;
    max-width: 155mm;
  }}
  .cover-badges {{
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 18px;
  }}
  .cbadge {{
    background: rgba(255,255,255,0.14);
    border-radius: 8px;
    padding: 8px 13px;
    font-size: 9.2pt;
    border: 1px solid rgba(255,255,255,0.22);
  }}
  .cbadge b {{ display: block; font-size: 13pt; color: #fde68a; }}
  .cover-toc {{
    background: rgba(255,255,255,0.97);
    color: #0f172a;
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 10px 26px rgba(0,0,0,0.25);
  }}
  .cover-toc h3 {{
    margin: 0 0 10px 0;
    font-size: 11.5pt;
    color: #1b3f6e;
    border-bottom: 2px solid #0e7490;
    padding-bottom: 5px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
  }}
  .toc-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px 18px;
    font-size: 9.2pt;
  }}
  .toc-item {{ display: flex; gap: 8px; align-items: flex-start; }}
  .toc-num {{
    background: #1b3f6e;
    color: #fff;
    font-weight: 800;
    font-size: 8.5pt;
    min-width: 22px;
    height: 22px;
    border-radius: 6px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-top: 1px;
  }}
  .cover-tip {{
    margin-top: 12px;
    background: #fef3c7;
    color: #78350f;
    border-left: 4px solid #d97706;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 8.9pt;
    line-height: 1.38;
  }}
  .cover-foot {{
    display: flex;
    justify-content: space-between;
    font-size: 8.8pt;
    color: #cbd5e1;
    border-top: 1px solid rgba(255,255,255,0.22);
    padding-top: 10px;
  }}

  /* CHAPTER HEADER */
  .chapter-bar {{
    background: linear-gradient(90deg, #1b3f6e 0%, #0e7490 100%);
    color: #ffffff;
    padding: 8px 14px;
    border-radius: 8px;
    margin: 0 0 10px 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    break-after: avoid;
    page-break-after: avoid;
  }}
  .chapter-bar h2 {{
    margin: 0;
    font-size: 13pt;
    font-weight: 800;
    letter-spacing: 0.1px;
  }}
  .chapter-bar span {{
    font-size: 8.1pt;
    background: rgba(255,255,255,0.2);
    padding: 2px 9px;
    border-radius: 999px;
    font-weight: 600;
    white-space: nowrap;
    flex-shrink: 0;
  }}
  .page-break {{ page-break-before: always; break-before: page; }}

  h3.sec {{
    font-size: 10.5pt;
    color: #1b3f6e;
    margin: 10px 0 5px 0;
    border-left: 4px solid #0e7490;
    padding-left: 8px;
    break-after: avoid;
  }}
  p.lead {{
    margin: 0 0 7px 0;
    text-align: justify;
  }}

  /* DIAGRAM & FIGURE CARDS */
  .diagram-card {{
    border: 1.4px solid #cbd5e1;
    border-radius: 9px;
    padding: 8px 10px 6px 10px;
    background: #fafcff;
    margin: 6px 0 8px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .diagram-title {{
    font-size: 9.1pt;
    font-weight: 800;
    color: #1b3f6e;
    margin: 0 0 5px 0;
    display: flex;
    align-items: center;
    gap: 6px;
  }}
  .diagram-title .pill {{
    background: #dbeafe;
    color: #1e40af;
    font-size: 7.6pt;
    padding: 1px 6px;
    border-radius: 4px;
    text-transform: uppercase;
  }}
  .diagram-card svg {{ width: 100%; height: auto; display: block; }}

  .fig-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin: 6px 0;
    break-inside: avoid;
  }}
  .fig-card {{
    border: 1.2px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px;
    background: #ffffff;
    break-inside: avoid;
  }}
  .fig-card img {{ width: 100%; height: auto; display: block; border-radius: 4px; }}
  .fig-cap {{
    font-size: 7.9pt;
    color: #475569;
    margin-top: 4px;
    line-height: 1.3;
    text-align: center;
    font-weight: 600;
  }}

  /* GLOSSARY BOX (RIGHT UNDER CONTENT) */
  .glossary-box {{
    background: #fffbeb;
    border: 1.3px solid #fcd34d;
    border-left: 5px solid #d97706;
    border-radius: 8px;
    padding: 7px 11px;
    margin: 5px 0 9px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .glossary-head {{
    font-size: 8.3pt;
    font-weight: 800;
    color: #92400e;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    margin-bottom: 4px;
  }}
  .gl-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 3px 14px;
    font-size: 8.2pt;
    line-height: 1.32;
  }}
  .gl-grid.single {{ grid-template-columns: 1fr; }}
  .gl-item b {{ color: #78350f; }}

  /* INFO / WARNING CALLOUT */
  .callout {{
    background: #eff6ff;
    border: 1.2px solid #bfdbfe;
    border-left: 5px solid #1d4ed8;
    border-radius: 7px;
    padding: 7px 11px;
    margin: 6px 0;
    font-size: 8.6pt;
    break-inside: avoid;
  }}
  .callout.warn {{
    background: #fef2f2;
    border-color: #fecaca;
    border-left-color: #dc2626;
  }}
  .callout.ok {{
    background: #ecfdf5;
    border-color: #a7f3d0;
    border-left-color: #059669;
  }}

  /* TABLES */
  table.nice {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.1pt;
    margin: 5px 0 7px 0;
    break-inside: avoid;
  }}
  table.nice th {{
    background: #1b3f6e;
    color: #ffffff;
    font-weight: 700;
    padding: 5px 6px;
    border: 0.8px solid #1b3f6e;
    text-align: center;
  }}
  table.nice td {{
    padding: 4px 6px;
    border: 0.7px solid #cbd5e1;
    vertical-align: top;
  }}
  table.nice tr:nth-child(even) td {{ background: #f4f7fb; }}
  table.nice td.c {{ text-align: center; }}
  table.nice td.b {{ font-weight: 700; }}

  /* QA BOXES */
  .qa-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 7px;
    margin: 5px 0;
  }}
  .qa-box {{
    border: 1.2px solid #cbd5e1;
    border-left: 4px solid #0e7490;
    border-radius: 7px;
    padding: 6px 9px;
    background: #f8fafc;
    font-size: 8.15pt;
    line-height: 1.34;
    break-inside: avoid;
  }}
  .qa-box .q {{ font-weight: 800; color: #0f3d6e; margin-bottom: 2px; }}
  .qa-box .a {{ color: #1e293b; }}

  /* COMMAND CARDS */
  .cmd-card {{
    border: 1.3px solid #cbd5e1;
    border-radius: 8px;
    overflow: hidden;
    margin: 6px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .cmd-hdr {{
    padding: 4px 10px;
    font-size: 8.3pt;
    font-weight: 800;
    color: #fff;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .cmd-hdr.win {{ background: #1d4ed8; }}
  .cmd-hdr.pi {{ background: #0f766e; }}
  .cmd-hdr.ws {{ background: #6d28d9; }}
  .cmd-body {{
    padding: 6px 10px;
    background: #0f172a;
    color: #e2e8f0;
    font-family: 'Consolas', monospace;
    font-size: 7.9pt;
    line-height: 1.42;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  .cmd-note {{
    padding: 4px 10px;
    background: #f1f5f9;
    font-size: 7.95pt;
    color: #334155;
    border-top: 1px solid #cbd5e1;
  }}
</style>
</head>
<body>

<!-- ==================== TRANG BÌA ==================== -->
<section class="cover">
  <div>
    <div class="cover-tag">EE4266 · Nhóm G03 · Tài liệu tự học &amp; Vấn đáp</div>
    <h1>SỔ TAY ÔN TẬP &amp; VẤN ĐÁP<br>TOÀN TẬP MỐC M3</h1>
    <p class="cover-sub">
      Cẩm nang trực quan từ mức <strong>0 → hiểu sâu toàn bộ dự án</strong>:
      Gateway chuyển đổi giao thức <strong>CoAP ↔ MQTT</strong>, đánh giá dưới mạng suy giảm,
      trả lời trọn 6 câu hỏi Mục 6.9 và hướng dẫn thao tác phần cứng thực tế.
    </p>
    <div class="cover-badges">
      <div class="cbadge"><b>14</b>Sơ đồ khối &amp; Đồ thị màu</div>
      <div class="cbadge"><b>69/69</b>Lượt thí nghiệm E1–E6</div>
      <div class="cbadge"><b>68/69</b>Lượt hợp lệ ≤ 15 ms</div>
      <div class="cbadge"><b>100%</b>Giải thích mọi thuật ngữ</div>
    </div>
  </div>

  <div class="cover-toc">
    <h3>Mục lục 6 chương (Đọc theo thứ tự từ trên xuống)</h3>
    <div class="toc-grid">
      <div class="toc-item"><span class="toc-num">1</span><div><strong>Bức tranh toàn cảnh &amp; M1 → M2 → M3</strong><br><span style="color:#475569;font-size:8.2pt">Sơ đồ 3 tầng, 3 luồng A/B/C &amp; lộ trình 3 mốc</span></div></div>
      <div class="toc-item"><span class="toc-num">2</span><div><strong>CoAP vs MQTT &amp; 5 chế độ đo</strong><br><span style="color:#475569;font-size:8.2pt">UDP/TCP, CON/NON, QoS 0/1/2, Keep Alive, LWT</span></div></div>
      <div class="toc-item"><span class="toc-num">3</span><div><strong>Bridge (F5) &amp; Luồng lệnh LED (F6)</strong><br><span style="color:#475569;font-size:8.2pt">FIFO 500, Store-and-Forward &amp; 4 trạng thái lệnh</span></div></div>
      <div class="toc-item"><span class="toc-num">4</span><div><strong>Quy trình đo 8 bước &amp; tc netem</strong><br><span style="color:#475569;font-size:8.2pt">Chrony, Offload, ifb0/ifb1, CDF, Overhead</span></div></div>
      <div class="toc-item"><span class="toc-num">5</span><div><strong>Kết quả thật E1–E6 &amp; Vấn đáp</strong><br><span style="color:#475569;font-size:8.2pt">6 đồ thị thật, 6 câu 6.9, U1–U3 &amp; 10 Q&amp;A nhanh</span></div></div>
      <div class="toc-item"><span class="toc-num">6</span><div><strong>Thao tác phần cứng &amp; Lệnh chính</strong><br><span style="color:#475569;font-size:8.2pt">3 cửa sổ chạy, demo tại lớp, Wireshark &amp; cứu hộ</span></div></div>
    </div>
    <div class="cover-tip">
      <strong>💡 Cách dùng sổ tay này:</strong> Mỗi khi thấy một <strong>sơ đồ khối</strong>, ngay bên dưới luôn có khung màu vàng
      <strong>📖 GIẢI THÍCH THUẬT NGỮ &amp; KÝ HIỆU</strong> dịch từng từ viết tắt sang ngôn ngữ đời thường.
      Không cần nhớ máy móc — chỉ cần hiểu <em>"hộp này làm gì?"</em> và <em>"bỏ nó đi thì hỏng gì?"</em>!
    </div>
  </div>

  <div class="cover-foot">
    <span>Hệ thống: ESP32-S3 · Raspberry Pi Linux · Laptop Windows (Mosquitto 2.1.4)</span>
    <span>Cập nhật: Tháng 12/2026</span>
  </div>
</section>

<!-- ==================== CHƯƠNG 1 ==================== -->
<div class="chapter-bar">
  <h2>CHƯƠNG 1 · Bức tranh toàn cảnh &amp; Bản đồ M1 → M2 → M3</h2>
  <span>2 Sơ đồ khối</span>
</div>

<p class="lead">
  Dự án xây một hệ thống IoT 3 tầng để <strong>so sánh 2 cách gửi dữ liệu cảm biến</strong> (<strong>Luồng A</strong> qua trạm dịch giao thức có kho chứa vs <strong>Luồng B</strong> chạy thẳng qua router) và <strong>1 cách điều khiển đèn LED từ xa</strong> (<strong>Luồng C</strong>), sau đó cố tình làm mạng xấu đi để đo xem cách nào bền hơn, nhanh hơn và tốn ít băng thông hơn.
</p>

<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 1</span> Kiến trúc 3 tầng &amp; Đường đi của 3 luồng A, B, C</div>
  <svg viewBox="0 0 760 226" role="img" aria-label="Kiến trúc 3 tầng EE4266">
    <defs>
      <marker id="c1A" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#1d4ed8"/></marker>
      <marker id="c1B" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#dc2626"/></marker>
      <marker id="c1C" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#7c3aed"/></marker>
      <marker id="c1CR" markerWidth="8" markerHeight="8" refX="1" refY="4" orient="auto"><path d="M8,1 L1,4 L8,7 Z" fill="#7c3aed"/></marker>
    </defs>
    <!-- Tier 1 -->
    <rect x="8" y="10" width="174" height="196" rx="11" fill="#eff6ff" stroke="#1d4ed8" stroke-width="2"/>
    <rect x="8" y="10" width="174" height="28" rx="10" fill="#1d4ed8"/>
    <text x="95" y="29" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff">TẦNG 1 · ESP32-S3 (Nút biên)</text>
    <text x="95" y="54" text-anchor="middle" font-size="10.2" font-family="Consolas" font-weight="700" fill="#1e3a8a">esp32-1 · 10.42.0.99/24</text>
    <rect x="20" y="63" width="150" height="38" rx="6" fill="#fff" stroke="#93c5fd" stroke-width="1.2"/>
    <text x="95" y="80" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0f172a">Cảm biến nhiệt độ</text>
    <text x="95" y="94" text-anchor="middle" font-size="9.5" fill="#475569">Giả lập 1 mẫu/s · NVS boot</text>
    <rect x="20" y="109" width="150" height="38" rx="6" fill="#fff" stroke="#93c5fd" stroke-width="1.2"/>
    <text x="95" y="126" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0f172a">Hàng đợi 64 + Outbox</text>
    <text x="95" y="140" text-anchor="middle" font-size="9.5" fill="#475569">Tách task sinh &amp; task gửi</text>
    <rect x="20" y="155" width="150" height="40" rx="6" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1.4"/>
    <text x="95" y="173" text-anchor="middle" font-size="10.5" font-weight="700" fill="#5b21b6">Đèn LED (GPIO 2)</text>
    <text x="95" y="187" text-anchor="middle" font-size="9.5" fill="#5b21b6">Actuator · /actuator/led</text>

    <!-- Tier 2 -->
    <rect x="276" y="10" width="208" height="196" rx="11" fill="#ecfeff" stroke="#0e7490" stroke-width="2"/>
    <rect x="276" y="10" width="208" height="28" rx="10" fill="#0e7490"/>
    <text x="380" y="29" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff">TẦNG 2 · RASPBERRY PI (Gateway)</text>
    <text x="380" y="54" text-anchor="middle" font-size="9.8" font-family="Consolas" font-weight="700" fill="#155e75">wlan0: .0.1  |  eth0: .100.1</text>
    <rect x="290" y="63" width="180" height="50" rx="7" fill="#fff" stroke="#1d4ed8" stroke-width="1.6"/>
    <text x="380" y="81" text-anchor="middle" font-size="10.8" font-weight="700" fill="#1e3a8a">Bridge (bridge.py)</text>
    <text x="380" y="96" text-anchor="middle" font-size="9.5" fill="#334155">Dịch CoAP ↔ MQTT · Chống trùng</text>
    <text x="380" y="108" text-anchor="middle" font-size="9.8" font-weight="700" fill="#1d4ed8">Kho FIFO 500 mẫu</text>
    <rect x="290" y="121" width="180" height="36" rx="7" fill="#fef2f2" stroke="#dc2626" stroke-width="1.4" stroke-dasharray="4 3"/>
    <text x="380" y="137" text-anchor="middle" font-size="10.2" font-weight="700" fill="#991b1b">NAT Router (nftables)</text>
    <text x="380" y="150" text-anchor="middle" font-size="9.2" fill="#7f1d1d">Cho Luồng B đi nhờ thẳng qua</text>
    <rect x="290" y="164" width="180" height="31" rx="7" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.2"/>
    <text x="380" y="183" text-anchor="middle" font-size="9.5" font-weight="700" fill="#166534">Chrony · tc netem · ifb0/1 · pcap</text>

    <!-- Tier 3 -->
    <rect x="578" y="10" width="174" height="196" rx="11" fill="#f5f3ff" stroke="#6d28d9" stroke-width="2"/>
    <rect x="578" y="10" width="174" height="28" rx="10" fill="#6d28d9"/>
    <text x="665" y="29" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff">TẦNG 3 · LAPTOP (Server)</text>
    <text x="665" y="54" text-anchor="middle" font-size="10.2" font-family="Consolas" font-weight="700" fill="#4c1d95">Ethernet 2 · 192.168.100.2</text>
    <rect x="590" y="63" width="150" height="42" rx="6" fill="#fff" stroke="#c4b5fd" stroke-width="1.3"/>
    <text x="665" y="81" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0f172a">Mosquitto Broker</text>
    <text x="665" y="96" text-anchor="middle" font-size="9.5" fill="#475569">Cổng MQTT :1883 (TCP)</text>
    <rect x="590" y="112" width="150" height="40" rx="6" fill="#fff" stroke="#c4b5fd" stroke-width="1.3"/>
    <text x="665" y="130" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0f172a">Logger F7 (logger.py)</text>
    <text x="665" y="144" text-anchor="middle" font-size="9.5" fill="#475569">QoS 2 → raw_logger.csv</text>
    <rect x="590" y="159" width="150" height="36" rx="6" fill="#fff" stroke="#7c3aed" stroke-width="1.4"/>
    <text x="665" y="176" text-anchor="middle" font-size="10.5" font-weight="700" fill="#5b21b6">send_cmd.py</text>
    <text x="665" y="189" text-anchor="middle" font-size="9.2" fill="#475569">Gửi lệnh &amp; đo RTT ACK</text>

    <!-- Arrows -->
    <line x1="182" y1="84" x2="288" y2="84" stroke="#1d4ed8" stroke-width="3" marker-end="url(#c1A)"/>
    <rect x="190" y="61" width="84" height="19" rx="4" fill="#dbeafe"/>
    <text x="232" y="74" text-anchor="middle" font-size="9.4" font-weight="800" fill="#1e40af">A: CoAP/UDP</text>
    <line x1="470" y1="84" x2="588" y2="84" stroke="#1d4ed8" stroke-width="3" marker-end="url(#c1A)"/>
    <rect x="492" y="61" width="80" height="19" rx="4" fill="#dbeafe"/>
    <text x="532" y="74" text-anchor="middle" font-size="9.4" font-weight="800" fill="#1e40af">A: MQTT Q1</text>

    <line x1="182" y1="138" x2="288" y2="138" stroke="#dc2626" stroke-width="2.8" stroke-dasharray="6 3" marker-end="url(#c1B)"/>
    <line x1="470" y1="138" x2="588" y2="138" stroke="#dc2626" stroke-width="2.8" stroke-dasharray="6 3" marker-end="url(#c1B)"/>
    <rect x="190" y="116" width="84" height="18" rx="4" fill="#fee2e2"/>
    <text x="232" y="128" text-anchor="middle" font-size="9.2" font-weight="800" fill="#991b1b">B: MQTT/TCP</text>
    <rect x="490" y="116" width="84" height="18" rx="4" fill="#fee2e2"/>
    <text x="532" y="128" text-anchor="middle" font-size="9.2" font-weight="800" fill="#991b1b">B: Q0/Q1/Q2</text>

    <path d="M590,178 L496,178 Q487,178 487,169 L487,108 Q487,103 482,103 L472,103" fill="none" stroke="#7c3aed" stroke-width="2.4" marker-end="url(#c1C)" marker-start="url(#c1CR)"/>
    <path d="M290,103 L266,103 Q259,103 259,111 L259,170 Q259,178 250,178 L172,178" fill="none" stroke="#7c3aed" stroke-width="2.4" marker-end="url(#c1C)" marker-start="url(#c1CR)"/>
    <rect x="190" y="183" width="76" height="17" rx="4" fill="#ede9fe"/>
    <text x="228" y="195" text-anchor="middle" font-size="9" font-weight="800" fill="#5b21b6">C: PUT CON</text>
    <rect x="494" y="183" width="76" height="17" rx="4" fill="#ede9fe"/>
    <text x="532" y="195" text-anchor="middle" font-size="9" font-weight="800" fill="#5b21b6">C: cmd/ack</text>

    <text x="229" y="220" text-anchor="middle" font-size="9.6" font-weight="700" fill="#475569">📶 Sóng Wi-Fi (giao diện wlan0)</text>
    <text x="531" y="220" text-anchor="middle" font-size="9.6" font-weight="700" fill="#475569">🔌 Cáp Ethernet (giao diện eth0)</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích thuật ngữ &amp; ký hiệu ngay dưới Sơ đồ khối 1</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• Nút biên (Node / ESP32-S3):</b> Mạch vi điều khiển nhỏ nằm ngoài rìa mạng để đo cảm biến và bật/tắt LED.</div>
    <div class="gl-item"><b>• Gateway / Bridge:</b> Trạm trung chuyển đứng giữa 2 mạng; <em>Bridge</em> là phần mềm "dịch ngôn ngữ" CoAP ↔ MQTT và có kho chứa.</div>
    <div class="gl-item"><b>• Broker (Mosquitto):</b> "Bưu cục trung tâm" cổng <code>1883</code>: nhận tin từ nơi gửi rồi phát lại cho đúng người đăng ký (topic).</div>
    <div class="gl-item"><b>• Logger (F7):</b> "Cuốn sổ ghi chép thô" (<code>raw_logger.csv</code>) — lưu mọi bản tin nhận được trước khi lọc trùng để số liệu trung thực.</div>
    <div class="gl-item"><b>• Telemetry:</b> Dữ liệu cảm biến gửi một chiều <em>từ dưới lên</em> (ESP32 → Server), ở đây là nhiệt độ giả lập <code>27.0–27.9°C</code>.</div>
    <div class="gl-item"><b>• Actuator (GPIO 2):</b> Thiết bị chấp hành nhận lệnh để làm hành động; trong dự án là đèn LED ở chân <code>GPIO 2</code> trên ESP32.</div>
    <div class="gl-item"><b>• NAT (nftables):</b> Kiểu "cho đi nhờ qua cổng" — Pi chuyển thẳng gói TCP của Luồng B từ Wi-Fi sang Ethernet, <em>không cất kho</em>.</div>
    <div class="gl-item"><b>• IP / wlan0 / eth0:</b> Địa chỉ số nhà trên mạng; <code>wlan0</code> là cổng Wi-Fi (<code>10.42.0.x</code>), <code>eth0</code> là cổng dây Ethernet (<code>192.168.100.x</code>).</div>
    <div class="gl-item"><b>• Khóa (run, dev, boot, seq):</b> "Số CCCD" duy nhất của 1 mẫu. <code>run</code> = mã lượt, <code>dev</code> = tên mạch, <code>boot</code> = số lần khởi động, <code>seq</code> = 1..200.</div>
    <div class="gl-item"><b>• NVS (Non-Volatile Storage):</b> Bộ nhớ không mất dữ liệu khi mất điện trên ESP32, dùng lưu biến <code>boot</code> để bắt lỗi mạch tự reset.</div>
  </div>
</div>

<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 2</span> Lộ trình kết nối giữa 3 mốc M1 → M2 → M3</div>
  <svg viewBox="0 0 760 112" role="img" aria-label="Lộ trình M1 M2 M3">
    <defs>
      <marker id="mArr" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto"><path d="M0,1 L8,4.5 L0,8 Z" fill="#1b3f6e"/></marker>
    </defs>
    <rect x="8" y="8" width="224" height="96" rx="10" fill="#ecfdf5" stroke="#059669" stroke-width="2"/>
    <rect x="8" y="8" width="224" height="25" rx="9" fill="#059669"/>
    <text x="120" y="25" text-anchor="middle" font-size="11" font-weight="800" fill="#fff">M1 · Nền mạng &amp; Luồng B (MQTT)</text>
    <text x="20" y="50" font-size="9.6" fill="#064e3b">✓ Mạng 3 tầng + Chrony/SNTP (F1)</text>
    <text x="20" y="66" font-size="9.6" fill="#064e3b">✓ Queue 64, NVS boot, 6 bộ đếm (F2)</text>
    <text x="20" y="82" font-size="9.6" fill="#064e3b">✓ MQTT QoS 0/1/2, retained, LWT (F3)</text>
    <text x="20" y="97" font-size="9.6" fill="#064e3b">✓ Logger F7 (SUBACK QoS 2)</text>

    <line x1="232" y1="56" x2="262" y2="56" stroke="#1b3f6e" stroke-width="2.6" marker-end="url(#mArr)"/>

    <rect x="266" y="8" width="228" height="96" rx="10" fill="#eff6ff" stroke="#1d4ed8" stroke-width="2"/>
    <rect x="266" y="8" width="228" height="25" rx="9" fill="#1d4ed8"/>
    <text x="380" y="25" text-anchor="middle" font-size="11" font-weight="800" fill="#fff">M2 · CoAP, Bridge &amp; Luồng lệnh C</text>
    <text x="278" y="50" font-size="9.6" fill="#1e3a8a">✓ ESP32 CoAP POST CON/NON (F4)</text>
    <text x="278" y="66" font-size="9.6" fill="#1e3a8a">✓ Bridge FIFO 500 + PUBACK (F5)</text>
    <text x="278" y="82" font-size="9.6" fill="#1e3a8a">✓ Store-and-Forward 30 s không mất</text>
    <text x="278" y="97" font-size="9.6" fill="#1e3a8a">✓ Lệnh LED F6 + Script E1 (F8)</text>

    <line x1="494" y1="56" x2="524" y2="56" stroke="#1b3f6e" stroke-width="2.6" marker-end="url(#mArr)"/>

    <rect x="528" y="8" width="224" height="96" rx="10" fill="#f5f3ff" stroke="#6d28d9" stroke-width="2"/>
    <rect x="528" y="8" width="224" height="25" rx="9" fill="#6d28d9"/>
    <text x="640" y="25" text-anchor="middle" font-size="11" font-weight="800" fill="#fff">M3 · Đo đại trà &amp; Tổng duyệt</text>
    <text x="540" y="50" font-size="9.6" fill="#4c1d95">✓ Đủ 69 lượt E1–E6 (138 file pcap)</text>
    <text x="540" y="66" font-size="9.6" fill="#4c1d95">✓ 6 đồ thị tái lập bằng script</text>
    <text x="540" y="82" font-size="9.6" fill="#4c1d95">✓ Trả lời 6 câu hỏi Mục 6.9</text>
    <text x="540" y="97" font-size="9.6" fill="#4c1d95">✓ Chọn U1–U3, Báo cáo Word &amp; Slide</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích thuật ngữ &amp; ký hiệu ngay dưới Sơ đồ khối 2</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• M1 / M2 / M3:</b> 3 mốc chấm tiến độ của môn EE4266 (M3 = tổng duyệt kết quả thực nghiệm trước buổi cuối kỳ).</div>
    <div class="gl-item"><b>• F1 – F8:</b> Mã 8 yêu cầu chức năng bắt buộc trong đề bài (F1: Mạng/Giờ → F8: Script chạy thí nghiệm tự động).</div>
    <div class="gl-item"><b>• ESP-IDF:</b> Bộ công cụ lập trình C chính hãng của Espressif cho chip ESP32-S3 (nhóm dùng <code>v5.3.5</code>).</div>
    <div class="gl-item"><b>• aiocoap &amp; paho-mqtt:</b> 2 thư viện Python trên Pi/Laptop — <code>aiocoap</code> nói chuyện CoAP, <code>paho-mqtt</code> nói chuyện MQTT.</div>
  </div>
</div>

<div class="callout ok">
  <strong>🧠 Câu chốt Chương 1 (nói trong 10 giây nếu thầy hỏi tổng quan):</strong>
  <em>"Hệ thống của nhóm có 3 tầng: ESP32 gửi nhiệt độ theo 2 đường — Luồng A (CoAP/UDP qua Bridge có kho FIFO 500 trên Pi) và Luồng B (MQTT/TCP đi thẳng qua NAT) — cùng Luồng C điều khiển LED. M1 dựng Luồng B, M2 dựng Luồng A/C/Bridge, M3 đo đủ 69 lượt E1–E6 để so sánh."</em>
</div>

<!-- ==================== CHƯƠNG 2 ==================== -->
<div class="page-break"></div>
<div class="chapter-bar">
  <h2>CHƯƠNG 2 · CoAP vs MQTT &amp; 5 chế độ thực nghiệm</h2>
  <span>1 Sơ đồ + Bảng</span>
</div>

<p class="lead">
  Để so sánh công bằng, mỗi kịch bản mạng (E1–E4) đều chạy qua <strong>5 chế độ</strong>: 2 chế độ thuộc <strong>Luồng A</strong> (dùng CoAP chạy trên UDP) và 3 chế độ thuộc <strong>Luồng B</strong> (dùng MQTT chạy trên TCP). Hình dưới đây đặt cả 5 chế độ cạnh nhau để nhìn 1 giây là thấy ngay ai nhẹ, ai nặng, ai gửi mấy bước!
</p>

<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 3</span> So sánh song song 5 chế độ trao đổi gói tin (kèm Overhead Wi-Fi đo thật ở E1)</div>
  <svg viewBox="0 0 760 226" role="img" aria-label="So sánh 5 chế độ A-NON A-CON B-Q0 B-Q1 B-Q2">
    <defs>
      <marker id="ar1" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#0891b2"/></marker>
      <marker id="ar2" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#1d4ed8"/></marker>
      <marker id="ar3" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#d97706"/></marker>
      <marker id="ar4" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#dc2626"/></marker>
      <marker id="ar5" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#7c3aed"/></marker>
      <marker id="arG" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#334155"/></marker>
    </defs>
    <!-- 5 Columns: width 144, gap 8 -> 5*144 + 4*8 = 752 -->
    <!-- Col 1: A-NON -->
    <rect x="4" y="6" width="144" height="214" rx="9" fill="#ecfeff" stroke="#0891b2" stroke-width="1.8"/>
    <rect x="4" y="6" width="144" height="28" rx="8" fill="#0891b2"/>
    <text x="76" y="25" text-anchor="middle" font-size="11.5" font-weight="800" fill="#fff">A-NON (UDP)</text>
    <text x="26" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#0e7490">ESP32</text>
    <text x="126" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#0e7490">Bridge</text>
    <line x1="26" y1="54" x2="26" y2="152" stroke="#67e8f9" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="126" y1="54" x2="126" y2="152" stroke="#67e8f9" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="28" y1="86" x2="124" y2="86" stroke="#0891b2" stroke-width="2.4" marker-end="url(#ar1)"/>
    <text x="76" y="79" text-anchor="middle" font-size="8.8" font-weight="700" fill="#0e7490">1. POST (NON)</text>
    <text x="76" y="108" text-anchor="middle" font-size="8.2" fill="#475569">(Không trả lời,</text>
    <text x="76" y="120" text-anchor="middle" font-size="8.2" fill="#475569">không gửi lại)</text>
    <rect x="12" y="158" width="128" height="54" rx="6" fill="#fff" stroke="#a5f3fc"/>
    <text x="76" y="175" text-anchor="middle" font-size="9.5" font-weight="800" fill="#0e7490">Overhead: 1.87×</text>
    <text x="76" y="191" text-anchor="middle" font-size="8.3" fill="#334155">1 gói · Rất nhẹ</text>
    <text x="76" y="205" text-anchor="middle" font-size="8.2" fill="#b45309">Wi-Fi rơi → mất mẫu</text>

    <!-- Col 2: A-CON -->
    <rect x="156" y="6" width="144" height="214" rx="9" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.8"/>
    <rect x="156" y="6" width="144" height="28" rx="8" fill="#1d4ed8"/>
    <text x="228" y="25" text-anchor="middle" font-size="11.5" font-weight="800" fill="#fff">A-CON (UDP)</text>
    <text x="178" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#1e40af">ESP32</text>
    <text x="278" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#1e40af">Bridge</text>
    <line x1="178" y1="54" x2="178" y2="152" stroke="#93c5fd" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="278" y1="54" x2="278" y2="152" stroke="#93c5fd" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="180" y1="78" x2="276" y2="78" stroke="#1d4ed8" stroke-width="2.4" marker-end="url(#ar2)"/>
    <text x="228" y="71" text-anchor="middle" font-size="8.8" font-weight="700" fill="#1e40af">1. POST (CON)</text>
    <line x1="276" y1="114" x2="180" y2="114" stroke="#334155" stroke-width="2.2" marker-end="url(#arG)"/>
    <text x="228" y="107" text-anchor="middle" font-size="8.8" font-weight="700" fill="#334155">2. 2.04 Changed</text>
    <text x="228" y="135" text-anchor="middle" font-size="8" fill="#475569">Retry: 2→4→8→16 s</text>
    <text x="228" y="147" text-anchor="middle" font-size="8" font-weight="700" fill="#1e40af">NSTART = 1</text>
    <rect x="164" y="158" width="128" height="54" rx="6" fill="#fff" stroke="#bfdbfe"/>
    <text x="228" y="175" text-anchor="middle" font-size="9.5" font-weight="800" fill="#1e40af">Overhead: 1.86×</text>
    <text x="228" y="191" text-anchor="middle" font-size="8.3" fill="#334155">2 gói · Nhẹ &amp; tin cậy</text>
    <text x="228" y="205" text-anchor="middle" font-size="8.2" fill="#dc2626">Loss 20% → kẹt hàng</text>

    <!-- Col 3: B-Q0 -->
    <rect x="308" y="6" width="144" height="214" rx="9" fill="#fffbeb" stroke="#d97706" stroke-width="1.8"/>
    <rect x="308" y="6" width="144" height="28" rx="8" fill="#d97706"/>
    <text x="380" y="25" text-anchor="middle" font-size="11.5" font-weight="800" fill="#fff">B-Q0 (TCP)</text>
    <text x="330" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#b45309">ESP32</text>
    <text x="430" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#b45309">Broker</text>
    <line x1="330" y1="54" x2="330" y2="152" stroke="#fcd34d" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="430" y1="54" x2="430" y2="152" stroke="#fcd34d" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="332" y1="84" x2="428" y2="84" stroke="#d97706" stroke-width="2.4" marker-end="url(#ar3)"/>
    <text x="380" y="77" text-anchor="middle" font-size="8.6" font-weight="700" fill="#b45309">1. PUBLISH Q0</text>
    <line x1="428" y1="120" x2="332" y2="120" stroke="#64748b" stroke-width="1.8" stroke-dasharray="4 3" marker-end="url(#arG)"/>
    <text x="380" y="113" text-anchor="middle" font-size="8.2" fill="#475569">(TCP ACK ngầm)</text>
    <text x="380" y="140" text-anchor="middle" font-size="8" fill="#475569">Không có PUBACK</text>
    <rect x="316" y="158" width="128" height="54" rx="6" fill="#fff" stroke="#fde68a"/>
    <text x="380" y="175" text-anchor="middle" font-size="9.5" font-weight="800" fill="#b45309">Overhead: 2.22×</text>
    <text x="380" y="191" text-anchor="middle" font-size="8.3" fill="#334155">Nặng hơn A vì TCP</text>
    <text x="380" y="205" text-anchor="middle" font-size="8.2" fill="#b45309">L10 mất ~7.5%</text>

    <!-- Col 4: B-Q1 -->
    <rect x="460" y="6" width="144" height="214" rx="9" fill="#fef2f2" stroke="#dc2626" stroke-width="1.8"/>
    <rect x="460" y="6" width="144" height="28" rx="8" fill="#dc2626"/>
    <text x="532" y="25" text-anchor="middle" font-size="11.5" font-weight="800" fill="#fff">B-Q1 (TCP)</text>
    <text x="482" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#991b1b">ESP32</text>
    <text x="582" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#991b1b">Broker</text>
    <line x1="482" y1="54" x2="482" y2="152" stroke="#fca5a5" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="582" y1="54" x2="582" y2="152" stroke="#fca5a5" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="484" y1="78" x2="580" y2="78" stroke="#dc2626" stroke-width="2.4" marker-end="url(#ar4)"/>
    <text x="532" y="71" text-anchor="middle" font-size="8.6" font-weight="700" fill="#991b1b">1. PUBLISH Q1</text>
    <line x1="580" y1="114" x2="484" y2="114" stroke="#334155" stroke-width="2.2" marker-end="url(#arG)"/>
    <text x="532" y="107" text-anchor="middle" font-size="8.8" font-weight="700" fill="#334155">2. PUBACK</text>
    <text x="532" y="135" text-anchor="middle" font-size="8" fill="#475569">Ít nhất 1 lần</text>
    <text x="532" y="147" text-anchor="middle" font-size="8" fill="#991b1b">Có thể trùng (DUP=1)</text>
    <rect x="468" y="158" width="128" height="54" rx="6" fill="#fff" stroke="#fecaca"/>
    <text x="532" y="175" text-anchor="middle" font-size="9.5" font-weight="800" fill="#991b1b">Overhead: 2.64×</text>
    <text x="532" y="191" text-anchor="middle" font-size="8.3" fill="#059669" font-weight="700">L20 bền nhất: 99%</text>
    <text x="532" y="205" text-anchor="middle" font-size="8.2" fill="#dc2626">E5 xả lộn xộn ~200 s</text>

    <!-- Col 5: B-Q2 -->
    <rect x="612" y="6" width="144" height="214" rx="9" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1.8"/>
    <rect x="612" y="6" width="144" height="28" rx="8" fill="#7c3aed"/>
    <text x="684" y="25" text-anchor="middle" font-size="11.5" font-weight="800" fill="#fff">B-Q2 (TCP)</text>
    <text x="634" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#5b21b6">ESP32</text>
    <text x="734" y="50" text-anchor="middle" font-size="8.6" font-weight="700" fill="#5b21b6">Broker</text>
    <line x1="634" y1="54" x2="634" y2="152" stroke="#c4b5fd" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="734" y1="54" x2="734" y2="152" stroke="#c4b5fd" stroke-width="1.6" stroke-dasharray="3 3"/>
    <line x1="636" y1="68" x2="732" y2="68" stroke="#7c3aed" stroke-width="2.1" marker-end="url(#ar5)"/>
    <text x="684" y="63" text-anchor="middle" font-size="8.1" font-weight="700" fill="#5b21b6">1. PUBLISH Q2</text>
    <line x1="732" y1="92" x2="636" y2="92" stroke="#334155" stroke-width="1.9" marker-end="url(#arG)"/>
    <text x="684" y="87" text-anchor="middle" font-size="8.1" font-weight="700" fill="#334155">2. PUBREC</text>
    <line x1="636" y1="116" x2="732" y2="116" stroke="#7c3aed" stroke-width="2.1" marker-end="url(#ar5)"/>
    <text x="684" y="111" text-anchor="middle" font-size="8.1" font-weight="700" fill="#5b21b6">3. PUBREL</text>
    <line x1="732" y1="140" x2="636" y2="140" stroke="#334155" stroke-width="1.9" marker-end="url(#arG)"/>
    <text x="684" y="135" text-anchor="middle" font-size="8.1" font-weight="700" fill="#334155">4. PUBCOMP</text>
    <rect x="620" y="158" width="128" height="54" rx="6" fill="#fff" stroke="#ddd6fe"/>
    <text x="684" y="175" text-anchor="middle" font-size="9.5" font-weight="800" fill="#5b21b6">Overhead: 3.51×</text>
    <text x="684" y="191" text-anchor="middle" font-size="8.3" fill="#334155">4 bước · Đúng 1 lần</text>
    <text x="684" y="205" text-anchor="middle" font-size="8.2" fill="#dc2626">Nặng nhất (gấp ~2× A)</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích tất cả thuật ngữ &amp; ký hiệu ngay dưới Sơ đồ khối 3</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• UDP vs TCP:</b> <em>UDP</em> (header 8 B) = thả thư nhanh, không bắt tay, nhẹ. <em>TCP</em> (header 20 B) = ống nước bảo đảm, có đánh số thứ tự &amp; tự gửi lại gói mất nhưng nặng hơn.</div>
    <div class="gl-item"><b>• CoAP GET / POST / PUT:</b> Lệnh giống web — <code>GET /time</code> (hỏi giờ), <code>POST /telemetry</code> (nộp số liệu), <code>PUT /actuator/led</code> (đặt trạng thái đèn).</div>
    <div class="gl-item"><b>• NON / CON (CoAP):</b> <code>NON</code> (Non-confirmable) = gửi 1 lần không cần đáp. <code>CON</code> (Confirmable) = bắt đầu kia phải trả lời, mất thì tự gửi lại.</div>
    <div class="gl-item"><b>• 2.04 Changed vs Empty ACK:</b> <code>Empty ACK</code> chỉ báo "tôi nghe thấy rồi, đừng gửi lại"; còn <code>2.04 Changed</code> mới là "đã cất kho/bật đèn xong!".</div>
    <div class="gl-item"><b>• RFC 7252:</b> Bộ luật quốc tế chuẩn của CoAP. Mặc định: <code>ACK_TIMEOUT = 2 s</code>, <code>MAX_RETRANSMIT = 4</code> (gửi lại tối đa 4 lần), <code>NSTART = 1</code>.</div>
    <div class="gl-item"><b>• Backoff T, 3T, 7T:</b> Vì T ∈ [2, 3] s và mỗi lần chờ <em>gấp đôi</em> (T → 2T → 4T), nên mốc xong sau 1, 2, 3 lần thử lại rơi quanh <strong>T, 3T, 7T</strong> (~2–3 s, 6–9 s, 14–21 s)!</div>
    <div class="gl-item"><b>• NSTART = 1:</b> Quy tắc "mỗi lúc chỉ được gửi <strong>đúng 1 gói CON</strong> chưa xong". Gói trước kẹt 14 s là cả hàng phía sau phải ngồi đợi theo!</div>
    <div class="gl-item"><b>• MQTT QoS 0 / 1 / 2:</b> 3 mức đảm bảo của MQTT: <code>0</code> = nhiều nhất 1 lần; <code>1</code> = ít nhất 1 lần (có thể trùng); <code>2</code> = đúng 1 lần duy nhất (4 bước bắt tay).</div>
    <div class="gl-item"><b>• PUBACK / PUBREC / PUBREL / PUBCOMP:</b> 4 loại "giấy biên lai" của MQTT (QoS 1 chỉ dùng <code>PUBACK</code>; QoS 2 dùng cả <code>PUBREC → PUBREL → PUBCOMP</code>).</div>
    <div class="gl-item"><b>• DUP = 1 (MQTT):</b> Cờ đánh dấu <em>"gói này là bản gửi lại"</em>. Trong <code>esp-mqtt</code> của nhóm, chỉ bật khi đợi <code>PUBACK</code> quá <code>10 s</code> (<code>message_retransmit_timeout</code>).</div>
    <div class="gl-item"><b>• Clean Session = 0 &amp; Client ID:</b> Nhắc Broker <em>"đừng xóa sổ phiên cũ của tôi khi rớt mạng"</em>, nhận diện bằng tên cố định (<code>g03-esp32-1</code>, <code>bridge-g03</code>, <code>logger-g03</code>).</div>
    <div class="gl-item"><b>• Keep Alive &amp; PINGREQ / PINGRESP:</b> Cứ im lặng <code>30 s</code> (hoặc <code>10 s</code> khi demo LWT) thì gửi <code>PINGREQ</code> hỏi "còn sống không?", quá <code>1.5× Keep Alive</code> (45 s) coi như đứt!</div>
    <div class="gl-item"><b>• Retained (giữ lại):</b> Broker "ghim" tin mới nhất lên bảng thông báo (ví dụ <code>status = online</code>) để người mới vào đọc thấy ngay.</div>
    <div class="gl-item"><b>• LWT (Last Will &amp; Testament):</b> "Di chúc" gửi trước cho Broker — nếu ESP32 bị rút điện đột ngột (không kịp chào), Broker tự đăng chữ <code>offline</code> báo mọi người!</div>
  </div>
</div>

<h3 class="sec">Bảng tóm tắt cấu hình tham chiếu của nhóm G03 (ghi trong <code>run.json</code> mọi lượt)</h3>
<table class="nice">
  <thead>
    <tr><th style="width:24%">Thành phần</th><th style="width:76%">Thông số chính xác (thầy rất hay hỏi khi vấn đáp!)</th></tr>
  </thead>
  <tbody>
    <tr><td class="b">ESP32 – MQTT (Luồng B)</td><td><code>Clean Session = 0</code> · <code>Client ID = g03-esp32-1</code> · <code>Keep Alive = 30 s</code> · <code>outbox expiry = 360 s</code> (≥ 300 s) · <code>message_retransmit_timeout = 10000 ms</code> · LWT <code>offline</code> (QoS 1, retained).</td></tr>
    <tr><td class="b">ESP32 – CoAP (Luồng A)</td><td>RFC 7252 mặc định: <code>ACK_TIMEOUT = 2 s</code> · <code>MAX_RETRANSMIT = 4</code> · <code>NSTART = 1</code> · <code>POST coap://10.42.0.1/telemetry</code>.</td></tr>
    <tr><td class="b">Bridge (Raspberry Pi)</td><td><code>Clean Session = 0</code> · <code>Client ID = bridge-g03</code> · Publish telemetry <strong>QoS 1</strong> · Subscribe lệnh <strong>QoS 1</strong> · Backoff reconnect <code>1–8 s</code> · Kho <strong>FIFO 500</strong> (đầy bỏ cũ nhất).</td></tr>
    <tr><td class="b">Logger F7 (Server)</td><td><code>Clean Session = 0</code> · <code>Client ID = logger-g03</code> · Subscribe <code>ee4266/g03/#</code> với <strong>QoS 2</strong> (kiểm tra <code>SUBACK Granted QoS == 2</code>).</td></tr>
  </tbody>
</table>

<!-- ==================== CHƯƠNG 3 ==================== -->
<div class="page-break"></div>
<div class="chapter-bar">
  <h2>CHƯƠNG 3 · Bên trong Bridge (F5) &amp; Luồng lệnh LED (F6)</h2>
  <span>2 Sơ đồ khối</span>
</div>

<h3 class="sec">3.1. Vòng đời chuẩn của 1 mẫu dữ liệu qua Bridge (Yêu cầu F5)</h3>
<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 4</span> Vòng đời 5 bước qua Bridge &amp; Cơ chế Store-and-Forward khi đứt eth0</div>
  <svg viewBox="0 0 760 202" role="img" aria-label="Vòng đời F5 Bridge">
    <defs>
      <marker id="f5B" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#1d4ed8"/></marker>
      <marker id="f5G" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#059669"/></marker>
      <marker id="f5O" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#d97706"/></marker>
    </defs>
    <!-- Top row: 5 normal steps -->
    <rect x="8" y="14" width="128" height="82" rx="9" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.8"/>
    <text x="72" y="34" text-anchor="middle" font-size="10.2" font-weight="800" fill="#1e40af">1. Nhận POST</text>
    <text x="72" y="52" text-anchor="middle" font-size="9.2" fill="#0f172a">Từ ESP32</text>
    <text x="72" y="67" text-anchor="middle" font-size="9" fill="#475569">/telemetry</text>
    <text x="72" y="82" text-anchor="middle" font-size="8.7" fill="#475569">(CON hoặc NON)</text>

    <line x1="136" y1="55" x2="156" y2="55" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#f5B)"/>

    <rect x="158" y="14" width="136" height="82" rx="9" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1.8"/>
    <text x="226" y="34" text-anchor="middle" font-size="10.2" font-weight="800" fill="#5b21b6">2. Chống trùng</text>
    <text x="226" y="52" text-anchor="middle" font-size="9.1" fill="#0f172a">Tra (peer_ip, port, MID)</text>
    <text x="226" y="67" text-anchor="middle" font-size="8.8" fill="#475569">Trùng → trả 2.04 cũ</text>
    <text x="226" y="82" text-anchor="middle" font-size="8.6" fill="#475569">(TTL nhớ = 247 s)</text>

    <line x1="294" y1="55" x2="314" y2="55" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#f5B)"/>

    <rect x="316" y="8" width="144" height="94" rx="9" fill="#dbeafe" stroke="#1b3f6e" stroke-width="2.3"/>
    <text x="388" y="28" text-anchor="middle" font-size="10.4" font-weight="800" fill="#0f2744">3. Cất FIFO 500</text>
    <text x="388" y="46" text-anchor="middle" font-size="9" fill="#0f172a">Xếp cuối hàng đợi</text>
    <text x="388" y="60" text-anchor="middle" font-size="8.7" fill="#334155">Đầy → bỏ cũ nhất</text>
    <rect x="328" y="69" width="120" height="24" rx="5" fill="#059669"/>
    <text x="388" y="85" text-anchor="middle" font-size="9.2" font-weight="800" fill="#fff">Xong MỚI trả 2.04!</text>

    <line x1="460" y1="55" x2="480" y2="55" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#f5B)"/>

    <rect x="482" y="14" width="128" height="82" rx="9" fill="#fff7ed" stroke="#ea580c" stroke-width="1.8"/>
    <text x="546" y="34" text-anchor="middle" font-size="10.2" font-weight="800" fill="#c2410c">4. Publish QoS 1</text>
    <text x="546" y="52" text-anchor="middle" font-size="9.2" fill="#0f172a">Lấy từ ĐẦU FIFO</text>
    <text x="546" y="67" text-anchor="middle" font-size="8.8" fill="#475569">Tồn đọng đi trước</text>
    <text x="546" y="82" text-anchor="middle" font-size="8.6" fill="#475569">tới Mosquitto</text>

    <line x1="610" y1="55" x2="630" y2="55" stroke="#059669" stroke-width="2.2" marker-end="url(#f5G)"/>

    <rect x="632" y="14" width="120" height="82" rx="9" fill="#ecfdf5" stroke="#059669" stroke-width="2.1"/>
    <text x="692" y="34" text-anchor="middle" font-size="10.2" font-weight="800" fill="#047857">5. PUBACK</text>
    <text x="692" y="52" text-anchor="middle" font-size="9.1" fill="#0f172a">Cầm biên lai rồi</text>
    <text x="692" y="68" text-anchor="middle" font-size="9.4" font-weight="800" fill="#059669">→ MỚI XÓA</text>
    <text x="692" y="82" text-anchor="middle" font-size="8.6" fill="#475569">khỏi FIFO 500</text>

    <!-- Bottom Store-and-Forward branch -->
    <path d="M546,96 L546,120" fill="none" stroke="#d97706" stroke-width="2" stroke-dasharray="4 3" marker-end="url(#f5O)"/>
    <rect x="8" y="122" width="744" height="68" rx="9" fill="#fffbeb" stroke="#d97706" stroke-width="1.9"/>
    <rect x="8" y="122" width="180" height="68" rx="8" fill="#d97706"/>
    <text x="98" y="149" text-anchor="middle" font-size="10.5" font-weight="800" fill="#fff">NHÁNH ĐỨT CÁP eth0</text>
    <text x="98" y="166" text-anchor="middle" font-size="9.6" font-weight="700" fill="#fef3c7">(Store-and-Forward)</text>
    <text x="202" y="143" font-size="9.3" font-weight="700" fill="#92400e">Chưa có PUBACK → TUYỆT ĐỐI KHÔNG XÓA khỏi kho FIFO 500!</text>
    <text x="202" y="160" font-size="8.9" fill="#334155">• ESP32 vẫn gửi đều vào Wi-Fi và nhận 2.04 bình thường (nhờ tách TCP tại Bridge).</text>
    <text x="202" y="176" font-size="8.9" fill="#334155">• Bridge tự nối lại (backoff 1→2→4→8 s), xong xả đúng thứ tự seq 61→120 trong ~1–5 s!</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích thuật ngữ &amp; ký hiệu ngay dưới Sơ đồ khối 4</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• FIFO 500 (First-In, First-Out):</b> "Vào trước ra trước" như xếp hàng mua vé — tối đa chứa 500 mẫu (~8 phút nếu 1 mẫu/s).</div>
    <div class="gl-item"><b>• drop_oldest:</b> Chính sách khi kho 500 mẫu bị đầy: bỏ mẫu <em>cũ nhất</em> để nhận mẫu mới và ghi log <code>QUEUE_OVERFLOW</code>.</div>
    <div class="gl-item"><b>• (peer, MID):</b> <code>peer</code> = IP &amp; cổng người gửi, <code>MID</code> = Message ID gói CoAP. Trùng cặp này tức ESP32 đang gửi lại vì rớt <code>2.04</code>.</div>
    <div class="gl-item"><b>• Store-and-Forward:</b> "Đứt đường thì cất kho, có đường thì xả tiếp" — bảo đảm 0 mất mẫu khi rớt cáp trong giới hạn 500 mẫu.</div>
    <div class="gl-item"><b>• Reconnect backoff (1–8 s):</b> Tự nối lại Broker giãn dần 1 s → 2 s → 4 s → 8 s để không làm quá tải mạng khi Broker vừa sập.</div>
    <div class="gl-item"><b>• Outbox:</b> Bộ đệm giữ tin chờ xác nhận nằm trong chính ESP32 (Luồng B). Khi đứt cáp, ESP32 tự giữ ở Outbox (xả lộn xộn hơn FIFO).</div>
    <div class="gl-item"><b>• t_accept / t_pub_submit / t_puback:</b> 3 dấu giờ (ms) Bridge ghi vào <code>bridge_log.csv</code>: lúc cất kho / lúc gửi MQTT / lúc nhận <code>PUBACK</code>.</div>
    <div class="gl-item"><b>• TTL cache 247 s:</b> Thời gian Bridge nhớ <code>(peer, MID)</code> theo RFC 7252 (<code>EXCHANGE_LIFETIME = 247 s</code>) để chống trùng lâu dài.</div>
  </div>
</div>

<h3 class="sec">3.2. Hợp đồng điều khiển LED — Luồng lệnh C (Yêu cầu F6 &amp; Mục 5.3)</h3>
<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 5</span> Lưu đồ kiểm tra an toàn 4 trạng thái của Luồng lệnh C</div>
  <svg viewBox="0 0 760 198" role="img" aria-label="Lưu đồ Luồng lệnh C">
    <defs>
      <marker id="lC" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#6d28d9"/></marker>
      <marker id="lOk" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#059669"/></marker>
      <marker id="lBl" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#1d4ed8"/></marker>
      <marker id="lW" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#d97706"/></marker>
      <marker id="lE" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#dc2626"/></marker>
    </defs>
    <!-- Input -->
    <rect x="8" y="54" width="144" height="90" rx="9" fill="#f5f3ff" stroke="#7c3aed" stroke-width="2"/>
    <text x="80" y="76" text-anchor="middle" font-size="10.2" font-weight="800" fill="#5b21b6">Server gửi lệnh</text>
    <text x="80" y="95" text-anchor="middle" font-size="8.6" font-family="Consolas" fill="#0f172a">cmd_id: g03-0001</text>
    <text x="80" y="110" text-anchor="middle" font-size="8.6" font-family="Consolas" fill="#0f172a">ver: 1 · led: 1</text>
    <text x="80" y="125" text-anchor="middle" font-size="8.6" font-family="Consolas" fill="#dc2626">ttl_ms: 10000</text>
    <text x="80" y="138" text-anchor="middle" font-size="8.1" fill="#475569">(MQTT Q1, ko retain)</text>

    <line x1="152" y1="99" x2="178" y2="99" stroke="#6d28d9" stroke-width="2.2" marker-end="url(#lC)"/>

    <!-- Bridge gate -->
    <rect x="180" y="54" width="136" height="90" rx="9" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.8"/>
    <text x="248" y="76" text-anchor="middle" font-size="10.2" font-weight="800" fill="#1e40af">Bridge (Pi)</text>
    <text x="248" y="96" text-anchor="middle" font-size="8.9" fill="#0f172a">1. Kiểm tra ttl_ms</text>
    <text x="248" y="111" text-anchor="middle" font-size="8.9" fill="#0f172a">2. Xếp hàng tuần tự</text>
    <text x="248" y="126" text-anchor="middle" font-size="8.9" fill="#0f172a">3. PUT CON tới ESP</text>
    <text x="248" y="139" text-anchor="middle" font-size="8.1" fill="#475569">Quá hạn → expired</text>

    <line x1="316" y1="99" x2="342" y2="99" stroke="#6d28d9" stroke-width="2.2" marker-end="url(#lC)"/>

    <!-- ESP32 decision -->
    <rect x="344" y="42" width="160" height="114" rx="10" fill="#dbeafe" stroke="#1b3f6e" stroke-width="2.2"/>
    <text x="424" y="64" text-anchor="middle" font-size="10.4" font-weight="800" fill="#0f2744">ESP32 (/actuator/led)</text>
    <text x="424" y="84" text-anchor="middle" font-size="8.8" fill="#0f172a">B1: Có trong 32 cmd_id?</text>
    <text x="424" y="102" text-anchor="middle" font-size="8.8" fill="#0f172a">B2: ver &lt;= last_ver?</text>
    <text x="424" y="120" text-anchor="middle" font-size="8.8" fill="#0f172a">B3: now − ts &gt; ttl_ms?</text>
    <text x="424" y="140" text-anchor="middle" font-size="8.8" font-weight="800" fill="#059669">Thực thi xong → trả 2.04</text>

    <!-- 4 Status outcomes -->
    <path d="M504,64 L548,28" fill="none" stroke="#059669" stroke-width="2.2" marker-end="url(#lOk)"/>
    <rect x="550" y="8" width="202" height="40" rx="7" fill="#ecfdf5" stroke="#059669" stroke-width="1.8"/>
    <text x="651" y="25" text-anchor="middle" font-size="10" font-weight="800" fill="#047857">applied (Hợp lệ, mới nhất)</text>
    <text x="651" y="40" text-anchor="middle" font-size="8.4" fill="#334155">Đặt LED=0/1, lưu ver mới &amp; cmd_id</text>

    <path d="M504,88 L548,74" fill="none" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#lBl)"/>
    <rect x="550" y="54" width="202" height="40" rx="7" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.8"/>
    <text x="651" y="71" text-anchor="middle" font-size="10" font-weight="800" fill="#1e40af">duplicate (Trùng cmd_id)</text>
    <text x="651" y="86" text-anchor="middle" font-size="8.4" fill="#334155">KHÔNG chạy lại · trả kết quả cũ</text>

    <path d="M504,114 L548,120" fill="none" stroke="#d97706" stroke-width="2.2" marker-end="url(#lW)"/>
    <rect x="550" y="100" width="202" height="40" rx="7" fill="#fffbeb" stroke="#d97706" stroke-width="1.8"/>
    <text x="651" y="117" text-anchor="middle" font-size="10" font-weight="800" fill="#b45309">stale (ver cũ ≤ last_ver)</text>
    <text x="651" y="132" text-anchor="middle" font-size="8.4" fill="#334155">Bỏ qua · không ghi đè trạng thái mới</text>

    <path d="M504,136 L548,166" fill="none" stroke="#dc2626" stroke-width="2.2" marker-end="url(#lE)"/>
    <rect x="550" y="146" width="202" height="40" rx="7" fill="#fef2f2" stroke="#dc2626" stroke-width="1.8"/>
    <text x="651" y="163" text-anchor="middle" font-size="10" font-weight="800" fill="#b91c1c">expired (Quá hạn &gt; ttl_ms)</text>
    <text x="651" y="178" text-anchor="middle" font-size="8.4" fill="#334155">Hủy lệnh · tránh bật nhầm khi đã muộn</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích thuật ngữ &amp; ký hiệu ngay dưới Sơ đồ khối 5</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• Đặt trạng thái (led: 0/1) vs toggle:</b> Nói thẳng <em>"Bật đèn"</em> thay vì <em>"Đảo công tắc"</em> — lỡ gửi lặp 2 lần đèn vẫn Bật, không bị tắt ngược!</div>
    <div class="gl-item"><b>• Idempotent:</b> Tính chất "làm 1 lần hay lặp 2 lần kết quả đều như nhau" — bảo đảm an toàn cho điều khiển IoT.</div>
    <div class="gl-item"><b>• cmd_id &amp; Ring buffer 32:</b> Mã định danh mỗi lệnh (vd <code>g03-000123</code>). ESP32 giữ mảng vòng nhớ đúng <strong>32 lệnh gần nhất</strong>.</div>
    <div class="gl-item"><b>• ver (Version):</b> Số phiên bản tăng dần (<code>1, 2, 3...</code>). Trạng thái cuối LED <em>luôn khớp</em> lệnh có <code>ver</code> lớn nhất đã <code>applied</code>.</div>
    <div class="gl-item"><b>• ttl_ms (Time-To-Live):</b> "Hạn sử dụng" (10 s) tính từ lúc Server gửi. Cả Bridge lẫn ESP32 đều kiểm tra để chặn lệnh kẹt mạng.</div>
    <div class="gl-item"><b>• RTT lệnh (Mục 5.3):</b> <code>t_nhận_ack − t_gửi_lệnh</code> trên Server, chỉ tính theo ACK <code>applied</code> <em>đầu tiên</em> (ACK trùng đếm riêng!).</div>
  </div>
</div>

<!-- ==================== CHƯƠNG 4 ==================== -->
<div class="page-break"></div>
<div class="chapter-bar">
  <h2>CHƯƠNG 4 · Quy trình đo 8 bước (F8), tc netem &amp; Mọi chỉ số</h2>
  <span>2 Sơ đồ khối</span>
</div>

<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 6</span> Quy trình tự động 8 bước trong mỗi lượt chạy (<code>run_exp.py</code>)</div>
  <svg viewBox="0 0 760 156" role="img" aria-label="Quy trình 8 bước F8">
    <defs>
      <marker id="sArr" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#475569"/></marker>
    </defs>
    <!-- Row 1 -->
    <rect x="6" y="8" width="170" height="58" rx="8" fill="#ecfdf5" stroke="#059669" stroke-width="1.8"/>
    <text x="91" y="27" text-anchor="middle" font-size="9.8" font-weight="800" fill="#047857">1. Chrony &amp; SNTP</text>
    <text x="91" y="43" text-anchor="middle" font-size="8.6" fill="#0f172a">Sync giờ ESP32 + 10× /time</text>
    <text x="91" y="57" text-anchor="middle" font-size="8.2" fill="#475569">RTT≤20 ms · err≤15 ms</text>
    <line x1="176" y1="37" x2="196" y2="37" stroke="#475569" stroke-width="2" marker-end="url(#sArr)"/>

    <rect x="198" y="8" width="170" height="58" rx="8" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.8"/>
    <text x="283" y="27" text-anchor="middle" font-size="9.8" font-weight="800" fill="#1e40af">2. Tắt Offload</text>
    <text x="283" y="43" text-anchor="middle" font-size="8.6" fill="#0f172a">GRO / GSO / TSO off</text>
    <text x="283" y="57" text-anchor="middle" font-size="8.2" fill="#475569">Mọi khung thật ≤ 1514 B</text>
    <line x1="368" y1="37" x2="388" y2="37" stroke="#475569" stroke-width="2" marker-end="url(#sArr)"/>

    <rect x="390" y="8" width="170" height="58" rx="8" fill="#fef2f2" stroke="#dc2626" stroke-width="1.8"/>
    <text x="475" y="27" text-anchor="middle" font-size="9.8" font-weight="800" fill="#b91c1c">3. tc netem + ifb</text>
    <text x="475" y="43" text-anchor="middle" font-size="8.6" fill="#0f172a">Tạo lỗi 2 chiều + tcpdump</text>
    <text x="475" y="57" text-anchor="middle" font-size="8.2" fill="#475569">Lưu wlan0.pcap &amp; eth0.pcap</text>
    <line x1="560" y1="37" x2="580" y2="37" stroke="#475569" stroke-width="2" marker-end="url(#sArr)"/>

    <rect x="582" y="8" width="170" height="58" rx="8" fill="#fffbeb" stroke="#d97706" stroke-width="1.8"/>
    <text x="667" y="27" text-anchor="middle" font-size="9.8" font-weight="800" fill="#b45309">4. Warm-up (10 s)</text>
    <text x="667" y="43" text-anchor="middle" font-size="8.6" fill="#0f172a">Gửi 10 mẫu làm nóng</text>
    <text x="667" y="57" text-anchor="middle" font-size="8.2" fill="#475569">Mã ...-warmup (loại ra)</text>

    <!-- Turnaround -->
    <path d="M667,66 L667,79 L91,79 L91,89" fill="none" stroke="#475569" stroke-width="1.8" stroke-dasharray="4 3" marker-end="url(#sArr)"/>

    <!-- Row 2 -->
    <rect x="6" y="91" width="170" height="58" rx="8" fill="#dbeafe" stroke="#1b3f6e" stroke-width="2"/>
    <text x="91" y="110" text-anchor="middle" font-size="9.8" font-weight="800" fill="#0f2744">5. Đo 200 mẫu chính</text>
    <text x="91" y="126" text-anchor="middle" font-size="8.6" fill="#0f172a">1 mẫu/s · seq = 1..200</text>
    <text x="91" y="140" text-anchor="middle" font-size="8.2" fill="#475569">Trong khi mạng đang xấu</text>
    <line x1="176" y1="120" x2="196" y2="120" stroke="#475569" stroke-width="2" marker-end="url(#sArr)"/>

    <rect x="198" y="91" width="170" height="58" rx="8" fill="#ecfeff" stroke="#0891b2" stroke-width="1.8"/>
    <text x="283" y="110" text-anchor="middle" font-size="9.8" font-weight="800" fill="#0e7490">6. Drain (120/180 s)</text>
    <text x="283" y="126" text-anchor="middle" font-size="8.6" fill="#0f172a">Chờ xả sạch hàng đợi</text>
    <text x="283" y="140" text-anchor="middle" font-size="8.2" fill="#475569">Xóa netem + check giờ lần 2</text>
    <line x1="368" y1="120" x2="388" y2="120" stroke="#475569" stroke-width="2" marker-end="url(#sArr)"/>

    <rect x="390" y="91" width="170" height="58" rx="8" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1.8"/>
    <text x="475" y="110" text-anchor="middle" font-size="9.8" font-weight="800" fill="#5b21b6">7. Tail (30 s)</text>
    <text x="475" y="126" text-anchor="middle" font-size="8.6" fill="#0f172a">Nghe thêm bắt trùng &amp; late</text>
    <text x="475" y="140" text-anchor="middle" font-size="8.2" fill="#475569">Xuất run.json &amp; esp32_stats</text>
    <line x1="560" y1="120" x2="580" y2="120" stroke="#475569" stroke-width="2" marker-end="url(#sArr)"/>

    <rect x="582" y="91" width="170" height="58" rx="8" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.8"/>
    <text x="667" y="110" text-anchor="middle" font-size="9.8" font-weight="800" fill="#166534">8. Phân tích (analyze)</text>
    <text x="667" y="126" text-anchor="middle" font-size="8.6" fill="#0f172a">Lọc trùng → dedup_csv</text>
    <text x="667" y="140" text-anchor="middle" font-size="8.2" fill="#475569">p50/p95, CDF, Overhead, GP</text>
  </svg>
</div>

<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 7</span> Cơ chế giả lập mạng xấu 2 chiều bằng <code>tc netem</code> + card ảo <code>ifb0 / ifb1</code></div>
  <svg viewBox="0 0 760 154" role="img" aria-label="Cơ chế ifb0 ifb1 hai chiều">
    <defs>
      <marker id="nB" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#1d4ed8"/></marker>
      <marker id="nR" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,1 L6,3.5 L0,6 Z" fill="#dc2626"/></marker>
    </defs>
    <rect x="10" y="34" width="116" height="82" rx="9" fill="#eff6ff" stroke="#1d4ed8" stroke-width="2"/>
    <text x="68" y="70" text-anchor="middle" font-size="11" font-weight="800" fill="#1e3a8a">ESP32-S3</text>
    <text x="68" y="88" text-anchor="middle" font-size="9.2" font-family="Consolas" fill="#475569">10.42.0.99</text>

    <rect x="168" y="10" width="424" height="130" rx="11" fill="#f8fafc" stroke="#0e7490" stroke-width="2"/>
    <text x="380" y="29" text-anchor="middle" font-size="9.1" font-weight="800" fill="#0e7490">RASPBERRY PI — CẦN ifb0 &amp; ifb1 VÌ tc netem CHỈ CHẶN ĐƯỢC CHIỀU RA</text>

    <rect x="184" y="40" width="178" height="38" rx="6" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5"/>
    <text x="273" y="57" text-anchor="middle" font-size="9.6" font-weight="800" fill="#1e40af">wlan0 (egress: chiều RA)</text>
    <text x="273" y="71" text-anchor="middle" font-size="8.4" fill="#334155">Pi → ESP32 (mất 2.04 / ACK)</text>

    <rect x="184" y="86" width="178" height="38" rx="6" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.5" stroke-dasharray="4 3"/>
    <text x="273" y="103" text-anchor="middle" font-size="9.6" font-weight="800" fill="#1e40af">ifb0 (ingress → chuyển RA)</text>
    <text x="273" y="117" text-anchor="middle" font-size="8.4" fill="#334155">ESP32 → Pi (mất gói dữ liệu)</text>

    <rect x="398" y="40" width="178" height="38" rx="6" fill="#fee2e2" stroke="#dc2626" stroke-width="1.5"/>
    <text x="487" y="57" text-anchor="middle" font-size="9.6" font-weight="800" fill="#991b1b">eth0 (egress: chiều RA)</text>
    <text x="487" y="71" text-anchor="middle" font-size="8.4" fill="#334155">Pi → Laptop (mất PUBLISH)</text>

    <rect x="398" y="86" width="178" height="38" rx="6" fill="#fef2f2" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="4 3"/>
    <text x="487" y="103" text-anchor="middle" font-size="9.6" font-weight="800" fill="#991b1b">ifb1 (ingress → chuyển RA)</text>
    <text x="487" y="117" text-anchor="middle" font-size="8.4" fill="#334155">Laptop → Pi (mất PUBACK)</text>

    <rect x="634" y="34" width="116" height="82" rx="9" fill="#fef2f2" stroke="#dc2626" stroke-width="2"/>
    <text x="692" y="70" text-anchor="middle" font-size="11" font-weight="800" fill="#991b1b">Laptop Server</text>
    <text x="692" y="88" text-anchor="middle" font-size="9.2" font-family="Consolas" fill="#475569">.100.2</text>

    <line x1="184" y1="59" x2="128" y2="59" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#nB)"/>
    <line x1="126" y1="105" x2="182" y2="105" stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#nB)"/>
    <line x1="576" y1="59" x2="632" y2="59" stroke="#dc2626" stroke-width="2.2" marker-end="url(#nR)"/>
    <line x1="634" y1="105" x2="578" y2="105" stroke="#dc2626" stroke-width="2.2" marker-end="url(#nR)"/>

    <text x="273" y="135" text-anchor="middle" font-size="8.5" font-weight="800" fill="#1e40af">Dùng cho: E2 (10/20%), E4 (50 ms), E6</text>
    <text x="487" y="135" text-anchor="middle" font-size="8.5" font-weight="800" fill="#991b1b">Dùng cho: E3 (10%), E5b (loss 100%)</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích tất cả thuật ngữ &amp; ký hiệu ngay dưới Sơ đồ khối 6 &amp; 7</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• Chrony &amp; SNTP:</b> <em>Chrony</em> (Pi) là đồng hồ gốc; Laptop đồng bộ NTP, ESP32 đồng bộ <em>SNTP</em> (chu kỳ dài 1 giờ để không nhảy giờ giữa lượt).</div>
    <div class="gl-item"><b>• RTT_min, offset &amp; Sai số bảo thủ:</b> Pi hỏi ESP 10 lần <code>/time</code>, lấy lần nhanh nhất (<code>RTT_min ≤ 20 ms</code>). Sai số = <code>|offset| + RTT_min/2 ≤ 15 ms</code>.</div>
    <div class="gl-item"><b>• Clock step:</b> Hiện tượng đồng hồ bị chỉnh nhảy đột ngột giữa lúc đo → làm trễ bị âm/sai. Kiểm tra bằng biến <code>sntp_sync_count</code> không đổi.</div>
    <div class="gl-item"><b>• Offload (GRO / GSO / TSO):</b> Tính năng card mạng tự gom 3–4 gói nhỏ thành 1 gói ~4000 B (<code>&gt; 1514 B</code>) → phải tắt bằng <code>ethtool -K</code> để tính đúng Overhead!</div>
    <div class="gl-item"><b>• 1514 B (MTU Ethernet):</b> Kích thước tối đa 1 khung Ethernet thật (<code>14 B</code> đầu + <code>1500 B</code> IP). Đã tắt offload thì <code>over_1514 = 0</code>.</div>
    <div class="gl-item"><b>• tc netem:</b> "Máy tạo mưa bão nhân tạo" trong Linux (<code>loss 10%</code>, <code>delay 50ms</code>). Xong mỗi lượt script tự xóa sạch trả về <code>fq_codel</code>.</div>
    <div class="gl-item"><b>• egress / ingress:</b> Nhìn từ Pi: gói <em>đi ra</em> là <code>egress</code>; gói <em>bay vào</em> là <code>ingress</code>.</div>
    <div class="gl-item"><b>• ifb0 / ifb1:</b> 2 card mạng ảo giúp bẻ gói <code>ingress</code> thành <code>egress</code> để áp <code>tc netem</code> được đều cả <strong>2 chiều</strong>.</div>
    <div class="gl-item"><b>• Warm-up / Drain / Tail / late:</b> Chạy nóng 10 s (bỏ), xả kho 120–180 s, nghe thêm 30 s. Mẫu về ở pha <code>Tail</code> là <code>late</code> (tính mất trong cửa sổ, báo riêng).</div>
    <div class="gl-item"><b>• tcpdump &amp; .pcap:</b> "Camera quay lại từng gói tin thật" trên dây thành file <code>.pcap</code> để mở Wireshark soi TCP retrans / MQTT DUP / CoAP retry.</div>
    <div class="gl-item"><b>• p50 / p95 / CDF:</b> Xếp 200 mẫu từ nhanh→chậm: <code>p50</code> = mẫu #100 (trung vị), <code>p95</code> = mẫu #190 (đuôi 5% xấu nhất). <code>CDF</code> vẽ hết 0→100% (càng sát TRÁI càng nhanh, <em>luôn kèm % mất!</em>).</div>
    <div class="gl-item"><b>• Overhead:</b> "Tiền vỏ hộp" = <code>Tổng byte IP trên dây ÷ Tổng byte payload JSON duy nhất</code>. Càng gần <code>1.0</code> càng tiết kiệm pin &amp; băng thông.</div>
    <div class="gl-item"><b>• Goodput (B/s):</b> Tốc độ <em>dữ liệu thật duy nhất</em> đến Server (<code>byte ÷ 200 s</code>), không tính vỏ hộp hay gói gửi lặp.</div>
    <div class="gl-item"><b>• Seed / Shuffle:</b> Xáo trộn ngẫu nhiên thứ tự 5 chế độ mỗi lần lặp (ghi lại số <code>seed</code>) để khử nhiễu Wi-Fi thay đổi theo giờ.</div>
  </div>
</div>

<!-- ==================== CHƯƠNG 5 ==================== -->
<div class="page-break"></div>
<div class="chapter-bar">
  <h2>CHƯƠNG 5 · Kết quả thật E1–E6, 6 câu Mục 6.9 &amp; Vấn đáp nhanh</h2>
  <span>6 Đồ thị thật PNG</span>
</div>

<p class="lead">
  <strong>Tổng kiểm toán 69 lượt thật (25–26/12/2026):</strong> <strong>68/69 lượt hợp lệ trọn vẹn</strong> (<code>clock_valid ≤ 15 ms</code>, <code>boot_consistent</code>, tắt offload <code>over_1514 = 0</code>, lọc trùng <code>dup_after_dedup = 0</code>). Duy nhất <code>E2-L20-A-NON-r1</code> có <code>clock_before = 18.833 ms</code> (nhỉnh 3.8 ms) nên giữ nguyên dữ liệu thô và <strong>loại khỏi thống kê độ trễ</strong>.
</p>

<div class="fig-grid">
  <div class="fig-card">
    <img src="{fig1}" alt="Hình 1 E1 CDF" />
    <div class="fig-cap">Hình 1 · E1 (nền 0% mất): Cả 5 chế độ gần như trùng nhau (p50 = 29–42 ms, p95 = 66–71 ms). Bridge xử lý chỉ mất ~9–10 ms.</div>
  </div>
  <div class="fig-card">
    <img src="{fig2}" alt="Hình 2 E2 vs E3" />
    <div class="fig-cap">Hình 2 · E2 (mất Wi-Fi) vs E3 (mất Uplink): E3 cả 5 chế độ đều 100%! E2-L20: B-Q1 bền nhất (99%), A-CON tràn hàng đợi.</div>
  </div>
</div>

<div class="fig-grid">
  <div class="fig-card">
    <img src="{fig3}" alt="Hình 3 Q6.9.2 A-CON" />
    <div class="fig-cap">Hình 3 · Câu 6.9.2 (E2-L10 A-CON): Có bậc T, 3T, 7T — nhưng <strong>73.7%–95.6%</strong> tổng độ trễ là do chờ hàng đợi NSTART=1!</div>
  </div>
  <div class="fig-card">
    <img src="{fig4}" alt="Hình 4 Overhead" />
    <div class="fig-cap">Hình 4 · Câu 6.9.3 (Overhead): Trên wlan0, A (1.86–1.87×) nhẹ hơn B từ <strong>16%–47%</strong>. Trên eth0, A ngang B-Q1 (~2.6×).</div>
  </div>
</div>

<div class="fig-grid">
  <div class="fig-card">
    <img src="{fig5}" alt="Hình 5 E5a vs E5b" />
    <div class="fig-cap">Hình 5 · Câu 6.9.4 (E5 đứt 60 s): A-CON xả FIFO đúng thứ tự trong ~5–26 s; B-Q1 (Outbox) xả lộn xộn mất ~184–212 s!</div>
  </div>
  <div class="fig-card">
    <img src="{fig6}" alt="Hình 6 E6 Command" />
    <div class="fig-cap">Hình 6 · E6 (Luồng lệnh C): L0 đạt 100/100 (p95=87 ms). L10 bắt 7 duplicate, 8 expired (an toàn 100%), nhưng p95 = 6.39 s &gt; 1 s.</div>
  </div>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích ký hiệu xuất hiện trên 6 đồ thị trên</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• E1, E2-L10/L20, E3-L10, E4-D50:</b> <code>L10/L20</code> = mất gói 10%/20% 2 chiều; <code>D50</code> = trễ 50 ms mỗi chiều (RTT +100 ms).</div>
    <div class="gl-item"><b>• E5a vs E5b:</b> <code>E5a</code> = tắt card <code>ip link set eth0 down</code> (như rút dây mạng); <code>E5b</code> = <code>loss 100%</code> (như router ngoài bị treo).</div>
    <div class="gl-item"><b>• HOL blocking (Head-of-Line):</b> "1 xe chết máy đầu hẻm chặn cả đoàn xe sau" — xảy ra ở <code>A-CON</code> do <code>NSTART = 1</code>.</div>
    <div class="gl-item"><b>• ρ &gt; 1 &amp; dropped_src:</b> Khi tốc độ gửi ra chậm hơn 1 mẫu/s (ở E2-L20), hàng đợi 64 ô trên ESP32 tràn → vứt mẫu ngay tại nguồn (49–79 mẫu).</div>
  </div>
</div>

<h3 class="sec">5.1. "Phao" trả lời ngắn gọn 6 câu hỏi bắt buộc Mục 6.9 (kèm số liệu thật)</h3>
<div class="qa-grid">
  <div class="qa-box">
    <div class="q">Câu 6.9.1 · Luồng B mất gói: TCP retrans hay MQTT DUP=1?</div>
    <div class="a">Đa số là <strong>TCP retransmission</strong> (25–63 lần/lượt, vd Frame <code>#48, #74</code> ở <code>E2-L10-B-Q1-r1/wlan0.pcap</code>). <strong>MQTT DUP=1</strong> (0–12 lần, vd Frame <code>#62→#104→#174</code> cách đúng <code>10 s</code>) chỉ bật khi trễ vượt <code>message_retransmit_timeout = 10 s</code> của <code>esp-mqtt</code>.</div>
  </div>
  <div class="qa-box">
    <div class="q">Câu 6.9.2 · A-CON có bậc T, 3T, 7T không? Hàng đợi chiếm bao nhiêu?</div>
    <div class="a"><strong>CÓ</strong> rõ bậc <code>~T (77 mẫu)</code>, <code>~3T (20 mẫu)</code>, <code>~7T (2 mẫu)</code> trên 600 mẫu E2-L10. Nhưng thủ phạm lớn nhất là <strong>chờ hàng đợi nguồn do NSTART=1</strong> chiếm <strong>73.7% – 95.6%</strong> tổng độ trễ tại ESP32!</div>
  </div>
  <div class="qa-box">
    <div class="q">Câu 6.9.3 · Overhead từng đoạn QoS 0/1/2 so với NON/CON?</div>
    <div class="a">Trên <strong>Wi-Fi (<code>wlan0</code>)</strong>: <code>A-CON (1.86) ≈ A-NON (1.87)</code> nhẹ hơn <strong>16%–47%</strong> so với <code>B-Q0 (2.22), B-Q1 (2.64), B-Q2 (3.51)</code>. Trên <strong>Uplink (<code>eth0</code>)</strong>: Luồng A (~2.6) ngang <code>B-Q1</code> vì Bridge dùng MQTT Q1/TCP.</div>
  </div>
  <div class="qa-box">
    <div class="q">Câu 6.9.4 · E5a vs E5b: ai phát hiện nhanh hơn &amp; ai xả tốt hơn?</div>
    <div class="a">Trên <strong>Broker</strong>: E5a tức thì (<code>0.1–0.4 s</code>), E5b chờ TCP/Keep Alive (<code>18–45 s</code>). Trên <strong>Bridge</strong>: cả hai đều qua Keep Alive (<code>31–57 s</code>). <strong>E5b phục hồi nhanh hơn ~16 s</strong> (không chờ auto-neg cáp). Xả bù: <strong>A-CON đúng thứ tự 5–26 s</strong> &gt;&gt; B-Q1 lộn xộn ~200 s!</div>
  </div>
  <div class="qa-box">
    <div class="q">Câu 6.9.5 · Kết luận hệ thống A/B &amp; Giới hạn so sánh (Mục 6.1)?</div>
    <div class="a"><strong>Giới hạn bắt buộc nêu:</strong> Ta so sánh 2 <em>kiến trúc hệ thống</em> (tách TCP + FIFO vs TCP xuyên NAT), <strong>KHÔNG</strong> kết luận chung "CoAP tốt hơn MQTT". E3 chứng minh Bridge bảo vệ uplink; E2-L20 chứng minh TCP window tránh được nghẽn <code>NSTART=1</code>.</div>
  </div>
  <div class="qa-box">
    <div class="q">Câu 6.9.6 · Chọn cấu hình cho 3 hồ sơ U1, U2, U3 (Mục 6.8)?</div>
    <div class="a"><strong>U1 (giám sát, mất ≤5%):</strong> <code>A-NON</code> (mạng sạch, 1.87×) / <code>A-CON</code> (Wi-Fi mất ≤10%). <strong>U2 (cảnh báo, 0 mất, p95≤3s):</strong> ko cấu hình nào đạt trọn @ Wi-Fi loss 10%; riêng uplink xấu/đứt 60 s chọn <code>A-CON</code>. <strong>U3 (điều khiển):</strong> an toàn 100%, cần giảm <code>ACK_TIMEOUT</code> xuống <code>0.3–0.5 s</code> để p95 ≤ 1 s.</div>
  </div>
</div>

<h3 class="sec">5.2. 10 câu hỏi "xoáy" hay gặp nhất khi vấn đáp &amp; đáp án bỏ túi</h3>
<table class="nice">
  <thead>
    <tr><th style="width:4%">#</th><th style="width:42%">Câu hỏi giảng viên có thể hỏi</th><th style="width:54%">Đáp án ngắn gọn (nói đúng ý ăn điểm ngay!)</th></tr>
  </thead>
  <tbody>
    <tr><td class="c">1</td><td>Sao E3 mất 10% mà <code>A-NON</code> vẫn nhận 200/200?</td><td>Vì <code>A-NON</code> chỉ chạy UDP trên Wi-Fi sạch; còn chặng <code>eth0</code> xấu đã được Bridge bọc bằng <strong>MQTT QoS 1 trên TCP</strong>!</td></tr>
    <tr><td class="c">2</td><td>Mất gói 10% mỗi chiều ở E6 thì xác suất gói bị retry là mấy?</td><td><code>1 − 0.9 × 0.9 = 19%</code> (vượt 5%). Mà 1 lần backoff CoAP đã <code>2–3 s &gt; 1 s</code> → chắc chắn <code>p95 &gt; 1 s</code>!</td></tr>
    <tr><td class="c">3</td><td>Ở <code>E5a</code>, tại sao <code>eth0</code> vẫn có 2 gói trùng tới Logger?</td><td>Do ranh giới mất <code>PUBACK</code> của MQTT QoS 1 lúc đứt/nối lại; sau khi lọc trùng theo khóa <code>(run, dev, boot, seq)</code> còn đúng <strong>0</strong>.</td></tr>
    <tr><td class="c">4</td><td>Dự đoán: nếu đổi sang <code>NSTART = 4</code> thì <code>E2-L20 A-CON</code> ra sao?</td><td>Hết chặn đầu hàng (giảm HOL blocking), tỉ lệ nhận tăng mạnh &amp; hết tràn hàng đợi 64 ô, nhưng có thể mất thứ tự mẫu tới.</td></tr>
    <tr><td class="c">5</td><td>Sao <code>E4-D50</code> làm <code>B-Q2</code> tăng tới 205 ms còn các chế độ khác ~85 ms?</td><td>Vì <code>B-Q2</code> cần <strong>2 vòng RTT</strong> (4 bước bắt tay), cộng thêm 2×100 ms ≈ 200 ms; các chế độ khác chỉ tốn 1 chiều/1 vòng.</td></tr>
    <tr><td class="c">6</td><td>Nếu quên tắt <code>GRO/GSO/TSO</code> thì số liệu nào bị sai?</td><td>Chỉ số <strong>Overhead</strong> bị nhỏ giả tạo do card mạng gộp nhiều gói thành siêu khung <code>&gt; 1514 B</code>, thiếu header IP/TCP.</td></tr>
    <tr><td class="c">7</td><td>Tại sao không dùng lệnh <code>toggle</code> cho đèn LED?</td><td>Vì nếu gửi lặp 2 lần do lag, <code>toggle</code> làm đèn bật rồi tắt ngược. Đặt trạng thái <code>led: 0/1</code> (idempotent) luôn đúng!</td></tr>
    <tr><td class="c">8</td><td>Tại sao biết được ESP32 có bị reset giữa lượt chạy không?</td><td>Nhờ biến <code>boot</code> lưu trong bộ nhớ <strong>NVS</strong> tự tăng +1 mỗi lần reset; so sánh <code>boot_before == boot_after</code> trong <code>run.json</code>.</td></tr>
    <tr><td class="c">9</td><td>Sao Logger phải subscribe <strong>QoS 2</strong>?</td><td>Để chính Logger không bị mất gói do chặng Broker → Logger; phải kiểm tra <code>SUBACK</code> thật sự cấp đúng QoS 2 (F7).</td></tr>
    <tr><td class="c">10</td><td>Thấy <code>boot</code> tự tăng liên tục khi chạy Wi-Fi, nhóm sửa lỗi gì?</td><td>Giải mã <code>addr2line</code> bắt được <strong>brownout</strong> (sụt áp USB khi phát Wi-Fi 20 dBm). Hạ xuống <code>11 dBm</code> + mức 5 → hết hẳn reset!</td></tr>
  </tbody>
</table>

<!-- ==================== CHƯƠNG 6 ==================== -->
<div class="page-break"></div>
<div class="chapter-bar">
  <h2>CHƯƠNG 6 · Thao tác phần cứng &amp; Lệnh quan trọng M3</h2>
  <span>1 Sơ đồ + Lệnh chính</span>
</div>

<div class="diagram-card">
  <div class="diagram-title"><span class="pill">Sơ đồ khối 8</span> Bản đồ 3 cửa sổ vận hành (luôn bật đúng thứ tự 1 → 2 → 3!)</div>
  <svg viewBox="0 0 760 120" role="img" aria-label="Sơ đồ 3 cửa sổ vận hành">
    <defs>
      <marker id="wArr" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,1 L7,4 L0,7 Z" fill="#1b3f6e"/></marker>
    </defs>
    <rect x="8" y="10" width="224" height="98" rx="10" fill="#eff6ff" stroke="#1d4ed8" stroke-width="2"/>
    <rect x="8" y="10" width="224" height="26" rx="9" fill="#1d4ed8"/>
    <text x="120" y="28" text-anchor="middle" font-size="10.5" font-weight="800" fill="#fff">CỬA SỔ 1 · Laptop (PowerShell)</text>
    <text x="120" y="53" text-anchor="middle" font-size="10.2" font-weight="700" fill="#0f172a">Mosquitto Broker (:1883)</text>
    <text x="120" y="70" text-anchor="middle" font-size="8.8" fill="#475569">"Bưu cục trung tâm"</text>
    <text x="120" y="90" text-anchor="middle" font-size="8.5" font-weight="700" fill="#1d4ed8">Bật đầu tiên → để yên chạy nền</text>

    <line x1="232" y1="59" x2="262" y2="59" stroke="#1b3f6e" stroke-width="2.6" marker-end="url(#wArr)"/>

    <rect x="266" y="10" width="224" height="98" rx="10" fill="#eff6ff" stroke="#2563eb" stroke-width="2"/>
    <rect x="266" y="10" width="224" height="26" rx="9" fill="#2563eb"/>
    <text x="378" y="28" text-anchor="middle" font-size="10.5" font-weight="800" fill="#fff">CỬA SỔ 2 · Laptop (PowerShell)</text>
    <text x="378" y="53" text-anchor="middle" font-size="10.2" font-weight="700" fill="#0f172a">Logger F7 (logger.py)</text>
    <text x="378" y="70" text-anchor="middle" font-size="8.8" fill="#475569">"Người ghi sổ raw_logger.csv"</text>
    <text x="378" y="90" text-anchor="middle" font-size="8.5" font-weight="700" fill="#2563eb">Thấy SUBACK QoS=[2] → để yên</text>

    <line x1="490" y1="59" x2="520" y2="59" stroke="#1b3f6e" stroke-width="2.6" marker-end="url(#wArr)"/>

    <rect x="524" y="10" width="228" height="98" rx="10" fill="#f0fdfa" stroke="#0f766e" stroke-width="2"/>
    <rect x="524" y="10" width="228" height="26" rx="9" fill="#0f766e"/>
    <text x="638" y="28" text-anchor="middle" font-size="10.5" font-weight="800" fill="#fff">CỬA SỔ 3 · SSH Raspberry Pi</text>
    <text x="638" y="53" text-anchor="middle" font-size="10.2" font-weight="700" fill="#0f172a">Bridge + run_exp.py</text>
    <text x="638" y="70" text-anchor="middle" font-size="8.8" fill="#475569">"Điều khiển thí nghiệm tự động"</text>
    <text x="638" y="90" text-anchor="middle" font-size="8.5" font-weight="700" fill="#0f766e">Suốt buổi chỉ gõ lệnh ở đây!</text>
  </svg>
</div>

<div class="glossary-box">
  <div class="glossary-head">📖 Giải thích thuật ngữ thao tác ngay dưới Sơ đồ khối 8</div>
  <div class="gl-grid">
    <div class="gl-item"><b>• SSH / SCP:</b> <code>ssh</code> = mở màn hình điều khiển Pi từ xa qua cáp mạng; <code>scp</code> = copy file giữa Laptop và Pi.</div>
    <div class="gl-item"><b>• sudo &amp; nohup:</b> <code>sudo</code> = chạy với quyền quản trị (để bật <code>netem/tcpdump</code>); <code>nohup ... &amp;</code> = chạy ngầm không chết khi rớt SSH.</div>
    <div class="gl-item"><b>• COM3 &amp; idf.py:</b> <code>COM3</code> là tên cổng USB nối ESP32-S3 với Windows; <code>idf.py</code> là lệnh biên dịch/nạp firmware ESP-IDF.</div>
    <div class="gl-item"><b>• QuickEdit Mode:</b> Tính năng PowerShell làm <em>đứng hình chương trình</em> nếu vô tình click chuột vào nền đen (bấm <code>Esc</code> để gỡ!).</div>
  </div>
</div>

<h3 class="sec">Chỉ gồm các câu lệnh QUAN TRỌNG NHẤT (nhìn màu là biết chạy ở máy nào!)</h3>

<div class="cmd-card">
  <div class="cmd-hdr win"><span>A1. Khởi động Mosquitto Broker (Cửa sổ 1)</span><span>💻 LAPTOP WINDOWS</span></div>
  <div class="cmd-body">&amp; "C:\\Program Files\\mosquitto\\mosquitto.exe" -c d:\\IoT_1\\EE4266-G03\\server\\mosquitto.conf -v</div>
  <div class="cmd-note">Chờ thấy <code>mosquitto version 2.1.4 running</code> là để yên (đã bật ghi file <code>server/mosquitto.log</code> cho E5).</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr win"><span>A2. Kiểm tra đồng hồ Server &amp; bật Logger F7 (Cửa sổ 2)</span><span>💻 LAPTOP WINDOWS</span></div>
  <div class="cmd-body">cd d:\\IoT_1\\EE4266-G03
python server\\check_clock.py --ntp-server 192.168.100.1 --samples 10
python server\\logger.py --broker 192.168.100.2 --output server\\demo_raw.csv</div>
  <div class="cmd-note">Xác nhận <code>VALID (HOP LE)</code> và <code>[SUBACK OK] Granted QoS=[2]</code> rồi để yên cửa sổ này.</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr pi"><span>A3. Vào SSH Pi &amp; chạy ngầm Bridge (Cửa sổ 3)</span><span>🍓 RASPBERRY PI</span></div>
  <div class="cmd-body">ssh pi@192.168.100.1
pgrep -af bridge.py || (nohup python3 ~/ee4266/gateway/bridge.py --broker 192.168.100.2 --esp-ip 10.42.0.99 > ~/ee4266/bridge_daemon.log 2>&amp;1 &amp;)</div>
  <div class="cmd-note">Dòng 1 gõ trên PowerShell Laptop để đăng nhập Pi; dòng 2 kiểm tra (hoặc bật) Bridge chạy ngầm.</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr win"><span>B. Tái lập bảng số liệu &amp; 6 đồ thị ngay tại lớp (Mục 7.2)</span><span>💻 LAPTOP WINDOWS</span></div>
  <div class="cmd-body">cd d:\\IoT_1\\EE4266-G03
python analysis\\analyze.py --all experiments --out analysis\\summary_table.csv
python analysis\\generate_m3_charts.py</div>
  <div class="cmd-note">Đọc 100% dữ liệu thô trong <code>experiments/</code> → xuất lại đúng <code>m3_grouped_summary.csv</code> và 6 file PNG trong <code>analysis/plots/</code>!</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr pi"><span>C1. Demo nhanh theo điều kiện giảng viên chỉ định (vd mất gói 15% hoặc E5a)</span><span>🍓 RASPBERRY PI</span></div>
  <div class="cmd-body"># Demo E1 nền (hoặc đổi --mode A-NON / B-Q0 / B-Q1 / B-Q2):
sudo -v &amp;&amp; python3 ~/ee4266/gateway/run_exp.py --exp E1 --mode A-CON --samples 30 --warmup 0 --drain 30 --tail 5 --esp-ip 10.42.0.99
# Demo mất gói 15% hai chiều ngay tại chỗ (giảng viên hay yêu cầu!):
sudo -v &amp;&amp; python3 ~/ee4266/gateway/run_exp.py --exp E1 --mode A-CON --netem-wifi "loss 15%" --samples 30 --warmup 0 --drain 40 --tail 5 --esp-ip 10.42.0.99</div>
  <div class="cmd-note">Script tự sync SNTP, tắt offload, bật <code>tc netem</code> 2 chiều, bắt <code>.pcap</code>, xong tự dọn sạch mạng!</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr win"><span>C2. Demo Luồng lệnh C (4 trạng thái applied / duplicate / stale / expired)</span><span>💻 LAPTOP WINDOWS</span></div>
  <div class="cmd-body">python server\\send_cmd.py --mode demo --log server\\demo_cmd_ack.csv</div>
  <div class="cmd-note">Chạy khi Cửa sổ 1 (Mosquitto) và Bridge trên Pi đang bật; thấy LED trên ESP32 nháy và in đủ cả 4 trạng thái.</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr pi"><span>D. Lệnh cứu hộ (xóa sạch tc netem &amp; bật lại eth0) + kéo dữ liệu về Laptop</span><span>🍓 PI / 💻 LAPTOP</span></div>
  <div class="cmd-body"># Trên Pi — chạy ngay nếu bấm Ctrl+C giữa chừng làm mạng còn lag:
sudo tc qdisc del dev wlan0 root 2&gt;/dev/null; sudo tc qdisc del dev wlan0 ingress 2&gt;/dev/null; sudo tc qdisc del dev ifb0 root 2&gt;/dev/null; sudo tc qdisc del dev eth0 root 2&gt;/dev/null; sudo tc qdisc del dev eth0 ingress 2&gt;/dev/null; sudo tc qdisc del dev ifb1 root 2&gt;/dev/null; sudo ip link set dev eth0 up
# Trên Laptop — kéo toàn bộ thư mục thí nghiệm từ Pi về:
scp -r pi@192.168.100.1:~/ee4266/experiments/* experiments\\</div>
  <div class="cmd-note">Chạy xong lệnh trên Pi, gõ <code>tc qdisc show dev wlan0</code> thấy <code>fq_codel</code> là đã sạch 100%!</div>
</div>

<div class="cmd-card">
  <div class="cmd-hdr ws"><span>E. 4 Display Filter Wireshark "ăn điểm" nhất (mở file .pcap)</span><span>🟣 WIRESHARK</span></div>
  <div class="cmd-body">tcp.analysis.retransmission || mqtt.dupflag == 1   # Câu 6.9.1 (E2-L10-B-Q1-r1/wlan0.pcap: Frame #48, #62, #104)
coap                                               # Câu 6.9.2 (E2-L10-A-CON-r1/wlan0.pcap: backoff 2-3 s, 6-9 s)
mqtt.msgtype == 12 || mqtt.msgtype == 13           # Xem PINGREQ / PINGRESP (Keep Alive 30 s)
frame.len &gt; 1514                                   # Chứng minh đã tắt Offload (phải ra 0 gói!)</div>
  <div class="cmd-note"><strong>Mẹo gộp 2 file:</strong> Mở <code>wlan0.pcap</code> → <code>File → Merge...</code> → chọn <code>eth0.pcap</code> (theo thời gian) rồi lọc <code>coap || mqtt</code> để thấy trọn đường đi qua Gateway. Khi đóng chọn <em>Close without Saving</em> để không sửa file gốc!</div>
</div>

<div class="callout warn">
  <strong>🛠️ Xử lý nhanh 3 lỗi kinh điển khi demo trực tiếp:</strong>
  (1) <strong>Mosquitto/Logger tự nhiên đứng im:</strong> lỡ click vào nền đen (<em>QuickEdit Mode</em>) → bấm phím <strong><code>Esc</code></strong>.
  (2) <strong><code>COM3 error 31</code> / không nạp được:</strong> rút cáp USB ESP32 ra đếm 3 giây rồi cắm lại, nạp với <code>-b 115200</code>.
  (3) <strong>ESP32 không trả lời ping <code>10.42.0.99</code>:</strong> bấm nút <strong><code>RST</code></strong> trên bo mạch và chờ 10 s (firmware đã hạ công suất Wi-Fi xuống <code>11 dBm</code> nên đã hết hẳn lỗi brownout).
</div>

<h3 class="sec">Checklist tự kiểm tra 60 giây trước khi vào phòng vấn đáp M3</h3>
<table class="nice">
  <thead>
    <tr><th style="width:6%">Xong</th><th style="width:44%">Hạng mục cần nhớ / kiểm tra trước giờ chấm</th><th style="width:50%">Mẹo đối chiếu nhanh</th></tr>
  </thead>
  <tbody>
    <tr><td class="c">☐</td><td>Mở sẵn đúng repo Git sạch &amp; file <code>SoTay_OnTap_VanDap_M3</code></td><td>Chạy <code>git status</code> sạch; đã có đủ 69 lượt trong <code>experiments/</code>.</td></tr>
    <tr><td class="c">☐</td><td>Thử chạy lại 2 lệnh mục <strong>B</strong> để chắc chắn tái lập đúng đồ thị</td><td><code>analyze.py --all ...</code> rồi <code>generate_m3_charts.py</code>.</td></tr>
    <tr><td class="c">☐</td><td>Mở sẵn 1 cửa sổ Wireshark với file <code>E2-L10-B-Q1-r1/wlan0.pcap</code></td><td>Lọc <code>tcp.analysis.retransmission || mqtt.dupflag == 1</code> (Frame #48, #62, #104).</td></tr>
    <tr><td class="c">☐</td><td>Nhớ rõ <strong>giới hạn phép so sánh A/B (Mục 6.1)</strong></td><td>So sánh 2 <em>kiến trúc hệ thống</em>, không nói "CoAP luôn tốt hơn MQTT".</td></tr>
    <tr><td class="c">☐</td><td>Nhớ rõ <strong>đánh đổi của U1, U2, U3 (Mục 6.8)</strong></td><td>U1: <code>A-NON/A-CON</code> · U2: <code>A-CON</code> (uplink/E5) · U3: hạ <code>ACK_TIMEOUT</code>.</td></tr>
    <tr><td class="c">☐</td><td>Sau mỗi lần demo <code>tc netem</code>, kiểm tra đã xóa sạch chưa</td><td><code>tc qdisc show dev wlan0</code> phải hiện <code>fq_codel</code>.</td></tr>
  </tbody>
</table>

<div class="callout ok">
  <strong>📌 Lời nhắn cuối trước giờ chấm:</strong> Bạn không cần học thuộc từng dòng số lẻ. Chỉ cần nhớ <strong>5 ý cốt lõi</strong>:
  (1) <em>3 tầng &amp; 3 luồng A/B/C</em> · (2) <em>Bridge chỉ trả 2.04 sau khi cất FIFO 500, chỉ xóa sau PUBACK</em> ·
  (3) <em>ifb0/ifb1 để chặn 2 chiều &amp; tắt Offload để ≤ 1514 B</em> ·
  (4) <em>E2: A-CON kẹt NSTART=1 (74–96% chờ), E3: A-NON vẫn 100%, E5: FIFO thắng Outbox</em> ·
  (5) <em>E6: an toàn 100% nhưng RFC 7252 p95 = 6.39 s &gt; 1 s!</em> Chúc nhóm G03 bảo vệ M3 điểm cao! 🎉
</div>

</body>
</html>
"""


def main() -> None:
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_pdf = os.path.join(root_dir, "docs", "SoTay_OnTap_VanDap_M3_EE4266_G03.pdf")
    os.makedirs(os.path.dirname(out_pdf), exist_ok=True)

    browsers = find_browser()
    if not browsers:
        raise RuntimeError("Khong tim thay Chrome hoac Edge de xuat PDF!")

    html_content = build_html(root_dir)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_content)
        tmp_html = tmp.name

    file_url = pathlib.Path(tmp_html).as_uri()
    last_err = ""
    try:
        for exe in browsers:
            cmd = [
                exe,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={out_pdf}",
                file_url,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if res.returncode == 0 and os.path.isfile(out_pdf) and os.path.getsize(out_pdf) > 50000:
                print(f"DA XUAT SO TAY PDF THANH CONG: {out_pdf} ({os.path.getsize(out_pdf):,} bytes) bang {os.path.basename(exe)}")
                return
            last_err = f"{exe}: rc={res.returncode} stderr={res.stderr[:300]}"
        raise RuntimeError(f"Xuat PDF that bai. {last_err}")
    finally:
        try:
            os.remove(tmp_html)
        except OSError:
            pass


if __name__ == "__main__":
    main()
