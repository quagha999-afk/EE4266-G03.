"""EE4266 - Nhom G03 - Tai lap bang tong hop va 6 do thi bao cao M3 tu du lieu tho.

Chi DOC cac file trong experiments/ (khong sua bat ky file tho nao), xuat:
  - analysis/m3_grouped_summary.csv
  - analysis/plots/fig1_e1_latency_cdf.png
  - analysis/plots/fig2_e2_e3_loss_and_cdf.png
  - analysis/plots/fig3_q2_acon_decomposition.png
  - analysis/plots/fig4_overhead_by_segment.png
  - analysis/plots/fig5_e5_outage_comparison.png
  - analysis/plots/fig6_e6_command_cdf.png

Cach chay:
    python analysis/generate_m3_charts.py
"""

import argparse
import collections
import csv
import datetime
import json
import math
import os
import re
import statistics
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


MODES_ORDER = ["A-CON", "A-NON", "B-Q0", "B-Q1", "B-Q2"]
MODE_COLORS = {
    "A-CON": "#1f77b4",
    "A-NON": "#17becf",
    "B-Q0": "#ff7f0e",
    "B-Q1": "#d62728",
    "B-Q2": "#9467bd",
}
SKIP_DIRS = {"E1-A-CON-r1-20261225_152531"}


def percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil(pct / 100.0 * len(s)) - 1))
    return round(float(s[idx]), 1)


