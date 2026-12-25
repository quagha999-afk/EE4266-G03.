"""EE4266 - Nhom G03 - CoAP <-> MQTT Bridge (F5, F6, Muc 5.2, 5.3, 6.4, 6.5).

Chay tren Raspberry Pi Gateway:
    python3 gateway/bridge.py --broker 192.168.100.2 --group g03
"""

import argparse
import asyncio
import csv
import json
import os
import time
from collections import OrderedDict, deque
from typing import Any, Dict, Optional, Tuple


def now_ms() -> int:
    return int(time.time() * 1000)


class CoapDedupCache:
    """Chong trung CoAP theo dung khoa (peer_ip, peer_port, mid) co TTL (RFC 7252)."""

    def __init__(self, max_entries: int = 512, ttl_s: float = 247.0):
        self.max_entries = max_entries
        self.ttl_s = ttl_s
        self._entries: "OrderedDict[Tuple[str, int, int], Tuple[float, bytes]]" = OrderedDict()
        self.dup_coap_count = 0

    def _prune(self, now_s: float) -> None:
        expire_before = now_s - self.ttl_s
        while self._entries:
            oldest_key, (ts_s, _) = next(iter(self._entries.items()))
            if ts_s < expire_before:
                self._entries.popitem(last=False)
            else:
                break

    def get(self, peer_ip: str, peer_port: int, mid: int, now_s: Optional[float] = None) -> Optional[bytes]:
        t = time.monotonic() if now_s is None else now_s
        self._prune(t)
        key = (str(peer_ip), int(peer_port), int(mid))
        rec = self._entries.get(key)
        if rec is None:
            return None
        ts_s, resp_bytes = rec
        if t - ts_s > self.ttl_s:
            self._entries.pop(key, None)
            return None
        self.dup_coap_count += 1
        return resp_bytes

    def put(self, peer_ip: str, peer_port: int, mid: int, resp_bytes: bytes, now_s: Optional[float] = None) -> None:
        t = time.monotonic() if now_s is None else now_s
        self._prune(t)
        key = (str(peer_ip), int(peer_port), int(mid))
        if key in self._entries:
            self._entries.move_to_end(key)
        self._entries[key] = (t, resp_bytes)
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def clear(self) -> None:
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


class TelemetryFIFOQueue:
    """Hang doi FIFO 500 mau cho luong A (F5): day thi bo mau cu nhat, chi xoa khi PUBACK."""

    def __init__(self, max_size: int = 500):
        self.max_size = max_size
        self.queue: "deque[Dict[str, Any]]" = deque()
        self.inflight_by_mid: Dict[int, Dict[str, Any]] = {}
        self.dropped_overflow = 0

    def enqueue(self, key: str, topic: str, payload: str, t_accept_ms: int) -> Tuple[Optional[Dict[str, Any]], int]:
        dropped = None
        if len(self.queue) >= self.max_size:
            dropped = self.queue.popleft()
            self.dropped_overflow += 1
            old_mid = dropped.get("mid")
            if old_mid is not None:
                self.inflight_by_mid.pop(old_mid, None)

        self.queue.append({
            "key": key,
            "topic": topic,
            "payload": payload,
            "t_accept": int(t_accept_ms),
            "t_pub_submit": None,
            "mid": None,
            "in_flight": False,
        })
        return dropped, len(self.queue)

    def peek_ready(self) -> Optional[Dict[str, Any]]:
        if self.queue and not self.queue[0]["in_flight"]:
            return self.queue[0]
        return None

    def mark_in_flight(self, item: Dict[str, Any], mid: int, t_pub_submit_ms: int) -> None:
        item["in_flight"] = True
        item["mid"] = int(mid)
        item["t_pub_submit"] = int(t_pub_submit_ms)
        self.inflight_by_mid[int(mid)] = item

    def cancel_in_flight(self, item: Dict[str, Any]) -> None:
        old_mid = item.get("mid")
        if old_mid is not None:
            self.inflight_by_mid.pop(old_mid, None)
        item["in_flight"] = False
        item["mid"] = None

    def handle_puback(self, mid: int, t_puback_ms: int) -> Optional[Tuple[Dict[str, Any], int]]:
        item = self.inflight_by_mid.pop(int(mid), None)
        if item is None:
            return None
        if self.queue and self.queue[0]["key"] == item["key"] and self.queue[0] is item:
            self.queue.popleft()
            item["t_puback"] = int(t_puback_ms)
            item["in_flight"] = False
            return item, len(self.queue)
        # Neu mau da bi drop vi tran hang doi hoac khong con o dau queue
        return None

    def reset_all_inflight(self) -> int:
        count = 0
        self.inflight_by_mid.clear()
        for item in self.queue:
            if item["in_flight"]:
                item["in_flight"] = False
                item["mid"] = None
                count += 1
        return count

    def reset_stale_inflight(self, now_ms_val: int, stale_ms: int = 30000) -> int:
        count = 0
        for item in self.queue:
            if item["in_flight"] and item["t_pub_submit"] is not None:
                if (now_ms_val - item["t_pub_submit"]) >= stale_ms:
                    self.cancel_in_flight(item)
                    count += 1
        return count

    def clear_all(self) -> None:
        self.queue.clear()
        self.inflight_by_mid.clear()

    def inflight_count(self) -> int:
        return sum(1 for item in self.queue if item["in_flight"])

    def __len__(self) -> int:
        return len(self.queue)


