import asyncio
import csv
import json
import os
import time
from collections import deque
import aiocoap
from aiocoap import resource
from aiocoap.numbers.codes import Code
import paho.mqtt.client as mqtt

GROUP = "g03"
BROKER_HOST = "192.168.100.2"
BROKER_PORT = 1883
MAX_QUEUE = 500
MAX_DEDUP = 256
LOG_FILE = os.path.expanduser("~/ee4266/gateway/bridge_log.csv")

# Mặc định IP của ESP32-S3 (tự động cập nhật khi ESP32 gửi telemetry)
device_ip_map = {"esp32-1": "10.42.0.99"}

# Luồng A: Hàng đợi FIFO tối đa 500 mẫu (F5)
fifo_queue = deque()
dedup_cache = {}
inflight_mqtt = {}

# Luồng C: Hàng đợi lệnh điều khiển gửi tuần tự (F6)
cmd_queue = asyncio.Queue()
main_loop = None

dropped_overflow = 0
dup_coap_count = 0

if not os.path.exists(LOG_FILE):
    with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(["key", "t_accept", "t_pub_submit", "t_puback", "q_len"])

def now_ms():
    return int(time.time() * 1000)

def write_bridge_log(key, t_accept, t_pub_submit, t_puback, q_len):
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([key, t_accept, t_pub_submit, t_puback, q_len])

mqtt_client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"bridge-{GROUP}",
    clean_session=False
)
mqtt_connected = False

def on_mqtt_connect(client, userdata, flags, rc, properties=None):
    global mqtt_connected
    mqtt_connected = (rc == 0)
    if mqtt_connected:
        client.subscribe(f"ee4266/{GROUP}/+/cmd/led", qos=1)
    print(f"[MQTT] Connected rc={rc}, queue_len={len(fifo_queue)}", flush=True)

def on_mqtt_disconnect(client, userdata, disconnect_flags, rc, properties=None):
    global mqtt_connected
    mqtt_connected = False
    print(f"[MQTT] Disconnected rc={rc}, queue_len={len(fifo_queue)}", flush=True)

def on_mqtt_publish(client, userdata, mid, reason_code, properties=None):
    item = inflight_mqtt.pop(mid, None)
    if item and fifo_queue and fifo_queue[0]["key"] == item["key"]:
        fifo_queue.popleft()
        t_puback = now_ms()
        write_bridge_log(item["key"], item["t_accept"], item["t_pub_submit"], t_puback, len(fifo_queue))
        print(f"[PUBACK] key={item['key']} q_len={len(fifo_queue)}", flush=True)

def on_mqtt_message(client, userdata, msg):
    # Nhận lệnh từ Server trên topic ee4266/g03/<dev>/cmd/led
    parts = msg.topic.split("/")
    dev = parts[2] if len(parts) >= 5 else "esp32-1"
    raw_cmd = msg.payload.decode("utf-8", errors="replace")
    print(f"[CMD RECV] topic={msg.topic} payload={raw_cmd}", flush=True)
    if main_loop:
        main_loop.call_soon_threadsafe(cmd_queue.put_nowait, (dev, raw_cmd))

mqtt_client.on_connect = on_mqtt_connect
mqtt_client.on_disconnect = on_mqtt_disconnect
mqtt_client.on_publish = on_mqtt_publish
mqtt_client.on_message = on_mqtt_message
mqtt_client.reconnect_delay_set(min_delay=1, max_delay=8)

