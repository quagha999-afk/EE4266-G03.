import argparse
import datetime
import json
import os
import signal
import subprocess
import time

DEFAULT_SAMPLES = 200
BASE_DIR = os.path.expanduser("~/ee4266/experiments")

def now_ms():
    return int(time.time() * 1000)

def get_clock_offset_ms(host="192.168.100.2"):
    # Đo RTT ping nhanh để ước lượng độ lệch đồng hồ cơ bản khi không dùng công cụ ngoài
    try:
        out = subprocess.check_output(
            ["ping", "-c", "3", "-i", "0.2", host],
            stderr=subprocess.STDOUT,
            text=True,
        )
        for line in out.splitlines():
            if "rtt min/avg/max" in line or "round-trip" in line:
                parts = line.split("=")[1].strip().split("/")[1]
                return float(parts) / 2.0
    except Exception:
        pass
    return None

def disable_offload(iface):
    subprocess.run(
        ["sudo", "ethtool", "-K", iface, "gro", "off", "gso", "off", "tso", "off"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

def main():
    parser = argparse.ArgumentParser(description="Chay tu dong 1 luot thi nghiem E1 (F8)")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES, help="So mau can thu (mac dinh 200)")
    parser.add_argument("--interval", type=float, default=1.0, help="Chu ky sinh mau giay (mac dinh 1.0s)")
    parser.add_argument("--mode", default="A-CON", help="Che do luong (vd: A-CON, A-NON)")
    parser.add_argument("--netem-wlan0", default="", help="Tham so netem cho wlan0 (vd: 'loss 10%')")
    parser.add_argument("--netem-eth0", default="", help="Tham so netem cho eth0 (vd: 'delay 50ms')")
    args = parser.parse_args()

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"E1-{stamp}"
    run_dir = os.path.join(BASE_DIR, run_id)
    os.makedirs(run_dir, exist_ok=True)

    netem_cmds = []
    if args.netem_wlan0.strip():
        cmd = f"sudo tc qdisc replace dev wlan0 root netem {args.netem_wlan0.strip()}"
        netem_cmds.append(cmd)
        subprocess.run(cmd, shell=True, check=False)
    if args.netem_eth0.strip():
        cmd = f"sudo tc qdisc replace dev eth0 root netem {args.netem_eth0.strip()}"
        netem_cmds.append(cmd)
        subprocess.run(cmd, shell=True, check=False)

    with open(os.path.join(run_dir, "netem_commands.txt"), "w", encoding="utf-8") as f:
        if netem_cmds:
            f.write("\n".join(netem_cmds) + "\n")
        else:
            f.write("none (baseline)\n")

    disable_offload("wlan0")
    disable_offload("eth0")

    pcap_wlan = os.path.join(run_dir, "wlan0.pcap")
    pcap_eth = os.path.join(run_dir, "eth0.pcap")

    tcpdump_wlan = subprocess.Popen(
        ["sudo", "tcpdump", "-i", "wlan0", "-n", "-w", pcap_wlan],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tcpdump_eth = subprocess.Popen(
        ["sudo", "tcpdump", "-i", "eth0", "-n", "-w", pcap_eth],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    t_start_ms = now_ms()
    offset_before = get_clock_offset_ms()
    duration_sec = args.samples * args.interval + 5

    print(f"[RUN E1] Thu muc: {run_dir}")
    print(f"[RUN E1] Dang thu {args.samples} mau (~{duration_sec:.0f}s). Hay dam bao ESP32 va bridge.py dang chay...", flush=True)

    try:
        time.sleep(duration_sec)
    except KeyboardInterrupt:
        print("\n[RUN E1] Da dung som theo yeu cau nguoi dung.", flush=True)

    t_end_ms = now_ms()
    offset_after = get_clock_offset_ms()

    for proc in (tcpdump_wlan, tcpdump_eth):
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    if args.netem_wlan0.strip():
        subprocess.run(["sudo", "tc", "qdisc", "del", "dev", "wlan0", "root"], check=False, stderr=subprocess.DEVNULL)
    if args.netem_eth0.strip():
        subprocess.run(["sudo", "tc", "qdisc", "del", "dev", "eth0", "root"], check=False, stderr=subprocess.DEVNULL)

    bridge_log_src = os.path.expanduser("~/ee4266/gateway/bridge_log.csv")
    bridge_log_dst = os.path.join(run_dir, "bridge_log.csv")
    if os.path.exists(bridge_log_src):
        with open(bridge_log_src, "rb") as src, open(bridge_log_dst, "wb") as dst:
            dst.write(src.read())

    run_meta = {
        "run_id": run_id,
        "experiment": "E1",
        "samples_target": args.samples,
        "interval_s": args.interval,
        "mode": args.mode,
        "netem": {
            "wlan0": args.netem_wlan0 or "none",
            "eth0": args.netem_eth0 or "none",
        },
        "mqtt_esp32": {
            "clean_session": 0,
            "client_id": "esp32-1",
            "keep_alive_s": 30,
            "outbox_limit_s": 300,
            "message_retransmit_timeout_s": 10,
            "auto_reconnect": True,
        },
        "coap_esp32": {
            "ack_timeout_s": 2,
            "max_retransmit": 4,
            "nstart": 1,
        },
        "bridge_mqtt": {
            "clean_session": 0,
            "client_id": "bridge-g03",
            "publish_qos": 1,
            "subscribe_cmd_qos": 1,
            "reconnect_backoff_s": "1-8",
            "queue_max_size": 500,
            "overflow_policy": "drop_oldest",
        },
        "logger": {
            "subscribe_qos": 2,
            "granted_qos": 2,
            "clean_session": 0,
            "client_id": "logger-g03",
        },
        "clock_offset_est_ms": {
            "before": offset_before,
            "after": offset_after,
        },
        "t_start_ms": t_start_ms,
        "t_end_ms": t_end_ms,
        "shuffle_seed": None,
    }

    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8") as f:
        json.dump(run_meta, f, indent=2, ensure_ascii=False)

    print(f"[RUN E1] Hoan tat! Kiem tra file tai: {run_dir}", flush=True)

if __name__ == "__main__":
    main()
