# Copart lot fields

## Where the data comes from

The lot page `https://www.copart.de/lot/<number>` loads its data from `https://www.copart.de/public/data/lotdetails/solr/<number>` (JSON, under `data.lotDetails`). Copart's bot protection usually blocks scripts, so read the page with a browsing tool or ask the user for the page text or a screenshot. The page shows the same facts in its "Fahrzeugdetails" / "Vehicle details" block.

## Fields

| JSON key | Page label (EN / DE) | Use |
|---|---|---|
| `lotNumberStr` | Lot number / Losnummer | title chip, footer |
| `lcy`, `mkn`, `lm` | Year, Make, Model | title |
| `ltd` | Trim | title line 2 if present |
| `yn` | Location / Standort | title chip |
| `orr`, `ouom` | Odometer / Kilometerstand (value, km or mi) | odometer card |
| `aobd` | Actual / Not actual | odometer note ("Actual reading") |
| `rfd` | Highlights, e.g. "Run And Drive" | green card + end chip |
| `dd` | Primary damage / Primärschaden | red card |
| `sdd` | Secondary damage / Sekundärschaden | red card |
| `tsmn` | Transmission / Getriebe | gearbox card |
| `drv` | Drive / Antrieb (RWD, FWD, AWD, 4WD) | gearbox card note |
| `ft` | Fuel / Kraftstoff | engine card note or end row |
| `cy` | Cylinders / Zylinder | engine card |
| `egn_disp`, `egn_pow` | Displacement (cc), power (kW). 0 means unknown: do not show | engine card |
| `clr`, `bstl` | Colour, body style | rarely needed |
| `hk` | Keys / Schlüssel | end chip "Keys present" |
| `psds`, `lotStatusCode` | Documents status, e.g. "Pending from Seller" | end row "Documents" |
| `add_info` | Seller notes, often German ("Dokumente Belgien", "TÜV bis 10/2027", "Reimport USA") | optional cards |

Engine label: litres from `egn_disp` rounded to one decimal ("2,995 cc" → "3.0 L"), plus the layout when it is certain (V8 from 8 cylinders on a Mustang GT badge, W12 from the model name). Power in kW and PS: PS = kW × 1.36.

## German wording (`"language": "de"`)

| English | German |
|---|---|
| Lot 50757406 · Mannheim | Los 50757406 · Mannheim |
| Primary damage / Secondary damage | Primärschaden / Sekundärschaden |
| Front end, Rear end, Side, All over | Front, Heck, Seite, Rundum |
| Hail, Flood, Mechanical, Minor dents | Hagel, Wasser, Mechanik, Kleine Dellen |
| Condition check · Run & Drive | Zustand · Fährt (sub: "Startet und fährt") |
| Odometer · Actual reading | Kilometerstand · Tatsächlicher Stand |
| Gearbox · Manual / Automatic | Getriebe · Schaltgetriebe / Automatik |
| Rear-wheel / Front-wheel / All-wheel drive | Heckantrieb / Frontantrieb / Allradantrieb |
| Engine · Petrol / Diesel / Electric / Hybrid | Motor · Benzin / Diesel / Elektro / Hybrid |
| 8 cylinders | 8 Zylinder |
| Fuel | Kraftstoff |
| Damage | Schaden |
| Documents · Pending | Dokumente · Ausstehend |
| Keys present | Schlüssel vorhanden |
| Footer: Lot 50757406 · copart.de | Los 50757406 · copart.de |

Numbers in German use a dot for thousands: `35.650` with `"count": true` counts up in German format.