def load_m3_runs(exp_dir: str) -> List[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
    runs: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []
    for name in sorted(os.listdir(exp_dir)):
        if name.startswith("archive_") or name in SKIP_DIRS:
            continue
        d = os.path.join(exp_dir, name)
        rj_path = os.path.join(d, "run.json")
        ms_path = os.path.join(d, "metrics_summary.json")
        if not (os.path.isdir(d) and os.path.isfile(rj_path) and os.path.isfile(ms_path)):
            continue
        with open(rj_path, encoding="utf-8") as f:
            rj = json.load(f)
        with open(ms_path, encoding="utf-8") as f:
            ms = json.load(f)
        runs.append((d, rj, ms))
    return runs


def read_e2e_latencies(run_dir: str) -> List[float]:
    p = os.path.join(run_dir, "dedup_telemetry.csv")
    if not os.path.isfile(p):
        return []
    vals: List[float] = []
    with open(p, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("in_window") in ("1", "True", "true", None, ""):
                try:
                    v = float(r["e2e_ms"])
                    if v >= 0:
                        vals.append(v)
                except (KeyError, ValueError):
                    pass
    return vals


def plot_cdf_curve(ax, values: List[float], label: str, color: str, ls: str = "-", lw: float = 2.0) -> None:
    if not values:
        return
    s = np.sort(np.array(values, dtype=float))
    s = np.maximum(s, 1.0)
    y = np.arange(1, len(s) + 1) / float(len(s))
    ax.plot(s, y, label=label, color=color, linestyle=ls, linewidth=lw)


def write_grouped_summary(runs: List[Tuple[str, Dict[str, Any], Dict[str, Any]]], out_csv: str) -> Dict[Tuple[str, str], Dict[str, Any]]:
    groups: Dict[Tuple[str, str], List[Tuple[str, Dict[str, Any], Dict[str, Any]]]] = collections.defaultdict(list)
    for item in runs:
        _, _, ms = item
        groups[(ms["experiment"], ms["mode"])].append(item)

    table_rows: List[Dict[str, Any]] = []
    summary_map: Dict[Tuple[str, str], Dict[str, Any]] = {}

    for (exp, mode) in sorted(groups.keys()):
        items = groups[(exp, mode)]
        n = len(items)
        mss = [x[2] for x in items]
        valid_mss = [m for m in mss if (m.get("validity") or {}).get("clock_valid")]

        p50_vals = [m["e2e_latency_ms"]["p50"] for m in valid_mss if (m.get("e2e_latency_ms") or {}).get("p50") is not None]
        p95_vals = [m["e2e_latency_ms"]["p95"] for m in valid_mss if (m.get("e2e_latency_ms") or {}).get("p95") is not None]
        max_vals = [m["e2e_latency_ms"]["max"] for m in valid_mss if (m.get("e2e_latency_ms") or {}).get("max") is not None]
        ov_w_vals = [m["overhead_wifi"] for m in mss if m.get("overhead_wifi") is not None]
        ov_u_vals = [m["overhead_up"] for m in mss if m.get("overhead_up") is not None]
        gp_vals = [m["goodput_Bps"] for m in mss if m.get("goodput_Bps") is not None]

        row = {
            "experiment": exp,
            "mode": mode,
            "n_runs": n,
            "clock_valid_runs": len(valid_mss),
            "generated_avg": round(statistics.mean(m.get("generated") or 0 for m in mss), 2),
            "unique_avg": round(statistics.mean(m.get("unique_in_window") or 0 for m in mss), 2),
            "loss_pct_avg": round(statistics.mean(m.get("loss_pct") if m.get("loss_pct") is not None else 0.0 for m in mss), 2),
            "late_total": sum(m.get("late_samples") or 0 for m in mss),
            "dup_logger_total": sum(m.get("dup_to_logger") or 0 for m in mss),
            "dup_after_dedup_total": sum(m.get("dup_after_app_dedup") or 0 for m in mss),
            "dropped_src_avg": round(statistics.mean(((m.get("esp32_counters") or {}).get("dropped_src") or 0) for m in mss), 2),
            "send_fail_avg": round(statistics.mean(((m.get("esp32_counters") or {}).get("send_fail") or 0) for m in mss), 2),
            "max_q_len_max": max(((m.get("esp32_counters") or {}).get("max_q_len") or 0) for m in mss),
            "e2e_p50_ms": round(statistics.mean(p50_vals), 1) if p50_vals else "",
            "e2e_p95_ms": round(statistics.mean(p95_vals), 1) if p95_vals else "",
            "e2e_max_ms": round(statistics.mean(max_vals), 1) if max_vals else "",
            "overhead_wifi_avg": round(statistics.mean(ov_w_vals), 3) if ov_w_vals else "",
            "overhead_up_avg": round(statistics.mean(ov_u_vals), 3) if ov_u_vals else "",
            "goodput_Bps_avg": round(statistics.mean(gp_vals), 2) if gp_vals else "",
        }
        table_rows.append(row)
        summary_map[(exp, mode)] = row

    os.makedirs(os.path.dirname(out_csv) or ".", exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table_rows[0].keys()))
        w.writeheader()
        w.writerows(table_rows)
    return summary_map


def make_fig1_e1_cdf(runs, out_dir: str) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for mode in MODES_ORDER:
        vals: List[float] = []
        for d, _, ms in runs:
            if ms["experiment"] == "E1" and ms["mode"] == mode and ms["validity"]["clock_valid"]:
                vals.extend(read_e2e_latencies(d))
        p50 = percentile(vals, 50)
        p95 = percentile(vals, 95)
        lbl = f"{mode} (loss=0%, p50={p50:.0f} ms, p95={p95:.0f} ms)"
        plot_cdf_curve(ax, vals, lbl, MODE_COLORS[mode])
    ax.set_xlabel("Độ trễ đầu-cuối (ms)")
    ax.set_ylabel("CDF")
    ax.set_title("E1 (Nền 0% mất gói) — CDF độ trễ đầu-cuối (gộp r1–r3, n=600/chế độ)")
    ax.set_xlim(0, 140)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig1_e1_latency_cdf.png"), dpi=160)
    plt.close(fig)


def make_fig2_e2_e3(runs, summary_map, out_dir: str) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8))

    exps = ["E2-L10", "E2-L20", "E3-L10"]
    exp_labels = ["E2-L10\n(Wi-Fi 10%)", "E2-L20\n(Wi-Fi 20%)", "E3-L10\n(Uplink 10%)"]
    x = np.arange(len(exps))
    width = 0.16
    for idx, mode in enumerate(MODES_ORDER):
        recv_pcts = [100.0 - float(summary_map[(e, mode)]["loss_pct_avg"]) for e in exps]
        bars = ax1.bar(x + (idx - 2) * width, recv_pcts, width, label=mode, color=MODE_COLORS[mode])
        for b, v in zip(bars, recv_pcts):
            ax1.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.0f}%", ha="center", va="bottom", fontsize=6.5, rotation=90)
    ax1.axhline(95.0, color="green", linestyle="--", linewidth=1.2, label="Ngưỡng U1 (95%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(exp_labels)
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("Tỉ lệ nhận trong cửa sổ (%)")
    ax1.set_title("Tỉ lệ nhận: E2 (mất Wi-Fi) vs E3 (mất Uplink)")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=7.5, ncol=3, loc="lower left")

    for mode in MODES_ORDER:
        vals: List[float] = []
        for d, _, ms in runs:
            if ms["experiment"] == "E2-L10" and ms["mode"] == mode and ms["validity"]["clock_valid"]:
                vals.extend(read_e2e_latencies(d))
        loss = summary_map[("E2-L10", mode)]["loss_pct_avg"]
        p95 = summary_map[("E2-L10", mode)]["e2e_p95_ms"]
        lbl = f"{mode} (loss={loss:.1f}%, p95={p95:.0f} ms)"
        plot_cdf_curve(ax2, vals, lbl, MODE_COLORS[mode])
    ax2.axvline(3000.0, color="black", linestyle="--", linewidth=1.2, label="Ngưỡng U2 (3000 ms)")
    ax2.set_xscale("log")
    ax2.set_xlim(10, 120000)
    ax2.set_xlabel("Độ trễ đầu-cuối (ms, trục log)")
    ax2.set_ylabel("CDF")
    ax2.set_title("E2-L10 — CDF độ trễ đầu-cuối (kèm tỉ lệ mất trong cửa sổ)")
    ax2.grid(True, which="both", alpha=0.25)
    ax2.legend(fontsize=7.5, loc="lower right")

    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig2_e2_e3_loss_and_cdf.png"), dpi=160)
    plt.close(fig)


