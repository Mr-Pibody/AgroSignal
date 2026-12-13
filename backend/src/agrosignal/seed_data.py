"""Jeu de données de démonstration — 100 % synthétique et versionné.

Tous les identifiants métier sont explicites afin que le seed soit idempotent.
Aucune donnée personnelle réelle, aucune exploitation réelle.
Le dictionnaire de données complet figure dans docs/DATA_DICTIONARY.md.
"""

from __future__ import annotations

from typing import Any

DEMO_PASSWORD = "Demo1234!"

DEMO_USERS: list[dict[str, Any]] = [
    {
        "email": "exploitant@demo.agrosignal.local",
        "full_name": "Awa Dossou (démo)",
        "role": "operator",
        "label": "Exploitant — profil de démonstration",
    },
    {
        "email": "conseiller@demo.agrosignal.local",
        "full_name": "Benoît Kpogan (démo)",
        "role": "operator",
        "label": "Conseiller agricole — profil de démonstration",
    },
    {
        "email": "gestionnaire@demo.agrosignal.local",
        "full_name": "Clarisse Ahouandjinou (démo)",
        "role": "reader",
        "label": "Gestionnaire — lecture seule (démo)",
    },
    {
        "email": "admin@demo.agrosignal.local",
        "full_name": "Administrateur (démo)",
        "role": "admin",
        "label": "Administrateur — profil de démonstration",
    },
]

