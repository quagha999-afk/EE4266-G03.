#!/usr/bin/env bash
export HOME=/home/pi
export PYTHONPATH="/home/pi/.local/lib/python3.13/site-packages:${PYTHONPATH:-}"
ESP_IP="${1:-10.42.0.99}"
BASE_DIR="/home/pi/ee4266/experiments"
RUN_EXP="/home/pi/ee4266/gateway/run_exp.py"

cleanup_net() {
  tc qdisc del dev wlan0 root 2>/dev/null || true
  tc qdisc del dev wlan0 ingress 2>/dev/null || true
  tc qdisc del dev ifb0 root 2>/dev/null || true
  tc qdisc del dev eth0 root 2>/dev/null || true
  tc qdisc del dev eth0 ingress 2>/dev/null || true
  tc qdisc del dev ifb1 root 2>/dev/null || true
  ip link set dev eth0 up 2>/dev/null || true
  chown -R pi:pi "$BASE_DIR" 2>/dev/null || true
}

echo "=== OVERNIGHT M3 START: $(date '+%Y-%m-%d %H:%M:%S') (ESP_IP=$ESP_IP) ==="
cleanup_net

echo "--- [1/5] E2-L20 (15 luot) START: $(date '+%H:%M:%S') ---"
for rep in 1 2 3; do
  python3 "$RUN_EXP" --exp E2-L20 --modes A-CON,A-NON,B-Q0,B-Q1,B-Q2 --shuffle --seed $((220 + rep)) --rep "$rep" --esp-ip "$ESP_IP" --base-dir "$BASE_DIR" || echo "[WARN] E2-L20 rep=$rep exit=$?"
done
cleanup_net

echo "--- [2/5] E3-L10 (5 luot) START: $(date '+%H:%M:%S') ---"
python3 "$RUN_EXP" --exp E3-L10 --modes A-CON,A-NON,B-Q0,B-Q1,B-Q2 --shuffle --seed 301 --rep 1 --esp-ip "$ESP_IP" --base-dir "$BASE_DIR" || echo "[WARN] E3-L10 exit=$?"
cleanup_net

echo "--- [3/5] E4-D50 (5 luot) START: $(date '+%H:%M:%S') ---"
python3 "$RUN_EXP" --exp E4-D50 --modes A-CON,A-NON,B-Q0,B-Q1,B-Q2 --shuffle --seed 401 --rep 1 --esp-ip "$ESP_IP" --base-dir "$BASE_DIR" || echo "[WARN] E4-D50 exit=$?"
cleanup_net

echo "--- [4/5] E5a (6 luot) START: $(date '+%H:%M:%S') ---"
for rep in 1 2 3; do
  python3 "$RUN_EXP" --exp E5a --modes A-CON,B-Q1 --shuffle --seed $((500 + rep)) --rep "$rep" --esp-ip "$ESP_IP" --base-dir "$BASE_DIR" || echo "[WARN] E5a rep=$rep exit=$?"
done
cleanup_net

echo "--- [5/5] E5b (6 luot) START: $(date '+%H:%M:%S') ---"
for rep in 1 2 3; do
  python3 "$RUN_EXP" --exp E5b --modes A-CON,B-Q1 --shuffle --seed $((510 + rep)) --rep "$rep" --esp-ip "$ESP_IP" --base-dir "$BASE_DIR" || echo "[WARN] E5b rep=$rep exit=$?"
done
cleanup_net

echo "=== SUMMARY ($(date '+%Y-%m-%d %H:%M:%S')) ==="
python3 -c "
import glob, json, os
pats = ['E2-L20-*', 'E3-L10-*', 'E4-D50-*', 'E5a-*', 'E5b-*']
dirs = sorted({d for p in pats for d in glob.glob(os.path.join('$BASE_DIR', p)) if os.path.isdir(d)})
print(f'Total dirs: {len(dirs)}')
for d in dirs:
    rj = os.path.join(d, 'run.json')
    if not os.path.exists(rj):
        print(os.path.basename(d), 'NO run.json')
        continue
    j = json.load(open(rj))
    print(os.path.basename(d), 'clock_valid=', j.get('clock_check', {}).get('valid'), 'boot_chg=', j.get('boot_changed'), 'offload=', j.get('offload_disabled'))
"
chown -R pi:pi "$BASE_DIR" 2>/dev/null || true
echo "=== OVERNIGHT M3 FINISHED: $(date '+%Y-%m-%d %H:%M:%S') ==="