def make_fig3_q2_acon(exp_dir: str, out_dir: str) -> None:
    pat_con = re.compile(r"CON seq=(\d+).*?t_gen=(\d+)\s*\|\s*t_start=(\d+)\s*\|\s*t_done=(\d+)")
    bin_names = ["0 retry\n(<1 s)", "1 retry\n(~T: 2–3 s)", "2 retry\n(~3T: 6–9 s)", "3 retry\n(~7T: 14–21 s)", "≥4 retry\n(>22 s)"]
    bin_counts = [0] * 5
    rep_labels: List[str] = []
    wait_pcts: List[float] = []
    tx_pcts: List[float] = []

    acon_runs = sorted(
        n for n in os.listdir(exp_dir) if n.startswith("E2-L10-A-CON-r") and os.path.isfile(os.path.join(exp_dir, n, "esp32_serial.log"))
    )
    for name in acon_runs:
        waits, txs = [], []
        with open(os.path.join(exp_dir, name, "esp32_serial.log"), encoding="utf-8", errors="replace") as f:
            for line in f:
                m = pat_con.search(line)
                if not m:
                    continue
                tg, ts, td = int(m.group(2)), int(m.group(3)), int(m.group(4))
                waits.append(ts - tg)
                tx = td - ts
                txs.append(tx)
                if tx < 1000:
                    bin_counts[0] += 1
                elif tx < 4500:
                    bin_counts[1] += 1
                elif tx < 10500:
                    bin_counts[2] += 1
                elif tx < 22000:
                    bin_counts[3] += 1
                else:
                    bin_counts[4] += 1
        tot = sum(waits) + sum(txs)
        if tot > 0:
            rep = name.split("-")[3]
            rep_labels.append(f"E2-L10 A-CON\n{rep}")
            wait_pcts.append(100.0 * sum(waits) / tot)
            tx_pcts.append(100.0 * sum(txs) / tot)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.6))
    bars = ax1.bar(bin_names, bin_counts, color=["#2ca02c", "#1f77b4", "#ff7f0e", "#d62728", "#7f7f7f"])
    for b, c in zip(bars, bin_counts):
        ax1.text(b.get_x() + b.get_width() / 2, c + 8, str(c), ha="center", va="bottom", fontsize=9)
    ax1.set_ylabel("Số mẫu (gộp 3 lần lặp = 600 mẫu)")
    ax1.set_title("Phân bố thời gian truyền CoAP CON (t_done − t_start)")
    ax1.grid(axis="y", alpha=0.3)

    x = np.arange(len(rep_labels))
    ax2.bar(x, wait_pcts, width=0.55, label="Chờ hàng đợi nguồn (t_start − t_gen, NSTART=1)", color="#d62728")
    ax2.bar(x, tx_pcts, width=0.55, bottom=wait_pcts, label="Truyền CoAP (t_done − t_start)", color="#1f77b4")
    for xi, wp, tp in zip(x, wait_pcts, tx_pcts):
        ax2.text(xi, wp / 2, f"{wp:.1f}%", ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")
        if tp >= 6:
            ax2.text(xi, wp + tp / 2, f"{tp:.1f}%", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(rep_labels)
    ax2.set_ylim(0, 108)
    ax2.set_ylabel("Tỉ trọng tổng độ trễ tại ESP32 (%)")
    ax2.set_title("Câu 6.9.2: Tách trễ chờ hàng đợi vs truyền lại")
    ax2.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, 1.0))
    ax2.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig3_q2_acon_decomposition.png"), dpi=160)
    plt.close(fig)


