# STGS - Incidents possibles et essais sur table

Ces scénarios donnent des hypothèses à vérifier sur le banc. Les comportements radio dépendent de la distance, de l’environnement et de la position des antennes. Aucun taux de perte n’est garanti.

## Que se passe-t-il si je mets ma main entre les deux cartes ?

**Entre les deux antennes**, la main peut atténuer la liaison à 2,4 GHz. Les réflexions dans une pièce et les retransmissions automatiques peuvent suffire à maintenir la réception. À courte distance, ne voir aucun changement est donc plausible. Approcher la main de l’antenne sans la toucher peut produire un effet différent d’un passage à mi-chemin. Une main ne constitue pas un écran radio fiable.

**Devant les deux transducteurs du HC-SR04**, la main peut remplacer le carton comme première cible détectée. La valeur de distance baisse si l’écho revient. Une paume inclinée peut renvoyer le son ailleurs et provoquer des mesures instables ou un délai dépassé. La radio peut continuer à fonctionner parfaitement pendant ce temps.

**Pour séparer les deux effets**, orienter le capteur vers une cible fixe, à angle droit de l’axe reliant les antennes. Ne pas déplacer les cartes. Laisser les doigts loin des pistes et des broches.

## Localiser le problème en trois étapes

1. Sur le PC A, vérifier si les lignes de tx.csv continuent et si seq progresse. Observer quality et echo_us pour juger la mesure.
2. Sur le PC B, comparer seq et uptime_ms à ceux du PC A. Une ligne reçue avec quality=timeout signifie que le message est arrivé et que l’écho a manqué.
3. Si rx.csv progresse mais que la station n’affiche rien, vérifier la passerelle UDP et la station locale. La liaison entre les cartes a déjà acheminé ces mesures.

| Ce que tu observes | Cause possible | Test ou correction |
|---|---|---|
| Aucune différence avec la main entre les antennes | Marge radio suffisante ou nouvelles tentatives réussies | Comparer des essais de même durée à plusieurs distances, en ne changeant qu’un paramètre à la fois. |
| ack=0 dans tx.csv et séquence présente dans rx.csv | Le récepteur a reçu le paquet, mais le retour de confirmation a échoué | Rechercher la même paire seq et uptime_ms des deux côtés. Compter séparément ces cas. |
| ack=0 et aucune ligne correspondante côté RX | Récepteur éteint, obstacle, interférences, perte radio ou enregistrement incomplet | Revenir à un mètre en vue dégagée, vérifier que RX est prêt et refaire une référence. |
| ack=1 et ligne absente de rx.csv | Confirmation par la puce radio, puis perte ou rejet après réception | Vérifier les dates de début et de fin de capture, les rejets série, le redémarrage de l’Uno RX et le câble USB. |
| Les lignes RX s’arrêtent complètement | Liaison coupée, récepteur hors tension, application fermée | Vérifier l’activité TX et le port RX. Pendant le silence, aucune nouvelle ligne ne peut indiquer missing. Vérifier la première séquence après reprise. |
| missing devient positif | Des numéros intermédiaires manquent dans ce journal | Comparer les journaux. Une perte série ou une réinitialisation peut aussi expliquer l’écart. |
| quality=timeout, echo_us=0 | Aucun écho complet avant la fin de l’attente de 30 ms | Viser un carton plat à 50 cm, vérifier TRIG D6 et ECHO D7, puis l’alimentation 5 V du capteur. |
| quality=range, distance vide | Écho hors de la plage de conversion retenue, de 116 à 23 200 µs | Éloigner une cible trop proche, rapprocher une cible trop lointaine ou éliminer un reflet parasite. |
| Distance erratique mais séquences continues | Cible inclinée, tissu absorbant, bords de table ou échos multiples | Refaire le test avec une cible rigide perpendiculaire et un espace dégagé. |
| # ERROR radio.begin | Le microcontrôleur ne communique pas avec sa radio | Couper l’alimentation avant de vérifier GND, 3,3 V, CE D9, CSN D10 et SPI D11 à D13. |
| Pertes par rafales ou redémarrages | Alimentation instable, contacts ou fils trop longs, perturbations radio | Hors tension, vérifier le condensateur 10 µF près de chaque module et sa polarité. Réduire les longueurs des fils. Garder la radio nue en 3,3 V. |
| Les deux cartes démarrent mais aucun ACK | Rôles inversés, canal ou adresse incompatibles | Vérifier les bannières TX et RX, puis recompiler les deux firmwares avec le même StgsLink.h. Adresse STG01, canal 76, 1 Mbit/s. |
| Permission denied, Device busy ou port absent | Droits Linux, autre lecteur ou câble de charge seul | Fermer le moniteur série, lancer arduino-cli board list, vérifier le groupe du périphérique et essayer un câble de données. |
| Rejets série répétés | Rôle incorrect, débit différent ou ancienne version | Vérifier tx sur A et rx sur B, 115200 bauds, 8N1. Une ligne incomplète à l’ouverture est possible. |
| seq repart à zéro avec un petit uptime_ms | Ouverture du port série ou redémarrage de TX | Redémarrer une capture propre. Le script de comparaison exige une session sans remise à zéro. |
| rx.csv est correct mais station.csv reste vide après arrêt | --udp absent, port occupé, station lancée trop tard | Démarrer la station sur 127.0.0.1:9000 avant la passerelle RX avec --udp. Vérifier le rejeu de sol.stgf. |

