"""EE4266 - Nhom G03 - Script tu dong thi nghiem F8 cho E1-E6 (Muc 6.2-6.7 & Phu luc B).

Vi du chay tren Raspberry Pi Gateway:
    python3 gateway/run_exp.py --exp E1 --mode A-CON
    python3 gateway/run_exp.py --exp E2-L10 --modes A-CON,A-NON,B-Q0,B-Q1,B-Q2 --shuffle --seed 42
    python3 gateway/run_exp.py --exp E5a --mode A-CON
"""

import argparse
import asyncio
import datetime
import json
import os
import random
import re
import signal
import subprocess
import time
from typing import Any, Dict, List, Optional

EXP_PRESETS: Dict[str, Dict[str, Any]] = {
    "E1":     {"netem_wifi": "",           "netem_up": "",         "e5_mode": "",        "drain_s": 120},
    "E2-L10": {"netem_wifi": "loss 10%",   "netem_up": "",         "e5_mode": "",        "drain_s": 120},
    "E2-L20": {"netem_wifi": "loss 20%",   "netem_up": "",         "e5_mode": "",        "drain_s": 120},
    "E3-L10": {"netem_wifi": "",           "netem_up": "loss 10%", "e5_mode": "",        "drain_s": 120},
    "E4-D50": {"netem_wifi": "delay 50ms", "netem_up": "",         "e5_mode": "",        "drain_s": 120},
    "E5a":    {"netem_wifi": "",           "netem_up": "",         "e5_mode": "down",    "drain_s": 180},
    "E5b":    {"netem_wifi": "",           "netem_up": "",         "e5_mode": "loss100", "drain_s": 180},
    "E6-L0":  {"netem_wifi": "",           "netem_up": "",         "e5_mode": "",        "drain_s": 30},
    "E6-L10": {"netem_wifi": "loss 10%",   "netem_up": "",         "e5_mode": "",        "drain_s": 30},
}


def now_ms() -> int:
    return int(time.time() * 1000)


def shuffle_modes(modes: List[str], seed: int) -> List[str]:
    out = list(modes)
    random.Random(seed).shuffle(out)
    return out


def build_netem_commands(
    if_wifi: str = "wlan0",
    if_up: str = "eth0",
    netem_wifi: str = "",
    netem_up: str = "",
    e5_mode: str = "",
) -> Dict[str, Any]:
    """Sinh day du lenh tc netem 2 chieu qua ifb0 (wifi) va ifb1 (uplink) theo Phu luc B."""
    wifi_p = netem_wifi.strip()
    up_p = netem_up.strip()
    apply_cmds: List[str] = []
    outage_start: List[str] = []
    outage_end: List[str] = []

    need_ifb = bool(wifi_p or up_p or e5_mode == "loss100")
    if need_ifb:
        apply_cmds.append("sudo modprobe ifb numifbs=2")

    if wifi_p:
        apply_cmds.extend([
            "sudo ip link set dev ifb0 up",
            f"sudo tc qdisc replace dev {if_wifi} root netem {wifi_p}",
            f"sudo tc qdisc del dev {if_wifi} ingress || true",
            f"sudo tc qdisc add dev {if_wifi} handle ffff: ingress",
            f"sudo tc filter add dev {if_wifi} parent ffff: matchall action mirred egress redirect dev ifb0",
            f"sudo tc qdisc replace dev ifb0 root netem {wifi_p}",
        ])

    if up_p:
        apply_cmds.extend([
            "sudo ip link set dev ifb1 up",
            f"sudo tc qdisc replace dev {if_up} root netem {up_p}",
            f"sudo tc qdisc del dev {if_up} ingress || true",
            f"sudo tc qdisc add dev {if_up} handle ffff: ingress",
            f"sudo tc filter add dev {if_up} parent ffff: matchall action mirred egress redirect dev ifb1",
            f"sudo tc qdisc replace dev ifb1 root netem {up_p}",
        ])

    if e5_mode == "down":
        outage_start = [f"sudo ip link set dev {if_up} down"]
        outage_end = [f"sudo ip link set dev {if_up} up"]
    elif e5_mode == "loss100":
        outage_start = [
            "sudo ip link set dev ifb1 up",
            f"sudo tc qdisc replace dev {if_up} root netem loss 100%",
            f"sudo tc qdisc del dev {if_up} ingress || true",
            f"sudo tc qdisc add dev {if_up} handle ffff: ingress",
            f"sudo tc filter add dev {if_up} parent ffff: matchall action mirred egress redirect dev ifb1",
            "sudo tc qdisc replace dev ifb1 root netem loss 100%",
        ]
        outage_end = [
            f"sudo tc qdisc del dev {if_up} root || true",
            f"sudo tc qdisc del dev {if_up} ingress || true",
            "sudo tc qdisc del dev ifb1 root || true",
        ]

    cleanup_cmds = [
        f"sudo tc qdisc del dev {if_wifi} root || true",
        f"sudo tc qdisc del dev {if_wifi} ingress || true",
        "sudo tc qdisc del dev ifb0 root || true",
        f"sudo tc qdisc del dev {if_up} root || true",
        f"sudo tc qdisc del dev {if_up} ingress || true",
        "sudo tc qdisc del dev ifb1 root || true",
        f"sudo ip link set dev {if_up} up || true",
    ]

    meta = {
        if_wifi: {
            "egress": wifi_p or "none",
            "ingress": wifi_p or "none",
        },
        if_up: {
            "egress": up_p or (f"e5:{e5_mode}" if e5_mode else "none"),
            "ingress": up_p or (f"e5:{e5_mode}" if e5_mode else "none"),
        },
    }
    return {
        "apply": apply_cmds,
        "outage_start": outage_start,
        "outage_end": outage_end,
        "cleanup": cleanup_cmds,
        "meta": meta,
    }