def make_fig4_overhead(summary_map, out_dir: str) -> None:
    exps = ["E1", "E2-L10", "E2-L20", "E3-L10", "E4-D50"]
    x = np.arange(len(exps))
    width = 0.16

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.2, 6.8), sharex=True)
    for idx, mode in enumerate(MODES_ORDER):
        ov_w = [float(summary_map[(e, mode)]["overhead_wifi_avg"]) for e in exps]
        ov_u = [float(summary_map[(e, mode)]["overhead_up_avg"]) for e in exps]
        b1 = ax1.bar(x + (idx - 2) * width, ov_w, width, label=mode, color=MODE_COLORS[mode])
        b2 = ax2.bar(x + (idx - 2) * width, ov_u, width, label=mode, color=MODE_COLORS[mode])
        for b, v in zip(b1, ov_w):
            ax1.text(b.get_x() + b.get_width() / 2, v + 0.05, f"{v:.2f}", ha="center", va="bottom", fontsize=6.5, rotation=90)
        for b, v in zip(b2, ov_u):
            ax2.text(b.get_x() + b.get_width() / 2, v + 0.05, f"{v:.2f}", ha="center", va="bottom", fontsize=6.5, rotation=90)

    ax1.set_ylabel("Overhead (IP bytes / payload)")
    ax1.set_title("Câu 6.9.3: Overhead trên chặng Wi-Fi (wlan0: ESP32 ↔ Gateway)")
    ax1.set_ylim(0, 4.4)
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(ncol=5, fontsize=8.5, loc="upper left")

    ax2.set_ylabel("Overhead (IP bytes / payload)")
    ax2.set_title("Overhead trên chặng Uplink (eth0: Gateway ↔ Server)")
    ax2.set_ylim(0, 4.4)
    ax2.set_xticks(x)
    ax2.set_xticklabels(exps)
    ax2.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig4_overhead_by_segment.png"), dpi=160)
    plt.close(fig)


