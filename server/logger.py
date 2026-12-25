"""EE4266 - Nhom G03 - Server Raw Logger (F7, Muc 6.5).

Chay tren Server (Laptop Windows - 192.168.100.2):
    python server/logger.py --broker 192.168.100.2 --output raw_logger.csv
"""

import argparse
import csv
import json
import os
import time
from typing import Any, List


def now_ms() -> int:
    return int(time.time() * 1000)


def parse_granted_qos(reason_code_list: Any) -> List[int]:
    """Trich danh sach QoS duoc cap trong SUBACK (ho tro ca paho v1 int va v2 ReasonCode)."""
    granted: List[int] = []
    if not isinstance(reason_code_list, (list, tuple)):
        reason_code_list = [reason_code_list]
    for rc in reason_code_list:
        val = getattr(rc, "value", rc)
        try:
            granted.append(int(val))
        except (TypeError, ValueError):
            granted.append(-1)
    return granted


def ensure_csv_header(path: str, header: List[str]) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(header)
            f.flush()


def write_status(path: str, status: dict) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2, ensure_ascii=False)
        f.flush()
    os.replace(tmp, path)


def run_logger(args: argparse.Namespace) -> None:
    import paho.mqtt.client as mqtt

    topic = f"ee4266/{args.group}/#"
    client_id = f"logger-{args.group}"
    ensure_csv_header(args.output, ["t_recv_ms", "topic", "qos", "dup", "retain", "payload"])
    ensure_csv_header(args.events_file, ["t_ms", "event", "detail"])

    state = {
        "client_id": client_id,
        "clean_session": 0,
        "subscribe_topic": topic,
        "subscribe_qos": 2,
        "granted_qos": [],
        "suback_ok": False,
        "t_suback_ms": None,
        "connected": False,
        "session_present": False,
        "messages_logged": 0,
        "output_file": os.path.abspath(args.output),
    }

    def log_event(event: str, detail: str, t_ms: int) -> None:
        with open(args.events_file, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([t_ms, event, detail])
            f.flush()

    def on_connect(client, userdata, flags, rc, properties=None):
        t_ms = now_ms()
        ok = (rc == 0)
        sp = bool(getattr(flags, "session_present", False))
        state["connected"] = ok
        state["session_present"] = sp
        write_status(args.status_file, state)
        log_event("CONNECT", f"rc={rc} session_present={sp}", t_ms)
        print(f"[Connected] t={t_ms} rc={rc}, session_present={sp}", flush=True)
        if ok:
            client.subscribe(topic, qos=2)

    def on_disconnect(client, userdata, disconnect_flags, rc, properties=None):
        t_ms = now_ms()
        state["connected"] = False
        write_status(args.status_file, state)
        log_event("DISCONNECT", f"rc={rc}", t_ms)
        print(f"[Disconnected] t={t_ms} rc={rc}", flush=True)

    def on_subscribe(client, userdata, mid, reason_code_list, properties=None):
        t_ms = now_ms()
        granted = parse_granted_qos(reason_code_list)
        suback_ok = bool(granted) and all(q == 2 for q in granted)
        state["granted_qos"] = granted
        state["suback_ok"] = suback_ok
        state["t_suback_ms"] = t_ms
        write_status(args.status_file, state)
        log_event("SUBACK", f"mid={mid} granted_qos={granted} ok={suback_ok}", t_ms)
        if suback_ok:
            print(f"[SUBACK OK] Granted QoS={granted} (dung yeu cau F7 = 2)", flush=True)
        else:
            print(f"[SUBACK FAIL] Granted QoS={granted} (KHONG phai 2!)", flush=True)

    def on_message(client, userdata, msg):
        # F7: Ghi tho moi ban tin nhan duoc, TRUOC moi buoc loc trung
        t_recv_ms = now_ms()
        payload_str = msg.payload.decode("utf-8", errors="replace")
        row = [t_recv_ms, msg.topic, msg.qos, int(msg.dup), int(msg.retain), payload_str]
        with open(args.output, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)
            f.flush()
        state["messages_logged"] += 1
        print(row, flush=True)

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=client_id,
        clean_session=False,
    )
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_subscribe = on_subscribe
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=8)

    write_status(args.status_file, state)
    print(f"[LOGGER] Ket noi {args.broker}:{args.port} client_id={client_id} -> {args.output}", flush=True)
    client.connect(args.broker, args.port, keepalive=args.keepalive)
    client.loop_forever()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EE4266 Server Raw MQTT Logger (F7)")
    parser.add_argument("--broker", default="192.168.100.2", help="IP Mosquitto Broker")
    parser.add_argument("--port", type=int, default=1883, help="Cong MQTT")
    parser.add_argument("--group", default="g03", help="Ma nhom")
    parser.add_argument("--keepalive", type=int, default=30, help="Keep Alive (s)")
    parser.add_argument("--output", default="raw_logger.csv", help="File CSV log tho")
    parser.add_argument("--status-file", default="logger_status.json", help="File JSON xac nhan SUBACK")
    parser.add_argument("--events-file", default="logger_events.csv", help="File CSV su kien ket noi")
    return parser.parse_args()


if __name__ == "__main__":
    run_logger(parse_args())