class TelemetryResource(resource.Resource):
    async def render_post(self, request):
        global dropped_overflow, dup_coap_count
        peer = getattr(request.remote, "uri_host", None) or str(request.remote)
        mid = getattr(request, "mid", None)
        dedup_key = (peer, mid)

        if mid is not None and dedup_key in dedup_cache:
            dup_coap_count += 1
            print(f"[CoAP DUP] peer={peer} mid={mid} -> return cached 2.04", flush=True)
            return aiocoap.Message(code=Code.CHANGED, payload=dedup_cache[dedup_key])

        raw_payload = request.payload.decode("utf-8", errors="replace")
        try:
            data = json.loads(raw_payload)
            sample_key = f"{data.get('run')}:{data.get('dev')}:{data.get('boot')}:{data.get('seq')}"
            dev = data.get("dev", "esp32-1")
        except Exception:
            sample_key = f"raw:{now_ms()}"
            dev = "esp32-1"

        # Lưu IP thực tế của thiết bị để gửi lệnh chiều xuống chính xác
        clean_ip = peer.split("%")[0].strip("[]")
        if clean_ip.startswith("10.42.0."):
            device_ip_map[dev] = clean_ip

        if len(fifo_queue) >= MAX_QUEUE:
            dropped = fifo_queue.popleft()
            dropped_overflow += 1
            print(f"[QUEUE FULL] Dropped oldest={dropped['key']} total_dropped={dropped_overflow}", flush=True)

        t_accept = now_ms()
        fifo_queue.append({
            "key": sample_key,
            "topic": f"ee4266/{GROUP}/{dev}/sensor/temp",
            "payload": raw_payload,
            "t_accept": t_accept,
            "in_flight": False,
        })

        resp_bytes = b"2.04"
        if mid is not None:
            if len(dedup_cache) >= MAX_DEDUP:
                dedup_cache.pop(next(iter(dedup_cache)))
            dedup_cache[dedup_key] = resp_bytes

        print(f"[CoAP ACCEPT] key={sample_key} q_len={len(fifo_queue)} -> 2.04", flush=True)
        return aiocoap.Message(code=Code.CHANGED, payload=resp_bytes)

async def mqtt_publisher_loop():
    while True:
        if mqtt_connected and fifo_queue and not fifo_queue[0]["in_flight"]:
            head = fifo_queue[0]
            t_submit = now_ms()
            info = mqtt_client.publish(head["topic"], head["payload"], qos=1)
            if info.rc == mqtt.MQTT_ERR_SUCCESS:
                head["in_flight"] = True
                head["t_pub_submit"] = t_submit
                inflight_mqtt[info.mid] = head
        await asyncio.sleep(0.01)

async def cmd_dispatcher_loop():
    # Tạo context client CoAP dùng để gửi lệnh PUT CON tuần tự xuống ESP32
    client_ctx = await aiocoap.Context.create_client_context()
    while True:
        dev, raw_cmd = await cmd_queue.get()
        ack_topic = f"ee4266/{GROUP}/{dev}/cmd/led/ack"
        try:
            cmd_obj = json.loads(raw_cmd)
        except Exception:
            continue

        cmd_id = cmd_obj.get("cmd_id", "")
        ver = cmd_obj.get("ver", 0)
        ts = cmd_obj.get("ts", 0)
        ttl_ms = cmd_obj.get("ttl_ms", 10000)
        led_val = cmd_obj.get("led", 0)

        # Mục 5.3: Bridge kiểm tra TTL trước khi bắn gói CoAP qua Wi-Fi
        if ts > 0 and (now_ms() - ts) > ttl_ms:
            ack_payload = json.dumps({
                "cmd_id": cmd_id,
                "ver": ver,
                "led": led_val,
                "status": "expired",
                "t_applied": now_ms()
            })
            mqtt_client.publish(ack_topic, ack_payload, qos=1)
            print(f"[CMD EXPIRED AT BRIDGE] {ack_payload}", flush=True)
            continue

        esp_ip = device_ip_map.get(dev, "10.42.0.99")
        uri = f"coap://{esp_ip}:5683/actuator/led"
        req = aiocoap.Message(
            code=Code.PUT,
            mtype=aiocoap.CON,
            uri=uri,
            payload=raw_cmd.encode("utf-8")
        )
        try:
            resp = await asyncio.wait_for(client_ctx.request(req).response, timeout=10.0)
            ack_payload = resp.payload.decode("utf-8", errors="replace")
            mqtt_client.publish(ack_topic, ack_payload, qos=1)
            print(f"[CMD ACK] code={resp.code} payload={ack_payload}", flush=True)
        except Exception as e:
            print(f"[CMD FAIL] uri={uri} cmd_id={cmd_id} err={e}", flush=True)

async def main():
    global main_loop
    main_loop = asyncio.get_running_loop()

    mqtt_client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=30)
    mqtt_client.loop_start()

    root = resource.Site()
    root.add_resource(["telemetry"], TelemetryResource())
    await aiocoap.Context.create_server_context(root, bind=("0.0.0.0", 5683))
    print("[BRIDGE] CoAP server 0.0.0.0:5683/telemetry & CMD dispatcher ready...", flush=True)

    await asyncio.gather(
        mqtt_publisher_loop(),
        cmd_dispatcher_loop()
    )

if __name__ == "__main__":
    asyncio.run(main())
