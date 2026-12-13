#!/usr/bin/env python3
"""Génère le jeu météo de démonstration synthétique (déterministe).

Sortie : data/sample/weather_demo.json — valeurs stockées en décalage de jours par
rapport à la date d'exécution, afin que la démo reste utilisable quelle que soit la date.

Usage :
    python scripts/generate_demo_weather.py
"""

from __future__ import annotations

import json
import random
from datetime import date
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
OUT = PROJECT_DIR / "data" / "sample" / "weather_demo.json"

SEED = 20261204
OFFSET_MIN = -30
OFFSET_MAX = 6

# Coordonnées des parcelles de démonstration (voir backend/src/agrosignal/seed_data.py)
LOCATIONS = [
    ("6.365", "2.418", "Houéyiho Est", 6.3654, 2.4183),
    ("6.370", "2.410", "Houéyiho Ouest", 6.3702, 2.4098),
    ("6.449", "2.356", "Akassato Bas-fond", 6.4489, 2.3556),
    ("6.461", "2.371", "Calavi Nord", 6.4612, 2.3712),
    ("7.178", "2.066", "Bohicon Centre", 7.1783, 2.0664),
    ("7.152", "2.081", "Bohicon Sud", 7.1521, 2.0812),
    ("7.186", "1.991", "Abomey Colline", 7.1856, 1.9912),
    ("10.304", "1.380", "Natitingou Plaine", 10.3042, 1.3796),
    ("10.421", "1.295", "Toucountouna Est", 10.4211, 1.2951),
    ("9.709", "1.666", "Djougou Route", 9.7085, 1.6659),
]

# Scénarios explicitement construits pour la démonstration des alertes.
# clé = location_key ; valeur = {offset: precip_mm}
PRECIP_OVERRIDES: dict[str, dict[int, float]] = {
    # Pluie forte prévue sur 72 h (offsets 0,1,2 -> 20 + 18 + 14 = 52 mm >= seuil 40 mm)
    "6.370,2.410": {0: 20.0, 1: 18.0, 2: 14.0},
    # Période sèche : 14 jours secs consécutifs sur la fenêtre observée
    "10.304,1.380": {o: 0.0 for o in range(-20, 1)},
    # Sol sec sans pluie récente (règle SOIL_MOISTURE_LOW)
    "6.449,2.356": {o: 0.0 for o in range(-16, 3)},
}


def build_location(key: str, label: str, lat: float, lon: float) -> dict:
    rng = random.Random(f"{SEED}:{key}")
    north = lat > 9.0
    days = []
    overrides = PRECIP_OVERRIDES.get(key, {})
    for offset in range(OFFSET_MIN, OFFSET_MAX + 1):
        # Saison sèche en décembre : pluies faibles et rares, plus marquées au sud.
        rain_prob = 0.30 if north else 0.45
        if rng.random() < rain_prob:
            precip = round(rng.uniform(0.2, 14.0), 1)
        else:
            precip = 0.0
        if offset in overrides:
            precip = overrides[offset]
        if north:
            tmin = round(rng.uniform(17.0, 22.5), 1)
            tmax = round(rng.uniform(31.0, 37.0), 1)
            hum = round(rng.uniform(35.0, 62.0), 1)
        else:
            tmin = round(rng.uniform(22.0, 26.5), 1)
            tmax = round(rng.uniform(28.5, 34.0), 1)
            hum = round(rng.uniform(62.0, 88.0), 1)
        if precip >= 8.0:  # journée pluvieuse : plus fraîche et plus humide
            tmax = round(tmax - rng.uniform(1.0, 3.0), 1)
            hum = min(96.0, round(hum + rng.uniform(4.0, 10.0), 1))
        days.append(
            {
                "offset": offset,
                "precipitation_mm": precip,
                "temperature_min": tmin,
                "temperature_max": max(tmax, tmin + 3.0),
                "humidity_pct": hum,
                "wind_speed_kmh": round(rng.uniform(4.0, 24.0), 1),
            }
        )
    return {
        "key": key,
        "label": label,
        "latitude": lat,
        "longitude": lon,
        "days": days,
    }


def main() -> None:
    payload = {
        "meta": {
            "dataset": "AgroSignal — jeu météo de démonstration",
            "synthetic": True,
            "version": "1.0.0",
            "seed": SEED,
            "generated_on": date.today().isoformat(),
            "generator": "scripts/generate_demo_weather.py",
            "reference": "Valeurs en décalage de jours (offset=0 correspond au jour d'exécution).",
            "warning": (
                "Toutes les valeurs de ce fichier sont synthétiques. Elles ne proviennent "
                "d'aucune station météo réelle et ne doivent pas être interprétées comme des relevés."
            ),
        },
        "locations": [
            build_location(f"{k},{klon}", label, lat, lon)
            for k, klon, label, lat, lon in LOCATIONS
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total = sum(len(loc["days"]) for loc in payload["locations"])
    print(f"OK -> {OUT} ({len(payload['locations'])} localisations, {total} jours)")


if __name__ == "__main__":
    main()