def check_cmd_ttl_at_bridge(cmd_obj: Dict[str, Any], now_ms_val: int) -> Optional[Dict[str, Any]]:
    """Kiem tra TTL tai bridge (Muc 5.3). Tra ve dict ACK expired neu qua han, nguoc lai None."""
    ts = int(cmd_obj.get("ts", 0) or 0)
    ttl_ms = int(cmd_obj.get("ttl_ms", 10000) or 10000)
    if ts > 0 and (int(now_ms_val) - ts) > ttl_ms:
        return {
            "cmd_id": cmd_obj.get("cmd_id", ""),
            "ver": cmd_obj.get("ver", 0),
            "led": cmd_obj.get("led", 0),
            "status": "expired",
            "t_applied": int(now_ms_val),
        }
    return None


def extract_peer(remote: Any) -> Tuple[str, int]:
    """Trich (peer_ip, peer_port) tu doi tuong request.remote cua aiocoap."""
    sockaddr = getattr(remote, "sockaddr", None)
    if isinstance(sockaddr, tuple) and len(sockaddr) >= 2:
        ip = str(sockaddr[0]).split("%")[0].strip("[]")
        port = int(sockaddr[1])
        return ip, port
    hostinfo = getattr(remote, "hostinfo", None)
    if hostinfo and ":" in str(hostinfo):
        host, port_s = str(hostinfo).rsplit(":", 1)
        try:
            return host.split("%")[0].strip("[]"), int(port_s)
        except ValueError:
            pass
    uri_host = getattr(remote, "uri_host", None) or str(remote)
    return str(uri_host).split("%")[0].strip("[]"), 0


class CsvLogWriter:
    """Quan ly file CSV co flush ngay va ho tro rotate theo tung luot chay."""

    def __init__(self, path: str, header: list):
        self.path = os.path.expanduser(path)
        self.header = header
        self._ensure_file(self.path)

    def _ensure_file(self, path: str) -> None:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(self.header)
                f.flush()

    def write(self, row: list) -> None:
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)
            f.flush()

    def rotate(self, new_path: str) -> None:
        self.path = os.path.expanduser(new_path)
        self._ensure_file(self.path)


