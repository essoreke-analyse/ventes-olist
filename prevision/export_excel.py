"""Classeur Excel des résultats de prévision : toutes les prévisions, les erreurs, les modèles et les familles."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

POLICE = "Arial"
ENTETE = PatternFill("solid", fgColor="12263A")
RETENU = PatternFill("solid", fgColor="E8EEFD")
BORD = Border(bottom=Side(style="thin", color="DDE2E9"))
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
NOMBRE, PCT, DATE = "#,##0", "0.0%", "dd/mm/yyyy"


def entetes(ws, ligne: int, titres: list[str], largeurs: list[int]) -> None:
    for j, (t, w) in enumerate(zip(titres, largeurs), 1):
        c = ws.cell(ligne, j, t)
        c.font = Font(name=POLICE, bold=True, color="FFFFFF", size=10)
        c.fill = ENTETE
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[ligne].height = 32


def valeur(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def periode(prev: pd.DataFrame, phase: str) -> str:
    d = pd.to_datetime(prev.loc[prev["phase"] == phase, "date_cible"])
    return f"du {d.min():%d/%m/%Y} au {d.max():%d/%m/%Y}"


def lisez_moi(wb, intervalles, debut_calcul: datetime, prev: pd.DataFrame) -> None:
    ws = wb.active
    ws.title = "Lisez-moi"
    lignes = [
        ("Prévision des ventes Olist à 14 jours", True),
        (f"Calculé le {debut_calcul:%d/%m/%Y à %H:%M} par prevision/prevoir.py. Montants en réals brésiliens (R$), hors frais de port.", False),
        ("", False),
        ("Onglets", True),
        ("Modèles : les 8 modèles comparés, leur réglage et leurs scores. Le WAPE de test est recalculé par formule à partir de l'onglet Prévisions.", False),
        ("Prévisions : chaque jour prévu par chaque modèle, avec la valeur réelle et les erreurs (formules). Filtrer la colonne « Modèle retenu » sur Oui pour ne garder que le modèle choisi.", False),
        ("Par famille : la prévision du modèle retenu répartie entre les familles de produits, comparée aux ventes réelles de chaque famille.", False),
        ("", False),
        ("Phases", True),
        (f"Sélection : 4 fenêtres de 14 jours ({periode(prev, 'Sélection')}) qui servent à régler les modèles et à choisir le meilleur.", False),
        (f"Test : 4 fenêtres de 14 jours ({periode(prev, 'Test')}) jamais utilisées pour un choix ; elles donnent le score annoncé.", False),
        (f"Futur : les 14 jours qui suivent la fin des données fiables ({periode(prev, 'Futur')}) ; pas de valeur réelle.", False),
        ("Les commandes s'effondrent à partir du 22 août 2018 : c'est la fin de l'extraction des données, pas une vraie baisse. "
         "L'analyse s'arrête donc au 21 août 2018 (voir docs/journal_qualite.md).", False),
        ("", False),
        ("Définitions", True),
        ("Erreur = valeur prévue - valeur réelle (positive : le modèle surestime).", False),
        ("Erreur relative = erreur absolue / valeur réelle.", False),
        ("WAPE = somme des erreurs absolues / somme des valeurs réelles.", False),
        ("MASE = erreur moyenne du modèle / erreur moyenne du naïf saisonnier (« comme la semaine dernière »). En dessous de 1, le modèle fait mieux.", False),
        ("Intervalle à 80 % : fourchette dans laquelle la valeur réelle devrait tomber 8 fois sur 10.", False),
        ("Par famille : part de chaque famille dans les ventes des 28 jours précédant la prévision, appliquée au total prévu (méthode descendante, « top-down »).", False),
        ("", False),
        ("Contrôle de l'intervalle sur le test", True),
    ]
    for lib, (bas, haut, couv) in intervalles.items():
        lignes.append((f"{lib} : de {bas:.2f} à {haut:.2f} fois la prévision ; il contient {couv:.0%} des valeurs réelles du test (objectif : 80 %).", False))
    lignes += [("", False), ("Source des données : Brazilian E-Commerce Public Dataset by Olist, Kaggle, licence CC BY-NC-SA 4.0.", False)]
    for i, (t, gras) in enumerate(lignes, 1):
        c = ws.cell(i, 1, t)
        c.font = Font(name=POLICE, bold=gras, size=13 if i == 1 else 10, color="12263A" if gras else "3D4756")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 120


def onglet_previsions(wb, prev: pd.DataFrame, cal: pd.DataFrame) -> int:
    ws = wb.create_sheet("Prévisions")
    titres = ["Date", "Jour", "Férié ou événement", "Indicateur", "Modèle", "Modèle retenu", "Phase", "Origine de la prévision",
              "Horizon (jours)", "Valeur réelle", "Valeur prévue", "Borne basse 80 %", "Borne haute 80 %",
              "Erreur (prévu - réel)", "Erreur absolue", "Erreur relative", "Dans l'intervalle"]
    entetes(ws, 1, titres, [12, 11, 24, 18, 28, 10, 10, 13, 9, 13, 13, 13, 13, 13, 13, 11, 11])
    ordre = {"Sélection": 0, "Test": 1, "Futur": 2}
    p = prev.assign(_o=prev["phase"].map(ordre), _r=~prev["retenu"]).sort_values(["indicateur", "_r", "modele", "_o", "date_cible"])
    for i, r in enumerate(p.itertuples(index=False), 2):
        d = pd.Timestamp(r.date_cible)
        evt = cal.at[d, "evenement"] if d in cal.index else None
        vals = [d.to_pydatetime(), JOURS[d.dayofweek], valeur(evt), r.indicateur, r.modele, "Oui" if r.retenu else "Non",
                r.phase, pd.Timestamp(r.origine).to_pydatetime(), int(r.horizon), valeur(r.valeur_reelle),
                valeur(r.valeur_prevue), valeur(r.borne_basse), valeur(r.borne_haute)]
        for j, v in enumerate(vals, 1):
            ws.cell(i, j, v)
        ws.cell(i, 14, f'=IF(J{i}="","",K{i}-J{i})')
        ws.cell(i, 15, f'=IF(J{i}="","",ABS(N{i}))')
        ws.cell(i, 16, f'=IF(OR(J{i}="",J{i}=0),"",O{i}/J{i})')
        ws.cell(i, 17, f'=IF(OR(J{i}="",L{i}=""),"",IF(AND(J{i}>=L{i},J{i}<=M{i}),"Oui","Non"))')
        for j in range(1, 18):
            c = ws.cell(i, j)
            c.font = Font(name=POLICE, size=10)
            if r.retenu:
                c.fill = RETENU
        for j in (1, 8):
            ws.cell(i, j).number_format = DATE
        for j in range(10, 16):
            ws.cell(i, j).number_format = NOMBRE
        ws.cell(i, 16).number_format = PCT
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:Q{len(p) + 1}"
    return len(p) + 1


def onglet_modeles(wb, evaluation: pd.DataFrame, derniere: int) -> None:
    ws = wb.create_sheet("Modèles", 1)
    titres = ["Indicateur", "Rang (sélection)", "Modèle", "Retenu", "Réglage retenu", "WAPE sélection",
              "WAPE test (jour)", "WAPE test (semaine)", "MASE test", "MAE test", "RMSE test", "Biais test"]
    entetes(ws, 1, titres, [18, 10, 28, 8, 52, 11, 11, 12, 9, 11, 11, 11])
    e = evaluation.sort_values(["indicateur", "rang"])
    plage = f"'Prévisions'!$%s$2:$%s${derniere}"
    for i, r in enumerate(e.itertuples(index=False), 2):
        vals = [r.indicateur, int(r.rang), r.modele, "Oui" if r.retenu else "Non", r.reglage, float(r.wape_selection)]
        for j, v in enumerate(vals, 1):
            ws.cell(i, j, v)
        # WAPE de test recalculé à partir des prévisions jour par jour
        crit = (f'{plage % ("D", "D")},$A{i},{plage % ("E", "E")},$C{i},{plage % ("G", "G")},"Test"')
        ws.cell(i, 7, f"=SUMIFS({plage % ('O', 'O')},{crit})/SUMIFS({plage % ('J', 'J')},{crit})")
        for j, v in enumerate([float(r.wape_semaine), float(r.mase), float(r.mae), float(r.rmse), float(r.biais)], 8):
            ws.cell(i, j, v)
        for j in range(1, 13):
            c = ws.cell(i, j)
            c.font = Font(name=POLICE, size=10, bold=bool(r.retenu))
            c.border = BORD
            if r.retenu:
                c.fill = RETENU
        for j in (6, 7, 8):
            ws.cell(i, j).number_format = PCT
        ws.cell(i, 9).number_format = "0.00"
        for j in (10, 11, 12):
            ws.cell(i, j).number_format = NOMBRE
    n = len(e) + 3
    notes = ["Le rang et le modèle retenu viennent du WAPE de sélection. Les colonnes « test » sont mesurées sur des fenêtres jamais utilisées pour un choix.",
             "WAPE test (jour) : formule qui recalcule le score à partir de l'onglet Prévisions. Les autres scores sont calculés par prevision/prevoir.py.",
             "MAE, RMSE et biais : en R$ pour le chiffre d'affaires, en nombre de commandes pour les commandes."]
    for k, t in enumerate(notes):
        c = ws.cell(n + k, 1, t)
        c.font = Font(name=POLICE, size=9, italic=True, color="5B6472")
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:L{len(e) + 1}"


def onglet_familles(wb, pf: pd.DataFrame) -> None:
    ws = wb.create_sheet("Par famille")
    titres = ["Indicateur", "Phase", "Du", "Au", "Famille de produits", "Part de la famille (28 jours avant)",
              "Total prévu (toutes familles)", "Prévu pour la famille", "Réel de la famille", "Erreur (prévu - réel)", "Erreur relative"]
    entetes(ws, 1, titres, [18, 9, 12, 12, 30, 14, 15, 14, 14, 14, 11])
    f = pf.sort_values(["indicateur", "phase", "debut", "part"], ascending=[True, False, True, False])
    for i, r in enumerate(f.itertuples(index=False), 2):
        vals = [r.indicateur, r.phase, pd.Timestamp(r.debut).to_pydatetime(), pd.Timestamp(r.fin).to_pydatetime(),
                r.famille, float(r.part), float(r.total_prevu)]
        for j, v in enumerate(vals, 1):
            ws.cell(i, j, v)
        ws.cell(i, 8, f"=F{i}*G{i}")
        ws.cell(i, 9, valeur(r.reel_famille))
        ws.cell(i, 10, f'=IF(I{i}="","",H{i}-I{i})')
        ws.cell(i, 11, f'=IF(OR(I{i}="",I{i}=0),"",ABS(J{i})/I{i})')
        for j in range(1, 12):
            ws.cell(i, j).font = Font(name=POLICE, size=10)
        for j in (3, 4):
            ws.cell(i, j).number_format = DATE
        ws.cell(i, 6).number_format = PCT
        for j in (7, 8, 9, 10):
            ws.cell(i, j).number_format = NOMBRE
        ws.cell(i, 11).number_format = PCT
    n = len(f) + 3
    ws.cell(n, 1, "Méthode descendante : le total prévu par le modèle retenu est réparti selon la part de chaque famille "
                  "dans les ventes des 28 jours précédant la prévision. Une commande peut contenir plusieurs familles : "
                  "pour l'indicateur Commandes, la somme des familles dépasse légèrement le total.").font = Font(name=POLICE, size=9, italic=True, color="5B6472")
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:K{len(f) + 1}"


def ecrire_excel(chemin: Path, prev, evaluation, par_famille, cal, intervalles, debut_calcul) -> None:
    wb = Workbook()
    lisez_moi(wb, intervalles, debut_calcul, prev)
    derniere = onglet_previsions(wb, prev, cal)
    onglet_modeles(wb, evaluation, derniere)
    onglet_familles(wb, par_famille)
    wb.save(chemin)