# Durées en jours après plantation — INDICATIF, à valider localement.
CALENDAR_PROFILES: list[dict[str, Any]] = [
    {
        "crop_code": "maize",
        "crop_label": "Maïs",
        "region_code": "LITTORAL",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 10},
            {"code": "vegetatif", "label": "Croissance végétative", "start_day": 11, "end_day": 40},
            {"code": "floraison", "label": "Floraison", "start_day": 41, "end_day": 60},
            {
                "code": "remplissage",
                "label": "Remplissage des grains",
                "start_day": 61,
                "end_day": 85,
            },
            {"code": "maturite", "label": "Maturité", "start_day": 86, "end_day": 105},
        ],
        "thresholds": {"rain_mm_14d_min": 20.0, "heat_max_c": 38.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "maize",
        "crop_label": "Maïs",
        "region_code": "ZOU",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 9},
            {"code": "vegetatif", "label": "Croissance végétative", "start_day": 10, "end_day": 42},
            {"code": "floraison", "label": "Floraison", "start_day": 43, "end_day": 64},
            {
                "code": "remplissage",
                "label": "Remplissage des grains",
                "start_day": 65,
                "end_day": 90,
            },
            {"code": "maturite", "label": "Maturité", "start_day": 91, "end_day": 110},
        ],
        "thresholds": {"rain_mm_14d_min": 22.0, "heat_max_c": 38.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "tomato",
        "crop_label": "Tomate",
        "region_code": "LITTORAL",
        "stages": [
            {"code": "pepiniere", "label": "Pépinière / reprise", "start_day": 0, "end_day": 15},
            {"code": "vegetatif", "label": "Croissance", "start_day": 16, "end_day": 40},
            {"code": "floraison", "label": "Floraison", "start_day": 41, "end_day": 60},
            {"code": "fructification", "label": "Fructification", "start_day": 61, "end_day": 85},
            {"code": "recolte", "label": "Récolte", "start_day": 86, "end_day": 100},
        ],
        "thresholds": {"rain_mm_14d_min": 18.0, "heat_max_c": 36.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "rice",
        "crop_label": "Riz",
        "region_code": "LITTORAL",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 12},
            {"code": "tallage", "label": "Tallage", "start_day": 13, "end_day": 40},
            {"code": "montaison", "label": "Montaison", "start_day": 41, "end_day": 65},
            {"code": "epiaison", "label": "Épiaison / floraison", "start_day": 66, "end_day": 85},
            {"code": "maturite", "label": "Maturité", "start_day": 86, "end_day": 115},
        ],
        "thresholds": {"rain_mm_14d_min": 30.0, "heat_max_c": 37.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "rice",
        "crop_label": "Riz",
        "region_code": "ATACORA",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 14},
            {"code": "tallage", "label": "Tallage", "start_day": 15, "end_day": 45},
            {"code": "montaison", "label": "Montaison", "start_day": 46, "end_day": 70},
            {"code": "epiaison", "label": "Épiaison / floraison", "start_day": 71, "end_day": 92},
            {"code": "maturite", "label": "Maturité", "start_day": 93, "end_day": 120},
        ],
        "thresholds": {"rain_mm_14d_min": 28.0, "heat_max_c": 38.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "pepper",
        "crop_label": "Piment",
        "region_code": "LITTORAL",
        "stages": [
            {"code": "pepiniere", "label": "Pépinière / reprise", "start_day": 0, "end_day": 18},
            {"code": "vegetatif", "label": "Croissance", "start_day": 19, "end_day": 45},
            {"code": "floraison", "label": "Floraison", "start_day": 46, "end_day": 70},
            {"code": "fructification", "label": "Fructification", "start_day": 71, "end_day": 100},
            {"code": "recolte", "label": "Récolte", "start_day": 101, "end_day": 120},
        ],
        "thresholds": {"rain_mm_14d_min": 16.0, "heat_max_c": 36.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "soybean",
        "crop_label": "Soja",
        "region_code": "ZOU",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 10},
            {"code": "vegetatif", "label": "Croissance", "start_day": 11, "end_day": 40},
            {"code": "floraison", "label": "Floraison", "start_day": 41, "end_day": 60},
            {"code": "gousses", "label": "Formation des gousses", "start_day": 61, "end_day": 85},
            {"code": "maturite", "label": "Maturité", "start_day": 86, "end_day": 100},
        ],
        "thresholds": {"rain_mm_14d_min": 18.0, "heat_max_c": 37.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "cotton",
        "crop_label": "Coton",
        "region_code": "ZOU",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 12},
            {"code": "vegetatif", "label": "Croissance", "start_day": 13, "end_day": 50},
            {"code": "floraison", "label": "Floraison", "start_day": 51, "end_day": 80},
            {
                "code": "capsules",
                "label": "Formation des capsules",
                "start_day": 81,
                "end_day": 120,
            },
            {"code": "maturite", "label": "Maturité", "start_day": 121, "end_day": 150},
        ],
        "thresholds": {"rain_mm_14d_min": 20.0, "heat_max_c": 38.0, "dry_day_mm": 0.5},
    },
    {
        "crop_code": "cotton",
        "crop_label": "Coton",
        "region_code": "ATACORA",
        "stages": [
            {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 14},
            {"code": "vegetatif", "label": "Croissance", "start_day": 15, "end_day": 55},
            {"code": "floraison", "label": "Floraison", "start_day": 56, "end_day": 85},
            {
                "code": "capsules",
                "label": "Formation des capsules",
                "start_day": 86,
                "end_day": 125,
            },
            {"code": "maturite", "label": "Maturité", "start_day": 126, "end_day": 160},
        ],
        "thresholds": {"rain_mm_14d_min": 20.0, "heat_max_c": 38.0, "dry_day_mm": 0.5},
    },
]

CALENDAR_SOURCE_NOTE = (
    "Calendrier indicatif de démonstration (durées en jours après plantation). "
    "Ne constitue pas une recommandation agronomique : à valider localement par un "
    "professionnel (service technique, CeRPA, institut de recherche)."
)