class BridgeService:
    """Dieu phoi CoAP <-> MQTT thread-safe tren 1 event loop asyncio duy nhat."""

    def __init__(self, args: argparse.Namespace):
        import aiocoap
        import paho.mqtt.client as mqtt

        self._aiocoap = aiocoap
        self._mqtt = mqtt

        self.group = args.group
        self.broker_host = args.broker
        self.broker_port = args.port
        self.keepalive = args.keepalive
        self.default_esp_ip = args.esp_ip
        self.log_dir = os.path.expanduser(args.log_dir)
        os.makedirs(self.log_dir, exist_ok=True)

        self.data_log = CsvLogWriter(
            os.path.join(self.log_dir, "bridge_log.csv"),
            ["key", "t_accept", "t_pub_submit", "t_puback", "q_len"],
        )
        self.events_log = CsvLogWriter(
            os.path.join(self.log_dir, "bridge_events.csv"),
            ["t_ms", "event", "detail"],
        )

        self.fifo = TelemetryFIFOQueue(max_size=args.max_queue)
        self.dedup = CoapDedupCache(max_entries=512, ttl_s=247.0)
        self.device_ip_map: Dict[str, str] = {"esp32-1": self.default_esp_ip}

        self.cmd_queues: Dict[str, "asyncio.Queue[str]"] = {}
        self.cmd_tasks: Dict[str, "asyncio.Task[None]"] = {}
        self.client_ctx = None
        self.main_loop: Optional[asyncio.AbstractEventLoop] = None
        self.mqtt_connected = False
        self.session_present = False
        self.last_connect_ms = 0
        self.last_disconnect_ms = 0

        self.mqtt_client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"bridge-{self.group}",
            clean_session=False,
        )
        self.mqtt_client.on_connect = self._on_mqtt_connect_thread
        self.mqtt_client.on_disconnect = self._on_mqtt_disconnect_thread
        self.mqtt_client.on_publish = self._on_mqtt_publish_thread
        self.mqtt_client.on_message = self._on_mqtt_message_thread
        self.mqtt_client.reconnect_delay_set(min_delay=1, max_delay=8)

    def _log_event(self, event: str, detail: str, t_ms: Optional[int] = None) -> None:
        ts = now_ms() if t_ms is None else int(t_ms)
        self.events_log.write([ts, event, detail])
        print(f"[{event}] t={ts} {detail}", flush=True)

    # --- Paho callbacks (chay tren thread Paho, CHI day su kien ve asyncio loop) ---

    def _on_mqtt_connect_thread(self, client, userdata, flags, rc, properties=None):
        t_ms = now_ms()
        ok = (rc == 0)
        sp = bool(getattr(flags, "session_present", False))
        if ok:
            client.subscribe(f"ee4266/{self.group}/+/cmd/led", qos=1)
        if self.main_loop:
            self.main_loop.call_soon_threadsafe(self._handle_mqtt_connect, ok, str(rc), sp, t_ms)

    def _on_mqtt_disconnect_thread(self, client, userdata, disconnect_flags, rc, properties=None):
        t_ms = now_ms()
        if self.main_loop:
            self.main_loop.call_soon_threadsafe(self._handle_mqtt_disconnect, str(rc), t_ms)

    def _on_mqtt_publish_thread(self, client, userdata, mid, reason_code, properties=None):
        t_ms = now_ms()
        if self.main_loop:
            self.main_loop.call_soon_threadsafe(self._handle_mqtt_puback, int(mid), t_ms)

    def _on_mqtt_message_thread(self, client, userdata, msg):
        t_ms = now_ms()
        parts = msg.topic.split("/")
        dev = parts[2] if len(parts) >= 5 else "esp32-1"
        raw_cmd = msg.payload.decode("utf-8", errors="replace")
        if self.main_loop:
            self.main_loop.call_soon_threadsafe(self._handle_cmd_recv, dev, msg.topic, raw_cmd, t_ms)

    # --- Cac handler chay an toan tren main_loop (khong race condition) ---

    def _handle_mqtt_connect(self, ok: bool, rc_str: str, session_present: bool, t_ms: int) -> None:
        self.mqtt_connected = ok
        self.session_present = session_present
        if ok:
            self.last_connect_ms = t_ms
            reset_n = 0
            if not session_present:
                reset_n = self.fifo.reset_all_inflight()
            self._log_event(
                "MQTT_CONNECT",
                f"rc={rc_str} session_present={session_present} q_len={len(self.fifo)} reset_inflight={reset_n}",
                t_ms=t_ms,
            )
        else:
            self._log_event("MQTT_CONNECT_FAIL", f"rc={rc_str} q_len={len(self.fifo)}", t_ms=t_ms)

    def _handle_mqtt_disconnect(self, rc_str: str, t_ms: int) -> None:
        self.mqtt_connected = False
        self.last_disconnect_ms = t_ms
        # Khong xoa hang doi; reset in_flight de khi reconnect se gui lai FIFO neu mat session
        self._log_event("MQTT_DISCONNECT", f"rc={rc_str} q_len={len(self.fifo)}", t_ms=t_ms)

    def _handle_mqtt_puback(self, mid: int, t_ms: int) -> None:
        res = self.fifo.handle_puback(mid, t_ms)
        if res is None:
            return
        item, q_len = res
        self.data_log.write([
            item["key"],
            item["t_accept"],
            item["t_pub_submit"],
            item["t_puback"],
            q_len,
        ])
        print(f"[PUBACK] key={item['key']} mid={mid} q_len={q_len}", flush=True)

    def _handle_cmd_recv(self, dev: str, topic: str, raw_cmd: str, t_ms: int) -> None:
        self._log_event("CMD_RECV", f"dev={dev} topic={topic} payload={raw_cmd}", t_ms=t_ms)
        if dev not in self.cmd_queues:
            q: "asyncio.Queue[str]" = asyncio.Queue()
            self.cmd_queues[dev] = q
            self.cmd_tasks[dev] = asyncio.create_task(self._cmd_dispatcher_for_dev(dev, q))
        self.cmd_queues[dev].put_nowait(raw_cmd)

    # --- Luong A: Xu ly CoAP POST /telemetry ---

    def handle_telemetry_post(self, request) -> Any:
        from aiocoap.numbers.codes import Code

        peer_ip, peer_port = extract_peer(request.remote)
        mid = getattr(request, "mid", None)

        if mid is not None:
            cached = self.dedup.get(peer_ip, peer_port, mid)
            if cached is not None:
                self._log_event(
                    "COAP_DUP",
                    f"peer={peer_ip}:{peer_port} mid={mid} total_dup={self.dedup.dup_coap_count}",
                )
                return self._aiocoap.Message(code=Code.CHANGED, payload=cached)

        raw_payload = request.payload.decode("utf-8", errors="replace")
        try:
            data = json.loads(raw_payload)
            sample_key = f"{data.get('run')}:{data.get('dev')}:{data.get('boot')}:{data.get('seq')}"
            dev = str(data.get("dev", "esp32-1"))
        except Exception:
            sample_key = f"raw:{now_ms()}"
            dev = "esp32-1"

        if peer_ip.startswith("10.42.0."):
            self.device_ip_map[dev] = peer_ip

        # F5(2): Dua vao FIFO TRUOC, sau do moi tra 2.04 Changed
        t_accept = now_ms()
        topic = f"ee4266/{self.group}/{dev}/sensor/temp"
        dropped, q_len = self.fifo.enqueue(sample_key, topic, raw_payload, t_accept)
        if dropped is not None:
            self._log_event(
                "QUEUE_OVERFLOW",
                f"dropped_key={dropped['key']} total_dropped={self.fifo.dropped_overflow} q_len={q_len}",
                t_ms=t_accept,
            )

        resp_bytes = b"2.04"
        if mid is not None:
            self.dedup.put(peer_ip, peer_port, mid, resp_bytes)

        print(f"[CoAP ACCEPT] key={sample_key} peer={peer_ip}:{peer_port} q_len={q_len} -> 2.04", flush=True)
        return self._aiocoap.Message(code=Code.CHANGED, payload=resp_bytes)

    def get_status_dict(self) -> Dict[str, Any]:
        return {
            "q_len": len(self.fifo),
            "in_flight": self.fifo.inflight_count(),
            "mqtt_connected": self.mqtt_connected,
            "session_present": self.session_present,
            "dropped_overflow": self.fifo.dropped_overflow,
            "dup_coap_count": self.dedup.dup_coap_count,
            "last_connect_ms": self.last_connect_ms,
            "last_disconnect_ms": self.last_disconnect_ms,
            "device_ip_map": self.device_ip_map,
            "log_file": self.data_log.path,
            "events_file": self.events_log.path,
        }

    def handle_bridge_control(self, raw_payload: bytes) -> Tuple[bool, Dict[str, Any]]:
        try:
            obj = json.loads(raw_payload.decode("utf-8", errors="replace"))
        except Exception:
            return False, {"ok": False, "err": "bad_json"}

        action = obj.get("action", "")
        if action == "rotate_logs":
            log_file = obj.get("log_file")
            events_file = obj.get("events_file")
            if log_file:
                self.data_log.rotate(str(log_file))
            if events_file:
                self.events_log.rotate(str(events_file))
            return True, {"ok": True, "log_file": self.data_log.path, "events_file": self.events_log.path}
        if action == "set_esp_ip":
            dev = str(obj.get("dev", "esp32-1"))
            ip = str(obj.get("ip", "")).strip()
            if not ip:
                return False, {"ok": False, "err": "missing_ip"}
            self.device_ip_map[dev] = ip
            return True, {"ok": True, "device_ip_map": self.device_ip_map}
        if action == "reset_stats":
            self.fifo.dropped_overflow = 0
            self.dedup.dup_coap_count = 0
            return True, {"ok": True, "status": self.get_status_dict()}
        return False, {"ok": False, "err": "unknown_action"}

    # --- Vong lap publish MQTT QoS 1 FIFO (F5(3)-(4)) ---

    async def mqtt_publisher_loop(self) -> None:
        while True:
            if self.mqtt_connected:
                # Bao ve neu 1 ban tin bi treo in_flight qua lau
                stale_n = self.fifo.reset_stale_inflight(now_ms(), stale_ms=30000)
                if stale_n > 0:
                    self._log_event("INFLIGHT_RETRY", f"reset_stale={stale_n} q_len={len(self.fifo)}")

                head = self.fifo.peek_ready()
                if head is not None:
                    t_submit = now_ms()
                    info = self.mqtt_client.publish(head["topic"], head["payload"], qos=1)
                    if info.rc == self._mqtt.MQTT_ERR_SUCCESS:
                        # An toan tuyet doi vi _handle_mqtt_puback chi chay tren event loop sau khi await
                        self.fifo.mark_in_flight(head, info.mid, t_submit)
                    else:
                        self._log_event("MQTT_PUB_ERR", f"key={head['key']} rc={info.rc}", t_ms=t_submit)
            await asyncio.sleep(0.01)

    # --- Luong C: Gui lenh tuan tu theo tung actuator (F6) ---

    async def _cmd_dispatcher_for_dev(self, dev: str, q: "asyncio.Queue[str]") -> None:
        from aiocoap.numbers.codes import Code

        ack_topic = f"ee4266/{self.group}/{dev}/cmd/led/ack"
        while True:
            raw_cmd = await q.get()
            try:
                cmd_obj = json.loads(raw_cmd)
            except Exception:
                self._log_event("CMD_BAD_JSON", f"dev={dev} payload={raw_cmd}")
                continue

            cmd_id = cmd_obj.get("cmd_id", "")
            ttl_ms = int(cmd_obj.get("ttl_ms", 10000) or 10000)

            expired_ack = check_cmd_ttl_at_bridge(cmd_obj, now_ms())
            if expired_ack is not None:
                ack_payload = json.dumps(expired_ack)
                self.mqtt_client.publish(ack_topic, ack_payload, qos=1)
                self._log_event("CMD_EXPIRED_BRIDGE", f"dev={dev} ack={ack_payload}")
                continue

            esp_ip = self.device_ip_map.get(dev, self.default_esp_ip)
            uri = f"coap://{esp_ip}:5683/actuator/led"
            req = self._aiocoap.Message(
                code=Code.PUT,
                mtype=self._aiocoap.CON,
                uri=uri,
                payload=raw_cmd.encode("utf-8"),
            )
            timeout_s = min(45.0, max(12.0, ttl_ms / 1000.0 + 2.0))
            try:
                resp = await asyncio.wait_for(self.client_ctx.request(req).response, timeout=timeout_s)
                if resp.code != Code.CHANGED:
                    self._log_event(
                        "CMD_BAD_CODE",
                        f"dev={dev} cmd_id={cmd_id} code={resp.code}",
                    )
                    continue
                ack_payload = resp.payload.decode("utf-8", errors="replace")
                json.loads(ack_payload)  # dam bao JSON hop le truoc khi publish
                self.mqtt_client.publish(ack_topic, ack_payload, qos=1)
                self._log_event("CMD_ACK", f"dev={dev} code={resp.code} ack={ack_payload}")
            except Exception as e:
                self._log_event("CMD_FAIL", f"dev={dev} uri={uri} cmd_id={cmd_id} err={e}")

    async def run(self) -> None:
        from aiocoap import resource
        from aiocoap.numbers.codes import Code

        self.main_loop = asyncio.get_running_loop()
        self.client_ctx = await self._aiocoap.Context.create_client_context()

        service = self

        class TelemetryResource(resource.Resource):
            async def render_post(self, request):
                return service.handle_telemetry_post(request)

        class BridgeStatusResource(resource.Resource):
            async def render_get(self, request):
                payload = json.dumps(service.get_status_dict()).encode("utf-8")
                return service._aiocoap.Message(code=Code.CONTENT, payload=payload)

        class BridgeControlResource(resource.Resource):
            async def render_post(self, request):
                ok, body = service.handle_bridge_control(request.payload)
                code = Code.CHANGED if ok else Code.BAD_REQUEST
                return service._aiocoap.Message(code=code, payload=json.dumps(body).encode("utf-8"))

        root = resource.Site()
        root.add_resource(["telemetry"], TelemetryResource())
        root.add_resource(["bridge_status"], BridgeStatusResource())
        root.add_resource(["bridge_control"], BridgeControlResource())
        await self._aiocoap.Context.create_server_context(root, bind=("0.0.0.0", 5683))

        self.mqtt_client.connect_async(self.broker_host, self.broker_port, keepalive=self.keepalive)
        self.mqtt_client.loop_start()
        print(
            f"[BRIDGE] Ready on 0.0.0.0:5683 [/telemetry,/bridge_status,/bridge_control] -> "
            f"{self.broker_host}:{self.broker_port} (max_queue={self.fifo.max_size})",
            flush=True,
        )

        await self.mqtt_publisher_loop()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EE4266 CoAP <-> MQTT Bridge (F5, F6)")
    parser.add_argument("--broker", default="192.168.100.2", help="IP Mosquitto Broker")
    parser.add_argument("--port", type=int, default=1883, help="Cong MQTT")
    parser.add_argument("--group", default="g03", help="Ma nhom")
    parser.add_argument("--esp-ip", default="10.42.0.99", help="IP mac dinh cua ESP32")
    parser.add_argument("--keepalive", type=int, default=30, help="Keep Alive MQTT (s)")
    parser.add_argument("--max-queue", type=int, default=500, help="Kich thuoc hang doi FIFO")
    parser.add_argument("--log-dir", default=os.path.expanduser("~/ee4266/gateway"), help="Thu muc ghi log")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(BridgeService(args).run())