def make_fig5_e5(exp_dir: str, out_dir: str) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.8))

    reps = [
        ("E5a-A-CON-r1-20261225_213822", "E5a A-CON r1 (FIFO)", "#1f77b4", "-"),
        ("E5a-B-Q1-r1-20261225_214232", "E5a B-Q1 r1 (Outbox)", "#d62728", "-"),
        ("E5b-A-CON-r1-20261225_221535", "E5b A-CON r1 (FIFO)", "#17becf", "--"),
        ("E5b-B-Q1-r1-20261225_220930", "E5b B-Q1 r1 (Outbox)", "#ff7f0e", "--"),
    ]
    for folder, lbl, color, ls in reps:
        seqs, lats = [], []
        p = os.path.join(exp_dir, folder, "dedup_telemetry.csv")
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                seqs.append(int(r["seq"]))
                lats.append(float(r["e2e_ms"]) / 1000.0)
        order = np.argsort(seqs)
        ax1.plot(np.array(seqs)[order], np.array(lats)[order], label=lbl, color=color, linestyle=ls, linewidth=1.6)
    ax1.axvspan(60, 120, color="gray", alpha=0.18, label="Cửa sổ mất uplink (60–120 s)")
    ax1.set_xlabel("Số thứ tự mẫu (seq)")
    ax1.set_ylabel("Độ trễ đầu-cuối (s)")
    ax1.set_title("E5: Độ trễ theo seq (FIFO của A-CON vs Outbox của B-Q1)")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=7.5, loc="upper left")

    # Right panel: exact average timing from mosquitto.log, bridge_events.csv, raw_logger.csv
    mosq_log = os.path.join(exp_dir, "archive_m3_session_logs", "mosquitto.log")
    mosq_events = []
    if os.path.isfile(mosq_log):
        with open(mosq_log, encoding="utf-8", errors="replace") as f:
            for line in f:
                if any(k in line for k in ("exceeded timeout", "closed its connection")) and ("bridge-g03" in line or "g03-esp32-1" in line):
                    parts = line.strip().split(": ", 1)
                    if len(parts) == 2:
                        try:
                            dt = datetime.datetime.strptime(parts[0], "%Y-%m-%dT%H:%M:%S")
                            mosq_events.append((int(dt.timestamp() * 1000), parts[1]))
                        except Exception:
                            pass

    def avg_e5_metrics(prefix: str, mode: str) -> List[float]:
        bk_det, br_det, first_rec, drain_done = [], [], [], []
        client_key = "bridge-g03" if mode == "A-CON" else "g03-esp32-1"
        for name in sorted(os.listdir(exp_dir)):
            if not name.startswith(f"{prefix}-{mode}-"):
                continue
            d = os.path.join(exp_dir, name)
            rj = json.load(open(os.path.join(d, "run.json"), encoding="utf-8"))
            t0, t1 = rj["t_outage_start_ms"], rj["t_outage_end_ms"]
            # Broker first disconnect
            bks = [(ts - t0) / 1000.0 for ts, msg in mosq_events if client_key in msg and t0 - 2000 <= ts <= t1 + 60000]
            if bks:
                bk_det.append(max(0.0, bks[0]))
            # Bridge first disconnect
            be = os.path.join(d, "bridge_events.csv")
            if os.path.isfile(be):
                with open(be, encoding="utf-8") as f:
                    for r in csv.DictReader(f):
                        if r["event"] == "MQTT_DISCONNECT":
                            br_det.append((int(r["t_ms"]) - t0) / 1000.0)
                            break
            # First sample & backlog drained after restore
            recvs = []
            with open(os.path.join(d, "raw_logger.csv"), encoding="utf-8") as f:
                rdr = csv.DictReader(f)
                t_col = rdr.fieldnames[0]
                for r in rdr:
                    if "/sensor/" not in r.get("topic", ""):
                        continue
                    p = json.loads(r["payload"])
                    if p.get("run") == name:
                        recvs.append((int(r[t_col]), int(p["seq"])))
            after = [x for x in recvs if x[0] > t1]
            if after:
                first_rec.append((after[0][0] - t1) / 1000.0)
            bl = [x for x in after if x[1] <= 125]
            if bl:
                drain_done.append((bl[-1][0] - t1) / 1000.0)
        return [
            statistics.mean(bk_det) if bk_det else 0.0,
            statistics.mean(br_det) if br_det else 0.0,
            statistics.mean(first_rec) if first_rec else 0.0,
            statistics.mean(drain_done) if drain_done else 0.0,
        ]

    cats = ["Broker\nphát hiện đứt\n(sau t_outage)", "Bridge\nphát hiện đứt\n(sau t_outage)", "Mẫu đầu tiên\ntới Server\n(sau khôi phục)", "Xả xong\ntồn đọng ≤125\n(sau khôi phục)"]
    vals_e5a_a = avg_e5_metrics("E5a", "A-CON")
    vals_e5b_a = avg_e5_metrics("E5b", "A-CON")
    vals_e5a_b = avg_e5_metrics("E5a", "B-Q1")
    vals_e5b_b = avg_e5_metrics("E5b", "B-Q1")

    x = np.arange(len(cats))
    w = 0.2
    series = [
        (vals_e5a_a, "E5a A-CON", "#1f77b4"),
        (vals_e5b_a, "E5b A-CON", "#17becf"),
        (vals_e5a_b, "E5a B-Q1", "#d62728"),
        (vals_e5b_b, "E5b B-Q1", "#ff7f0e"),
    ]
    for i, (arr, lbl, col) in enumerate(series):
        bars = ax2.bar(x + (i - 1.5) * w, arr, w, label=lbl, color=col)
        for b, v in zip(bars, arr):
            ax2.text(b.get_x() + b.get_width() / 2, v + 3, f"{v:.1f}s", ha="center", va="bottom", fontsize=6.5, rotation=90)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontsize=8)
    ax2.set_ylabel("Thời gian trung bình (s, r1–r3)")
    ax2.set_title("Câu 6.9.4: Phát hiện mất mạng & Phục hồi (E5a vs E5b)")
    ax2.set_ylim(0, 245)
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(fontsize=7.5, loc="upper left")

    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig5_e5_outage_comparison.png"), dpi=160)
    plt.close(fig)