# farm -> plots -> cycle (décalages en jours par rapport à la date du seed)
DEMO_FARMS: list[dict[str, Any]] = [
    {
        "name": "Exploitation Houéyiho (démo)",
        "region": "LITTORAL",
        "country_code": "BJ",
        "owner_email": "exploitant@demo.agrosignal.local",
        "plots": [
            {
                "name": "Houéyiho Est",
                "area_ha": 2.4,
                "latitude": 6.3654,
                "longitude": 2.4183,
                "soil_type": "sablo-limoneux",
                "irrigation_type": "manual",
                "cycle": {
                    "crop_code": "maize",
                    "variety": "DMR-ESR-Y (démo)",
                    "planting_offset_days": -52,
                    "harvest_offset_days": 58,
                    "growth_stage": "Floraison",
                },
            },
            {
                "name": "Houéyiho Ouest",
                "area_ha": 1.8,
                "latitude": 6.3702,
                "longitude": 2.4098,
                "soil_type": "limono-argileux",
                "irrigation_type": "drip",
                "cycle": {
                    "crop_code": "tomato",
                    "variety": "Padma (démo)",
                    "planting_offset_days": -28,
                    "harvest_offset_days": 72,
                    "growth_stage": "Floraison",
                },
            },
            {
                "name": "Akassato Bas-fond",
                "area_ha": 3.2,
                "latitude": 6.4489,
                "longitude": 2.3556,
                "soil_type": "argileux",
                "irrigation_type": "furrow",
                "cycle": {
                    "crop_code": "rice",
                    "variety": "IR841 (démo)",
                    "planting_offset_days": -40,
                    "harvest_offset_days": 75,
                    "growth_stage": "Tallage",
                },
            },
            {
                "name": "Calavi Nord",
                "area_ha": 1.2,
                "latitude": 6.4612,
                "longitude": 2.3712,
                "soil_type": "sableux",
                "irrigation_type": "rain_fed",
                "cycle": {
                    "crop_code": "pepper",
                    "variety": "Piment fort local (démo)",
                    "planting_offset_days": -18,
                    "harvest_offset_days": 102,
                    "growth_stage": "Croissance",
                },
            },
        ],
    },
    {
        "name": "Coopérative Zou (démo)",
        "region": "ZOU",
        "country_code": "BJ",
        "owner_email": "conseiller@demo.agrosignal.local",
        "plots": [
            {
                "name": "Bohicon Centre",
                "area_ha": 5.0,
                "latitude": 7.1783,
                "longitude": 2.0664,
                "soil_type": "ferralitique",
                "irrigation_type": "rain_fed",
                "cycle": {
                    "crop_code": "maize",
                    "variety": "EVDT-97 (démo)",
                    "planting_offset_days": -47,
                    "harvest_offset_days": 63,
                    "growth_stage": "Floraison",
                },
            },
            {
                "name": "Bohicon Sud",
                "area_ha": 2.7,
                "latitude": 7.1521,
                "longitude": 2.0812,
                "soil_type": "ferralitique",
                "irrigation_type": "rain_fed",
                "cycle": {
                    "crop_code": "soybean",
                    "variety": "TGX-1910 (démo)",
                    "planting_offset_days": -35,
                    "harvest_offset_days": 65,
                    "growth_stage": "Floraison",
                },
            },
            {
                "name": "Abomey Colline",
                "area_ha": 3.5,
                "latitude": 7.1856,
                "longitude": 1.9912,
                "soil_type": "argilo-sableux",
                "irrigation_type": "rain_fed",
                "cycle": {
                    "crop_code": "cotton",
                    "variety": "H279-1 (démo)",
                    "planting_offset_days": -62,
                    "harvest_offset_days": 88,
                    "growth_stage": "Floraison",
                },
            },
        ],
    },
    {
        "name": "Ferme Natitingou (démo)",
        "region": "ATACORA",
        "country_code": "BJ",
        "owner_email": "exploitant@demo.agrosignal.local",
        "plots": [
            {
                "name": "Natitingou Plaine",
                "area_ha": 4.0,
                "latitude": 10.3042,
                "longitude": 1.3796,
                "soil_type": "sablo-limoneux",
                "irrigation_type": "rain_fed",
                "cycle": {
                    "crop_code": "maize",
                    "variety": "Local Atacora (démo)",
                    "planting_offset_days": -58,
                    "harvest_offset_days": 52,
                    "growth_stage": "Remplissage des grains",
                },
            },
            {
                "name": "Toucountouna Est",
                "area_ha": 2.2,
                "latitude": 10.4211,
                "longitude": 1.2951,
                "soil_type": "caillouteux",
                "irrigation_type": "rain_fed",
                "cycle": {
                    "crop_code": "cotton",
                    "variety": "Local Nord (démo)",
                    "planting_offset_days": -70,
                    "harvest_offset_days": 80,
                    "growth_stage": "Formation des capsules",
                },
            },
            {
                "name": "Djougou Route",
                "area_ha": 6.0,
                "latitude": 9.7085,
                "longitude": 1.6659,
                "soil_type": "limoneux",
                "irrigation_type": "sprinkler",
                "cycle": {
                    "crop_code": "rice",
                    "variety": "NERICA-L (démo)",
                    "planting_offset_days": -33,
                    "harvest_offset_days": 82,
                    "growth_stage": "Tallage",
                },
            },
        ],
    },
]

