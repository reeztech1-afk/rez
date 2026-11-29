#!/usr/bin/env python3
"""Raw DNS UDP MX lookup. Usage: python3 verify_email.py <emails...>"""
import socket, struct, random, sys

RESOLVERS = ["8.8.8.8", "1.1.1.1", "9.9.9.9"]

def build_query(name):
    q = b""
    for part in name.split("."):
        q += bytes([len(part)]) + part.encode()
    q += b"\x00" + struct.pack(">HH", 15, 1)  # MX, IN
    return q

def dns_query(name, server, timeout=5):
    tid = random.randint(0, 65535)
    header = struct.pack(">HHHHHH", tid, 0x0100, 1, 0, 0, 0)
    pkt = header + build_query(name)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(timeout)
    try:
        s.sendto(pkt, (server, 53))
        data, _ = s.recvfrom(4096)
    finally:
        s.close()
    return data

def read_name(data, idx):
    """Read a possibly-compressed domain name. Returns (name, next_idx)."""
    labels = []
    jumped = False
    next_idx = idx
    seen = set()
    while True:
        if idx >= len(data):
            break
        ln = data[idx]
        if ln == 0:
            if not jumped:
                next_idx = idx + 1
            break
        if ln & 0xC0 == 0xC0:
            ptr = struct.unpack(">H", data[idx:idx + 2])[0] & 0x3FFF
            if not jumped:
                next_idx = idx + 2
            if ptr in seen:
                break
            seen.add(ptr)
            idx = ptr
            jumped = True
            continue
        idx += 1
        labels.append(data[idx:idx + ln].decode(errors="ignore"))
        idx += ln
    return ".".join(l for l in labels if l), next_idx

def parse_mx(data):
    idx = 12
    # skip question
    _, idx = read_name(data, idx)
    idx += 4
    answers = struct.unpack(">H", data[6:8])[0]
    mxs = []
    for _ in range(answers):
        _, idx = read_name(data, idx)
        rtype, rclass, ttl, rdlen = struct.unpack(">HHIH", data[idx:idx + 10])
        idx += 10
        rdata = data[idx:idx + rdlen]
        idx += rdlen
        if rtype == 15 and rdlen >= 3:
            pref = struct.unpack(">H", rdata[:2])[0]
            ex, _ = read_name(data + b"\x00" * 2, 2) if rdata[2] & 0xC0 else read_name(rdata, 2)
            mxs.append((pref, ex))
    return mxs

def domain_of(email):
    return email.rsplit("@", 1)[-1].strip().lower()

def verify(email):
    d = domain_of(email)
    votes = []
    for srv in RESOLVERS:
        try:
            mxs = parse_mx(dns_query(d, srv))
            votes.append(bool(mxs))
        except Exception:
            votes.append(None)
    real = [v for v in votes if v is not None]
    if not real:
        return "UNKNOWN"
    if all(real):
        return "VALID"
    if not any(real):
        return "INVALID"
    return "RISKY"

if __name__ == "__main__":
    for e in sys.argv[1:]:
        v = verify(e)
        print(f"{e:50s} {v}")