def make_fig6_e6(exp_dir: str, out_dir: str) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.5))
    status_data = {}

    for prefix, lbl, color in [
        ("E6-L0-C-", "E6-L0 (0% mất gói)", "#2ca02c"),
        ("E6-L10-C-", "E6-L10 (10% mất gói Wi-Fi)", "#d62728"),
    ]:
        matches = [n for n in sorted(os.listdir(exp_dir)) if n.startswith(prefix)]
        if not matches:
            continue
        p = os.path.join(exp_dir, matches[0], "cmd_ack_log.csv")
        rtts = []
        cnt = collections.Counter()
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cnt[r["status"]] += 1
                if r["status"] == "applied" and r.get("is_dup_ack") == "0" and r.get("rtt_ms"):
                    rtts.append(float(r["rtt_ms"]))
        p50 = percentile(rtts, 50)
        p95 = percentile(rtts, 95)
        plot_cdf_curve(ax1, rtts, f"{lbl}\n(applied={cnt['applied']}, p50={p50:.0f} ms, p95={p95:.0f} ms)", color)
        status_data[lbl] = cnt

    ax1.axvline(1000.0, color="black", linestyle="--", linewidth=1.2, label="Ngưỡng U3 (1000 ms)")
    ax1.set_xscale("log")
    ax1.set_xlim(20, 15000)
    ax1.set_xlabel("Độ trễ lệnh đầu-cuối (ms, trục log)")
    ax1.set_ylabel("CDF")
    ax1.set_title("E6 (Luồng lệnh C): CDF độ trễ ACK đầu tiên")
    ax1.grid(True, which="both", alpha=0.25)
    ax1.legend(fontsize=8, loc="lower right")

    statuses = ["applied", "duplicate", "stale", "expired"]
    x = np.arange(len(statuses))
    w = 0.35
    for i, (lbl, col) in enumerate([("E6-L0 (0% mất gói)", "#2ca02c"), ("E6-L10 (10% mất gói Wi-Fi)", "#d62728")]):
        cnt = status_data.get(lbl, {})
        vals = [cnt.get(s, 0) for s in statuses]
        bars = ax2.bar(x + (i - 0.5) * w, vals, w, label=lbl, color=col)
        for b, v in zip(bars, vals):
            ax2.text(b.get_x() + b.get_width() / 2, v + 1.5, str(v), ha="center", va="bottom", fontsize=8.5)
    ax2.set_xticks(x)
    ax2.set_xticklabels(statuses)
    ax2.set_ylim(0, 118)
    ax2.set_ylabel("Số bản tin ACK")
    ax2.set_title("Phân loại kết quả thực thi lệnh (100 lệnh/kịch bản)")
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig6_e6_command_cdf.png"), dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="EE4266 Sinh bang tong hop & 6 do thi M3")
    parser.add_argument("--exp-dir", default="experiments", help="Thu muc chua 69 luot chay M3")
    parser.add_argument("--out-dir", default="analysis/plots", help="Thu muc luu 6 do thi PNG")
    parser.add_argument("--summary-csv", default="analysis/m3_grouped_summary.csv", help="Bang tong hop theo (exp, mode)")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    runs = load_m3_runs(args.exp_dir)
    print(f"Da nap {len(runs)} luot chay M3 tu {args.exp_dir}")
    summary_map = write_grouped_summary(runs, args.summary_csv)
    print(f"Da ghi bang tong hop: {args.summary_csv}")

    make_fig1_e1_cdf(runs, args.out_dir)
    make_fig2_e2_e3(runs, summary_map, args.out_dir)
    make_fig3_q2_acon(args.exp_dir, args.out_dir)
    make_fig4_overhead(summary_map, args.out_dir)
    make_fig5_e5(args.exp_dir, args.out_dir)
    make_fig6_e6(args.exp_dir, args.out_dir)
    print(f"Da sinh 6 do thi M3 tai: {args.out_dir}")


if __name__ == "__main__":
    main()