def compute_clock_metrics(samples: List[Dict[str, float]]) -> Dict[str, Any]:
    """Tinh offset va sai so bao thu tu 10 lan GET /time theo dung Muc 6.7."""
    valid_rows = []
    for s in samples:
        t1 = float(s["t1_ms"])
        t4 = float(s["t4_ms"])
        t_esp = float(s["t_esp_ms"])
        rtt = t4 - t1
        offset = t_esp - (t1 + t4) / 2.0
        if rtt >= 0:
            valid_rows.append({"t1_ms": t1, "t4_ms": t4, "t_esp_ms": t_esp, "rtt_ms": rtt, "offset_ms": offset})

    if not valid_rows:
        return {
            "samples": 0,
            "rtt_min_ms": None,
            "offset_ms": None,
            "conservative_err_ms": None,
            "valid": False,
            "reason": "no_valid_samples",
        }

    best = min(valid_rows, key=lambda r: r["rtt_ms"])
    rtt_min = best["rtt_ms"]
    offset = best["offset_ms"]
    err = abs(offset) + rtt_min / 2.0
    is_valid = (rtt_min <= 20.0) and (err <= 15.0)
    return {
        "samples": len(valid_rows),
        "rtt_min_ms": round(rtt_min, 3),
        "offset_ms": round(offset, 3),
        "conservative_err_ms": round(err, 3),
        "valid": is_valid,
        "raw": valid_rows,
    }


def parse_ethtool_offload(ethtool_output: str) -> Dict[str, str]:
    """Trich trang thai GRO/GSO/TSO tu output lenh `ethtool -k <iface>`."""
    keys = (
        "generic-receive-offload",
        "generic-segmentation-offload",
        "tcp-segmentation-offload",
    )
    result: Dict[str, str] = {k: "unknown" for k in keys}
    for line in ethtool_output.splitlines():
        if ":" not in line:
            continue
        name, val = line.split(":", 1)
        name = name.strip()
        if name in result:
            result[name] = val.strip()
    return result


def offload_is_disabled(offload_map: Dict[str, str]) -> bool:
    for val in offload_map.values():
        low = val.lower()
        if low.startswith("on"):
            return False
    return True


def run_shell(cmd: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, shell=True, check=check, text=True, capture_output=True)


def run_cmd_list(cmds: List[str]) -> List[str]:
    logs = []
    for c in cmds:
        res = run_shell(c, check=False)
        status = f"rc={res.returncode}"
        if res.stderr.strip():
            status += f" stderr={res.stderr.strip()}"
        logs.append(f"$ {c}  # {status}")
    return logs


