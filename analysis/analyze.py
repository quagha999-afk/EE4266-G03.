"""EE4266 - Nhom G03 - Phan tich du lieu thuc nghiem (F7 & Muc 6.6).

Chi DOC file du lieu tho (.csv, .log, .json, .pcap), KHONG sua bat ky file tho nao.
Xuat tap du lieu loai trung rieng `dedup_telemetry.csv` va `metrics_summary.json`.

Vi du:
    python analysis/analyze.py --run-dir experiments/E1-A-CON-r1-...
    python analysis/analyze.py --all experiments --out analysis/summary_table.csv
"""

import argparse
import csv
import json
import math
import os
import re
import struct
from typing import Any, Dict, List, Optional, Tuple


def percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil(pct / 100.0 * len(s)) - 1))
    return round(float(s[idx]), 3)


def calc_stats(values: List[float]) -> Dict[str, Any]:
    if not values:
        return {"count": 0, "min": None, "p50": None, "p95": None, "max": None, "neg_count": 0}
    return {
        "count": len(values),
        "min": round(float(min(values)), 3),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "max": round(float(max(values)), 3),
        "neg_count": sum(1 for v in values if v < 0),
    }


def calc_pcap_ip_bytes(
    pcap_path: str,
    proto: Optional[int] = None,
    port: Optional[int] = None,
    t_start_ms: Optional[int] = None,
    t_end_ms: Optional[int] = None,
) -> Dict[str, Any]:
    """Doc file libpcap thuan Python, tinh tong byte tang IP (ip.len) dung Muc 6.6."""
    if not os.path.exists(pcap_path):
        return {"exists": False, "ip_bytes": 0, "packets": 0, "max_frame_len": 0, "over_1514": 0}

    ip_bytes = 0
    packets = 0
    max_frame_len = 0
    over_1514 = 0

    with open(pcap_path, "rb") as f:
        hdr = f.read(24)
        if len(hdr) < 24:
            return {"exists": True, "ip_bytes": 0, "packets": 0, "max_frame_len": 0, "over_1514": 0}
        magic_le = struct.unpack("<I", hdr[:4])[0]
        if magic_le in (0xA1B2C3D4, 0xA1B23C4D):
            endian = "<"
            nano = (magic_le == 0xA1B23C4D)
        else:
            magic_be = struct.unpack(">I", hdr[:4])[0]
            endian = ">"
            nano = (magic_be == 0xA1B23C4D)

        while True:
            ph = f.read(16)
            if len(ph) < 16:
                break
            ts_s, ts_u, incl_len, orig_len = struct.unpack(endian + "IIII", ph)
            pkt = f.read(incl_len)
            ts_ms = ts_s * 1000.0 + ts_u / (1e6 if nano else 1e3)
            if t_start_ms is not None and ts_ms < t_start_ms:
                continue
            if t_end_ms is not None and ts_ms > t_end_ms:
                continue

            if orig_len > max_frame_len:
                max_frame_len = orig_len
            if orig_len > 1514:
                over_1514 += 1

            if len(pkt) < 14:
                continue
            offset = 14
            eth_type = struct.unpack("!H", pkt[12:14])[0]
            if eth_type == 0x8100 and len(pkt) >= 18:
                eth_type = struct.unpack("!H", pkt[16:18])[0]
                offset = 18
            if eth_type != 0x0800 or len(pkt) < offset + 20:
                continue

            ihl = (pkt[offset] & 0x0F) * 4
            ip_total_len = struct.unpack("!H", pkt[offset + 2 : offset + 4])[0]
            ip_proto = pkt[offset + 9]

            if proto is not None and ip_proto != proto:
                continue
            if port is not None and ip_proto in (6, 17):
                l4_off = offset + ihl
                if len(pkt) < l4_off + 4:
                    continue
                sp, dp = struct.unpack("!HH", pkt[l4_off : l4_off + 4])
                if sp != port and dp != port:
                    continue

            ip_bytes += ip_total_len
            packets += 1

    return {
        "exists": True,
        "ip_bytes": ip_bytes,
        "packets": packets,
        "max_frame_len": max_frame_len,
        "over_1514": over_1514,
    }


