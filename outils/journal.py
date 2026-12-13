"""Journal d'exécution commun à tous les scripts du projet.

Chaque script obtient :
- des messages horodatés, à l'écran et dans un fichier daté du dossier logs/ ;
- des étapes chronométrées (début, fin, durée ; erreur détaillée si elle échoue) ;
- une ligne dans la table PostgreSQL suivi.executions : script, début, fin, statut, lignes traitées.

Utilisation :

    log = configurer("ingestion")
    with Execution("ingestion", log) as ex:
        with etape(log, "Chargement des commandes"):
            ...
        ex.lignes += 1000

Niveau de détail : variable d'environnement NIVEAU_LOG (INFO par défaut, DEBUG pour tout voir).
"""
from __future__ import annotations

import logging
import os
import time
import traceback
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import psycopg

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_LOGS = RACINE / "logs"
FORMAT = "%(asctime)s | %(levelname)-7s | %(name)-10s | %(message)s"
FORMAT_DATE = "%Y-%m-%d %H:%M:%S"


def configurer(nom: str) -> logging.Logger:
    """Crée le journal du script : écran + fichier logs/<nom>_<date>.log."""
    DOSSIER_LOGS.mkdir(exist_ok=True)
    niveau = getattr(logging, os.getenv("NIVEAU_LOG", "INFO").upper(), logging.INFO)
    log = logging.getLogger(nom)
    log.setLevel(niveau)
    log.handlers.clear()
    log.propagate = False
    fmt = logging.Formatter(FORMAT, FORMAT_DATE)
    ecran = logging.StreamHandler()
    ecran.setFormatter(fmt)
    fichier = logging.FileHandler(DOSSIER_LOGS / f"{nom}_{datetime.now():%Y%m%d_%H%M%S}.log", encoding="utf-8")
    fichier.setFormatter(fmt)
    log.addHandler(ecran)
    log.addHandler(fichier)
    log.fichier = fichier.baseFilename
    return log


def duree(secondes: float) -> str:
    if secondes < 60:
        return f"{secondes:.1f} s".replace(".", ",")
    return f"{int(secondes // 60)} min {int(secondes % 60):02d} s"


@contextmanager
def etape(log: logging.Logger, libelle: str):
    """Chronomètre une étape ; en cas d'erreur, l'écrit avec son détail puis la laisse remonter."""
    log.info(f"Début : {libelle}")
    t0 = time.perf_counter()
    try:
        yield
    except Exception:
        log.error(f"Échec : {libelle} après {duree(time.perf_counter() - t0)}")
        raise
    log.info(f"Fin : {libelle} ({duree(time.perf_counter() - t0)})")


class Execution:
    """Trace une exécution complète, à l'écran et dans la table suivi.executions."""

    def __init__(self, script: str, log: logging.Logger):
        self.script, self.log = script, log
        self.lignes = 0
        self.id = None

    def _base(self, sql: str, params: tuple):
        """Écrit dans la table de suivi sans jamais faire échouer le script."""
        try:
            with psycopg.connect(connect_timeout=5) as conn, conn.cursor() as cur:
                cur.execute("create schema if not exists suivi")
                cur.execute("""create table if not exists suivi.executions (
                    id serial primary key, script text, debut timestamp, fin timestamp, duree_secondes numeric,
                    statut text, lignes bigint, message text, fichier_log text)""")
                cur.execute(sql, params)
                return cur.fetchone() if cur.description else None
        except Exception as e:
            self.log.warning(f"Table de suivi non mise à jour : {e}")
            return None

    def __enter__(self):
        self.debut = datetime.now()
        self.t0 = time.perf_counter()
        self.log.info(f"===== Démarrage de {self.script} =====")
        self.log.info(f"Journal écrit dans {Path(self.log.fichier).relative_to(RACINE)}")
        r = self._base("insert into suivi.executions (script, debut, statut, fichier_log) values (%s, %s, 'En cours', %s) "
                       "returning id", (self.script, self.debut, Path(self.log.fichier).name))
        self.id = r[0] if r else None
        return self

    def __exit__(self, type_exc, exc, tb):
        t = time.perf_counter() - self.t0
        if exc is None:
            statut, message = "Succès", None
            lignes = f"{self.lignes:,}".replace(",", " ")
            self.log.info(f"===== {self.script} terminé avec succès en {duree(t)} ({lignes} lignes traitées) =====")
        else:
            statut, message = "Échec", f"{type_exc.__name__} : {exc}"
            self.log.error(f"Détail de l'erreur :\n{''.join(traceback.format_exception(type_exc, exc, tb))}")
            self.log.error(f"===== {self.script} a échoué après {duree(t)} : {message} =====")
        if self.id is not None:
            self._base("update suivi.executions set fin = %s, duree_secondes = %s, statut = %s, lignes = %s, message = %s "
                       "where id = %s", (datetime.now(), round(t, 1), statut, self.lignes, message, self.id))
        return False  # l'erreur remonte : le script se termine avec un code d'échec
