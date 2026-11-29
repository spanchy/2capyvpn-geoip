#!/usr/bin/env python3
"""Download once, normalize and assemble routing categories; no network during compilation."""
import argparse
import hashlib
from ipaddress import ip_network
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from ipset_ops import read_nets, normalize, op_difference, op_intersection, write_list

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def source_path(name, directory):
    return directory / (name + (".json" if name == "openai_voice" else ".txt"))


def read_source(name, path):
    if name != "openai_voice":
        return read_nets(path)
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(document, dict) or not isinstance(document.get("prefixes"), list) or not document["prefixes"]:
        raise ValueError(f"Invalid or empty OpenAI prefixes: {path}")
    networks = []
    for i, entry in enumerate(document["prefixes"]):
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid OpenAI prefix #{i}: {path}")
        fields = [(key, version) for key, version in (("ipv4Prefix", 4), ("ipv6Prefix", 6)) if key in entry]
        if len(fields) != 1:
            raise ValueError(f"Expected one IP prefix in OpenAI entry #{i}: {path}")
        key, version = fields[0]
        value = entry[key]
        if not isinstance(value, str) or "/" not in value:
            raise ValueError(f"Invalid CIDR in OpenAI entry #{i}: {path}")
        net = ip_network(value, strict=True)
        if net.version != version or net.prefixlen == 0:
            raise ValueError(f"Wrong IP version or default route in OpenAI entry #{i}: {path}")
        networks.append(net)
    return normalize(networks)


def download(name, url, directory):
    target = source_path(name, directory)
    temp = target.with_suffix(".part")
    subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                    "--retry", "3", "--retry-connrefused", "--connect-timeout", "15",
                    "--max-time", "120", "--output", str(temp), url], check=True)
    read_source(name, temp)
    temp.replace(target)

# Known overbroad Cloudflare range used by the legacy Discord feed.
# Correct only this envelope; do not infer Cloudflare ownership elsewhere.
CLOUDFLARE_LEGACY_SCOPE = (ip_network("104.16.0.0/12"),)

SERVICE_CATEGORIES = ("discord", "telegram", "threema", "meta", "roblox", "openai")
EXPECTED_CATEGORIES = frozenset((*SERVICE_CATEGORIES, "ban-ru", "cdn", "custom",
                                 "direct", "private", "whitelist", "cloudflare"))

def union(*groups):
    return normalize([n for group in groups for n in group])

def validate_categories(categories, direct_raw=None, *, official_cloudflare=None):
    if set(categories) != EXPECTED_CATEGORIES:
        raise ValueError(f"Unexpected categories: {set(categories) ^ EXPECTED_CATEGORIES}")
    for key, nets in categories.items():
        if not nets or any(n.prefixlen == 0 for n in nets):
            raise ValueError(f"Empty or default-route category: {key}")
    private = categories["private"]
    custom = categories["custom"]
    ban = categories["ban-ru"]
    proxy = union(ban, categories["cdn"])
    for key in ("meta", "cloudflare"):
        if {n.version for n in categories[key]} != {4, 6}:
            raise ValueError(f"{key} must contain IPv4 and IPv6")
    if op_intersection(categories["cloudflare"], private):
        raise ValueError("Cloudflare overlaps private")
    # Expanded ASN coverage is not evidence that a range serves Discord.
    if official_cloudflare is not None:
        if {n.version for n in official_cloudflare} != {4, 6}:
            raise ValueError("Official Cloudflare must contain IPv4 and IPv6")
        if op_difference(official_cloudflare, categories["cloudflare"]):
            raise ValueError("Missing official Cloudflare coverage")
        excess = op_difference(CLOUDFLARE_LEGACY_SCOPE, official_cloudflare)
        if op_intersection(categories["discord"], excess):
            raise ValueError("Discord exceeds official Cloudflare coverage in legacy /12")
    for key in SERVICE_CATEGORIES:
        if op_difference(categories[key], custom):
            raise ValueError(f"Missing {key} in custom")
    if op_difference(custom, ban):
        raise ValueError("Missing custom in ban-ru")
    if direct_raw is not None and op_intersection(categories["cdn"], direct_raw):
        raise ValueError("CDN overlaps RU/BY/KZ or manual direct networks")
    if op_intersection(proxy, private):
        raise ValueError("Proxy overlaps private")
    for key in ("direct", "whitelist"):
        if op_intersection(categories[key], union(proxy, private)):
            raise ValueError(f"Proxy/private overlap: {key}")

def coverage_stats(nets):
    return {"cidr": len(nets),
            "ipv4_addresses": sum(n.num_addresses for n in nets if n.version == 4),
            "ipv6_cidr": sum(n.version == 6 for n in nets)}

