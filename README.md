<div align="center">

# 🌎 2CapyVPN GeoIP File

**Актуализируемая база IP-адресов России, Беларуси и Казахстана,\
заблокированных в РФ ресурсов и популярных зарубежных сервисов.**

[![Build geoip](https://github.com/spanchy/2capyvpn-geoip/actions/workflows/build.yml/badge.svg)](https://github.com/spanchy/2capyvpn-geoip/actions/workflows/build.yml)
[![GitHub Release](https://img.shields.io/github/v/release/spanchy/2capyvpn-geoip?label=Release)](https://github.com/spanchy/2capyvpn-geoip/releases/latest)
![GeoIP](https://img.shields.io/badge/GeoIP-13%20categories-2563eb)
![IP](https://img.shields.io/badge/IP-IPv4%20%2F%20IPv6-0891b2)

[Скачать geoip.dat](https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/geoip.dat) · [Категории](#-категории-geoip) · [Использование](#-использование-с-xrayv2ray) · [Источники](#-источники-данных)

</div>

---

## 📌 О проекте

**2CapyVPN GeoIP** генерирует базу данных в формате `geoip.dat`, предназначенную для использования в **Xray-core** и **V2Ray-core**.

Проект объединяет несколько географических баз, списки заблокированных IP-адресов в РФ, диапазоны CDN и отдельные категории популярных сервисов. Все категории содержатся в одном файле `geoip.dat` и могут использоваться независимо друг от друга.

- **Россия, Беларусь и Казахстан** — объединение данных GeoLite2, DB-IP и IPinfo в категории `direct`.
- **VK Company и Яндекс** — дополнительные локальные диапазоны для прямой маршрутизации с учётом исключений.
- **Discord, Telegram, Threema, Meta и Roblox** — отдельные категории, одновременно включённые в `custom` и `ban-ru`.
- **OpenAI** — официальные IP-адреса голосовых серверов ChatGPT, включённые в `custom` и `ban-ru`.
- **Cloudflare** — отдельная категория официальных IPv4/IPv6-сетей и расширенных диапазонов из Loyalsoldier/geoip.
- **CDN и whitelist** — списки из RussiaFancyLists. Из CDN исключаются сети RU/BY/KZ и `changes/direct.txt`.
- Нормализация IPv4/IPv6, удаление дубликатов, объединение перекрывающихся CIDR и проверка конфликтов маршрутизации.

## 📥 Статические ссылки на актуальную версию

| Файл | GitHub Releases | jsDelivr CDN |
| :--- | :---: | :---: |
| `geoip.dat` | [Скачать](https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/geoip.dat) | [Скачать](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/geoip.dat) |
| `geoip.dat.sha256` | [SHA-256](https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/geoip.dat.sha256) | [SHA-256](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/geoip.dat.sha256) |
| `text.tar.gz` | [Текстовые списки](https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/text.tar.gz) | [Архив](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text.tar.gz) |
| `manifest.json` | [Манифест сборки](https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/manifest.json) | [Манифест](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/manifest.json) |
| `compiler-version.txt` | [Версия компилятора](https://github.com/spanchy/2capyvpn-geoip/releases/latest/download/compiler-version.txt) | [Версия](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/compiler-version.txt) |

Текстовые CIDR каждой категории также публикуются в каталоге [`release/text`](https://github.com/spanchy/2capyvpn-geoip/tree/release/text) ветки `release`.

> [!NOTE]
> Новые категории и дополнительные файлы релиза появятся по этим ссылкам после первой успешной публикации обновлённой сборки. CDN может некоторое время отдавать предыдущую версию.

## 🗂 Категории GeoIP

В сборке предусмотрено **13 категорий**. Направления `direct` и `proxy` в таблице — рекомендуемые назначения правил.

| Категория | Содержимое | Маршрутизация |
| :--- | :--- | :---: |
| `geoip:private` | Локальные и специальные сети | `direct` |
| `geoip:direct` | Россия, Беларусь, Казахстан, дополнительные локальные сети за вычетом исключений | `direct` |
| `geoip:whitelist` | Белый список за вычетом проксируемых и специальных сетей | `direct` |
| `geoip:ban-ru` | AntiFilter, Russia Blocked IPs и весь `custom` | `proxy` |
| `geoip:cdn` | CDN из RussiaFancyLists за вычетом RU/BY/KZ, ручных direct-сетей и `private` | `proxy` |
| `geoip:custom` | Ручной список и шесть сервисных категорий | `proxy` |
| `geoip:discord` | Голосовая и связанная инфраструктура Discord | `proxy` |
| `geoip:telegram` | Официальные CIDR Telegram | `proxy` |
| `geoip:threema` | Локальный список сетей Threema | `proxy` |
| `geoip:meta` | Общая инфраструктура Meta: WhatsApp, Facebook, Instagram и другие сервисы | `proxy` |
| `geoip:roblox` | Локальные и внешние диапазоны Roblox | `proxy` |
| `geoip:openai` | Официальные сети ChatGPT Voice | `proxy` |
| `geoip:cloudflare` | Официальные сети и расширенная ASN-инфраструктура Cloudflare | по необходимости |

<details>
<summary><b>📄 Прямые ссылки на текстовые списки сервисов</b></summary>

| Список | GitHub | CDN |
| :--- | :--- | :--- |
| Discord | [discord.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/discord.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/discord.txt) |
| Telegram | [telegram.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/telegram.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/telegram.txt) |
| Threema | [threema.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/threema.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/threema.txt) |
| Meta | [meta.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/meta.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/meta.txt) |
| Roblox | [roblox.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/roblox.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/roblox.txt) |
| OpenAI | [openai.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/openai.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/openai.txt) |
| Cloudflare | [cloudflare.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/cloudflare.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/cloudflare.txt) |
| Custom | [custom.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/custom.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/custom.txt) |
| Ban-RU | [ban-ru.txt](https://raw.githubusercontent.com/spanchy/2capyvpn-geoip/release/text/ban-ru.txt) | [CDN](https://cdn.jsdelivr.net/gh/spanchy/2capyvpn-geoip@release/text/ban-ru.txt) |

</details>

## 🧩 Логика формирования списков

```mermaid
flowchart TD
    M[Ручной custom.txt] --> C[geoip:custom]
    CF[Официальные сети Cloudflare] --> F[geoip:cloudflare]
    LS[Loyalsoldier Cloudflare ASN] --> F
    D[geoip:discord] --> C
    T[geoip:telegram] --> C
    TH[geoip:threema] --> C
    ME[geoip:meta] --> C
    R[geoip:roblox] --> C
    O[geoip:openai] --> C
    C --> B[geoip:ban-ru]
    A[AntiFilter] --> B
    RB[Russia Blocked IPs] --> B
```

- **`custom`** — объединение ручного списка, Discord, Telegram, Threema, Meta, Roblox и OpenAI (ChatGPT Voice) за вычетом `private`.
- **`ban-ru`** — объединение AntiFilter, Russia Blocked IPs и `custom` за вычетом `private`.
- **`cdn`** — самостоятельная категория за вычетом всех сетей RU/BY/KZ из GeoLite2, DB-IP, IPinfo, `changes/direct.txt` и `private`.
- **`cloudflare`** — официальные сети и расширенный список Loyalsoldier за вычетом `private`. Не добавляется целиком в `custom` и `ban-ru`. Для Discord диапазон `104.16.0.0/12` ограничивается официальными CDN-сетями Cloudflare. В `changes/custom.txt` корректируется только явно указанный `/12`; отдельно добавленные подсети сохраняются.
- **`direct`** — объединение страновых баз RU/BY/KZ и `changes/direct.txt` за вычетом `ban-ru`, `private` и `changes/list-del.txt`. Локальные сети больше не исключаются из `direct` из-за CDN.
- **`whitelist`** — исходный белый список за вычетом `ban-ru`, `cdn` и `private`.

Все шесть сервисных категорий являются подмножествами `custom` и `ban-ru`. Это намеренное дублирование между категориями, позволяющее выбирать как отдельные сервисы, так и общий список. Внутри каждой категории сети нормализуются без расширения их покрытия.

> [!WARNING]
> `ban-ru` и `custom` включают не только фактически заблокированные адреса, но и общую инфраструктуру сервисов и CDN. Discord может охватывать общие сети Google Cloud и Cloudflare; Meta — общие сети нескольких продуктов компании. Списки Threema и Roblox не гарантируют полного покрытия.

Сети из `ban-ru` сохраняют приоритет над `direct`, даже если входят в RU/BY/KZ. Сети из `changes/list-del.txt` по-прежнему исключаются из `direct`.

## 🛠 Использование с Xray/V2Ray

Поместите `geoip.dat` в каталог ресурсов вашего клиента или ядра. Добавьте нужные правила в секцию `routing`. Значения `outboundTag` должны соответствовать тегам существующих исходящих подключений.

### Вариант 1 — общая маршрутизация

Проксирует блок-листы, все сервисы из `custom` и CDN за вычетом RU/BY/KZ и ручных direct-сетей. Локальные сети, `direct` и `whitelist` направляются напрямую.

```json
{
  "routing": {
    "domainStrategy": "IPIfNonMatch",
    "rules": [
      {
        "type": "field",
        "ip": ["geoip:private"],
        "outboundTag": "direct"
      },
      {
        "type": "field",
        "ip": ["geoip:ban-ru", "geoip:cdn"],
        "outboundTag": "proxy"
      },
      {
        "type": "field",
        "ip": ["geoip:direct", "geoip:whitelist"],
        "outboundTag": "direct"
      }
    ]
  }
}
```

### Вариант 2 — только общий пользовательский список

```json
{
  "type": "field",
  "ip": ["geoip:custom"],
  "outboundTag": "proxy"
}
```

### Вариант 3 — отдельные сервисы

```json
{
  "type": "field",
  "ip": [
    "geoip:discord",
    "geoip:telegram",
    "geoip:threema",
    "geoip:meta",
    "geoip:roblox",
    "geoip:openai"
  ],
  "outboundTag": "proxy"
}
```

Можно оставить только необходимые категории или назначить им разные исходящие подключения отдельными правилами. Для проксирования расширенного списка Cloudflare добавьте `geoip:cloudflare` отдельным правилом перед `direct` и `whitelist`.

Для AI-сервисов рекомендуется использовать доменные правила из совместимого `geosite.dat`, например `geosite:openai`, `geosite:anthropic`, `geosite:google-deepmind` или `geosite:category-ai-!cn`. Категория `geoip:openai` дополняет их IP-адресами голосового режима ChatGPT (UDP 3478, TCP 443), но не покрывает весь веб-интерфейс и API.

> [!TIP]
> Правила проверяются по порядку. Размещайте исключения и специфичные правила раньше общих. Если `geoip:ban-ru` уже направляется в `proxy`, перечислять `custom` и шесть сервисных категорий с тем же тегом не требуется. Для трафика, не совпавшего ни с одним правилом, настройте поведение по умолчанию в своей конфигурации. Для мессенджеров дополнительно полезны соответствующие доменные правила из совместимого `geosite.dat` и поддержка UDP.

## 📅 Обновления

Сборка запускается через GitHub Actions:

- ежедневно в **03:10 UTC**;
- при изменениях в ветках `master` и `test` (кроме изменений только README и `release/**`);
- при pull request в `master`;
- вручную через **Actions → Build geoip → Run workflow**.

Публикация выполняется только из `master`, не из pull request, после успешного тестирования, компиляции и проверки базы. Результаты размещаются в GitHub Releases и ветке `release`, без принудительной перезаписи истории. Для обновления CDN выполняется попытка очистки кеша jsDelivr.

## 🔗 Источники данных

Полный перечень используемых URL находится в [`sources.json`](sources.json).

| Источник | Назначение |
| :--- | :--- |
| [hydraponique/countrydb](https://github.com/hydraponique/countrydb) | GeoLite2 и DB-IP для RU/BY/KZ (IPv4) |
| [Davoyan/ipinfo](https://github.com/Davoyan/ipinfo) | IPinfo для RU/BY/KZ |
| [AntiFilter](https://antifilter.download/list/allyouneed.lst) | Основной блок-лист `allyouneed.lst` |
| [eduard256/russia-blocked-ips](https://github.com/eduard256/russia-blocked-ips) | Дополнительный список `ip.txt` |
| [Noktomezo/RussiaFancyLists](https://github.com/Noktomezo/RussiaFancyLists) | `cdn.lst` и `cidr.lst` для CDN и whitelist |
| [itdoginfo/allow-domains](https://github.com/itdoginfo/allow-domains) | Discord IPv4/IPv6 и Roblox IPv4 |
| [Telegram](https://core.telegram.org/resources/cidr.txt) | Официальные сети Telegram |
| [Cloudflare IPv4](https://www.cloudflare.com/ips-v4/) / [IPv6](https://www.cloudflare.com/ips-v6/) | Официальные CDN-сети и коррекция `104.16.0.0/12` |
| [Loyalsoldier/geoip — cloudflare.txt](https://raw.githubusercontent.com/Loyalsoldier/geoip/release/text/cloudflare.txt) | Расширенная инфраструктура Cloudflare по ASN, включая AS13335 |
| [OpenAI — chatgpt-voice.json](https://openai.com/chatgpt-voice.json) | Официальные сети голосовых серверов ChatGPT |
| [Loyalsoldier/geoip — facebook.txt](https://raw.githubusercontent.com/Loyalsoldier/geoip/release/text/facebook.txt) | IPv4/IPv6 инфраструктуры Meta |
| [changes/](changes/) | Ручные диапазоны, исключения, Threema, Roblox и private |
| [v2fly/geoip](https://github.com/v2fly/geoip) | Компилятор формата `geoip.dat` |

Для Meta используется готовая категория `facebook` от Loyalsoldier, переименованная в `meta`. Она включает общие сети Meta. Для Roblox внешний список IPv4 дополняет локальный. Threema поддерживается локально. Поддержка IPv6 в формате базы не означает наличие IPv6-данных во всех источниках.

## ⚙️ Сборка и проверка

<details>
<summary><b>Инструкция для локальной сборки и сопровождения</b></summary>

Требуются Python 3, `curl`, Go 1.26.10, доступ к сети и наличие каталога `$(go env GOPATH)/bin` в `PATH`.

```bash
python3 -m unittest -v test_ipsets test_build_paths
python3 prepare.py

go install github.com/v2fly/geoip@v0.0.0-20261108002638-dcb3001639b4
export PATH="$(go env GOPATH)/bin:$PATH"
python3 compile_geoip.py
```

Компилятор запускается через `compile_geoip.py`: скрипт проверяет все входные файлы и их SHA-256 по манифесту, использует абсолютные пути и проверяет готовый DAT. Для проверки без компиляции: `python3 compile_geoip.py --check-only`.

Результат: `build/dist/geoip.dat`. Текстовые категории — `build/text/`, манифест — `build/manifest.json`. Для повторной обработки уже загруженных источников предусмотрен `python3 prepare.py --offline`.

Сборка проверяет корректность и непустоту списков, запрещает маршруты `/0`, нормализует сети, проверяет включение сервисов в `custom` и `ban-ru`, наличие IPv4/IPv6 в Meta и Cloudflare и отсутствие пересечения `ban-ru` и `cdn` с `direct`, `whitelist` и `private`. Дополнительно проверяется отсутствие пересечений CDN с исходными сетями RU/BY/KZ и `changes/direct.txt`. Самостоятельная категория `cloudflare` может пересекаться с другими списками. Готовый DAT сверяется с текстовыми списками и официальными CIDR Cloudflare из `manifest.json` (манифест должен находиться рядом с каталогом `text/`). В манифесте сохраняются SHA-256 и статистика, включая `cdn_filter` (исключённые из CDN сети и восстановленные в `direct`) и `cloudflare_coverage` (официальные и дополнительные сети); хеши используются для контроля содержимого, а не как подтверждение подлинности источника.

Перед переходом на новую сборку рекомендуется запустить workflow в `test`, проверить манифест и изменение покрытия, затем объединить изменения с `master`. Ветка `release` должна существовать и разрешать запись GitHub Actions. Сгенерированные файлы больше не коммитятся в `master`. Старые ручные диапазоны MEGA и Sephora сохранены и требуют дополнительной проверки принадлежности. При сопровождении учитывайте лицензии внешних источников и контролируйте неожиданные изменения покрытия.

</details>

---

## 💙 Благодарности

Спасибо [@hydraponique](https://github.com/hydraponique/) за [roscomvpn-geoip](https://github.com/hydraponique/roscomvpn-geoip) и countrydb, а также разработчикам V2Fly, Loyalsoldier, AntiFilter, RussiaFancyLists, itdoginfo и всех остальных источников данных.
