"""Unit test offline cho logic loi M1/M2 (khong can phan cung, mang, hay file du lieu that).

Chay tu thu muc goc repo:
    python analysis/test_logic_offline.py -v
"""

import csv
import json
import os
import struct
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gateway"))
sys.path.insert(0, os.path.join(ROOT, "server"))
sys.path.insert(0, os.path.join(ROOT, "analysis"))

from bridge import CoapDedupCache, TelemetryFIFOQueue, check_cmd_ttl_at_bridge  # noqa: E402
from run_exp import (  # noqa: E402
    build_netem_commands,
    compute_clock_metrics,
    offload_is_disabled,
    parse_ethtool_offload,
    shuffle_modes,
)
from logger import parse_granted_qos  # noqa: E402
from send_cmd import CmdTracker  # noqa: E402
from check_clock import summarize_sntp  # noqa: E402
from analyze import analyze_run_dir, calc_pcap_ip_bytes  # noqa: E402


class FakeReasonCode:
    def __init__(self, value: int):
        self.value = value


class Esp32LedContractRef:
    """Mo phong dung logic hnd_put_led() trong firmware/esp32_node/main/esp32_node.c."""

    def __init__(self, history_len: int = 32):
        self.history_len = history_len
        self.hist = []
        self.led_state = 0
        self.last_ver = -1
        self.gpio_writes = 0

    def handle_put_led(self, cmd: dict, t_now_ms: int) -> dict:
        cmd_id = cmd.get("cmd_id", "")
        ver = int(cmd.get("ver", 0))
        ts = int(cmd.get("ts", 0))
        ttl = int(cmd.get("ttl_ms", 10000))
        led_req = int(cmd.get("led", self.led_state))

        for rec in self.hist:
            if cmd_id and rec["cmd_id"] == cmd_id:
                return {
                    "cmd_id": rec["cmd_id"],
                    "ver": rec["ver"],
                    "led": rec["led"],
                    "status": "duplicate",
                    "t_applied": rec["t_applied"],
                }

        if ver <= self.last_ver:
            status = "stale"
        elif ts > 0 and (t_now_ms - ts) > ttl:
            status = "expired"
        else:
            status = "applied"
            self.led_state = 1 if led_req != 0 else 0
            self.gpio_writes += 1
            self.last_ver = ver

        rec = {
            "cmd_id": cmd_id,
            "ver": ver,
            "led": self.led_state,
            "t_applied": t_now_ms,
        }
        if len(self.hist) >= self.history_len:
            self.hist.pop(0)
        self.hist.append(rec)
        return {
            "cmd_id": cmd_id,
            "ver": ver,
            "led": self.led_state,
            "status": status,
            "t_applied": t_now_ms,
        }


class TestCoapDedupCache(unittest.TestCase):
    def test_dedup_by_ip_port_mid_and_ttl(self):
        cache = CoapDedupCache(max_entries=3, ttl_s=10.0)
        self.assertIsNone(cache.get("10.42.0.50", 50000, 1234, now_s=100.0))
        cache.put("10.42.0.50", 50000, 1234, b"2.04", now_s=100.0)

        # Cung (ip, port, mid) -> hit
        self.assertEqual(cache.get("10.42.0.50", 50000, 1234, now_s=105.0), b"2.04")
        self.assertEqual(cache.dup_coap_count, 1)

        # Khac port hoac khac mid -> miss (khong drop nham mau moi)
        self.assertIsNone(cache.get("10.42.0.50", 50001, 1234, now_s=105.0))
        self.assertIsNone(cache.get("10.42.0.50", 50000, 1235, now_s=105.0))

        # Het TTL -> miss
        self.assertIsNone(cache.get("10.42.0.50", 50000, 1234, now_s=111.0))

    def test_max_entries_eviction(self):
        cache = CoapDedupCache(max_entries=2, ttl_s=100.0)
        cache.put("10.42.0.10", 5000, 1, b"r1", now_s=1.0)
        cache.put("10.42.0.10", 5000, 2, b"r2", now_s=2.0)
        cache.put("10.42.0.10", 5000, 3, b"r3", now_s=3.0)
        self.assertEqual(len(cache), 2)
        self.assertIsNone(cache.get("10.42.0.10", 5000, 1, now_s=4.0))
        self.assertEqual(cache.get("10.42.0.10", 5000, 2, now_s=4.0), b"r2")


