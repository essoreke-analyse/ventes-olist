"""Prévision des ventes quotidiennes (chiffre d'affaires et commandes) à 14 jours.

Démarche, sans regarder l'avenir à aucune étape :

1. On lit la série `marts.ventes_quotidiennes` (janvier 2017 à août 2018) et le calendrier dans PostgreSQL.
2. Validation croisée temporelle : 8 fenêtres successives de 14 jours, chacune prévue avec les seules
   données antérieures. Les 4 premières (« sélection ») servent à régler les hyperparamètres et à
   choisir le modèle ; les 4 dernières (« test ») ne servent qu'à mesurer le score final annoncé.
3. Neuf modèles, du plus simple au plus avancé : naïf, naïf saisonnier, moyennes mobiles 7 et 28 jours,
   Holt-Winters, ARIMA automatique (ordres choisis par AIC), Prophet, LightGBM.
4. Intervalle à 80 % calculé sur les erreurs de sélection, vérifié sur le test.
5. Prévision des 14 jours qui suivent la fin des données, répartie aussi par famille de produits.
6. Écriture dans PostgreSQL (schéma `prevision`), d'un rapport (docs/rapport_prevision.md) et d'un
   classeur Excel (resultats/previsions_ventes.xlsx).

    python prevision/prevoir.py
"""
from __future__ import annotations

import itertools
import logging
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import psycopg
from dotenv import load_dotenv

for _nom in ("cmdstanpy", "prophet", "prophet.plot"):   # Prophet est très bavard
    logging.getLogger(_nom).disabled = True
from prophet import Prophet  # noqa: E402
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from export_excel import ecrire_excel

warnings.filterwarnings("ignore")

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
from outils.journal import Execution, configurer, duree, etape  # noqa: E402

log = configurer("prevision")
RAPPORT = RACINE / "docs" / "rapport_prevision.md"
EXCEL = RACINE / "resultats" / "previsions_ventes.xlsx"
HORIZON = 14          # jours prévus à chaque fois
FENETRES = 8          # fenêtres de validation : 4 de sélection, puis 4 de test
NIVEAU = 0.80         # intervalle de prévision
INDICATEURS = {"chiffre_affaires": "Chiffre d'affaires", "commandes": "Commandes"}
REFERENCE = "Naïf saisonnier"


# ------------------------------------------------------------------ données
def lire(conn, sql: str, colonnes: list[str]) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=colonnes)


def lire_donnees(conn):
    cal = lire(conn, "select jour, ferie, evenement_commercial, evenement from marts.dim_date order by jour",
               ["jour", "ferie", "evenement_commercial", "evenement"])
    cal["jour"] = pd.to_datetime(cal["jour"])
    cal = cal.set_index("jour")
    serie = lire(conn, """select jour, commandes, chiffre_affaires from marts.ventes_quotidiennes
                          where dans_periode_analyse order by jour""", ["jour", "commandes", "chiffre_affaires"])
    serie["jour"] = pd.to_datetime(serie["jour"])
    serie = serie.set_index("jour").astype(float).asfreq("D")
    familles = lire(conn, """select jour_achat, famille, sum(prix) as ca, count(distinct id_commande) as commandes
                             from marts.fct_lignes_commande
                             where statut_groupe <> 'Perdue' and dans_periode_analyse
                             group by 1, 2""", ["jour", "famille", "chiffre_affaires", "commandes"])
    familles["jour"] = pd.to_datetime(familles["jour"])
    familles[["chiffre_affaires", "commandes"]] = familles[["chiffre_affaires", "commandes"]].astype(float)
    return serie, cal, familles


# ------------------------------------------------------------------ modèles
# Chaque modèle reçoit : y (historique), jours (dates à prévoir), cal (calendrier complet), p (réglages).

def naif(y, jours, cal, p):
    return np.repeat(y.iloc[-1], len(jours))


def naif_saisonnier(y, jours, cal, p):
    return np.resize(y.iloc[-7:].to_numpy(), len(jours))


def moyenne_mobile(y, jours, cal, p):
    return np.repeat(y.iloc[-p["fenetre"]:].mean(), len(jours))


def holt_winters(y, jours, cal, p):
    m = ExponentialSmoothing(np.log1p(y), trend=p["tendance"], damped_trend=p["tendance"] is not None,
                             seasonal="add", seasonal_periods=7).fit()
    return np.expm1(m.forecast(len(jours)).to_numpy())