## Expérience reproductible

Suivre [la mise en route](ARDUINO.md) et enregistrer les deux PC. Démarrer RX avant TX et arrêter TX avant RX. Utiliser des noms distincts pour chaque essai. Garder la cible fixe à 50 cm sauf pour le dernier essai. Viser 60 secondes par essai, soit environ 300 émissions à 5 Hz. Utiliser le nombre effectivement enregistré pour les calculs.

| Essai | Changement unique | TX consignés | Absents RX | Sans ACK | Échos invalides TX |
|---|---|---:|---:|---:|---:|
| A | Vue dégagée | | | | |
| B | Main à mi-distance entre les antennes | | | | |
| C | Main proche de l’antenne TX sans contact | | | | |
| D | Retour à la position de référence | | | | |
| E | Main à 20 cm devant le HC-SR04 | | | | |

Pour chaque essai, copier les deux journaux sur le même PC. Depuis la racine du dépôt, adapter les noms des fichiers.

```bash
python3 scripts/compare_uno.py tx_B.csv rx_B.csv
awk -F, 'NR>1 && $7!="ok" {n++} END {print n+0}' tx_B.csv
```

Le script compare les paires séquence et temps embarqué. La colonne « Absents RX » se lit dans « absent at RX ». Le compteur « Received despite missing ACK » désigne les mesures arrivées malgré l’absence de confirmation. Le script ne calcule pas la puissance reçue. Le firmware ne journalise ni RSSI en dBm ni nombre de retransmissions. Zéro perte constatée ne permet donc pas de déduire une absence d’atténuation.

### Exemple fictif

Le PC A enregistre les séquences 40, 41, 42 et 43. Le PC B reçoit 40, 42 et 43. Sur la ligne 42, missing vaut 1. Si la ligne 43 porte quality=timeout, elle reste un paquet reçu. Le bilan est une mesure absente sur quatre et un message reçu avec absence d’écho. Il faut examiner les deux journaux avant d’attribuer la perte à la radio.

### Repères

- [Effet du corps humain sur les liaisons à 2,4 GHz](https://pmc.ncbi.nlm.nih.gov/articles/PMC6211019/) - Étude de propagation, sans prédiction chiffrée pour une main sur ce banc.
- [RF24 - Common issues](https://rf24.readthedocs.io/en/stable/md_COMMON__ISSUES.html) - Accusés de réception et alimentation.
- [Fiche du HC-SR04](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf) - Impulsions et mesure de distance.
