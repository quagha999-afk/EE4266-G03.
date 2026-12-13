import csv
import os
import time
import paho.mqtt.client as mqtt

GROUP = "g03"  
BROKER = "192.168.100.2"
TOPIC = f"ee4266/{GROUP}/#"
LOG_FILE = "raw_logger.csv"

if not os.path.exists(LOG_FILE):
    with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(["t_recv_ms", "topic", "qos", "dup", "retain", "payload"])

def on_connect(client, userdata, flags, rc, properties=None):
    print(f"[Connected] rc={rc}, session_present={flags.session_present}")
    client.subscribe(TOPIC, qos=2)

def on_subscribe(client, userdata, mid, granted_qos, properties=None):
    # Yêu cầu F7: xác nhận QoS được cấp trong SUBACK phải là 2
    print(f"[SUBACK] Granted QoS: {granted_qos}")

def on_message(client, userdata, msg):
    t_recv_ms = int(time.time() * 1000)
    payload_str = msg.payload.decode("utf-8", errors="replace")
    row = [t_recv_ms, msg.topic, msg.qos, int(msg.dup), int(msg.retain), payload_str]
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)
    print(row)

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"logger-{GROUP}",
    clean_session=False
)
client.on_connect = on_connect
client.on_subscribe = on_subscribe
client.on_message = on_message

client.connect(BROKER, 1883, keepalive=30)
client.loop_forever()