class TestTelemetryFIFOQueue(unittest.TestCase):
    def test_fifo_puback_only_pop(self):
        q = TelemetryFIFOQueue(max_size=500)
        q.enqueue("k1", "t", "p1", 1000)
        q.enqueue("k2", "t", "p2", 2000)

        head = q.peek_ready()
        self.assertEqual(head["key"], "k1")
        q.mark_in_flight(head, mid=10, t_pub_submit_ms=1005)

        # Chua PUBACK -> khong gui tiep k2, k1 van o trong hang doi
        self.assertIsNone(q.peek_ready())
        self.assertEqual(len(q), 2)

        # PUBACK sai mid -> khong xoa
        self.assertIsNone(q.handle_puback(999, 1010))
        self.assertEqual(len(q), 2)

        # PUBACK dung mid -> xoa k1, tra ve dung q_len=1
        res = q.handle_puback(10, 1012)
        self.assertIsNotNone(res)
        item, q_len = res
        self.assertEqual(item["key"], "k1")
        self.assertEqual(item["t_puback"], 1012)
        self.assertEqual(q_len, 1)
        self.assertEqual(q.peek_ready()["key"], "k2")

    def test_overflow_500_drops_oldest_and_cleans_inflight(self):
        q = TelemetryFIFOQueue(max_size=500)
        for i in range(1, 501):
            dropped, q_len = q.enqueue(f"k{i}", "t", f"p{i}", i * 1000)
            self.assertIsNone(dropped)
            self.assertEqual(q_len, i)

        # Danh dau mau 1 dang in_flight roi day them 5 mau nua
        head = q.peek_ready()
        q.mark_in_flight(head, mid=77, t_pub_submit_ms=500001)

        dropped_keys = []
        for i in range(501, 506):
            dropped, q_len = q.enqueue(f"k{i}", "t", f"p{i}", i * 1000)
            self.assertIsNotNone(dropped)
            dropped_keys.append(dropped["key"])
            self.assertEqual(q_len, 500)

        self.assertEqual(dropped_keys, ["k1", "k2", "k3", "k4", "k5"])
        self.assertEqual(q.dropped_overflow, 5)
        self.assertEqual(q.queue[0]["key"], "k6")
        self.assertEqual(q.queue[-1]["key"], "k505")

        # PUBACK tre cua k1 (da bi drop) khong duoc lam hong k6
        self.assertIsNone(q.handle_puback(77, 506000))
        self.assertEqual(q.peek_ready()["key"], "k6")

    def test_store_and_forward_drain_in_order(self):
        q = TelemetryFIFOQueue(max_size=500)
        for seq in range(1, 35):
            q.enqueue(f"r:d:1:{seq}", "t", f"p{seq}", seq * 1000)
        drained = []
        mid = 1
        while True:
            head = q.peek_ready()
            if head is None:
                break
            q.mark_in_flight(head, mid, 40000 + mid)
            item, _ = q.handle_puback(mid, 40002 + mid)
            drained.append(item["key"])
            mid += 1
        self.assertEqual(drained, [f"r:d:1:{seq}" for seq in range(1, 35)])
        self.assertEqual(len(q), 0)

    def test_reset_all_inflight_after_session_loss(self):
        q = TelemetryFIFOQueue(max_size=500)
        q.enqueue("k1", "t", "p1", 1000)
        q.mark_in_flight(q.peek_ready(), mid=5, t_pub_submit_ms=1010)
        self.assertEqual(q.reset_all_inflight(), 1)
        self.assertEqual(q.peek_ready()["key"], "k1")
        self.assertIsNone(q.handle_puback(5, 1020))


