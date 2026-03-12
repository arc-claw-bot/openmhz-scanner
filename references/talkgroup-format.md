# Talkgroup Configuration Format

The `talkgroups.json` file defines your monitored system and alert rules.

## Top-level fields

| Field | Type | Description |
|---|---|---|
| `system` | string | OpenMHz system short name (from the URL, e.g. `chicagop25`) |
| `name` | string | Human-readable system name |
| `api_base` | string | OpenMHz API URL (default `https://api.openmhz.com`) |
| `media_base` | string | Media URL for audio downloads |
| `talkgroups` | object | Map of talkgroup number → info (see below) |
| `priority_talkgroups` | int[] | Talkgroup numbers that boost alert priority |
| `location_talkgroups` | int[] | Talkgroup numbers that always trigger location-based alerts |
| `alert_keywords` | object | Keyword lists for alert detection (see below) |

## Talkgroup entry

Each key in `talkgroups` is the talkgroup number as a string. Value:

```json
{
  "alpha": "PD Dispatch",
  "desc": "Police Department Dispatch Channel",
  "category": "police"
}
```

- `alpha` — short display name
- `desc` — longer description
- `category` — one of: `police`, `fire`, `ems`, `other`

## Alert keywords

Three priority tiers:

```json
{
  "high": ["structure fire", "cardiac arrest", "shooting", "active shooter"],
  "medium": ["MVA", "gas leak", "pursuit", "domestic"],
  "location": ["main street", "highway 101"]
}
```

- **high** — triggers high-priority alert if found in transcript
- **medium** — triggers medium-priority alert
- **location** — triggers alert when your monitored locations are mentioned

Multi-word keywords (e.g. "structure fire") are more reliable than single words.

## Finding your system short name

1. Go to [openmhz.com](https://www.openmhz.com)
2. Browse or search for your local system
3. The short name is in the URL: `https://www.openmhz.com/system/SHORTNAME`
4. Use that as your `system` value and `OPENMHZ_SYSTEM` env var

## Finding talkgroup numbers

1. On the OpenMHz system page, click "Talkgroups" 
2. Note the talkgroup numbers and names
3. Alternatively, check [RadioReference.com](https://www.radioreference.com) for your county
4. Map each talkgroup number to a category (`police`, `fire`, `ems`, `other`)
