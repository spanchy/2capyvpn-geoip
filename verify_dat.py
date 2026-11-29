#!/usr/bin/env python3
"""Check V2Ray GeoIPList protobuf against the canonical text sets."""
import ipaddress
import json
import sys
from pathlib import Path
from ipset_ops import normalize, read_nets
from prepare import validate_categories

def varint(data, i):
    value = shift = 0
    while True:
        if i >= len(data) or shift >= 70:
            raise ValueError("Invalid protobuf varint")
        byte = data[i]; i += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, i
        shift += 7

def fields(data):
    i = 0
    while i < len(data):
        tag, i = varint(data, i)
        wire = tag & 7
        if wire == 2:
            size, i = varint(data, i)
            if i + size > len(data):
                raise ValueError("Truncated protobuf")
            value = data[i:i+size]; i += size
        elif wire == 0:
            value, i = varint(data, i)
        else:
            raise ValueError(f"Unexpected wire type: {wire}")
        yield tag >> 3, value

def decode(path):
    result = {}
    for tag, entry in fields(path.read_bytes()):
        if tag != 1:
            raise ValueError("Unexpected GeoIPList field")
        fs = list(fields(entry))
        name = next(v.decode().lower() for t,v in fs if t == 1)
        if name in result or any(t == 3 and v for t,v in fs):
            raise ValueError(f"Duplicate or reversed category: {name}")
        nets = []
        for t,v in fs:
            if t == 2:
                x = dict(fields(v))
                nets.append(ipaddress.ip_network((ipaddress.ip_address(x[1]), x.get(2, 0))))
        result[name] = normalize(nets)
    return result

def verify(dat, text):
    actual = decode(dat)
    expected = {p.stem: normalize(read_nets(p)) for p in text.glob("*.txt")}
    if not expected or actual != expected:
        raise ValueError("DAT / text categories differ: " + str(sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))))
    # The published manifest retains the official reference separately from
    # the expanded Cloudflare category so the legacy Discord check survives.
    manifest = json.loads((text.parent / "manifest.json").read_text(encoding="utf-8"))
    official = [ipaddress.ip_network(cidr, strict=True)
                for cidr in manifest["cloudflare_coverage"]["official_cidrs"]]
    if any(n.prefixlen == 0 for n in official):
        raise ValueError("Default route in official Cloudflare reference")
    validate_categories(actual, official_cloudflare=official)
    print(f"Verified {len(expected)} categories and routing invariants")

if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