def deduplicate_logger_rows(
    raw_csv_path: str,
    run_id: str,
    t_win_start: int,
    t_win_end: int,
    t_tail_end: int,
    out_dedup_csv: str,
) -> Dict[str, Any]:
    """Loc trung theo khoa (run, dev, boot, seq), tach in-window vs late, xuat file rieng (F7)."""
    if not os.path.exists(raw_csv_path):
        return {"exists": False}

    seen_in_win = set()
    seen_late = set()
    dedup_rows: List[List[Any]] = []
    e2e_latencies: List[float] = []
    payload_bytes_unique = 0
    raw_in_win = 0
    dup_to_logger = 0
    dup_flag_count = 0
    boots = set()
    first_recv_ms: Optional[int] = None
    last_recv_ms: Optional[int] = None

    with open(raw_csv_path, encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for r in reader:
            topic = r.get("topic", "")
            if "/sensor/" not in topic:
                continue
            payload_str = r.get("payload", "")
            try:
                p = json.loads(payload_str)
            except json.JSONDecodeError:
                continue
            if p.get("run") != run_id:
                continue

            t_recv = int(r["t_recv_ms"])
            dup_flag = int(r.get("dup", 0))
            key = (str(p.get("run")), str(p.get("dev")), int(p.get("boot", -1)), int(p.get("seq", -1)))
            ts_gen = int(p.get("ts", 0))

            if t_win_start <= t_recv <= t_win_end:
                raw_in_win += 1
                if dup_flag == 1:
                    dup_flag_count += 1
                if key in seen_in_win:
                    dup_to_logger += 1
                    continue
                seen_in_win.add(key)
                boots.add(key[2])
                e2e_latencies.append(float(t_recv - ts_gen))
                payload_bytes_unique += len(payload_str.encode("utf-8"))
                if first_recv_ms is None or t_recv < first_recv_ms:
                    first_recv_ms = t_recv
                if last_recv_ms is None or t_recv > last_recv_ms:
                    last_recv_ms = t_recv
                dedup_rows.append([
                    t_recv, key[0], key[1], key[2], key[3], ts_gen, t_recv - ts_gen,
                    r.get("qos", ""), dup_flag, r.get("retain", ""), payload_str,
                ])
            elif t_win_end < t_recv <= t_tail_end:
                if key not in seen_in_win and key not in seen_late:
                    seen_late.add(key)

    # Kiem chung sau khi loai trung khong con trung lap nao
    check_keys = [(row[1], row[2], row[3], row[4]) for row in dedup_rows]
    dup_after_dedup = len(check_keys) - len(set(check_keys))

    parent = os.path.dirname(out_dedup_csv)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_dedup_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_recv_ms", "run", "dev", "boot", "seq", "ts_gen_ms", "e2e_ms", "qos", "dup", "retain", "payload"])
        w.writerows(dedup_rows)

    return {
        "exists": True,
        "raw_in_window": raw_in_win,
        "unique_in_window": len(seen_in_win),
        "late_samples": len(seen_late),
        "dup_to_logger": dup_to_logger,
        "dup_flag_count": dup_flag_count,
        "dup_after_app_dedup": dup_after_dedup,
        "payload_bytes_unique": payload_bytes_unique,
        "boots": sorted(boots),
        "e2e_latency_ms": calc_stats(e2e_latencies),
        "first_recv_ms": first_recv_ms,
        "last_recv_ms": last_recv_ms,
        "raw_e2e_list": e2e_latencies,
        "dedup_file": out_dedup_csv,
    }


def parse_serial_wait_times(serial_path: str) -> Dict[str, Any]:
    if not os.path.exists(serial_path):
        return {"exists": False, "src_wait_ms": calc_stats([])}
    waits: List[float] = []
    ok_last = fail_last = None
    with open(serial_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "WARMUP" in line:
                continue
            m = re.search(r"t_gen=(\d+)\s*\|\s*t_start=(\d+)", line)
            if m:
                waits.append(float(int(m.group(2)) - int(m.group(1))))
            m_ok = re.search(r"ok=(\d+)\s+fail=(\d+)", line)
            if m_ok:
                ok_last, fail_last = int(m_ok.group(1)), int(m_ok.group(2))
    return {
        "exists": True,
        "src_wait_ms": calc_stats(waits),
        "last_send_ok": ok_last,
        "last_send_fail": fail_last,
    }


def parse_bridge_log(bridge_csv_path: str, run_id: str) -> Dict[str, Any]:
    if not os.path.exists(bridge_csv_path):
        return {"exists": False, "bridge_proc_ms": calc_stats([]), "max_q_len": None}
    procs: List[float] = []
    max_q = 0
    prefix = f"{run_id}:"
    with open(bridge_csv_path, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            if not r.get("key", "").startswith(prefix):
                continue
            procs.append(float(int(r["t_puback"]) - int(r["t_accept"])))
            ql = int(r.get("q_len", 0))
            if ql > max_q:
                max_q = ql
    return {
        "exists": True,
        "rows_for_run": len(procs),
        "bridge_proc_ms": calc_stats(procs),
        "max_q_len": max_q,
    }


def analyze_run_dir(run_dir: str, plot: bool = False) -> Dict[str, Any]:
    run_json_path = os.path.join(run_dir, "run.json")
    with open(run_json_path, encoding="utf-8") as f:
        meta = json.load(f)

    run_id = meta["run_id"]
    mode = meta.get("mode", "A-CON")
    samples_target = int(meta.get("samples_target", 200))
    interval_s = float(meta.get("interval_s", 1.0))
    t_win_start = int(meta.get("t_window_start_ms", meta.get("t_start_ms", 0)))
    t_win_end = int(meta.get("t_window_end_ms", meta.get("t_end_ms", 0)))
    t_tail_end = int(meta.get("t_tail_end_ms", t_win_end + 30000))

    stats_path = os.path.join(run_dir, "esp32_stats.json")
    esp_stats: Dict[str, Any] = {}
    if os.path.exists(stats_path):
        with open(stats_path, encoding="utf-8") as f:
            esp_stats = json.load(f)
    serial_info = parse_serial_wait_times(os.path.join(run_dir, "esp32_serial.log"))
    bridge_info = parse_bridge_log(os.path.join(run_dir, "bridge_log.csv"), run_id)

    dedup_csv = os.path.join(run_dir, "dedup_telemetry.csv")
    logger_info = deduplicate_logger_rows(
        os.path.join(run_dir, "raw_logger.csv"),
        run_id=run_id,
        t_win_start=t_win_start,
        t_win_end=t_win_end,
        t_tail_end=t_tail_end,
        out_dedup_csv=dedup_csv,
    )

    generated = esp_stats.get("generated")
    if generated is None and logger_info.get("exists"):
        generated = samples_target

    unique_cnt = logger_info.get("unique_in_window", 0)
    payload_bytes = logger_info.get("payload_bytes_unique", 0)

    gen_ratio = round(generated / samples_target, 4) if (generated is not None and samples_target > 0) else None
    delivery_ratio = round(unique_cnt / generated, 4) if (generated and generated > 0) else None
    loss_pct = round((1.0 - delivery_ratio) * 100.0, 2) if delivery_ratio is not None else None
    goodput_Bps = round(payload_bytes / (samples_target * interval_s), 3) if (samples_target * interval_s) > 0 else None

    completion_time_s = None
    if logger_info.get("first_recv_ms") is not None and logger_info.get("last_recv_ms") is not None:
        completion_time_s = round((logger_info["last_recv_ms"] - logger_info["first_recv_ms"]) / 1000.0, 3)

    if_wifi = meta.get("interfaces", {}).get("wifi", "wlan0")
    if_up = meta.get("interfaces", {}).get("up", "eth0")
    wifi_proto, wifi_port = (17, 5683) if mode.startswith("A-") else (6, 1883)
    pcap_wifi = calc_pcap_ip_bytes(os.path.join(run_dir, f"{if_wifi}.pcap"), proto=wifi_proto, port=wifi_port, t_start_ms=t_win_start, t_end_ms=t_win_end)
    pcap_up = calc_pcap_ip_bytes(os.path.join(run_dir, f"{if_up}.pcap"), proto=6, port=1883, t_start_ms=t_win_start, t_end_ms=t_win_end)

    overhead_wifi = round(pcap_wifi["ip_bytes"] / payload_bytes, 4) if payload_bytes > 0 else None
    overhead_up = round(pcap_up["ip_bytes"] / payload_bytes, 4) if payload_bytes > 0 else None

    boots = logger_info.get("boots", [])
    boot_consistent = (len(boots) <= 1) and (not meta.get("boot_changed", False))
    clock_valid = meta.get("clock_check", {}).get("valid")
    offload_map = meta.get("offload_disabled", {})
    offload_ok = all(offload_map.values()) if offload_map else None
    max_frame_le_1514 = (pcap_wifi["over_1514"] == 0 and pcap_up["over_1514"] == 0)

    e2e_list = logger_info.pop("raw_e2e_list", [])
    summary = {
        "run_id": run_id,
        "experiment": meta.get("experiment"),
        "mode": mode,
        "samples_target": samples_target,
        "generated": generated,
        "gen_ratio": gen_ratio,
        "unique_in_window": unique_cnt,
        "delivery_ratio": delivery_ratio,
        "loss_pct": loss_pct,
        "late_samples": logger_info.get("late_samples", 0),
        "dup_to_logger": logger_info.get("dup_to_logger", 0),
        "dup_flag_count": logger_info.get("dup_flag_count", 0),
        "dup_after_app_dedup": logger_info.get("dup_after_app_dedup", 0),
        "e2e_latency_ms": logger_info.get("e2e_latency_ms"),
        "src_wait_ms": serial_info.get("src_wait_ms"),
        "bridge_proc_ms": bridge_info.get("bridge_proc_ms"),
        "bridge_max_q_len": bridge_info.get("max_q_len"),
        "payload_bytes_unique": payload_bytes,
        "goodput_Bps": goodput_Bps,
        "completion_time_s": completion_time_s,
        "pcap_wifi": pcap_wifi,
        "pcap_up": pcap_up,
        "overhead_wifi": overhead_wifi,
        "overhead_up": overhead_up,
        "esp32_counters": {
            k: esp_stats.get(k) for k in ("generated", "enqueued", "dropped_src", "send_ok", "send_fail", "max_q_len")
        },
        "validity": {
            "boot_consistent": boot_consistent,
            "clock_valid": clock_valid,
            "offload_ok": offload_ok,
            "max_frame_le_1514": max_frame_le_1514,
        },
    }

    out_json = os.path.join(run_dir, "metrics_summary.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    if plot and e2e_list:
        _plot_cdf(e2e_list, run_id, os.path.join(run_dir, "e2e_cdf.png"))

    return summary


def _plot_cdf(values: List[float], title: str, out_png: str) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("[WARN] Chua cai matplotlib, bo qua ve CDF.", flush=True)
        return
    s = sorted(values)
    ys = [(i + 1) / len(s) for i in range(len(s))]
    plt.figure(figsize=(6, 4))
    plt.plot(s, ys)
    plt.xlabel("Do tre dau-cuoi (ms)")
    plt.ylabel("CDF")
    plt.title(title)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_png, dpi=150)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="EE4266 Phan tich du lieu thuc nghiem (F7 & Muc 6.6)")
    parser.add_argument("--run-dir", default="", help="Phan tich 1 thu muc luot chay")
    parser.add_argument("--all", default="", help="Quet tat ca luot chay trong thu muc experiments/")
    parser.add_argument("--out", default="analysis/summary_table.csv", help="File CSV tong hop khi dung --all")
    parser.add_argument("--plot", action="store_true", help="Ve do thi CDF do tre dau-cuoi")
    args = parser.parse_args()

    if args.run_dir:
        res = analyze_run_dir(args.run_dir, plot=args.plot)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if args.all:
        rows = []
        for name in sorted(os.listdir(args.all)):
            if name.startswith("archive_"):
                continue
            d = os.path.join(args.all, name)
            if os.path.isdir(d) and os.path.exists(os.path.join(d, "run.json")):
                res = analyze_run_dir(d, plot=args.plot)
                e2e = res.get("e2e_latency_ms") or {}
                rows.append({
                    "run_id": res["run_id"],
                    "exp": res["experiment"],
                    "mode": res["mode"],
                    "generated": res["generated"],
                    "unique": res["unique_in_window"],
                    "loss_pct": res["loss_pct"],
                    "late": res["late_samples"],
                    "dup_logger": res["dup_to_logger"],
                    "dup_after_dedup": res["dup_after_app_dedup"],
                    "e2e_p50_ms": e2e.get("p50"),
                    "e2e_p95_ms": e2e.get("p95"),
                    "e2e_max_ms": e2e.get("max"),
                    "overhead_wifi": res["overhead_wifi"],
                    "overhead_up": res["overhead_up"],
                    "goodput_Bps": res["goodput_Bps"],
                    "clock_valid": res["validity"]["clock_valid"],
                    "boot_ok": res["validity"]["boot_consistent"],
                })
        if rows:
            parent = os.path.dirname(args.out)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(args.out, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
            print(f"Da tong hop {len(rows)} luot chay vao: {args.out}")
        else:
            print(f"Khong tim thay thu muc luot chay nao (tru archive_*) trong {args.all}")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
