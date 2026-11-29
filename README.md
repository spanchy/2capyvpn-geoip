# 2CapyVPN GeoIP — proposed refactor

Produces one `geoip.dat` with `direct`, `whitelist`, `private`, `ban-ru`, `cdn`, `roblox`, `custom`, `discord`, `telegram`, `threema`, `meta`.

`custom` = manual changes/custom.txt + official Cloudflare IPv4/IPv6 + Discord + Telegram + Threema + Meta + Roblox, excluding private ranges. `ban-ru` retains the broad aggregate policy; `direct` and `whitelist` exclude proxy sets. All five service categories are subsets of both `custom` and `ban-ru`; `private` preserves the old release category. Discord community feed is **broad shared infrastructure**, not an exclusive inventory; use domain routing when possible. Threema is a maintained local list, not exhaustive. Legacy Sephora and MEGA overrides are retained pending ownership review. No raw ru/by/kz output categories.

Meta is sourced from [Loyalsoldier facebook CIDRs](https://raw.githubusercontent.com/Loyalsoldier/geoip/release/text/facebook.txt) (AS32934, AS63293, AS54115, AS34825, AS149642; IPv4 and IPv6). It covers shared Meta infrastructure, including WhatsApp, but is not a guarantee of complete app or peer-to-peer coverage. No separate `whatsapp` category. Roblox combines the existing local `changes/roblox.txt` with [itdoginfo Roblox IPv4](https://raw.githubusercontent.com/itdoginfo/allow-domains/main/Subnets/IPv4/roblox.lst). No IPv6 Roblox feed is configured; coverage is not exhaustive. Both feeds are downloaded once per build. Publication fails if Meta lacks either address family or the set invariants fail.

## Build

```sh
python3 -m unittest -v test_ipsets
python3 prepare.py
# Requires Go 1.26.10, network, and GOPATH/bin on PATH
 go install github.com/v2fly/geoip@v0.0.0-20261108002638-dcb3001639b4
 geoip -c config.json
python3 verify_dat.py build/dist/geoip.dat build/text
```

GitHub Actions runs daily and on master/test changes. Only master publishes. Existing `release` branch must exist and allow bot pushes; it is updated without force push. Master generated files are no longer committed. Download: https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/geoip.dat ; CDN https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/geoip.dat .

## Routing example

Order matters: private first, proxy sets next, direct and whitelist last. Outbound tags must match your configuration. Set IP-based domain resolution as appropriate for the client and configure domain rules separately. `custom` is included in `ban-ru` by design; listing both is redundant if the outbound is identical.

## Migration

Overlay these files on the repository in a test branch. Generated release/ files from master may be removed later; stable release branch URLs stay the same. Review source licensing and provenance. Run Actions on test and inspect manifest and coverage before merging. CI Go and live HTTP download were not executed in the offline audit environment. Source hashes are recorded for diagnosis, not authentication. Action major versions are not immutable SHA pins. Consider source history and coverage thresholds before automatic production deployment.
