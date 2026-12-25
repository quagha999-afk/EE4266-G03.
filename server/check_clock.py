"""EE4266 - Nhom G03 - Kiem tra do lech dong ho Server Windows voi Gateway chrony (Muc 6.7).

Dung thuan thu vien chuan Python (khong can cai them goi ngoai):
    python server/check_clock.py --ntp-server 192.168.100.1 --samples 10 --out server_clock.json
"""

import argparse
import json
import socket
import struct
import subprocess
import time
from typing import Any, Dict, List

NTP_EPOCH_DELTA = 2208988800


def _ntp_to_unix(sec: int, frac: int) -> float:
    return (sec - NTP_EPOCH_DELTA) + (frac / 4294967296.0)


def query_sntp_once(server: str, port: int = 123, timeout_s: float = 2.0) -> Dict[str, float]:
    packet = b"\x23" + b"\x00" * 47  # LI=0, VN=4, Mode=3 (client)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout_s)
    try:
        t1 = time.time()
        sock.sendto(packet, (server, port))
        data, _ = sock.recvfrom(1024)
        t4 = time.time()
    finally:
        sock.close()

    if len(data) < 48:
        raise ValueError(f"Phan hoi SNTP qua ngan: {len(data)} bytes")

    rx_sec, rx_frac, tx_sec, tx_frac = struct.unpack("!IIII", data[32:48])
    t2 = _ntp_to_unix(rx_sec, rx_frac)
    t3 = _ntp_to_unix(tx_sec, tx_frac)
    rtt_ms = ((t4 - t1) - (t3 - t2)) * 1000.0
    offset_ms = (((t2 - t1) + (t3 - t4)) / 2.0) * 1000.0
    return {"rtt_ms": rtt_ms, "offset_ms": offset_ms, "t1": t1, "t4": t4}


def summarize_sntp(samples: List[Dict[str, float]]) -> Dict[str, Any]:
    if not samples:
        return {"samples": 0, "rtt_min_ms": None, "offset_ms": None, "conservative_err_ms": None, "valid": False}
    best = min(samples, key=lambda s: s["rtt_ms"])
    rtt_min = best["rtt_ms"]
    offset = best["offset_ms"]
    err = abs(offset) + rtt_min / 2.0
    return {
        "samples": len(samples),
        "rtt_min_ms": round(rtt_min, 3),
        "offset_ms": round(offset, 3),
        "conservative_err_ms": round(err, 3),
        "valid": (rtt_min <= 20.0) and (err <= 15.0),
    }


def get_w32tm_status() -> str:
    try:
        res = subprocess.run(["w32tm", "/query", "/status"], text=True, capture_output=True, timeout=5)
        return (res.stdout or res.stderr).strip()
    except Exception as e:
        return f"w32tm unavailable: {e}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Kiem tra dong ho Server Windows voi Gateway chrony")
    parser.add_argument("--ntp-server", default="192.168.100.1", help="IP Gateway chrony")
    parser.add_argument("--samples", type=int, default=10, help="So lan truy van SNTP")
    parser.add_argument("--out", default="", help="Luu ket qua JSON (tuy chon)")
    args = parser.parse_args()

    samples: List[Dict[str, float]] = []
    for i in range(args.samples):
        try:
            s = query_sntp_once(args.ntp_server)
            samples.append(s)
            print(f"[{i + 1}/{args.samples}] rtt={s['rtt_ms']:.3f} ms offset={s['offset_ms']:.3f} ms")
        except Exception as e:
            print(f"[{i + 1}/{args.samples}] ERR: {e}")
        time.sleep(0.1)

    summary = summarize_sntp(samples)
    summary["ntp_server"] = args.ntp_server
    summary["t_check_ms"] = int(time.time() * 1000)
    summary["w32tm_status"] = get_w32tm_status()

    verdict = "VALID (HOP LE)" if summary["valid"] else "INVALID (KHONG HOP LE)"
    print(f"\n=== KET QUA DONG HO SERVER -> {args.ntp_server}: {verdict} ===")
    print(json.dumps({k: v for k, v in summary.items() if k != "w32tm_status"}, indent=2, ensure_ascii=False))

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        print(f"Da luu tai: {args.out}")


if __name__ == "__main__":
    main()