ORDRES_ARIMA = [(o, s) for o in [(0, 1, 1), (1, 1, 0), (1, 1, 1), (2, 1, 1), (1, 1, 2), (2, 1, 2)]
                for s in [(0, 0, 0, 0), (1, 0, 1, 7)]]


def arima_auto(y, jours, cal, p):
    """Ordres choisis par le critère AIC, sur les seules données d'apprentissage de la fenêtre."""
    meilleur, aic = None, np.inf
    for ordre, saison in ORDRES_ARIMA:
        try:
            m = SARIMAX(np.log1p(y), order=ordre, seasonal_order=saison).fit(disp=False)
        except Exception:
            continue
        if m.aic < aic:
            meilleur, aic = m, m.aic
    arima_auto.derniers_ordres = meilleur.model.order, meilleur.model.seasonal_order
    return np.expm1(meilleur.forecast(len(jours)).to_numpy())


def jours_speciaux(cal: pd.DataFrame) -> pd.DataFrame:
    s = cal[cal["evenement"].notna()]
    return pd.DataFrame({"holiday": s["evenement"].str.split(",").str[0], "ds": s.index,
                         "lower_window": 0, "upper_window": 1})


def prophet(y, jours, cal, p):
    m = Prophet(weekly_seasonality=True, yearly_seasonality=False, daily_seasonality=False,
                changepoint_prior_scale=p["souplesse_tendance"], holidays=jours_speciaux(cal),
                uncertainty_samples=0)
    m.fit(pd.DataFrame({"ds": y.index, "y": np.log1p(y.to_numpy())}))
    return np.expm1(m.predict(pd.DataFrame({"ds": jours}))["yhat"].to_numpy())


def variables(serie: pd.Series, cal: pd.DataFrame) -> pd.DataFrame:
    """Variables du gradient boosting. Les retards commencent à 14 jours : on prévoit les 14 jours d'un coup,
    sans réutiliser ses propres prévisions."""
    x = pd.DataFrame(index=serie.index)
    x["jour_semaine"] = serie.index.dayofweek
    x["jour_du_mois"] = serie.index.day
    x["ferie"] = cal.loc[serie.index, "ferie"].astype(int).to_numpy()
    x["evenement_commercial"] = cal.loc[serie.index, "evenement_commercial"].astype(int).to_numpy()
    for k in (14, 21, 28):
        x[f"retard_{k}"] = serie.shift(k)
    x["moyenne_7_retard_14"] = serie.shift(14).rolling(7).mean()
    x["moyenne_28_retard_14"] = serie.shift(14).rolling(28).mean()
    x["tendance"] = np.arange(len(x))
    return x


def gradient_boosting(y, jours, cal, p):
    serie = pd.concat([np.log1p(y), pd.Series(np.nan, index=jours)])
    x = variables(serie, cal)
    entr = x.loc[y.index].dropna()
    m = lgb.LGBMRegressor(n_estimators=p["arbres"], learning_rate=p["taux_apprentissage"], num_leaves=p["feuilles"],
                          min_child_samples=10, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                          random_state=42, verbose=-1)
    m.fit(entr, serie.loc[entr.index])
    return np.expm1(m.predict(x.loc[jours]))


def grille(**axes):
    return [dict(zip(axes, v)) for v in itertools.product(*axes.values())]


# nom -> (fonction, réglages à comparer sur les fenêtres de sélection)
MODELES = {
    "Naïf": (naif, [{}]),
    "Naïf saisonnier": (naif_saisonnier, [{}]),
    "Moyenne mobile 7 jours": (moyenne_mobile, [{"fenetre": 7}]),
    "Moyenne mobile 28 jours": (moyenne_mobile, [{"fenetre": 28}]),
    "Holt-Winters": (holt_winters, grille(tendance=["add", None])),
    "ARIMA automatique": (arima_auto, [{}]),
    "Prophet": (prophet, grille(souplesse_tendance=[0.05, 0.5])),
    "Gradient boosting (LightGBM)": (gradient_boosting,
                                     grille(feuilles=[7, 15, 31], taux_apprentissage=[0.03, 0.08], arbres=[200, 500])),
}