# Observations de démonstration : (parcelle, type, décalage jours, valeur, note)
DEMO_OBSERVATIONS: list[dict[str, Any]] = [
    # Parcours D — une alerte à vérifier naît de cette observation
    {
        "plot": "Bohicon Centre",
        "type": "pest_symptom",
        "offset_days": -2,
        "value": {"text": "Chenilles sur jeunes feuilles, 3 plants sur 20 observés", "severity": 3},
        "notes": "Symptôme signalé par l'exploitant, à confirmer par un conseiller.",
    },
    {
        "plot": "Bohicon Centre",
        "type": "crop_condition",
        "offset_days": -2,
        "value": {"condition": "fair", "severity": 2},
        "notes": "Végétation hétérogène sur la bordure nord.",
    },
    # Sol sec sur la rizière d'Akassato
    {
        "plot": "Akassato Bas-fond",
        "type": "soil_moisture",
        "offset_days": -1,
        "value": {"numeric": 16.0, "unit": "%"},
        "notes": "Sondage manuel à 10 cm, moyenne de 5 points.",
    },
    {
        "plot": "Akassato Bas-fond",
        "type": "soil_moisture",
        "offset_days": -4,
        "value": {"numeric": 18.5, "unit": "%"},
        "notes": "Sondage manuel à 10 cm.",
    },
    {
        "plot": "Akassato Bas-fond",
        "type": "irrigation",
        "offset_days": -3,
        "value": {"numeric": 12.0, "unit": "mm"},
        "notes": "Irrigation gravitaire de 12 mm.",
    },
    # Suivi maïs Houéyiho
    {
        "plot": "Houéyiho Est",
        "type": "crop_condition",
        "offset_days": -3,
        "value": {"condition": "good", "severity": 1},
        "notes": "Floraison homogène, quelques pieds versés après la pluie.",
    },
    {
        "plot": "Houéyiho Est",
        "type": "rainfall",
        "offset_days": -3,
        "value": {"numeric": 8.0, "unit": "mm"},
        "notes": "Relevé du pluviomètre de l'exploitation.",
    },
    {
        "plot": "Houéyiho Est",
        "type": "field_work",
        "offset_days": -6,
        "value": {"text": "Désherbage manuel"},
        "notes": "Équipe de 4 personnes, 1 journée.",
    },
    {
        "plot": "Houéyiho Ouest",
        "type": "crop_condition",
        "offset_days": -1,
        "value": {"condition": "good", "severity": 1},
        "notes": "Floraison en cours, tuteurage terminé.",
    },
    {
        "plot": "Houéyiho Ouest",
        "type": "irrigation",
        "offset_days": -2,
        "value": {"numeric": 6.0, "unit": "mm"},
        "notes": "Goutte-à-goutte, 45 minutes.",
    },
    {
        "plot": "Calavi Nord",
        "type": "crop_condition",
        "offset_days": -5,
        "value": {"condition": "fair", "severity": 2},
        "notes": "Reprise hétérogène après plantation.",
    },
    {
        "plot": "Bohicon Sud",
        "type": "crop_condition",
        "offset_days": -4,
        "value": {"condition": "good", "severity": 1},
        "notes": "Floraison du soja, bonne couverture du sol.",
    },
    {
        "plot": "Abomey Colline",
        "type": "field_work",
        "offset_days": -7,
        "value": {"text": "Éclaircissage"},
        "notes": "Passage sur l'ensemble de la parcelle.",
    },
    {
        "plot": "Natitingou Plaine",
        "type": "crop_condition",
        "offset_days": -2,
        "value": {"condition": "fair", "severity": 2},
        "notes": "Remplissage des grains, quelques épis courts.",
    },
    {
        "plot": "Toucountouna Est",
        "type": "field_work",
        "offset_days": -9,
        "value": {"text": "Sarclage"},
        "notes": "Parcelle nettoyée avant la formation des capsules.",
    },
    {
        "plot": "Djougou Route",
        "type": "rainfall",
        "offset_days": -5,
        "value": {"numeric": 14.5, "unit": "mm"},
        "notes": "Relevé du pluviomètre.",
    },
    {
        "plot": "Djougou Route",
        "type": "crop_condition",
        "offset_days": -5,
        "value": {"condition": "good", "severity": 1},
        "notes": "Tallage régulier.",
    },
]