def disable_and_check_offload(iface: str) -> Dict[str, Any]:
    for feat in ("gro", "gso", "tso"):
        subprocess.run(
            ["sudo", "ethtool", "-K", iface, feat, "off"],
            check=False,
            text=True,
            capture_output=True,
        )
    res = subprocess.run(
        ["sudo", "ethtool", "-k", iface],
        check=False,
        text=True,
        capture_output=True,
    )
    raw = res.stdout or res.stderr
    parsed = parse_ethtool_offload(raw)
    return {
        "iface": iface,
        "rc": res.returncode,
        "features": parsed,
        "ok": offload_is_disabled(parsed),
        "raw_lines": [
            line for line in raw.splitlines()
            if any(k in line for k in ("generic-receive-offload", "generic-segmentation-offload", "tcp-segmentation-offload"))
        ],
    }


def get_chrony_info() -> str:
    parts = []
    for cmd in ("chronyc tracking", "chronyc clients"):
        res = run_shell(cmd, check=False)
        parts.append(f"=== {cmd} (rc={res.returncode}) ===\n{(res.stdout or res.stderr).strip()}")
    return "\n\n".join(parts)


async def coap_request(method: str, uri: str, payload: Optional[dict] = None, timeout_s: float = 5.0) -> Any:
    import aiocoap
    from aiocoap.numbers.codes import Code

    code = Code.GET if method.upper() == "GET" else Code.POST
    body = json.dumps(payload).encode("utf-8") if payload is not None else b""
    ctx = await aiocoap.Context.create_client_context()
    try:
        req = aiocoap.Message(code=code, mtype=aiocoap.CON, uri=uri, payload=body)
        resp = await asyncio.wait_for(ctx.request(req).response, timeout=timeout_s)
        return resp
    finally:
        await ctx.shutdown()


async def coap_json(method: str, uri: str, payload: Optional[dict] = None, timeout_s: float = 5.0) -> Optional[Dict[str, Any]]:
    try:
        resp = await coap_request(method, uri, payload=payload, timeout_s=timeout_s)
        txt = resp.payload.decode("utf-8", errors="replace")
        return json.loads(txt)
    except Exception as e:
        print(f"[CoAP WARN] {method} {uri} -> {e}", flush=True)
        return None


async def measure_esp_clock(esp_ip: str, count: int = 10) -> Dict[str, Any]:
    import aiocoap
    from aiocoap.numbers.codes import Code

    uri = f"coap://{esp_ip}:5683/time"
    samples: List[Dict[str, float]] = []
    ctx = await aiocoap.Context.create_client_context()
    try:
        for _ in range(count):
            t1 = time.time() * 1000.0
            try:
                req = aiocoap.Message(code=Code.GET, mtype=aiocoap.CON, uri=uri)
                resp = await asyncio.wait_for(ctx.request(req).response, timeout=2.0)
                t4 = time.time() * 1000.0
                obj = json.loads(resp.payload.decode("utf-8", errors="replace"))
                if "t_esp" in obj:
                    samples.append({"t1_ms": t1, "t4_ms": t4, "t_esp_ms": float(obj["t_esp"])})
            except Exception as e:
                print(f"[CLOCK WARN] GET /time failed: {e}", flush=True)
            await asyncio.sleep(0.1)
    finally:
        await ctx.shutdown()
    return compute_clock_metrics(samples)


async def sync_esp_sntp(esp_ip: str, timeout_s: float = 5.0) -> bool:
    """Yeu cau ESP32 dong bo lai SNTP giua cac luot chay (truoc Buoc 1 & Buoc 2)."""
    resp = await coap_json(
        "POST",
        f"coap://{esp_ip}:5683/control",
        {"action": "sntp_sync"},
        timeout_s=3.0,
    )
    if not resp or not resp.get("ok"):
        print(f"[SNTP SYNC WARN] Khong goi duoc action=sntp_sync tai {esp_ip}: {resp}", flush=True)
        return False

    before = int(resp.get("sntp_sync_count", 0))
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        await asyncio.sleep(0.25)
        st = await coap_json("GET", f"coap://{esp_ip}:5683/stats", timeout_s=2.0)
        if st is not None and int(st.get("sntp_sync_count", 0)) > before:
            print(f"[SNTP SYNC] ESP32 dong bo lai thanh cong (count={st.get('sntp_sync_count')})", flush=True)
            return True

    print(f"[SNTP SYNC WARN] Het {timeout_s}s nhung sntp_sync_count chua tang (before={before})", flush=True)
    return False


