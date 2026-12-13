import json
import time
import paho.mqtt.client as mqtt

GROUP = "g03"
DEV = "esp32-1"
BROKER = "192.168.100.2"
CMD_TOPIC = f"ee4266/{GROUP}/{DEV}/cmd/led"
ACK_TOPIC = f"ee4266/{GROUP}/{DEV}/cmd/led/ack"

sent_times = {}

def now_ms():
    return int(time.time() * 1000)

def on_connect(client, userdata, flags, rc, properties=None):
    client.subscribe(ACK_TOPIC, qos=1)
    print(f"[SERVER CMD] Connected & subscribed to {ACK_TOPIC}")

def on_message(client, userdata, msg):
    t_recv = now_ms()
    payload = msg.payload.decode("utf-8", errors="replace")
    data = json.loads(payload)
    cmd_id = data.get("cmd_id")
    t_sent = sent_times.get(cmd_id)
    rtt = (t_recv - t_sent) if t_sent else -1
    print(f"[ACK RECV] rtt={rtt} ms | payload={payload}")

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id="cmd-sender-g03")
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, 1883, keepalive=30)
client.loop_start()
time.sleep(1)

def send_command(cmd_id, ver, led, ttl_ms=10000, offset_ts=0):
    t_send = now_ms() + offset_ts
    sent_times[cmd_id] = now_ms()
    cmd = {
        "cmd_id": cmd_id,
        "ver": ver,
        "ts": t_send,
        "ttl_ms": ttl_ms,
        "led": led
    }
    raw = json.dumps(cmd)
    print(f"\n[SEND] {raw}")
    client.publish(CMD_TOPIC, raw, qos=1)
    time.sleep(1.5)

# 1. Bat LED (applied)
send_command("g03-000001", ver=1, led=1)
# 2. Gui lap lai y het cmd_id tren (duplicate - khong doi LED)
send_command("g03-000001", ver=1, led=1)
# 3. Gui lenh ver cu (stale - bi bo qua)
send_command("g03-000002", ver=1, led=0)
# 4. Gui lenh qua han ttl_ms (expired - bi bo qua)
send_command("g03-000003", ver=2, led=0, ttl_ms=5000, offset_ts=-20000)
# 5. Tat LED hop le (applied)
send_command("g03-000004", ver=3, led=0)

time.sleep(2)
client.loop_stop()