#!/usr/bin/env python3
"""Download once, normalize and assemble routing categories; no network during compilation."""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from ipset_ops import read_nets, normalize, op_difference, op_intersection, write_list

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def download(name, url, directory):
    target = directory / (name + ".txt")
    temp = target.with_suffix(".part")
    subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                    "--retry", "3", "--retry-connrefused", "--connect-timeout", "15",
                    "--max-time", "120", "--output", str(temp), url], check=True)
    read_nets(temp)
    temp.replace(target)

SERVICE_CATEGORIES = ("discord", "telegram", "threema", "meta", "roblox")
EXPECTED_CATEGORIES = frozenset((*SERVICE_CATEGORIES, "ban-ru", "cdn", "custom",
                                 "direct", "private", "whitelist"))

def union(*groups):
    return normalize([n for group in groups for n in group])

def validate_categories(categories):
    if set(categories) != EXPECTED_CATEGORIES:
        raise ValueError(f"Unexpected categories: {set(categories) ^ EXPECTED_CATEGORIES}")
    for key, nets in categories.items():
        if not nets or any(n.prefixlen == 0 for n in nets):
            raise ValueError(f"Empty or default-route category: {key}")
    private = categories["private"]
    custom = categories["custom"]
    ban = categories["ban-ru"]
    proxy = union(ban, categories["cdn"])
    if {n.version for n in categories["meta"]} != {4, 6}:
        raise ValueError("Meta must contain IPv4 and IPv6")
    for key in SERVICE_CATEGORIES:
        if op_difference(categories[key], custom):
            raise ValueError(f"Missing {key} in custom")
    if op_difference(custom, ban):
        raise ValueError("Missing custom in ban-ru")
    if op_intersection(proxy, private):
        raise ValueError("Proxy overlaps private")
    for key in ("direct", "whitelist"):
        if op_intersection(categories[key], union(proxy, private)):
            raise ValueError(f"Proxy/private overlap: {key}")

def assemble(source, local):
    private = union(local["private"])
    # Community Discord coverage includes shared GCP / Cloudflare ranges.
    raw_services = {
        "discord": union(source["discord4"], source["discord6"]),
        "telegram": union(source["telegram"]),
        "threema": union(local["threema"]),
        "meta": union(source["meta"]),
        "roblox": union(local["roblox"], source["roblox4"]),
    }
    # Service categories are public routing sets; private always takes priority.
    services = {key: op_difference(nets, private) for key, nets in raw_services.items()}
    custom = op_difference(union(local["custom"], source["cloudflare4"],
                                 source["cloudflare6"], *services.values()), private)
    ban = op_difference(union(source["antifilter"], source["blocked"], custom), private)
    cdn = op_difference(source["cdn"], private)
    proxy = union(ban, cdn)
    direct_raw = union(local["direct"], *(source[f"{db}_{cc}"] for db in ("geolite", "dbip", "ipinfo") for cc in ("ru", "by", "kz")))
    direct = op_difference(direct_raw, union(proxy, private, local["list-del"]))
    whitelist = op_difference(source["whitelist"], union(proxy, private))
    categories = {"ban-ru": ban, "cdn": cdn, "custom": custom, "direct": direct,
                  "private": private, "whitelist": whitelist, **services}
    validate_categories(categories)
    return categories

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Use existing build/sources files")
    args = parser.parse_args()
    inputs = ROOT / "build/sources"
    output = ROOT / "build/text"
    inputs.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    if not args.offline:
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda item: download(*item, inputs), SOURCES.items()))
    paths = {k: inputs / (k + ".txt") for k in SOURCES}
    local = {k: ROOT / "changes" / (k + ".txt") for k in ("custom", "threema", "private", "roblox", "direct", "list-del")}
    source = {k: read_nets(v) for k,v in paths.items()}
    categories = assemble(source, {k: read_nets(v) for k,v in local.items()})
    for k, nets in sorted(categories.items()):
        write_list(str(output / (k + ".txt")), nets)
        print(k, len(nets))
    manifest = {"sources": {k: {"url": SOURCES[k], "sha256": sha(v)} for k,v in paths.items()},
                "local": {k: sha(v) for k,v in local.items()},
                "categories": {k: {"cidr": len(v), "ipv4_addresses": sum(n.num_addresses for n in v if n.version == 4), "ipv6_cidr": sum(n.version == 6 for n in v), "sha256": sha(output / (k + ".txt"))} for k,v in categories.items()}}
    (ROOT / "build/manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