def discover_esp_ip(if_wifi: str, fallback: str = "10.42.0.99") -> str:
    # 1. Thu lay tu bridge_status localhost
    status = asyncio.run(coap_json("GET", "coap://127.0.0.1:5683/bridge_status", timeout_s=2.0))
    if status and isinstance(status.get("device_ip_map"), dict):
        ip = status["device_ip_map"].get("esp32-1", "")
        if ip.startswith("10.42.0."):
            return ip
    # 2. Thu doc bang ARP/neigh tren wlan0
    res = run_shell(f"ip neigh show dev {if_wifi}", check=False)
    for line in res.stdout.splitlines():
        m = re.match(r"^(10\.42\.0\.\d+)\s+.*(REACHABLE|STALE|DELAY)", line)
        if m:
            return m.group(1)
    return fallback


def execute_single_run(args: argparse.Namespace, mode: str, seed_used: Optional[int]) -> str:
    preset = EXP_PRESETS[args.exp]
    netem_wifi = args.netem_wifi if args.netem_wifi is not None else preset["netem_wifi"]
    netem_up = args.netem_up if args.netem_up is not None else preset["netem_up"]
    e5_mode = preset["e5_mode"]
    drain_s = args.drain if args.drain is not None else preset["drain_s"]

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = args.run_id or f"{args.exp}-{mode}-r{args.rep}-{stamp}"
    base_dir = os.path.expanduser(args.base_dir)
    run_dir = os.path.join(base_dir, run_id)
    os.makedirs(run_dir, exist_ok=True)
    try:
        os.chmod(run_dir, 0o777)
    except OSError:
        pass

    esp_ip = args.esp_ip or discover_esp_ip(args.if_wifi)
    print(f"\n========== RUN {run_id} (mode={mode}, esp={esp_ip}) ==========", flush=True)

    # Buoc 0: Tu dong bo lai SNTP tren ESP32 truoc moi luot de chong troi dong ho
    if not args.no_sync_before_run:
        asyncio.run(sync_esp_sntp(esp_ip, timeout_s=5.0))

    # Buoc 1: Kiem tra dieu kien bat dau (hang doi rong, trang thai bridge/ESP32)
    bridge_status_before = asyncio.run(coap_json("GET", "coap://127.0.0.1:5683/bridge_status", timeout_s=3.0))
    if bridge_status_before:
        if bridge_status_before.get("q_len", 0) != 0 or bridge_status_before.get("in_flight", 0) != 0:
            print(f"[WARN] Bridge queue chua rong: {bridge_status_before}", flush=True)
        asyncio.run(coap_json("POST", "coap://127.0.0.1:5683/bridge_control", {"action": "set_esp_ip", "dev": "esp32-1", "ip": esp_ip}))
        asyncio.run(coap_json("POST", "coap://127.0.0.1:5683/bridge_control", {"action": "reset_stats"}))
        asyncio.run(coap_json("POST", "coap://127.0.0.1:5683/bridge_control", {
            "action": "rotate_logs",
            "log_file": os.path.join(run_dir, "bridge_log.csv"),
            "events_file": os.path.join(run_dir, "bridge_events.csv"),
        }))
    else:
        print("[WARN] Khong ket noi duoc bridge localhost:5683 (van OK neu chi chay luong B).", flush=True)

    esp_stats_before = asyncio.run(coap_json("GET", f"coap://{esp_ip}:5683/stats", timeout_s=4.0))
    if esp_stats_before is None:
        print(f"[ERROR] Khong goi duoc GET /stats tai ESP32 ({esp_ip})!", flush=True)
        if not args.allow_no_esp:
            raise RuntimeError(f"ESP32 khong phan hoi tai {esp_ip}")
    elif esp_stats_before.get("q_len", 0) != 0:
        print(f"[WARN] Hang doi ESP32 chua rong: q_len={esp_stats_before.get('q_len')}", flush=True)

    # Buoc 2: Kiem tra dong ho TRUOC khi dat netem (Muc 6.7)
    clock_before = asyncio.run(measure_esp_clock(esp_ip, count=10))
    chrony_before = get_chrony_info()
    print(f"[CLOCK BEFORE] { {k: v for k, v in clock_before.items() if k != 'raw'} }", flush=True)

    # Buoc 2b: Pre-connect MQTT cho Luong B truoc khi dat netem va bat tcpdump
    if mode.startswith("B-") and esp_stats_before is not None:
        is_conn = bool(esp_stats_before.get("mqtt_connected", False))
        if not is_conn:
            asyncio.run(coap_json("POST", f"coap://{esp_ip}:5683/control", {
                "action": "mqtt_start",
                "keep_alive_s": args.keep_alive,
                "retransmit_timeout_ms": args.retransmit_ms,
            }, timeout_s=4.0))
            pre_deadline = time.time() + 5.0
            while time.time() < pre_deadline:
                time.sleep(0.25)
                st_pre = asyncio.run(coap_json("GET", f"coap://{esp_ip}:5683/stats", timeout_s=2.0))
                if st_pre is not None and st_pre.get("mqtt_connected", False):
                    is_conn = True
                    break
        print(f"[MQTT PRE-CONNECT] connected={is_conn}", flush=True)

    # Buoc 3: Tat offload & luu bang chung + ap dung netem 2 chieu + bat tcpdump
    offload_wifi = disable_and_check_offload(args.if_wifi)
    offload_up = disable_and_check_offload(args.if_up)
    with open(os.path.join(run_dir, "offload_status.txt"), "w", encoding="utf-8") as f:
        for info in (offload_wifi, offload_up):
            f.write(f"=== {info['iface']} (rc={info['rc']}, ok={info['ok']}) ===\n")
            f.write("\n".join(info["raw_lines"]) + "\n\n")

    plan = build_netem_commands(
        if_wifi=args.if_wifi,
        if_up=args.if_up,
        netem_wifi=netem_wifi,
        netem_up=netem_up,
        e5_mode=e5_mode,
    )
    netem_log_lines: List[str] = []
    if plan["apply"]:
        netem_log_lines.append("# APPLY")
        netem_log_lines.extend(run_cmd_list(plan["apply"]))
    else:
        netem_log_lines.append("none (baseline)")

    pcap_wifi = os.path.join(run_dir, f"{args.if_wifi}.pcap")
    pcap_up = os.path.join(run_dir, f"{args.if_up}.pcap")
    tcpdump_wifi = subprocess.Popen(
        ["sudo", "tcpdump", "-i", args.if_wifi, "-s", "0", "-n", "-w", pcap_wifi],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tcpdump_up = subprocess.Popen(
        ["sudo", "tcpdump", "-i", args.if_up, "-s", "0", "-n", "-w", pcap_up],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.5)

    t_ctrl_start_ms = now_ms()
    t_window_start_ms = t_ctrl_start_ms
    t_window_end_ms = t_ctrl_start_ms
    t_tail_end_ms = t_ctrl_start_ms
    t_outage_start_ms = None
    t_outage_end_ms = None
    esp_stats_after = None

    try:
        # Buoc 4 & 5: Warm-up va sinh mau chinh (hoac E6)
        if args.exp.startswith("E6"):
            asyncio.run(coap_json("POST", f"coap://{esp_ip}:5683/control", {
                "action": "start",
                "run": run_id,
                "mode": "C",
                "count": 0,
                "interval_ms": 1000,
                "warmup_s": 0,
            }))
            t_window_start_ms = now_ms()
            print(f"[E6] Chay lenh `python server\\send_cmd.py --mode e6 --count 100 --interval 2.0` tren Server ngay bay gio. Cho {args.duration}s...", flush=True)
            time.sleep(args.duration)
            t_window_end_ms = now_ms()
        else:
            ctrl_resp = asyncio.run(coap_json("POST", f"coap://{esp_ip}:5683/control", {
                "action": "start",
                "run": run_id,
                "mode": mode,
                "count": args.samples,
                "interval_ms": int(args.interval * 1000),
                "warmup_s": args.warmup,
                "keep_alive_s": args.keep_alive,
                "retransmit_timeout_ms": args.retransmit_ms,
            }))
            print(f"[CTRL START] {ctrl_resp}", flush=True)

            if args.warmup > 0:
                print(f"[WARMUP] Cho {args.warmup}s...", flush=True)
                time.sleep(args.warmup)

            t_window_start_ms = now_ms()
            main_dur = args.samples * args.interval
            if e5_mode:
                print(f"[E5:{e5_mode}] t=0-60s binh thuong...", flush=True)
                time.sleep(60)
                t_outage_start_ms = now_ms()
                netem_log_lines.append(f"# E5 OUTAGE START t={t_outage_start_ms}")
                netem_log_lines.extend(run_cmd_list(plan["outage_start"]))
                print(f"[E5:{e5_mode}] t=60-120s MAT UPLINK...", flush=True)
                time.sleep(60)
                t_outage_end_ms = now_ms()
                netem_log_lines.append(f"# E5 OUTAGE END t={t_outage_end_ms}")
                netem_log_lines.extend(run_cmd_list(plan["outage_end"]))
                rem = max(0.0, main_dur - 120.0)
                print(f"[E5:{e5_mode}] Khoi phuc uplink, tiep tuc {rem:.0f}s...", flush=True)
                time.sleep(rem)
            else:
                print(f"[RUN] Dang thu {args.samples} mau (~{main_dur:.0f}s)...", flush=True)
                time.sleep(main_dur)

            # Buoc 6: Drain toi da drain_s giay
            print(f"[DRAIN] Cho toi da {drain_s}s de xa het hang doi...", flush=True)
            drain_deadline = time.time() + drain_s
            while time.time() < drain_deadline:
                esp_done = True
                st_esp = asyncio.run(coap_json("GET", f"coap://{esp_ip}:5683/stats", timeout_s=2.5))
                if st_esp is not None:
                    if st_esp.get("phase") != "idle" or st_esp.get("q_len", 0) > 0:
                        esp_done = False
                    elif mode in ("B-Q1", "B-Q2"):
                        inflight = st_esp.get("mqtt_inflight", 0)
                        acked_or_failed = st_esp.get("send_ok", 0) + st_esp.get("send_fail", 0)
                        enqueued = st_esp.get("enqueued", 0)
                        if inflight > 0 or acked_or_failed < enqueued:
                            esp_done = False
                br_done = True
                if mode.startswith("A-"):
                    st_br = asyncio.run(coap_json("GET", "coap://127.0.0.1:5683/bridge_status", timeout_s=2.0))
                    if st_br is not None:
                        if st_br.get("q_len", 0) > 0 or st_br.get("in_flight", 0) > 0:
                            br_done = False
                if esp_done and br_done:
                    # Cho them 2s de MQTT PUBLISH cuoi cung toi Server Logger
                    time.sleep(2.0)
                    break
                time.sleep(2.0)
            t_window_end_ms = now_ms()

    finally:
        # Buoc 7a: LUON xoa sach netem du bi ngat Ctrl+C
        cleanup_logs = run_cmd_list(plan["cleanup"])
        netem_log_lines.append("# CLEANUP")
        netem_log_lines.extend(cleanup_logs)
        with open(os.path.join(run_dir, "netem_commands.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(netem_log_lines) + "\n")
        tc_after = run_shell(f"tc qdisc show dev {args.if_wifi}; tc qdisc show dev {args.if_up}", check=False)
        with open(os.path.join(run_dir, "tc_qdisc_after.txt"), "w", encoding="utf-8") as f:
            f.write(tc_after.stdout + tc_after.stderr)

    # Buoc 7b: Thu bo dem ESP32 & kiem tra lai dong ho SAU khi xoa netem
    esp_stats_after = asyncio.run(coap_json("GET", f"coap://{esp_ip}:5683/stats", timeout_s=4.0))
    if esp_stats_after is not None:
        with open(os.path.join(run_dir, "esp32_stats.json"), "w", encoding="utf-8") as f:
            json.dump(esp_stats_after, f, indent=2, ensure_ascii=False)

    clock_after = asyncio.run(measure_esp_clock(esp_ip, count=10))
    chrony_after = get_chrony_info()
    print(f"[CLOCK AFTER] { {k: v for k, v in clock_after.items() if k != 'raw'} }", flush=True)

    with open(os.path.join(run_dir, "clock_check.txt"), "w", encoding="utf-8") as f:
        f.write("=== BEFORE ===\n")
        f.write(json.dumps({k: v for k, v in clock_before.items() if k != "raw"}, indent=2) + "\n\n")
        f.write(chrony_before + "\n\n")
        f.write("=== AFTER ===\n")
        f.write(json.dumps({k: v for k, v in clock_after.items() if k != "raw"}, indent=2) + "\n\n")
        f.write(chrony_after + "\n")

    # Buoc 8: Theo doi them 30s de bat ban trung va ban den muon
    if args.tail > 0:
        print(f"[TAIL] Theo doi them {args.tail}s de bat ban trung / den muon...", flush=True)
        time.sleep(args.tail)
    t_tail_end_ms = now_ms()

    for proc in (tcpdump_wifi, tcpdump_up):
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    bridge_status_after = asyncio.run(coap_json("GET", "coap://127.0.0.1:5683/bridge_status", timeout_s=3.0))
    if bridge_status_before:
        asyncio.run(coap_json("POST", "coap://127.0.0.1:5683/bridge_control", {
            "action": "rotate_logs",
            "log_file": os.path.expanduser("~/ee4266/gateway/bridge_log.csv"),
            "events_file": os.path.expanduser("~/ee4266/gateway/bridge_events.csv"),
        }))

    boot_before = esp_stats_before.get("boot") if esp_stats_before else None
    boot_after = esp_stats_after.get("boot") if esp_stats_after else None
    sync_before = esp_stats_before.get("sntp_sync_count") if esp_stats_before else None
    sync_after = esp_stats_after.get("sntp_sync_count") if esp_stats_after else None

    boot_changed = (boot_before is not None and boot_after is not None and boot_before != boot_after)
    sntp_changed = (sync_before is not None and sync_after is not None and sync_before != sync_after)
    clock_valid = bool(clock_before.get("valid") and clock_after.get("valid") and not sntp_changed)

    run_meta = {
        "run_id": run_id,
        "experiment": args.exp,
        "mode": mode,
        "rep": args.rep,
        "samples_target": args.samples,
        "interval_s": args.interval,
        "warmup_s": args.warmup,
        "drain_max_s": drain_s,
        "tail_s": args.tail,
        "uplink": "ethernet",
        "interfaces": {"wifi": args.if_wifi, "up": args.if_up},
        "esp_ip": esp_ip,
        "netem": plan["meta"],
        "mqtt_esp32": {
            "clean_session": 0,
            "client_id": "g03-esp32-1",
            "keep_alive_s": args.keep_alive,
            "outbox_expiry_ms": esp_stats_after.get("outbox_expiry_ms") if esp_stats_after else 360000,
            "message_retransmit_timeout_ms": esp_stats_after.get("retransmit_timeout_ms") if esp_stats_after else args.retransmit_ms,
            "auto_reconnect": True,
        },
        "coap_esp32": {
            "ack_timeout_s": esp_stats_after.get("coap_ack_timeout_s") if esp_stats_after else 2,
            "max_retransmit": esp_stats_after.get("coap_max_retransmit") if esp_stats_after else 4,
            "nstart": esp_stats_after.get("coap_nstart") if esp_stats_after else 1,
        },
        "bridge_mqtt": {
            "clean_session": 0,
            "client_id": "bridge-g03",
            "publish_qos": 1,
            "subscribe_cmd_qos": 1,
            "reconnect_backoff_s": "1-8",
            "queue_max_size": 500,
            "overflow_policy": "drop_oldest",
            "dropped_overflow": bridge_status_after.get("dropped_overflow") if bridge_status_after else None,
            "dup_coap_count": bridge_status_after.get("dup_coap_count") if bridge_status_after else None,
        },
        "logger": {
            "subscribe_qos": 2,
            "granted_qos": "check_logger_status.json_on_server",
            "clean_session": 0,
            "client_id": "logger-g03",
        },
        "clock_check": {
            "before": {k: v for k, v in clock_before.items() if k != "raw"},
            "after": {k: v for k, v in clock_after.items() if k != "raw"},
            "esp_sntp_sync_before": sync_before,
            "esp_sntp_sync_after": sync_after,
            "clock_step_esp": sntp_changed,
            "valid": clock_valid,
        },
        "offload_disabled": {
            args.if_wifi: offload_wifi["ok"],
            args.if_up: offload_up["ok"],
        },
        "boot_before": boot_before,
        "boot_after": boot_after,
        "boot_changed": boot_changed,
        "t_ctrl_start_ms": t_ctrl_start_ms,
        "t_window_start_ms": t_window_start_ms,
        "t_window_end_ms": t_window_end_ms,
        "t_tail_end_ms": t_tail_end_ms,
        "t_outage_start_ms": t_outage_start_ms,
        "t_outage_end_ms": t_outage_end_ms,
        "shuffle_seed": seed_used,
    }
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8") as f:
        json.dump(run_meta, f, indent=2, ensure_ascii=False)

    print(
        f"[DONE] {run_dir}\n"
        f"  clock_valid={clock_valid} | boot_changed={boot_changed} | "
        f"offload_ok=({args.if_wifi}:{offload_wifi['ok']}, {args.if_up}:{offload_up['ok']})",
        flush=True,
    )
    print("  Nho copy raw_logger.csv (va logger_status.json) tu Server + esp32_serial.log vao thu muc nay!", flush=True)
    return run_dir


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EE4266 Script tu dong thi nghiem F8 (E1-E6)")
    parser.add_argument("--exp", choices=sorted(EXP_PRESETS.keys()), default="E1", help="Ma thi nghiem")
    parser.add_argument("--mode", default="A-CON", help="1 che do (A-CON, A-NON, B-Q0, B-Q1, B-Q2, C)")
    parser.add_argument("--modes", default="", help="Nhieu che do cach nhau dau phay (uu tien hon --mode)")
    parser.add_argument("--shuffle", action="store_true", help="Xao tron thu tu cac che do (Muc 6.2)")
    parser.add_argument("--seed", type=int, default=42, help="Seed xao tron")
    parser.add_argument("--rep", type=int, default=1, help="Lan lap (r1, r2, r3)")
    parser.add_argument("--run-id", default="", help="Ghi de ma run_id (chi dung khi chay 1 che do)")
    parser.add_argument("--samples", type=int, default=200, help="So mau chinh")
    parser.add_argument("--interval", type=float, default=1.0, help="Chu ky sinh mau (s)")
    parser.add_argument("--warmup", type=int, default=10, help="Thoi gian warm-up (s)")
    parser.add_argument("--drain", type=int, default=None, help="Drain toi da (s), mac dinh theo preset")
    parser.add_argument("--tail", type=int, default=30, help="Theo doi them sau drain (s)")
    parser.add_argument("--duration", type=int, default=220, help="Thoi gian cho rieng cho E6 (s)")
    parser.add_argument("--keep-alive", type=int, default=30, help="Keep Alive MQTT ESP32 (s)")
    parser.add_argument("--retransmit-ms", type=int, default=10000, help="message_retransmit_timeout ESP32 (ms)")
    parser.add_argument("--if-wifi", default="wlan0", help="Giao dien hotspot Wi-Fi")
    parser.add_argument("--if-up", default="eth0", help="Giao dien uplink Ethernet")
    parser.add_argument("--esp-ip", default="", help="IP ESP32 (bo trong de tu do)")
    parser.add_argument("--netem-wifi", default=None, help="Ghi de netem cho wlan0")
    parser.add_argument("--netem-up", default=None, help="Ghi de netem cho eth0")
    parser.add_argument("--base-dir", default=os.path.expanduser("~/ee4266/experiments"), help="Thu muc luu cac luot chay")
    parser.add_argument("--allow-no-esp", action="store_true", help="Khong dung neu ESP32 chua tra loi /stats")
    parser.add_argument("--no-sync-before-run", action="store_true", help="Tat tu dong dong bo SNTP truoc moi luot")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)
    if args.modes.strip():
        modes = [m.strip() for m in args.modes.split(",") if m.strip()]
        seed_used: Optional[int] = None
        if args.shuffle:
            modes = shuffle_modes(modes, args.seed)
            seed_used = args.seed
        print(f"[BATCH] Thu tu che do: {modes} (seed={seed_used})", flush=True)
        for m in modes:
            execute_single_run(args, m, seed_used)
    else:
        execute_single_run(args, args.mode, None)


if __name__ == "__main__":
    main()