class TestCommandContract(unittest.TestCase):
    def test_ttl_checked_at_both_bridge_and_esp32(self):
        cmd = {"cmd_id": "g03-000001", "ver": 1, "ts": 10000, "ttl_ms": 5000, "led": 1}
        # Bridge kiem tra luc con han -> None (cho phep chuyen tiep)
        self.assertIsNone(check_cmd_ttl_at_bridge(cmd, now_ms_val=14000))
        # Bridge kiem tra luc qua han -> tra expired ngay
        expired = check_cmd_ttl_at_bridge(cmd, now_ms_val=15001)
        self.assertIsNotNone(expired)
        self.assertEqual(expired["status"], "expired")

        # Gia lap qua bridge luc 14000 (con han) nhung den ESP32 luc 15500 (qua han) -> ESP32 tu choi
        esp = Esp32LedContractRef(history_len=32)
        res = esp.handle_put_led(cmd, t_now_ms=15500)
        self.assertEqual(res["status"], "expired")
        self.assertEqual(esp.led_state, 0)
        self.assertEqual(esp.gpio_writes, 0)

    def test_32_cmd_history_duplicate_stale_and_final_state(self):
        esp = Esp32LedContractRef(history_len=32)
        r1 = esp.handle_put_led({"cmd_id": "c1", "ver": 1, "ts": 1000, "ttl_ms": 5000, "led": 1}, 1050)
        self.assertEqual(r1["status"], "applied")
        self.assertEqual(esp.led_state, 1)

        # Gui lap lai c1 -> duplicate, KHONG ghi GPIO lan nua
        r2 = esp.handle_put_led({"cmd_id": "c1", "ver": 1, "ts": 1000, "ttl_ms": 5000, "led": 0}, 1100)
        self.assertEqual(r2["status"], "duplicate")
        self.assertEqual(r2["led"], 1)
        self.assertEqual(esp.gpio_writes, 1)

        # ver cu -> stale
        r3 = esp.handle_put_led({"cmd_id": "c2", "ver": 1, "ts": 1200, "ttl_ms": 5000, "led": 0}, 1250)
        self.assertEqual(r3["status"], "stale")
        self.assertEqual(esp.led_state, 1)

        # Day them 32 lenh moi (day c1 ra khoi ring buffer 32)
        last_led = 1
        for i in range(3, 35):
            last_led = i % 2
            r = esp.handle_put_led({"cmd_id": f"c{i}", "ver": i, "ts": 2000, "ttl_ms": 5000, "led": last_led}, 2050)
            self.assertEqual(r["status"], "applied")

        self.assertEqual(esp.led_state, last_led)
        # c34 van trong buffer -> duplicate
        r_dup = esp.handle_put_led({"cmd_id": "c34", "ver": 34, "ts": 2000, "ttl_ms": 5000, "led": 1 - last_led}, 2100)
        self.assertEqual(r_dup["status"], "duplicate")
        # c1 da bi day khoi 32 -> roi vao stale vi ver=1 <= last_ver=34 (khong bao gio applied!)
        r_old = esp.handle_put_led({"cmd_id": "c1", "ver": 1, "ts": 2000, "ttl_ms": 5000, "led": 1 - last_led}, 2100)
        self.assertEqual(r_old["status"], "stale")
        self.assertEqual(esp.led_state, last_led)


class TestLoggerAndCmdTracker(unittest.TestCase):
    def test_parse_granted_qos(self):
        self.assertEqual(parse_granted_qos([FakeReasonCode(2)]), [2])
        self.assertEqual(parse_granted_qos([2]), [2])
        self.assertEqual(parse_granted_qos([FakeReasonCode(1)]), [1])
        self.assertEqual(parse_granted_qos([FakeReasonCode(128)]), [128])

    def test_cmd_tracker_first_applied_only_and_no_overwrite(self):
        tr = CmdTracker()
        tr.record_send("g03-1", 1, 1, 1000)
        # Gui trung g03-1 -> KHONG ghi de t_send_ms = 1000
        tr.record_send("g03-1", 1, 1, 1500)
        rec1 = tr.record_ack({"cmd_id": "g03-1", "ver": 1, "led": 1, "status": "applied", "t_applied": 1080}, 1100)
        rec2 = tr.record_ack({"cmd_id": "g03-1", "ver": 1, "led": 1, "status": "applied", "t_applied": 1080}, 1600)
        rec3 = tr.record_ack({"cmd_id": "g03-1", "ver": 1, "led": 1, "status": "duplicate", "t_applied": 1080}, 1700)

        self.assertEqual(rec1["rtt_ms"], 100)
        self.assertEqual(rec1["is_dup_ack"], 0)
        self.assertEqual(rec2["is_dup_ack"], 1)
        self.assertEqual(rec3["status"], "duplicate")

        s = tr.summary()
        self.assertEqual(s["applied_first"], 1)
        self.assertEqual(s["duplicate_status"], 1)
        self.assertEqual(s["dup_ack_total"], 2)
        self.assertEqual(s["rtt_p50_ms"], 100.0)
        self.assertEqual(s["max_applied_ver"], 1)
        self.assertEqual(s["expected_final_led"], 1)


