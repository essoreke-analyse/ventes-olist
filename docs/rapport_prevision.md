# Rapport de prévision

*Généré par `prevision/prevoir.py` le 13/12/2026 à 22:03. Toutes les prévisions sont aussi dans `resultats/previsions_ventes.xlsx`.*

## Méthode

**Validation croisée temporelle** : 8 fenêtres successives de 14 jours (mai à août 2018, la série s'arrêtant au 21 août 2018, dernier jour aux données complètes), chacune prévue avec les seules données antérieures (fenêtre d'apprentissage croissante). Pas de validation croisée aléatoire : elle mélangerait passé et futur.

- **Sélection** (4 premières fenêtres) : réglage des hyperparamètres et choix du modèle.
- **Test** (4 dernières fenêtres) : jamais utilisées pour un choix ; elles donnent le score annoncé.

**Métriques** :

- **WAPE** : somme des erreurs absolues divisée par la somme des valeurs réelles, par jour et sur des totaux par semaine.
- **MASE** : erreur moyenne rapportée à celle du naïf saisonnier (« comme la semaine dernière ») ; en dessous de 1, le modèle fait mieux.
- **MAE** et **RMSE** : erreur moyenne et erreur quadratique moyenne ; la RMSE pénalise davantage les grosses erreurs.
- **Biais** : erreur moyenne signée ; positif, le modèle surestime.
- Le MAPE n'est pas utilisé : il est infini les jours sans vente et exagère les erreurs des petits jours.

**Variables exogènes** : seuls Prophet (jours fériés et événements commerciaux) et le gradient boosting (jour de la semaine, jour du mois, fériés, événements commerciaux, tendance) en utilisent. Elles sont toutes connues à l'avance. Les autres modèles n'utilisent que les ventes passées.

## Chiffre d'affaires

| Rang | Modèle | Réglage retenu | WAPE sélection | WAPE test (jour) | WAPE test (semaine) | MASE | MAE | RMSE | Biais |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Gradient boosting (LightGBM) **(retenu)** | feuilles = 7, taux d'apprentissage = 0,03, arbres = 200 | 23,2 % | 25,7 % | 23,1 % | 0,94 | 8 021 | 9 880 | -2 279 |
| 2 | Prophet | souplesse de la tendance = 0,5 | 23,5 % | 28,7 % | 25,3 % | 1,05 | 8 954 | 10 553 | -5 202 |
| 3 | Moyenne mobile 28 jours | fenêtre = 28 | 28,5 % | 27,1 % | 20,9 % | 0,99 | 8 435 | 10 329 | -2 602 |
| 4 | Holt-Winters | tendance = amortie | 35,2 % | 26,9 % | 24,7 % | 0,99 | 8 376 | 10 098 | -749 |
| 5 | ARIMA automatique | ordres choisis par AIC dans chaque fenêtre | 36,9 % | 28,8 % | 27,0 % | 1,06 | 8 978 | 10 928 | +844 |
| 6 | Naïf saisonnier | aucun | 37,0 % | 27,3 % | 20,6 % | 1,00 | 8 491 | 10 260 | -171 |
| 7 | Moyenne mobile 7 jours | fenêtre = 7 | 37,2 % | 25,6 % | 20,6 % | 0,94 | 7 990 | 9 933 | -171 |
| 8 | Naïf | aucun | 37,4 % | 33,0 % | 29,9 % | 1,21 | 10 271 | 12 395 | +3 631 |

Le rang suit le WAPE de sélection : c'est lui qui désigne le modèle retenu. Intervalle à 80 % : de 0,73 à 1,54 fois la prévision (erreurs de sélection) ; sur le test, il contient 64,3 % des valeurs réelles (objectif : 80 %).

## Commandes

| Rang | Modèle | Réglage retenu | WAPE sélection | WAPE test (jour) | WAPE test (semaine) | MASE | MAE | RMSE | Biais |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Prophet **(retenu)** | souplesse de la tendance = 0,05 | 20,7 % | 25,7 % | 23,7 % | 1,00 | 58 | 70 | -37 |
| 2 | Gradient boosting (LightGBM) | feuilles = 31, taux d'apprentissage = 0,03, arbres = 200 | 22,5 % | 21,3 % | 18,3 % | 0,83 | 48 | 63 | -19 |
| 3 | Moyenne mobile 28 jours | fenêtre = 28 | 29,2 % | 25,4 % | 18,9 % | 0,99 | 58 | 71 | -21 |
| 4 | Naïf saisonnier | aucun | 31,5 % | 25,6 % | 20,6 % | 1,00 | 58 | 69 | +3 |
| 5 | Holt-Winters | tendance = amortie | 32,8 % | 26,1 % | 24,3 % | 1,02 | 59 | 70 | +0 |
| 6 | Moyenne mobile 7 jours | fenêtre = 7 | 35,3 % | 25,1 % | 20,6 % | 0,98 | 57 | 70 | +3 |
| 7 | Naïf | aucun | 39,2 % | 33,8 % | 31,9 % | 1,32 | 77 | 92 | +24 |
| 8 | ARIMA automatique | ordres choisis par AIC dans chaque fenêtre | 44,6 % | 29,1 % | 27,3 % | 1,14 | 66 | 79 | +4 |

Le rang suit le WAPE de sélection : c'est lui qui désigne le modèle retenu. Intervalle à 80 % : de 0,49 à 1,19 fois la prévision (erreurs de sélection) ; sur le test, il contient 42,9 % des valeurs réelles (objectif : 80 %).

## Pourquoi pas de deep learning

La série compte environ 600 jours. Un réseau de neurones de type LSTM demande des milliers d'observations : il apprendrait le bruit. Il n'aurait sa place que s'il battait ces modèles sur les mêmes fenêtres.
