import ipaddress as ip
import json
import random
import tempfile
import unittest
from pathlib import Path
from ipset_ops import normalize, op_difference, op_intersection, read_nets
from prepare import assemble, EXPECTED_CATEGORIES, SERVICE_CATEGORIES, validate_categories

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
    def test_assembly(self):
        source = {f"{db}_{cc}": [N("192.0.2.0/24")] for db in ("geolite","dbip","ipinfo") for cc in ("ru","by","kz")}
        source.update({"antifilter":[N("192.0.2.1/32")], "blocked":[N("192.0.2.2/32")], "cdn":[N("192.0.2.3/32")], "whitelist":[N("192.0.2.0/24")], "discord4":[N("192.0.2.4/32")], "discord6":[N("2001:db8::1/128")], "telegram":[N("192.0.2.5/32")], "cloudflare4":[N("192.0.2.6/32")], "cloudflare6":[N("2001:db8::2/128")], "meta":[N("192.0.2.11/32"),N("2001:db8::3/128")], "roblox4":[N("192.0.2.12/32")]})
        local = {"direct":[N("192.0.2.0/24")], "list-del":[N("192.0.2.7/32")], "custom":[N("192.0.2.8/32")], "threema":[N("192.0.2.9/32")], "roblox":[N("192.0.2.10/32")], "private":[N("10.0.0.0/8")]}
        out = assemble(source,local)
        self.assertEqual(set(out), EXPECTED_CATEGORIES)
        self.assertEqual(len(out), 11)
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
        bad = dict(out, custom=local["custom"])
        with self.assertRaises(ValueError): validate_categories(bad)
        bad = dict(out, **{"ban-ru":source["blocked"]})
        with self.assertRaises(ValueError): validate_categories(bad)
        bad = dict(out, meta=[N("192.0.2.11/32")])
        with self.assertRaises(ValueError): validate_categories(bad)
        source["meta"].append(N("10.0.0.1/32"))
        self.assertFalse(op_intersection(assemble(source,local)["meta"],local["private"]))

    def test_config(self):
        config = json.loads(Path(__file__).with_name("config.json").read_text())
        entries = config["input"]
        self.assertEqual(len(entries), len(EXPECTED_CATEGORIES))
        self.assertEqual({e["args"]["name"] for e in entries}, EXPECTED_CATEGORIES)
        for e in entries:
            self.assertEqual(e["args"]["uri"], f'./build/text/{e["args"]["name"]}.txt')

if __name__ == "__main__": unittest.main()
