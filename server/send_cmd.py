"""EE4266 - Nhom G03 - Gui lenh dieu khien LED (Luong C, F6, Muc 5.3, E6).

Vi du chay:
    python server/send_cmd.py --mode demo
    python server/send_cmd.py --mode e6 --count 100 --interval 2.0 --start-ver 100
"""

import argparse
import csv
import json
import math
import os
import time
from typing import Any, Dict, List, Optional


def now_ms() -> int:
    return int(time.time() * 1000)


def percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil(pct / 100.0 * len(s)) - 1))
    return float(s[idx])


class CmdTracker:
    """Theo doi gui/nhan lenh luong C (Muc 5.3): RTT tinh theo ack applied dau tien."""

    def __init__(self) -> None:
        self.first_send_ms: Dict[str, int] = {}
        self.send_count: Dict[str, int] = {}
        self.seen_applied_ids: set = set()
        self.applied_rtts_ms: List[float] = []
        self.status_counts: Dict[str, int] = {
            "applied": 0,
            "duplicate": 0,
            "stale": 0,
            "expired": 0,
            "other": 0,
        }
        self.dup_ack_count = 0
        self.max_applied_ver = -1
        self.expected_final_led: Optional[int] = None

    def record_send(self, cmd_id: str, ver: int, led_req: int, t_send_ms: int) -> None:
        # KHONG ghi de moc thoi gian gui dau tien khi gui trung cmd_id
        if cmd_id not in self.first_send_ms:
            self.first_send_ms[cmd_id] = int(t_send_ms)
        self.send_count[cmd_id] = self.send_count.get(cmd_id, 0) + 1

    def record_ack(self, ack_obj: Dict[str, Any], t_recv_ms: int) -> Dict[str, Any]:
        cmd_id = str(ack_obj.get("cmd_id", ""))
        status = str(ack_obj.get("status", "other"))
        ver = int(ack_obj.get("ver", -1))
        led = int(ack_obj.get("led", -1))
        t_first = self.first_send_ms.get(cmd_id)
        rtt_ms = (int(t_recv_ms) - t_first) if t_first is not None else None

        is_dup_ack = False
        if status == "applied":
            if cmd_id in self.seen_applied_ids:
                is_dup_ack = True
                self.dup_ack_count += 1
            else:
                self.seen_applied_ids.add(cmd_id)
                self.status_counts["applied"] += 1
                if rtt_ms is not None:
                    self.applied_rtts_ms.append(float(rtt_ms))
                if ver > self.max_applied_ver:
                    self.max_applied_ver = ver
                    self.expected_final_led = led
        elif status == "duplicate":
            self.status_counts["duplicate"] += 1
            self.dup_ack_count += 1
        elif status in ("stale", "expired"):
            self.status_counts[status] += 1
        else:
            self.status_counts["other"] += 1

        return {
            "t_recv_ms": int(t_recv_ms),
            "cmd_id": cmd_id,
            "ver": ver,
            "led": led,
            "status": status,
            "is_dup_ack": int(is_dup_ack),
            "t_first_send_ms": t_first if t_first is not None else "",
            "rtt_ms": rtt_ms if rtt_ms is not None else "",
            "t_applied": ack_obj.get("t_applied", ""),
        }

    def summary(self) -> Dict[str, Any]:
        return {
            "sent_unique": len(self.first_send_ms),
            "sent_total": sum(self.send_count.values()),
            "applied_first": self.status_counts["applied"],
            "duplicate_status": self.status_counts["duplicate"],
            "stale": self.status_counts["stale"],
            "expired": self.status_counts["expired"],
            "other": self.status_counts["other"],
            "dup_ack_total": self.dup_ack_count,
            "rtt_p50_ms": percentile(self.applied_rtts_ms, 50),
            "rtt_p95_ms": percentile(self.applied_rtts_ms, 95),
            "rtt_max_ms": max(self.applied_rtts_ms) if self.applied_rtts_ms else None,
            "max_applied_ver": self.max_applied_ver,
            "expected_final_led": self.expected_final_led,
        }