def assemble(source, local, *, audit=None):
    private = union(local["private"])
    # Cloudflare is opt-in. The official feed validates the known overbroad
    # legacy /12 without injecting unrelated official ranges into aggregates.
    if {n.version for n in source["cloudflare4"]} != {4} or {n.version for n in source["cloudflare6"]} != {6}:
        raise ValueError("Invalid address family in official Cloudflare feed")
    if {n.version for n in source["cloudflare_asn"]} != {4, 6}:
        raise ValueError("Expanded Cloudflare feed must contain IPv4 and IPv6")
    official_cloudflare = op_difference(union(source["cloudflare4"], source["cloudflare6"]), private)
    cloudflare = op_difference(union(official_cloudflare, source["cloudflare_asn"]), private)
    excess = op_difference(CLOUDFLARE_LEGACY_SCOPE, official_cloudflare)
    # Manual entries are explicit routing overrides. Correct the old /12
    # only when that exact CIDR is present, BEFORE normalization can hide
    # separately listed, intentional subnets inside it.
    legacy = set(CLOUDFLARE_LEGACY_SCOPE)
    manual_custom = union(
        [net for net in local["custom"] if net not in legacy],
        op_intersection([net for net in local["custom"] if net in legacy],
                        official_cloudflare),
    )
    # Community Discord coverage includes shared GCP / Cloudflare ranges.
    raw_services = {
        "discord": op_difference(union(source["discord4"], source["discord6"]), excess),
        "telegram": union(source["telegram"]),
        "threema": union(local["threema"]),
        "meta": union(source["meta"]),
        "roblox": union(local["roblox"], source["roblox4"]),
        "openai": union(source["openai_voice"]),
    }
    # Service categories are public routing sets; private always takes priority.
    services = {key: op_difference(nets, private) for key, nets in raw_services.items()}
    # Preserve legitimate manual/service overlaps, without injecting Cloudflare.
    custom = op_difference(union(manual_custom, *services.values()), private)
    ban = op_difference(union(source["antifilter"], source["blocked"], custom), private)
    # Use the unfiltered country and manual direct sets, not final direct:
    # final direct excludes blocked IPs, but CDN must exclude all local coverage.
    country = {cc: union(*(source[f"{db}_{cc}"] for db in ("geolite", "dbip", "ipinfo")))
               for cc in ("ru", "by", "kz")}
    direct_raw = union(local["direct"], *country.values())
    cdn_public = op_difference(source["cdn"], private)
    cdn = op_difference(cdn_public, direct_raw)
    proxy = union(ban, cdn)
    direct = op_difference(direct_raw, union(proxy, private, local["list-del"]))
    if audit is not None:
        audit["cloudflare_coverage"] = {
            "official": coverage_stats(official_cloudflare),
            "official_cidrs": [str(n) for n in official_cloudflare],
            "asn_source": coverage_stats(union(source["cloudflare_asn"])),
            "added_by_asn": coverage_stats(op_difference(cloudflare, official_cloudflare)),
            "combined": coverage_stats(cloudflare),
        }
        removed = op_intersection(cdn_public, direct_raw)
        audit["cdn_filter"] = {
            "before_local_filter": coverage_stats(cdn_public),
            "removed_local_total": coverage_stats(removed),
            "removed_by_country": {cc: coverage_stats(op_intersection(cdn_public, nets))
                                   for cc, nets in country.items()},
            "removed_manual_direct": coverage_stats(op_intersection(cdn_public, local["direct"])),
            "restored_to_direct": coverage_stats(op_intersection(removed, direct)),
            "still_in_ban_ru": coverage_stats(op_intersection(removed, ban)),
            "after_local_filter": coverage_stats(cdn),
        }
    whitelist = op_difference(source["whitelist"], union(proxy, private))
    categories = {"ban-ru": ban, "cdn": cdn, "custom": custom, "direct": direct,
                  "private": private, "whitelist": whitelist, "cloudflare": cloudflare, **services}
    validate_categories(categories, direct_raw=direct_raw, official_cloudflare=official_cloudflare)
    return categories

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Use existing build/sources files")
    args = parser.parse_args()
    inputs = ROOT / "build/sources"
    output = ROOT / "build/text"
    # Invalidate the previous build before preparing fresh inputs.
    (ROOT / "build/manifest.json").unlink(missing_ok=True)
    inputs.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    if not args.offline:
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda item: download(*item, inputs), SOURCES.items()))
    paths = {k: source_path(k, inputs) for k in SOURCES}
    local = {k: ROOT / "changes" / (k + ".txt") for k in ("custom", "threema", "private", "roblox", "direct", "list-del")}
    source = {k: read_source(k, v) for k,v in paths.items()}
    audit = {}
    categories = assemble(source, {k: read_nets(v) for k,v in local.items()}, audit=audit)
    print("CDN filter:", json.dumps(audit["cdn_filter"], sort_keys=True))
    print("Cloudflare coverage:", json.dumps({k: v for k, v in audit["cloudflare_coverage"].items() if k != "official_cidrs"}, sort_keys=True))
    for path in output.glob("*.txt"):
        if path.stem not in EXPECTED_CATEGORIES:
            path.unlink()
    for k, nets in sorted(categories.items()):
        write_list(str(output / (k + ".txt")), nets)
        print(k, len(nets))
    manifest = {"sources": {k: {"url": SOURCES[k], "sha256": sha(v)} for k,v in paths.items()},
                "local": {k: sha(v) for k,v in local.items()},
                "categories": {k: {**coverage_stats(v), "sha256": sha(output / (k + ".txt"))} for k,v in categories.items()},
                **audit}
    (ROOT / "build/manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
