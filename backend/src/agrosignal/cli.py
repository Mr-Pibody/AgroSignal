"""Interface en ligne de commande d'administration.

Usage :
    python -m agrosignal.cli seed                 # charge le jeu de démonstration (idempotent)
    python -m agrosignal.cli create-user ...      # crée un utilisateur
    python -m agrosignal.cli refresh-alerts       # réévalue les règles sur toutes les parcelles
    python -m agrosignal.cli purge-weather        # vide le cache météo local
"""

from __future__ import annotations

import argparse
import os
import sys

from sqlalchemy import func, select

from agrosignal.config import get_settings
from agrosignal.db import session_scope
from agrosignal.models import Plot, User, UserRole, WeatherRecord
from agrosignal.observability import configure_logging
from agrosignal.security import hash_password
from agrosignal.services import plots as plot_service
from agrosignal.services.seed import seed_demo_data
from agrosignal.services.weather import get_weather_service, reset_weather_service


def cmd_seed(args: argparse.Namespace) -> int:
    with session_scope() as db:
        report = seed_demo_data(db, password=args.password)
    print("Seed terminé :", report.as_dict())
    print("Le mot de passe de démonstration n'est pas affiché.")
    return 0


def cmd_create_user(args: argparse.Namespace) -> int:
    with session_scope() as db:
        existing = db.scalar(select(User).where(User.email == args.email.lower()))
        if existing:
            print(f"L'utilisateur {args.email} existe déjà.")
            return 1
        db.add(
            User(
                email=args.email.lower(),
                full_name=args.name,
                password_hash=hash_password(args.password),
                role=UserRole(args.role),
                is_demo=False,
            )
        )
    print(f"Utilisateur {args.email} créé avec le rôle {args.role}.")
    return 0


def cmd_refresh_alerts(_args: argparse.Namespace) -> int:
    settings = get_settings()
    reset_weather_service()
    service = get_weather_service(settings)
    total = 0
    with session_scope() as db:
        plots = list(db.scalars(select(Plot)))
        for plot in plots:
            try:
                _analysis, alerts = plot_service.refresh_plot_alerts(db, plot, settings, service)
                total += len(alerts)
                print(f"  {plot.name}: {len(alerts)} alerte(s) sur la fenêtre courante")
            except Exception as exc:
                print(f"  {plot.name}: échec ({exc.__class__.__name__})")
    print(f"Rafraîchissement terminé — {len(plots)} parcelles, {total} alertes évaluées.")
    return 0


def cmd_purge_weather(_args: argparse.Namespace) -> int:
    with session_scope() as db:
        count = db.scalar(select(func.count(WeatherRecord.id))) or 0
        db.query(WeatherRecord).delete()
    print(f"Cache météo vidé ({count} enregistrements).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agrosignal", description="Administration AgroSignal")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="Charger le jeu de données de démonstration")
    seed.add_argument(
        "--password",
        default=os.getenv("SEED_PASSWORD", "Demo1234!"),
        help="Mot de passe des comptes de démo (ou variable SEED_PASSWORD)",
    )
    seed.set_defaults(func=cmd_seed)

    cu = sub.add_parser("create-user", help="Créer un utilisateur")
    cu.add_argument("--email", required=True)
    cu.add_argument("--name", required=True)
    cu.add_argument("--password", required=True)
    cu.add_argument("--role", default="operator", choices=[r.value for r in UserRole])
    cu.set_defaults(func=cmd_create_user)

    ra = sub.add_parser("refresh-alerts", help="Réévaluer les règles d'alerte")
    ra.set_defaults(func=cmd_refresh_alerts)

    pw = sub.add_parser("purge-weather", help="Vider le cache météo local")
    pw.set_defaults(func=cmd_purge_weather)
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging(get_settings().log_level)
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