def run_sender(args: argparse.Namespace) -> None:
    import paho.mqtt.client as mqtt

    cmd_topic = f"ee4266/{args.group}/{args.dev}/cmd/led"
    ack_topic = f"ee4266/{args.group}/{args.dev}/cmd/led/ack"
    tracker = CmdTracker()

    parent = os.path.dirname(args.log)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(args.log, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([
            "t_recv_ms", "cmd_id", "ver", "led", "status",
            "is_dup_ack", "t_first_send_ms", "rtt_ms", "t_applied", "raw_payload",
        ])

    def on_connect(client, userdata, flags, rc, properties=None):
        if rc == 0:
            client.subscribe(ack_topic, qos=1)
            print(f"[SERVER CMD] Connected & subscribed to {ack_topic}", flush=True)
        else:
            print(f"[SERVER CMD] Connect fail rc={rc}", flush=True)

    def on_message(client, userdata, msg):
        t_recv = now_ms()
        payload = msg.payload.decode("utf-8", errors="replace")
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            print(f"[ACK BAD JSON] {payload}", flush=True)
            return
        rec = tracker.record_ack(data, t_recv)
        with open(args.log, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([
                rec["t_recv_ms"], rec["cmd_id"], rec["ver"], rec["led"], rec["status"],
                rec["is_dup_ack"], rec["t_first_send_ms"], rec["rtt_ms"], rec["t_applied"], payload,
            ])
            f.flush()
        print(
            f"[ACK] status={rec['status']} dup_ack={rec['is_dup_ack']} "
            f"rtt={rec['rtt_ms']} ms | {payload}",
            flush=True,
        )

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"cmd-sender-{args.group}",
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=30)
    client.loop_start()
    time.sleep(1.0)

    def send_command(cmd_id: str, ver: int, led: int, ttl_ms: int = 10000, offset_ts: int = 0) -> None:
        t_real = now_ms()
        cmd = {
            "cmd_id": cmd_id,
            "ver": ver,
            "ts": t_real + offset_ts,
            "ttl_ms": ttl_ms,
            "led": led,
        }
        tracker.record_send(cmd_id, ver, led, t_real)
        raw = json.dumps(cmd)
        print(f"[SEND] {raw}", flush=True)
        client.publish(cmd_topic, raw, qos=1, retain=False)

    prefix = f"{args.group}-{args.prefix}" if args.prefix else args.group
    if args.mode == "demo":
        v = args.start_ver
        # 1. Bat LED (applied)
        send_command(f"{prefix}-{v:06d}", ver=v, led=1, ttl_ms=args.ttl_ms)
        time.sleep(args.interval)
        # 2. Gui lap lai y het cmd_id tren (duplicate - khong doi LED)
        send_command(f"{prefix}-{v:06d}", ver=v, led=1, ttl_ms=args.ttl_ms)
        time.sleep(args.interval)
        # 3. Gui lenh ver cu (stale - bi bo qua)
        send_command(f"{prefix}-{v + 1:06d}", ver=v, led=0, ttl_ms=args.ttl_ms)
        time.sleep(args.interval)
        # 4. Gui lenh qua han ttl_ms (expired - bi bo qua)
        send_command(f"{prefix}-{v + 2:06d}", ver=v + 1, led=0, ttl_ms=5000, offset_ts=-20000)
        time.sleep(args.interval)
        # 5. Tat LED hop le (applied)
        send_command(f"{prefix}-{v + 3:06d}", ver=v + 2, led=0, ttl_ms=args.ttl_ms)
        time.sleep(args.wait_after)
    else:
        # Mode e6: gui N lenh cach nhau interval giay (mac dinh 100 lenh, 1 lenh/2 s)
        for i in range(args.count):
            ver = args.start_ver + i
            led = 1 if (i % 2 == 0) else 0
            send_command(f"{prefix}-{ver:06d}", ver=ver, led=led, ttl_ms=args.ttl_ms)
            time.sleep(args.interval)
        time.sleep(args.wait_after)

    client.loop_stop()
    client.disconnect()

    summary = tracker.summary()
    print("\n=== TONG KET LUONG C ===", flush=True)
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
    print(f"Log ACK luu tai: {os.path.abspath(args.log)}", flush=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EE4266 Gui lenh LED luong C (demo / E6)")
    parser.add_argument("--broker", default="192.168.100.2", help="IP Mosquitto Broker")
    parser.add_argument("--port", type=int, default=1883, help="Cong MQTT")
    parser.add_argument("--group", default="g03", help="Ma nhom")
    parser.add_argument("--dev", default="esp32-1", help="Ma thiet bi")
    parser.add_argument("--mode", choices=["demo", "e6"], default="demo", help="Che do demo 4 trang thai hoac e6")
    parser.add_argument("--count", type=int, default=100, help="So lenh trong che do e6")
    parser.add_argument("--interval", type=float, default=1.5, help="Khoang cach giua cac lenh (s)")
    parser.add_argument("--start-ver", type=int, default=1, help="Gia tri ver bat dau")
    parser.add_argument("--ttl-ms", type=int, default=10000, help="TTL mac dinh (ms)")
    parser.add_argument("--prefix", default="", help="Tien to tranh trung cmd_id giua cac luot")
    parser.add_argument("--wait-after", type=float, default=5.0, help="Cho them sau lenh cuoi (s)")
    parser.add_argument("--log", default="cmd_ack_log.csv", help="File CSV ghi nhan ACK")
    return parser.parse_args()


if __name__ == "__main__":
    run_sender(parse_args())