# ------------------------------------------------------------------ validation
def fenetres(df: pd.DataFrame):
    fin = df.index[-1]
    debuts = [fin - pd.Timedelta(days=HORIZON * k - 1) for k in range(FENETRES, 0, -1)]
    return [(i, d, "Sélection" if i < FENETRES // 2 else "Test") for i, d in enumerate(debuts)]


def prevoir_fenetre(f, y, debut, cal, p):
    histo = y.loc[: debut - pd.Timedelta(days=1)]
    jours = pd.date_range(debut, periods=HORIZON, freq="D")
    return jours, np.clip(f(histo, jours, cal, p), 0, None), histo.index[-1]


def wape(reel, prevu):
    return np.abs(np.asarray(prevu) - np.asarray(reel)).sum() / np.asarray(reel).sum()


def valider(df, cal, indicateur):
    y = df[indicateur]
    lignes, reglages = [], {}
    for nom, (f, configs) in MODELES.items():
        # 1. réglage : chaque configuration est évaluée sur les fenêtres de sélection seulement
        t0 = time.perf_counter()
        if len(configs) > 1:
            scores = []
            for k, p in enumerate(configs, 1):
                reel, prevu = [], []
                for _, debut, phase in fenetres(df):
                    if phase != "Sélection":
                        continue
                    jours, prev, _ = prevoir_fenetre(f, y, debut, cal, p)
                    reel += list(y.loc[jours]); prevu += list(prev)
                scores.append(wape(reel, prevu))
                log.info(f"    {nom} : réglage {k}/{len(configs)} ({decrire(nom, p)}) : WAPE de sélection {pct(scores[-1])}")
            p = configs[int(np.argmin(scores))]
        else:
            p = configs[0]
        reglages[nom] = p
        # 2. prévisions de toutes les fenêtres avec le réglage retenu
        for i, debut, phase in fenetres(df):
            jours, prev, origine = prevoir_fenetre(f, y, debut, cal, p)
            detail = f"    {nom} : fenêtre {i + 1}/{FENETRES} ({phase}, {jours[0]:%d/%m} au {jours[-1]:%d/%m}) : WAPE {pct(wape(y.loc[jours], prev))}"
            if nom == "ARIMA automatique":   # le plus lent : on montre chaque fenêtre et les ordres choisis
                o, so = arima_auto.derniers_ordres
                log.info(f"{detail} ; ordres choisis par AIC : {o} x {so}")
            else:
                log.debug(detail)
            lignes.append(pd.DataFrame({"date_cible": jours, "modele": nom, "phase": phase, "origine": origine,
                                        "horizon": np.arange(1, HORIZON + 1), "valeur_reelle": y.loc[jours].to_numpy(),
                                        "valeur_prevue": prev}))
        log.info(f"  {nom:<30} prêt en {duree(time.perf_counter() - t0)} ; réglage retenu : {decrire(nom, p)}")
    return pd.concat(lignes, ignore_index=True), reglages


def decrire(nom, p):
    if nom == "ARIMA automatique":
        return "ordres choisis par AIC dans chaque fenêtre"
    if not p:
        return "aucun"
    noms = {"fenetre": "fenêtre", "tendance": "tendance", "souplesse_tendance": "souplesse de la tendance",
            "feuilles": "feuilles", "taux_apprentissage": "taux d'apprentissage", "arbres": "arbres"}
    return ", ".join(f"{noms[k]} = {'amortie' if v == 'add' else 'aucune' if v is None else str(v).replace('.', ',')}"
                     for k, v in p.items())


def scores(val: pd.DataFrame, phase: str) -> pd.DataFrame:
    v = val[val["phase"] == phase].copy()
    v["erreur"] = v["valeur_prevue"] - v["valeur_reelle"]
    v["semaine"] = (v["horizon"] - 1) // 7
    lignes = []
    for nom, g in v.groupby("modele"):
        sem = g.groupby(["origine", "semaine"])[["valeur_prevue", "valeur_reelle"]].sum()
        lignes.append({"modele": nom, "wape": wape(g["valeur_reelle"], g["valeur_prevue"]),
                       "wape_semaine": wape(sem["valeur_reelle"], sem["valeur_prevue"]),
                       "mae": g["erreur"].abs().mean(), "rmse": float(np.sqrt((g["erreur"] ** 2).mean())),
                       "biais": g["erreur"].mean()})
    s = pd.DataFrame(lignes).set_index("modele")
    s["mase"] = s["mae"] / s.loc[REFERENCE, "mae"]
    return s


def bornes(v: pd.DataFrame) -> tuple[float, float]:
    """Intervalle : quantiles du rapport réel / prévu observés."""
    v = v[v["valeur_prevue"] > 0]
    ratio = v["valeur_reelle"] / v["valeur_prevue"]
    a = (1 - NIVEAU) / 2
    return float(ratio.quantile(a)), float(ratio.quantile(1 - a))


# ------------------------------------------------------------------ prévision par famille (méthode descendante)
def repartir_par_famille(prev: pd.DataFrame, familles: pd.DataFrame, indicateur: str) -> pd.DataFrame:
    """Répartit le total prévu de chaque fenêtre entre les familles de produits, selon leur part dans les
    28 jours précédant l'origine (méthode descendante, dite « top-down »)."""
    col = indicateur
    lignes = []
    for (origine, phase), g in prev.groupby(["origine", "phase"]):
        debut_ref = origine - pd.Timedelta(days=27)
        ref = familles[(familles["jour"] >= debut_ref) & (familles["jour"] <= origine)].groupby("famille")[col].sum()
        parts = ref / ref.sum()
        jours = g["date_cible"]
        reel = (familles[familles["jour"].isin(jours)].groupby("famille")[col].sum()
                if phase != "Futur" else pd.Series(dtype=float))
        for fam, part in parts.items():
            lignes.append({"phase": phase, "origine": origine.date(), "debut": jours.min().date(), "fin": jours.max().date(),
                           "famille": fam, "part": round(float(part), 4), "total_prevu": round(float(g["valeur_prevue"].sum()), 2),
                           "reel_famille": round(float(reel.get(fam, 0.0)), 2) if phase != "Futur" else None})
    return pd.DataFrame(lignes)


# ------------------------------------------------------------------ écriture
def ecrire_base(conn, evaluation: pd.DataFrame, previsions: pd.DataFrame) -> None:
    with conn.cursor() as cur:
        cur.execute("create schema if not exists prevision")
        cur.execute("drop table if exists prevision.evaluation")
        cur.execute("""create table prevision.evaluation (
            indicateur text, modele text, reglage text, wape_selection numeric, wape numeric, wape_semaine numeric,
            mase numeric, mae numeric, rmse numeric, biais numeric, rang int, retenu boolean, date_calcul timestamp)""")
        cur.execute("drop table if exists prevision.previsions")
        cur.execute("""create table prevision.previsions (
            date_cible date, indicateur text, modele text, retenu boolean, phase text, origine date, horizon int,
            valeur_reelle numeric, valeur_prevue numeric, borne_basse numeric, borne_haute numeric, date_calcul timestamp)""")
        with cur.copy("copy prevision.evaluation from stdin") as cp:
            for r in evaluation.itertuples(index=False):
                cp.write_row(r)
        with cur.copy("copy prevision.previsions from stdin") as cp:
            for r in previsions.itertuples(index=False):
                cp.write_row([None if isinstance(v, float) and np.isnan(v) else v for v in r])
    conn.commit()


def pct(x: float) -> str:
    return f"{x:.1%}".replace(".", ",").replace("%", " %")


def nombre(x: float, signe=False) -> str:
    t = f"{x:+,.0f}" if signe else f"{x:,.0f}"
    return t.replace(",", " ")


def ecrire_rapport(evaluation: pd.DataFrame, intervalles: dict, debut_calcul: datetime) -> None:
    l = ["# Rapport de prévision", "",
         f"*Généré par `prevision/prevoir.py` le {debut_calcul:%d/%m/%Y à %H:%M}. "
         "Toutes les prévisions sont aussi dans `resultats/previsions_ventes.xlsx`.*", "",
         "## Méthode", "",
         f"**Validation croisée temporelle** : {FENETRES} fenêtres successives de {HORIZON} jours (mai à août 2018, "
         "la série s'arrêtant au 21 août 2018, dernier jour aux données complètes), "
         "chacune prévue avec les seules données antérieures (fenêtre d'apprentissage croissante). Pas de validation "
         "croisée aléatoire : elle mélangerait passé et futur.", "",
         "- **Sélection** (4 premières fenêtres) : réglage des hyperparamètres et choix du modèle.",
         "- **Test** (4 dernières fenêtres) : jamais utilisées pour un choix ; elles donnent le score annoncé.", "",
         "**Métriques** :", "",
         "- **WAPE** : somme des erreurs absolues divisée par la somme des valeurs réelles, par jour et sur des totaux par semaine.",
         f"- **MASE** : erreur moyenne rapportée à celle du naïf saisonnier (« comme la semaine dernière ») ; en dessous de 1, le modèle fait mieux.",
         "- **MAE** et **RMSE** : erreur moyenne et erreur quadratique moyenne ; la RMSE pénalise davantage les grosses erreurs.",
         "- **Biais** : erreur moyenne signée ; positif, le modèle surestime.",
         "- Le MAPE n'est pas utilisé : il est infini les jours sans vente et exagère les erreurs des petits jours.", "",
         "**Variables exogènes** : seuls Prophet (jours fériés et événements commerciaux) et le gradient boosting "
         "(jour de la semaine, jour du mois, fériés, événements commerciaux, tendance) en utilisent. Elles sont toutes "
         "connues à l'avance. Les autres modèles n'utilisent que les ventes passées.", ""]
    for lib in INDICATEURS.values():
        e = evaluation[evaluation["indicateur"] == lib].sort_values("rang")
        l += [f"## {lib}", "",
              "| Rang | Modèle | Réglage retenu | WAPE sélection | WAPE test (jour) | WAPE test (semaine) | MASE | MAE | RMSE | Biais |",
              "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for r in e.itertuples():
            l.append(f"| {r.rang} | {r.modele}{' **(retenu)**' if r.retenu else ''} | {r.reglage} | {pct(r.wape_selection)} | "
                     f"{pct(r.wape)} | {pct(r.wape_semaine)} | {r.mase:.2f} | {nombre(r.mae)} | {nombre(r.rmse)} | "
                     f"{nombre(r.biais, True)} |".replace(f"{r.mase:.2f}", f"{r.mase:.2f}".replace(".", ",")))
        bas, haut, couv = intervalles[lib]
        l += ["", f"Le rang suit le WAPE de sélection : c'est lui qui désigne le modèle retenu. Intervalle à 80 % : "
                  f"de {bas:.2f} à {haut:.2f} fois la prévision (erreurs de sélection) ; sur le test, il contient "
                  f"{pct(couv).replace(',0', '')} des valeurs réelles (objectif : 80 %).".replace("0.", "0,").replace("1.", "1,"), ""]
    l += ["## Pourquoi pas de deep learning", "",
          "La série compte environ 600 jours. Un réseau de neurones de type LSTM demande des milliers d'observations : "
          "il apprendrait le bruit. Il n'aurait sa place que s'il battait ces modèles sur les mêmes fenêtres.", ""]
    RAPPORT.write_text("\n".join(l), encoding="utf-8")


def main() -> None:
    load_dotenv(RACINE / ".env")
    debut_calcul = datetime.now().replace(microsecond=0)
    with Execution("prevision", log) as ex, psycopg.connect() as conn:
        with etape(log, "Lecture des ventes quotidiennes et du calendrier"):
            df, cal, familles = lire_donnees(conn)
            log.info(f"  {len(df)} jours, du {df.index[0]:%d/%m/%Y} au {df.index[-1]:%d/%m/%Y} ; "
                     f"{int(cal['ferie'].sum())} jours fériés et {int(cal['evenement_commercial'].sum())} événements commerciaux")
            if (df["commandes"] == 0).any():
                log.warning(f"  {int((df['commandes'] == 0).sum())} jour(s) sans aucune commande dans la période")
        evals, prevs, par_famille, intervalles = [], [], [], {}
        for ind, lib in INDICATEURS.items():
          with etape(log, f"{lib} : réglage et validation de {len(MODELES)} modèles sur {FENETRES} fenêtres de {HORIZON} jours"):
            val, reglages = valider(df, cal, ind)
            sel, test = scores(val, "Sélection"), scores(val, "Test")
            classement = sel.sort_values("wape")
            retenu = classement.index[0]
            v_ret = val[val["modele"] == retenu]
            bas, haut = bornes(v_ret[v_ret["phase"] == "Sélection"])
            t = v_ret[v_ret["phase"] == "Test"]
            couv = float(((t["valeur_reelle"] >= t["valeur_prevue"] * bas) & (t["valeur_reelle"] <= t["valeur_prevue"] * haut)).mean())
            intervalles[lib] = (bas, haut, couv)
            for rang, nom in enumerate(classement.index, 1):
                r = test.loc[nom]
                evals.append((lib, nom, decrire(nom, reglages[nom]), round(sel.loc[nom, "wape"], 4), round(r["wape"], 4),
                              round(r["wape_semaine"], 4), round(r["mase"], 3), round(r["mae"], 2), round(r["rmse"], 2),
                              round(r["biais"], 2), rang, nom == retenu, debut_calcul))
            log.info(f"  Classement sur la sélection : {', '.join(f'{m} ({pct(w)})' for m, w in classement['wape'].items())}")
            log.info(f"  Modèle retenu : {retenu} ; sur le test : WAPE {pct(test.loc[retenu, 'wape'])} par jour, "
                     f"{pct(test.loc[retenu, 'wape_semaine'])} par semaine, MASE {test.loc[retenu, 'mase']:.2f}".replace(".", ","))
            log.info(f"  Intervalle à 80 % : {bas:.2f} à {haut:.2f} fois la prévision ; couverture sur le test : {pct(couv)}".replace(".", ","))
            if couv < NIVEAU - 0.1:
                log.warning(f"  L'intervalle est trop étroit sur le test ({pct(couv)} au lieu de {NIVEAU:.0%})".replace("%)", " %)"))

            val["retenu"] = val["modele"] == retenu
            val["borne_basse"] = np.where(val["retenu"], val["valeur_prevue"] * bas, np.nan)
            val["borne_haute"] = np.where(val["retenu"], val["valeur_prevue"] * haut, np.nan)
            # avenir : modèle retenu, réentraîné sur tout l'historique ; intervalle tiré des 8 fenêtres
            bas_f, haut_f = bornes(v_ret)
            f, _ = MODELES[retenu]
            jours = pd.date_range(df.index[-1] + pd.Timedelta(days=1), periods=HORIZON, freq="D")
            p = np.clip(f(df[ind], jours, cal, reglages[retenu]), 0, None)
            log.info(f"  Prévision du {jours[0]:%d/%m/%Y} au {jours[-1]:%d/%m/%Y} : {nombre(p.sum())} au total, "
                     f"{nombre(p.mean())} par jour en moyenne")
            futur = pd.DataFrame({"date_cible": jours, "modele": retenu, "phase": "Futur", "origine": df.index[-1],
                                  "horizon": np.arange(1, HORIZON + 1), "valeur_reelle": np.nan, "valeur_prevue": p,
                                  "retenu": True, "borne_basse": p * bas_f, "borne_haute": p * haut_f})
            tout = pd.concat([val, futur], ignore_index=True)
            tout["indicateur"] = lib
            prevs.append(tout)
            pf = repartir_par_famille(tout[tout["retenu"] & tout["phase"].isin(["Test", "Futur"])], familles, ind)
            pf["indicateur"] = lib
            par_famille.append(pf)

        previsions = pd.concat(prevs, ignore_index=True)
        previsions["date_calcul"] = debut_calcul
        for c in ("valeur_prevue", "borne_basse", "borne_haute"):
            previsions[c] = previsions[c].astype(float).round(2)
        base = previsions[["date_cible", "indicateur", "modele", "retenu", "phase", "origine", "horizon", "valeur_reelle",
                           "valeur_prevue", "borne_basse", "borne_haute", "date_calcul"]].copy()
        base["date_cible"] = base["date_cible"].dt.date
        base["origine"] = pd.to_datetime(base["origine"]).dt.date
        evaluation = pd.DataFrame(evals, columns=["indicateur", "modele", "reglage", "wape_selection", "wape", "wape_semaine",
                                                  "mase", "mae", "rmse", "biais", "rang", "retenu", "date_calcul"])
        with etape(log, "Écriture dans PostgreSQL (schéma prevision)"):
            ecrire_base(conn, evaluation, base)
            log.info(f"  prevision.previsions : {len(base)} lignes ; prevision.evaluation : {len(evaluation)} lignes")
            ex.lignes = len(base)
        with etape(log, "Écriture du rapport et du classeur Excel"):
            ecrire_rapport(evaluation, intervalles, debut_calcul)
            EXCEL.parent.mkdir(exist_ok=True)
            ecrire_excel(EXCEL, previsions, evaluation, pd.concat(par_famille, ignore_index=True), cal, intervalles, debut_calcul)
            log.info(f"  {RAPPORT.relative_to(RACINE)} et {EXCEL.relative_to(RACINE)}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)   # le détail de l'erreur est déjà dans le journal
