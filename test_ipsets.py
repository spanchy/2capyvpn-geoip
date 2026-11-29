import ipaddress as ip
import json
import random
import tempfile
import unittest
from pathlib import Path
from ipset_ops import normalize, op_difference, op_intersection, read_nets
from prepare import assemble, EXPECTED_CATEGORIES, SERVICE_CATEGORIES, validate_categories, read_source, source_path

N = lambda x: ip.ip_network(x)
class TestSets(unittest.TestCase):
    def test_strict(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "list"
            for value in ("garbage", "# comment", "0.0.0.0/0", "::/0"):
                p.write_text(value)
                with self.assertRaises(ValueError): read_nets(p)
            with self.assertRaises(FileNotFoundError): read_nets(Path(d) / "absent")
    def test_random(self):
        rng = random.Random(42)
        for version in (4, 6):
            cls = ip.IPv4Network if version == 4 else ip.IPv6Network
            bits = 32 if version == 4 else 128
            base = int(ip.ip_address("192.0.2.0" if version == 4 else "2001:db8::"))
            for _ in range(250):
                groups = [[cls((base+rng.randrange(256), bits-rng.randrange(5)), strict=False) for _ in range(10)] for _ in range(2)]
                expand = lambda nets: {int(a) for n in nets for a in n}
                a,b = map(expand,groups)
                self.assertEqual(expand(normalize(groups[0])), a)
                self.assertEqual(expand(op_difference(*groups)), a-b)
                self.assertEqual(expand(op_intersection(*groups)), a&b)
    def sample_inputs(self):
        source = {f"{db}_{cc}": [N("192.0.2.0/24")] for db in ("geolite","dbip","ipinfo") for cc in ("ru","by","kz")}
        source.update({"antifilter":[N("192.0.2.1/32")], "blocked":[N("192.0.2.2/32")], "cdn":[N("192.0.2.3/32"), N("198.51.100.0/24")], "whitelist":[N("192.0.2.0/24")], "discord4":[N("192.0.2.4/32")], "discord6":[N("2001:db8::1/128")], "telegram":[N("192.0.2.5/32")], "cloudflare4":[N("192.0.2.6/32"),N("192.0.2.8/32"),N("192.0.2.1/32")], "cloudflare6":[N("2001:db8::2/128"),N("2001:db8::1/128")], "meta":[N("192.0.2.11/32"),N("2001:db8::3/128")], "roblox4":[N("192.0.2.12/32")]})
        local = {"direct":[N("192.0.2.0/24")], "list-del":[N("192.0.2.7/32")], "custom":[N("192.0.2.8/32")], "threema":[N("192.0.2.9/32")], "roblox":[N("192.0.2.10/32")], "private":[N("10.0.0.0/8")]}
        source["openai_voice"] = [N("192.0.2.13/32")]
        source["cloudflare_asn"] = source["cloudflare4"] + source["cloudflare6"] + [N("104.28.0.0/14"), N("2001:db8:ffff::/48"), N("10.0.0.0/8")]
        return source, local

    def test_assembly(self):
        source, local = self.sample_inputs()
        out = assemble(source,local)
        self.assertEqual(set(out), EXPECTED_CATEGORIES)
        self.assertEqual(len(out), 13)
        for key in SERVICE_CATEGORIES:
            for parent in ("custom", "ban-ru"):
                self.assertFalse(op_difference(out[key], out[parent]), (key,parent))
            for other in ("direct", "whitelist", "private"):
                self.assertFalse(op_intersection(out[key], out[other]), (key,other))
        self.assertFalse(op_difference(out["custom"],out["ban-ru"]))
        self.assertFalse(op_intersection(out["direct"],out["cdn"]))
        self.assertFalse(op_intersection(out["whitelist"],out["cdn"]))
        self.assertFalse(op_difference(source["roblox4"],out["roblox"]))
        self.assertFalse(op_difference(local["roblox"],out["roblox"]))
        self.assertFalse(op_difference(source["meta"],out["meta"]))
        self.assertEqual(out["cloudflare"], op_difference(normalize(source["cloudflare4"] + source["cloudflare6"] + source["cloudflare_asn"]), local["private"]))
        # Official-only networks must not enter the aggregate or be excluded from direct.
        exclusive = [N("192.0.2.6/32"), N("2001:db8::2/128")]
        for key in ("custom", "ban-ru"):
            self.assertFalse(op_intersection(exclusive, out[key]))
        for key in ("direct", "whitelist"):
            self.assertFalse(op_difference(exclusive[:1], out[key]))
        # Manual Cloudflare and Discord overlaps remain; independent blocklists also win.
        for key in ("custom", "ban-ru"):
            self.assertFalse(op_difference([N("192.0.2.8/32"), N("2001:db8::1/128")], out[key]))
        self.assertFalse(op_difference([N("192.0.2.1/32")], out["ban-ru"]))
        self.assertFalse(op_intersection([N("192.0.2.1/32")], out["custom"]))
        bad = dict(out, cloudflare=source["cloudflare4"])
        with self.assertRaises(ValueError): validate_categories(bad)

        bad = dict(out, custom=local["custom"])
        with self.assertRaises(ValueError): validate_categories(bad)
        bad = dict(out, **{"ban-ru":source["blocked"]})
        with self.assertRaises(ValueError): validate_categories(bad)
        bad = dict(out, meta=[N("192.0.2.11/32")])
        with self.assertRaises(ValueError): validate_categories(bad)
        source["meta"].append(N("10.0.0.1/32"))
        self.assertFalse(op_intersection(assemble(source,local)["meta"],local["private"]))

    def test_cdn_country_filter(self):
        source, local = self.sample_inputs()
        # Each of the nine databases contributes a distinct IPv4 network;
        # IPinfo also contributes IPv6. One manual network is outside them.
        country4 = []
        for i, (db, cc) in enumerate((db, cc) for db in ("geolite", "dbip", "ipinfo") for cc in ("ru", "by", "kz")):
            net = N(f"198.51.100.{16*i}/28")
            source[f"{db}_{cc}"] = [net]
            country4.append(net)
        country6 = [N("2001:db8:100::/48"), N("2001:db8:101::/48"), N("2001:db8:102::/48")]
        for cc, net in zip(("ru", "by", "kz"), country6):
            source[f"ipinfo_{cc}"].append(net)
        manual = N("198.51.100.144/28")
        local["direct"].append(manual)
        source["cdn"] = [N("198.51.100.0/24"), N("2001:db8:100::/46"), N("192.0.2.0/24"), N("10.0.0.0/8")]
        blocked = N("198.51.100.1/32")
        custom = N("198.51.100.17/32")
        excluded = N("198.51.100.33/32")
        source["blocked"].append(blocked)
        local["custom"].append(custom)
        local["list-del"].append(excluded)
        audit = {}
        out = assemble(source, local, audit=audit)
        expected_cdn = [N("198.51.100.160/27"), N("198.51.100.192/26"), N("2001:db8:103::/48")]
        self.assertEqual(out["cdn"], normalize(expected_cdn))
        for net in country4 + country6 + [manual]:
            self.assertFalse(op_intersection([net], out["cdn"]))
        self.assertFalse(op_intersection([excluded], out["direct"]))
        self.assertFalse(op_intersection([blocked, custom], out["direct"]))
        self.assertFalse(op_difference([blocked, custom], out["ban-ru"]))
        self.assertFalse(op_difference([custom], out["custom"]))
        self.assertFalse(op_difference(op_difference(country4 + country6 + [manual], [blocked, custom, excluded]), out["direct"]))
        self.assertFalse(op_intersection(out["cdn"], out["private"]))
        stats = audit["cdn_filter"]
        self.assertEqual(stats["removed_local_total"]["ipv4_addresses"], 416)
        self.assertEqual(stats["after_local_filter"]["ipv4_addresses"], 96)
        self.assertEqual(stats["before_local_filter"]["ipv4_addresses"], 512)
        self.assertEqual(stats["removed_by_country"]["ru"]["ipv4_addresses"], 48)
        self.assertEqual(stats["removed_manual_direct"]["ipv4_addresses"], 272)
        self.assertEqual(stats["still_in_ban_ru"]["ipv4_addresses"], 12)
        self.assertEqual(stats["restored_to_direct"]["ipv4_addresses"], 402)
        # Overlap must fail even when the conflicting address is not in final direct.
        bad = dict(out, cdn=normalize(out["cdn"] + [blocked]))
        with self.assertRaisesRegex(ValueError, "CDN overlaps RU/BY/KZ"):
            validate_categories(bad, direct_raw=country4 + country6 + [manual])

    def test_legacy_cloudflare(self):
        # Do not freeze the contents of the user's editable custom.txt.
        source, local = self.sample_inputs()
        official = [N("104.16.0.0/13"), N("104.24.0.0/14")]
        broad = N("104.16.0.0/12")
        manual = [N(s) for s in "104.28.0.0/16 104.29.128.0/18 104.29.192.0/20 104.29.224.0/19 104.30.0.0/19".split()]
        source["cloudflare4"] = official
        source["discord4"] = [broad]
        source["cloudflare_asn"] += manual
        for legacy in ([], [broad]):
            with self.subTest(legacy=legacy):
                local["custom"] = official + legacy + manual + [N("2001:db8:abcd::/48"), N("10.0.0.1/32")]
                out = assemble(source, local)
                for key in ("custom", "ban-ru"):
                    self.assertFalse(op_difference(manual, out[key]), key)
                    self.assertFalse(op_difference([N("2001:db8:abcd::/48")], out[key]), key)
                    self.assertEqual(op_intersection([N("104.28.0.0/14")], out[key]), normalize(manual), key)
                    self.assertFalse(op_intersection(local["private"], out[key]), key)
                self.assertFalse(op_intersection([N("104.28.0.0/14")], out["discord"]))
                self.assertFalse(op_difference(official, out["discord"]))

    def test_cloudflare_legacy_scope(self):
        official = [N("104.16.0.0/13"), N("104.24.0.0/14"), N("173.245.48.0/20")]
        broad = N("104.16.0.0/12")
        excess = N("104.28.0.0/14")
        source = {f"{db}_{cc}": [N("192.0.2.0/24")] for db in ("geolite", "dbip", "ipinfo") for cc in ("ru", "by", "kz")}
        source.update({"antifilter": [N("192.0.2.1/32")], "blocked": [N("192.0.2.2/32")], "cdn": [N("192.0.2.3/32"), N("198.51.100.0/24")], "whitelist": [N("192.0.2.0/24")], "discord4": [broad, N("66.22.192.0/18")], "discord6": [N("2606:4700::/32")], "telegram": [N("192.0.2.5/32")], "cloudflare4": official, "cloudflare6": [N("2606:4700::/32"), N("2400:cb00::/32")], "meta": [N("192.0.2.11/32"), N("2001:db8::3/128")], "roblox4": [N("192.0.2.12/32")]})
        local = {"direct": [N("192.0.2.0/24")], "list-del": [N("192.0.2.7/32")], "custom": [broad, N("198.154.182.0/24")], "threema": [N("192.0.2.9/32")], "roblox": [N("192.0.2.10/32")], "private": [N("10.0.0.0/8")]}
        source["openai_voice"] = [N("192.0.2.13/32")]
        source["cloudflare_asn"] = source["cloudflare4"] + source["cloudflare6"] + [N("104.28.0.0/14"), N("2001:db8:ffff::/48"), N("10.0.0.0/8")]
        out = assemble(source, local)
        for key in ("discord", "custom", "ban-ru"):
            self.assertFalse(op_intersection([excess], out[key]), key)
            self.assertFalse(op_difference(official[:2], out[key]), key)
            self.assertFalse(op_difference([N("66.22.192.0/18"), N("2606:4700::/32")], out[key]), key)
            self.assertFalse(op_intersection([official[2], N("2400:cb00::/32")], out[key]), key)
        self.assertEqual(out["cloudflare"], op_difference(normalize(official + source["cloudflare6"] + source["cloudflare_asn"]), local["private"]))
        self.assertFalse(op_difference([excess], out["cloudflare"]))
        self.assertFalse(op_difference([N("198.154.182.0/24")], out["custom"]))
        bad = dict(out, discord=normalize(out["discord"] + [excess]))
        with self.assertRaisesRegex(ValueError, "Discord exceeds"):
            validate_categories(bad, official_cloudflare=official + source["cloudflare6"])
        # An independently sourced blocked IP is not a Cloudflare attribution.
        independent = N("104.28.0.1/32")
        source["blocked"].append(independent)
        out = assemble(source, local)
        self.assertFalse(op_difference([independent], out["ban-ru"]))
        self.assertFalse(op_intersection([independent], out["custom"]))
        # The correction follows changes to the official feed inside the envelope.
        source["cloudflare4"] = [official[0], official[2]]
        out = assemble(source, local)
        for key in ("discord", "custom"):
            self.assertFalse(op_intersection([official[1]], out[key]))

    def test_expanded_cloudflare_is_opt_in(self):
        source, local = self.sample_inputs()
        source["cloudflare_asn"] = source["cloudflare4"] + source["cloudflare6"]
        before = assemble(source, local)
        added = [N("104.28.0.0/14"), N("2001:db8:ffff::/48"), N("192.0.2.20/32")]
        source["cloudflare_asn"] += added + local["private"]
        audit = {}
        after = assemble(source, local, audit=audit)
        for key in EXPECTED_CATEGORIES - {"cloudflare"}:
            self.assertEqual(before[key], after[key], key)
        self.assertFalse(op_difference(added, after["cloudflare"]))
        self.assertFalse(op_intersection(local["private"], after["cloudflare"]))
        self.assertEqual(audit["cloudflare_coverage"]["added_by_asn"]["ipv4_addresses"], 262145)
        self.assertEqual(audit["cloudflare_coverage"]["added_by_asn"]["ipv6_cidr"], 1)
        self.assertFalse(op_difference([N("192.0.2.20/32")], after["direct"]))
        source["cloudflare_asn"] = [N("104.28.0.0/14")]
        with self.assertRaisesRegex(ValueError, "Expanded Cloudflare feed"):
            assemble(source, local)
        source["cloudflare_asn"] = added
        source["cloudflare4"] = source["cloudflare6"]
        with self.assertRaisesRegex(ValueError, "Invalid address family"):
            assemble(source, local)

    def test_openai_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = source_path("openai_voice", Path(d))
            self.assertEqual(p.suffix, ".json")
            p.write_text(json.dumps({"creationTime": "2026-01-01T00:00:00Z", "prefixes": [
                {"ipv4Prefix": "192.0.2.0/25"}, {"ipv4Prefix": "192.0.2.128/25"},
                {"ipv6Prefix": "2001:db8::/32"}]}))
            self.assertEqual(read_source("openai_voice", p), [N("192.0.2.0/24"), N("2001:db8::/32")])
            for invalid in ([], {}, {"prefixes": []}, {"prefixes": [None]},
                            {"prefixes": [{"ipv4Prefix": "0.0.0.0/0"}]},
                            {"prefixes": [{"ipv4Prefix": "2001:db8::/32"}]},
                            {"prefixes": [{"ipv4Prefix": "192.0.2.1"}]},
                            {"prefixes": [{"ipv4Prefix": "192.0.2.1/24"}]},
                            {"prefixes": [{"ipv4Prefix": "192.0.2.0/24", "ipv6Prefix": "2001:db8::/32"}]},
                            {"prefixes": [{"unexpected": "192.0.2.0/24"}]}):
                p.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    read_source("openai_voice", p)
            p.write_text("<html>error</html>")
            with self.assertRaises(ValueError):
                read_source("openai_voice", p)

    def test_config(self):
        config = json.loads(Path(__file__).with_name("config.json").read_text())
        entries = config["input"]
        self.assertEqual(len(entries), len(EXPECTED_CATEGORIES))
        self.assertEqual({e["args"]["name"] for e in entries}, EXPECTED_CATEGORIES)
        for e in entries:
            self.assertEqual(e["args"]["uri"], f'./build/text/{e["args"]["name"]}.txt')

if __name__ == "__main__": unittest.main()