def _write_synthetic_pcap(path: str, packets: list) -> None:
    """Tao file libpcap gia trong thu muc tam de unit test parser."""
    with open(path, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for ts_ms, proto, sp, dp, payload_len in packets:
            ts_s = int(ts_ms // 1000)
            ts_us = int((ts_ms % 1000) * 1000)
            l4_hdr_len = 8 if proto == 17 else 20
            ip_len = 20 + l4_hdr_len + payload_len
            eth = b"\x00" * 12 + struct.pack("!H", 0x0800)
            ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, ip_len, 0, 0, 64, proto, 0, b"\x0a\x2a\x00\x02", b"\x0a\x2a\x00\x01")
            if proto == 17:
                l4 = struct.pack("!HHHH", sp, dp, l4_hdr_len + payload_len, 0)
            else:
                l4 = struct.pack("!HHIIBBHHH", sp, dp, 0, 0, 0x50, 0x18, 0, 0, 0)
            frame = eth + ip + l4 + b"X" * payload_len
            f.write(struct.pack("<IIII", ts_s, ts_us, len(frame), len(frame)))
            f.write(frame)


class TestRunExpAndClockAndAnalyze(unittest.TestCase):
    def test_build_netem_commands_two_way_and_e5(self):
        e1 = build_netem_commands("wlan0", "eth0", "", "", "")
        self.assertEqual(e1["apply"], [])
        self.assertEqual(e1["meta"]["wlan0"]["ingress"], "none")

        e2 = build_netem_commands("wlan0", "eth0", "loss 10%", "", "")
        joined_e2 = "\n".join(e2["apply"])
        self.assertIn("ifb0", joined_e2)
        self.assertIn("dev wlan0 root netem loss 10%", joined_e2)
        self.assertIn("dev ifb0 root netem loss 10%", joined_e2)
        self.assertEqual(e2["meta"]["wlan0"], {"egress": "loss 10%", "ingress": "loss 10%"})

        e3 = build_netem_commands("wlan0", "eth0", "", "loss 10%", "")
        joined_e3 = "\n".join(e3["apply"])
        self.assertIn("ifb1", joined_e3)
        self.assertIn("dev eth0 root netem loss 10%", joined_e3)
        self.assertIn("dev ifb1 root netem loss 10%", joined_e3)

        e5a = build_netem_commands("wlan0", "eth0", "", "", "down")
        self.assertEqual(e5a["outage_start"], ["sudo ip link set dev eth0 down"])
        self.assertEqual(e5a["outage_end"], ["sudo ip link set dev eth0 up"])

        e5b = build_netem_commands("wlan0", "eth0", "", "", "loss100")
        self.assertIn("ifb1", "\n".join(e5b["outage_start"]))
        self.assertIn("loss 100%", "\n".join(e5b["outage_start"]))

    def test_shuffle_modes_deterministic(self):
        modes = ["A-CON", "A-NON", "B-Q0", "B-Q1", "B-Q2"]
        self.assertEqual(shuffle_modes(modes, 42), shuffle_modes(modes, 42))
        self.assertEqual(sorted(shuffle_modes(modes, 42)), sorted(modes))

    def test_clock_metrics_thresholds(self):
        good = compute_clock_metrics([
            {"t1_ms": 1000, "t4_ms": 1010, "t_esp_ms": 1008},  # rtt=10, offset=+3, err=8
            {"t1_ms": 2000, "t4_ms": 2004, "t_esp_ms": 2004},  # rtt=4,  offset=+2, err=4 (best)
        ])
        self.assertTrue(good["valid"])
        self.assertEqual(good["rtt_min_ms"], 4.0)
        self.assertEqual(good["conservative_err_ms"], 4.0)

        bad_rtt = compute_clock_metrics([
            {"t1_ms": 1000, "t4_ms": 1025, "t_esp_ms": 1012},  # rtt=25 > 20
        ])
        self.assertFalse(bad_rtt["valid"])

        bad_err = compute_clock_metrics([
            {"t1_ms": 1000, "t4_ms": 1010, "t_esp_ms": 1020},  # rtt=10, offset=15, err=20 > 15
        ])
        self.assertFalse(bad_err["valid"])

        sntp_ok = summarize_sntp([{"rtt_ms": 1.2, "offset_ms": 0.5}, {"rtt_ms": 3.0, "offset_ms": 1.0}])
        self.assertTrue(sntp_ok["valid"])

    def test_parse_ethtool_offload(self):
        sample = """Features for eth0:
generic-receive-offload: off
generic-segmentation-offload: off
tcp-segmentation-offload: off
"""
        parsed = parse_ethtool_offload(sample)
        self.assertTrue(offload_is_disabled(parsed))
        self.assertFalse(offload_is_disabled(parse_ethtool_offload("generic-receive-offload: on\n")))

    def test_analyze_run_dir_dedup_late_and_pcap_overhead(self):
        with tempfile.TemporaryDirectory() as td:
            run_id = "E1-A-CON-r1-test"
            meta = {
                "run_id": run_id,
                "experiment": "E1",
                "mode": "A-CON",
                "samples_target": 4,
                "interval_s": 1.0,
                "interfaces": {"wifi": "wlan0", "up": "eth0"},
                "clock_check": {"valid": True},
                "offload_disabled": {"wlan0": True, "eth0": True},
                "boot_changed": False,
                "t_window_start_ms": 10000,
                "t_window_end_ms": 15000,
                "t_tail_end_ms": 45000,
            }
            with open(os.path.join(td, "run.json"), "w", encoding="utf-8") as f:
                json.dump(meta, f)
            with open(os.path.join(td, "esp32_stats.json"), "w", encoding="utf-8") as f:
                json.dump({"generated": 4, "enqueued": 4, "dropped_src": 0, "send_ok": 4, "send_fail": 0, "max_q_len": 1}, f)

            p1 = json.dumps({"run": run_id, "dev": "esp32-1", "boot": 10, "seq": 1, "ts": 10000, "v": 27.1})
            p2 = json.dumps({"run": run_id, "dev": "esp32-1", "boot": 10, "seq": 2, "ts": 11000, "v": 27.2})
            p3 = json.dumps({"run": run_id, "dev": "esp32-1", "boot": 10, "seq": 3, "ts": 12000, "v": 27.3})
            pw = json.dumps({"run": f"{run_id}-warmup", "dev": "esp32-1", "boot": 10, "seq": 1, "ts": 9000, "v": 27.0})

            with open(os.path.join(td, "raw_logger.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t_recv_ms", "topic", "qos", "dup", "retain", "payload"])
                w.writerow([9050, "ee4266/g03/esp32-1/sensor/temp", 1, 0, 0, pw])   # warmup -> loai
                w.writerow([10050, "ee4266/g03/esp32-1/sensor/temp", 1, 0, 0, p1])  # hop le 50ms
                w.writerow([10080, "ee4266/g03/esp32-1/sensor/temp", 1, 1, 0, p1])  # trung seq=1
                w.writerow([11100, "ee4266/g03/esp32-1/sensor/temp", 1, 0, 0, p2])  # hop le 100ms
                w.writerow([16000, "ee4266/g03/esp32-1/sensor/temp", 1, 0, 0, p3])  # den muon (tail)

            # Synthetic pcaps (CoAP UDP 5683 tren wlan0, MQTT TCP 1883 + SSH 22 nhieu tren eth0)
            _write_synthetic_pcap(os.path.join(td, "wlan0.pcap"), [
                (10020, 17, 50000, 5683, 80),  # ip_len = 20+8+80 = 108
                (11020, 17, 50000, 5683, 80),  # ip_len = 108
            ])
            _write_synthetic_pcap(os.path.join(td, "eth0.pcap"), [
                (10030, 6, 40000, 1883, 100),  # ip_len = 20+20+100 = 140
                (10040, 6, 55555, 22, 500),    # SSH nhieu -> phai bi bo qua!
            ])

            res = analyze_run_dir(td)
            self.assertEqual(res["unique_in_window"], 2)
            self.assertEqual(res["late_samples"], 1)
            self.assertEqual(res["dup_to_logger"], 1)
            self.assertEqual(res["dup_flag_count"], 1)
            self.assertEqual(res["dup_after_app_dedup"], 0)
            self.assertEqual(res["loss_pct"], 50.0)
            self.assertEqual(res["e2e_latency_ms"]["p50"], 50.0)
            self.assertEqual(res["e2e_latency_ms"]["max"], 100.0)
            self.assertEqual(res["pcap_wifi"]["ip_bytes"], 216)
            self.assertEqual(res["pcap_up"]["ip_bytes"], 140)
            self.assertTrue(os.path.exists(os.path.join(td, "dedup_telemetry.csv")))
            self.assertTrue(os.path.exists(os.path.join(td, "metrics_summary.json")))


if __name__ == "__main__":
    unittest.main()
