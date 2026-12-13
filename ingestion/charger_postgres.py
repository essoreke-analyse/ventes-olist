"""Chargement des 9 fichiers Olist dans PostgreSQL (schéma « brut »), avec contrôles.

Principe : la couche brute garde les données telles qu'elles arrivent. Toutes les
colonnes sont chargées en texte ; le typage, le nettoyage et les tests se font
ensuite dans dbt. Ce script vérifie que les fichiers sont complets et cohérents
avant de charger, puis que la base contient bien le même nombre de lignes.

Connexion : les paramètres sont lus dans le fichier .env (voir .env.example).

    python ingestion/charger_postgres.py
"""
from __future__ import annotations

import csv
import hashlib
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_DONNEES = RACINE / "data"
RAPPORT = RACINE / "docs" / "rapport_ingestion.md"
SCHEMA = "brut"

# table -> (fichier, colonnes attendues, clé censée être unique)
FICHIERS = {
    "commandes": ("olist_orders_dataset.csv",
                  ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at",
                   "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"],
                  ["order_id"]),
    "lignes_commande": ("olist_order_items_dataset.csv",
                        ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date",
                         "price", "freight_value"],
                        ["order_id", "order_item_id"]),
    "paiements": ("olist_order_payments_dataset.csv",
                  ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
                  ["order_id", "payment_sequential"]),
    "avis": ("olist_order_reviews_dataset.csv",
             ["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message",
              "review_creation_date", "review_answer_timestamp"],
             ["review_id"]),
    "clients": ("olist_customers_dataset.csv",
                ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
                ["customer_id"]),
    "produits": ("olist_products_dataset.csv",
                 ["product_id", "product_category_name", "product_name_lenght", "product_description_lenght",
                  "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm",
                  "product_width_cm"],
                 ["product_id"]),
    "vendeurs": ("olist_sellers_dataset.csv",
                 ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
                 ["seller_id"]),
    "geolocalisation": ("olist_geolocation_dataset.csv",
                        ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_city",
                         "geolocation_state"],
                        []),
    "traduction_categories": ("product_category_name_translation.csv",
                              ["product_category_name", "product_category_name_english"],
                              ["product_category_name"]),
}


class ErreurBloquante(Exception):
    """Un problème qui empêche de charger le fichier."""


def empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()[:16]


def controler(table: str, fichier: str, colonnes: list[str], cle: list[str]) -> dict:
    """Contrôles avant chargement. Lève ErreurBloquante si le fichier est inutilisable."""
    chemin = DOSSIER_DONNEES / fichier
    if not chemin.exists():
        raise ErreurBloquante(f"fichier absent : {chemin}")
    try:
        df = pd.read_csv(chemin, dtype=str, keep_default_na=False, encoding="utf-8")
    except UnicodeDecodeError as e:
        raise ErreurBloquante(f"{fichier} n'est pas en UTF-8 : {e}") from e

    if list(df.columns) != colonnes:
        raise ErreurBloquante(f"{fichier} : colonnes inattendues {list(df.columns)}")
    if df.empty:
        raise ErreurBloquante(f"{fichier} est vide")

    resultat = {"table": table, "fichier": fichier, "lignes": len(df), "empreinte": empreinte(chemin),
                "doublons_cle": 0, "lignes_dupliquees": int(df.duplicated().sum()),
                "vides": {c: int((df[c].str.strip() == "").sum()) for c in colonnes}}
    if cle:
        resultat["doublons_cle"] = int(df.duplicated(subset=cle).sum())
    return resultat


def charger(conn: psycopg.Connection, table: str, fichier: str, colonnes: list[str]) -> int:
    """Recrée la table brute (tout en texte) et y copie le fichier. Renvoie le nombre de lignes en base."""
    chemin = DOSSIER_DONNEES / fichier
    cols_sql = ", ".join(f'"{c}" text' for c in colonnes)
    with conn.cursor() as cur:
        cur.execute(f'drop table if exists {SCHEMA}."{table}"')
        cur.execute(f'create table {SCHEMA}."{table}" ({cols_sql})')
        liste = ", ".join(f'"{c}"' for c in colonnes)
        # les chaînes vides deviennent NULL : c'est dbt qui décidera de leur traitement
        with cur.copy(f'copy {SCHEMA}."{table}" ({liste}) from stdin with (format csv, header true)') as copie:
            with chemin.open("rb") as f:
                while bloc := f.read(1 << 20):
                    copie.write(bloc)
        cur.execute(f'select count(*) from {SCHEMA}."{table}"')
        return cur.fetchone()[0]


def ecrire_rapport(resultats: list[dict], debut: datetime) -> None:
    lignes = [
        "# Rapport d'ingestion",
        "",
        f"*Généré automatiquement par `ingestion/charger_postgres.py` le {debut:%d/%m/%Y à %H:%M}.*",
        "",
        "| Table | Fichier | Lignes CSV | Lignes en base | Doublons de clé | Lignes identiques | Empreinte |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for r in resultats:
        lignes.append(f"| `{r['table']}` | `{r['fichier']}` | {r['lignes']:,} | {r['en_base']:,} | "
                      f"{r['doublons_cle']:,} | {r['lignes_dupliquees']:,} | `{r['empreinte']}` |".replace(",", " "))
    lignes += ["", "## Valeurs vides par colonne", "", "Seules les colonnes qui en contiennent sont listées.", ""]
    for r in resultats:
        vides = {c: v for c, v in r["vides"].items() if v}
        if vides:
            detail = ", ".join(f"`{c}` : {v:,}".replace(",", " ") for c, v in vides.items())
            lignes.append(f"- **{r['table']}** : {detail}")
    lignes += ["", "Ces chiffres sont des constats, pas des corrections : le traitement est décidé dans dbt "
               "et justifié dans `docs/journal_qualite.md`.", ""]
    RAPPORT.parent.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text("\n".join(lignes), encoding="utf-8")


def main() -> int:
    load_dotenv(RACINE / ".env")
    debut = datetime.now()
    csv.field_size_limit(10_000_000)

    resultats = []
    for table, (fichier, colonnes, cle) in FICHIERS.items():
        try:
            resultats.append(controler(table, fichier, colonnes, cle))
        except ErreurBloquante as e:
            print(f"ERREUR, rien n'a été chargé : {e}")
            return 1
    print("Contrôles avant chargement : OK pour les 9 fichiers.")

    # psycopg lit PGHOST, PGPORT, PGUSER, PGPASSWORD et PGDATABASE dans l'environnement
    with psycopg.connect() as conn:
        with conn.cursor() as cur:
            cur.execute(f"create schema if not exists {SCHEMA}")
        for r in resultats:
            fichier, colonnes, _ = FICHIERS[r["table"]]
            r["en_base"] = charger(conn, r["table"], fichier, colonnes)
            etat = "OK" if r["en_base"] == r["lignes"] else "ÉCART"
            print(f"  {r['table']:<22} {r['en_base']:>9,} lignes  {etat}".replace(",", " "))
            if r["en_base"] != r["lignes"]:
                conn.rollback()
                print(f"ERREUR : {r['table']} a {r['en_base']} lignes en base pour {r['lignes']} dans le fichier.")
                return 1
        conn.commit()

    ecrire_rapport(resultats, debut)
    print(f"Chargement terminé. Rapport : {RAPPORT.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
