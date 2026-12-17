# STGS sur table - Deux Uno et deux PC Linux

[Émulation Wokwi et essais AVR8js](EMULATION.md) - [Résultats en une page](STGS_Essais_embarques.pdf)

Le capteur mesure la distance à une cible dans l’air. Une carte envoie la mesure par radio et fournit au PC A une trace de chaque tentative. L’autre carte transmet au PC B ce qu’elle reçoit. On peut ainsi vérifier la même mesure aux deux extrémités, puis la rejouer sans les cartes.

Pour une démonstration sans électronique, suivre [la simulation C++](../README.md#essayer-le-projet). Les deux modes peuvent être utilisés séparément. Éviter de mélanger leurs flux sur le même port UDP pendant un essai.

## Ouvrir le montage dans Cirkit Designer

Décompresser l’archive. Dans [Cirkit Designer](https://app.cirkitdesigner.com/project/), choisir **File -> Import -> Import Local Cirkit File -> Open As New File**, puis sélectionner [STGS_Uno_Cirkit.ckt](../hardware/cirkit/STGS_Uno_Cirkit.ckt). Utiliser la commande de recentrage puis dézoomer si nécessaire.

À gauche, le satellite TX avec le capteur. À droite, la station RX. Les deux ensembles sont indépendants. Les croisements sans point de jonction ne relient pas les fils. Le fichier utilise sept composants du catalogue Cirkit. Les deux Arduino UNO, les deux condensateurs électrolytiques de 10 µF et le HC-SR04 utilisent les références Cirkit. Les deux radios utilisent la [référence communautaire nRF24L01](https://docs.cirkitdesigner.com/component/071b98b4-66d8-4e92-b899-c36bb9b5a631/nrf24l01) pour le brochage du module standard nRF24L01+ à antenne imprimée. Le modèle permet d’éditer les connexions. Les deux firmwares restent dans hardware. La liaison radio et les effets des obstacles sont à tester sur le banc physique.

![Capture Cirkit Designer fournie par l’auteur](STGS_Cirkit.png)

[Incidents prévisibles et protocole d’essai avec la main](INCIDENTS_ARDUINO.md)

[Correspondance détaillée entre les broches, les firmwares et le traitement C++](INTEGRATION_MATERIELLE.md)

## 1. Préparer le matériel

| Quantité | Élément | À vérifier |
|---:|---|---|
| 2 | Arduino Uno R3, ATmega328P 5 V | Une par PC. La Uno R4 utilise une autre architecture. |
| 2 | Câbles USB de données adaptés aux Uno | Généralement USB-B côté R3 |
| 2 | Modules nRF24L01+ standard 3,3 V à antenne imprimée | Entrées logiques compatibles 5 V selon la fiche du module. Exclure les versions amplifiées PA/LNA de ce montage. |
| 2 | Condensateurs 10 µF, tension nominale ≥ 6,3 V | Un par radio, respecter la polarité |
| 1 | HC-SR04 5 V avec quatre broches | Uniquement pour la carte satellite |
| 2 lots | Fils courts et supports | Cavaliers mâle-femelle pour les radios à connecteur 2 × 4, petites plaques d’essai, fils mâle-mâle et éventuellement adaptateurs passifs 2 × 4 |
| 1 | Cible plane et règle graduée | Par exemple un carton rigide |

## 2. Câbler les deux côtés

Débrancher les USB avant de câbler. Repérer VCC et GND avec la documentation du module exact. Le dessin regroupe les broches par fonction. L’orientation physique peut varier. **Ne jamais alimenter le nRF24L01+ nu en 5 V.** Vérifier que les entrées de la variante utilisée tolèrent bien la logique de l’Uno. En cas de doute, arrêter avant mise sous tension et vérifier sa fiche.

![Schéma des deux cartes](STGS_UNO.svg)

| Broche Uno | Périphérique | Rôle | Côté |
|---|---|---|---|
| 3V3 | Radio VCC | Alimentation 3,3 V | Les deux |
| GND | Radio GND | Masse locale | Les deux |
| D9 | CE | Activation | Les deux |
| D10 | CSN | Sélection SPI | Les deux |
| D11 | MOSI | Uno vers radio | Les deux |
| D12 | MISO | Radio vers Uno | Les deux |
| D13 | SCK | Horloge SPI | Les deux |
| Libre | IRQ | Le firmware interroge la radio | Les deux |
| 5V | HC-SR04 VCC | Alimentation 5 V | TX |
| GND | HC-SR04 GND | Masse locale | TX |
| D6 | TRIG | Impulsion de 10 µs | TX |
| D7 | ECHO | Durée de retour | TX |

Brancher chaque condensateur en parallèle au plus près de sa radio, + sur VCC et − sur GND. Les deux modules côté satellite partagent le GND de leur Uno. Les deux montages restent indépendants, sans fil de masse entre les PC. Laisser D0/D1 libres. Ne pas enficher les deux rangées d’une radio dans des trous reliés entre eux sur une plaque d’essai. Dégager l’antenne des fils et du métal.

## 3. Compiler sur chaque PC

Depuis la racine du dépôt, sur un Linux récent (exemple Debian ou Ubuntu avec GCC 12 ou ultérieur). Installer [Arduino CLI](https://arduino.github.io/arduino-cli/latest/installation/) et mettre la commande dans le PATH. Internet sert à installer les dépendances.

```bash
sudo apt update
sudo apt install build-essential cmake python3
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
ctest --test-dir build --output-on-failure

arduino-cli version
arduino-cli core update-index
arduino-cli core install arduino:avr@1.8.8
arduino-cli lib update-index
arduino-cli lib install RF24@1.6.2
```

Brancher une carte sur chaque PC. Comparer les résultats avant et après branchement pour identifier le port. Le nom peut différer sur les deux PC.

```bash
arduino-cli board list
ls -l /dev/serial/by-id/
export PORT=/dev/ttyACM0
ls -l "$PORT"
```

Adapter PORT, par exemple à /dev/ttyUSB0. Répéter l’export dans chaque nouveau terminal qui ouvre la carte. Si le groupe du périphérique est dialout et que l’accès est refusé, exécuter `sudo usermod -aG dialout "$USER"` puis fermer et rouvrir la session. Fermer tout moniteur série avant téléversement. Le téléversement remplace le programme de la carte choisie.

## 4. Flasher et écouter

Sur **PC B - station sol** en premier.

```bash
arduino-cli compile -b arduino:avr:uno --libraries hardware/libraries hardware/ground
arduino-cli upload -p "$PORT" -b arduino:avr:uno hardware/ground
```

Sur **PC A - satellite** ensuite.

```bash
arduino-cli compile -b arduino:avr:uno --libraries hardware/libraries hardware/satellite
arduino-cli upload -p "$PORT" -b arduino:avr:uno hardware/satellite
```

Pour écouter les données brutes sur chaque PC, lancer la commande suivante. Quitter avec Ctrl+C avant de démarrer la passerelle. Une réouverture USB peut réinitialiser l’Uno et remettre sa séquence à zéro.

```bash
arduino-cli monitor -p "$PORT" --config baudrate=115200
```

La station affiche `# RX ready` puis attend le satellite. Une ligne d’exemple calculée pour une distance de 1 m est `R,1,200,5800,2,45443`. Le satellite affiche `# TX ready` puis des lignes commençant par T même si le récepteur est éteint. Un seul lecteur par port.

## 5. Faire une acquisition

Utiliser des noms de fichiers neufs à chaque essai. Les commandes écrasent les anciennes captures du même nom. Chaque PC écrit dans son propre répertoire de travail. Aucun routage IP entre les deux machines n’est requis.

**PC B, terminal 1** - démarrer la station historique.

```bash
./build/stgs_ground_station --udp --bind 127.0.0.1 --port 9000 --output station.csv
```

**PC B, terminal 2** - ouvrir le port série du récepteur et attendre quelques secondes.

```bash
export PORT=/dev/ttyACM0
./build/stgs_uno rx "$PORT" --udp --record sol.stgf | tee rx.csv
```

**PC A** - démarrer le journal de référence. Pour bien délimiter le début de l’essai, mettre le satellite sous tension après le démarrage du récepteur ou presser RESET sur le satellite juste avant cette commande.

```bash
export PORT=/dev/ttyACM0
./build/stgs_uno tx "$PORT" --record satellite.stgf | tee tx.csv
```

En déplaçant la cible de 30 à 60 cm, vérifier que les deux CSV suivent le mouvement. La station affiche un message par trame. L’option --udp transmet uniquement à 127.0.0.1:9000 sur le PC courant. Sans option, `./build/stgs_uno rx "$PORT"` suffit pour lire et convertir les mesures à l’écran.

Arrêter avec Ctrl+C dans cet ordre pour couvrir la période d’émission enregistrée sur A.

1. Journal TX sur A.
2. Passerelle RX sur B.
3. Station UDP sur B.

Sur B, rejouer la capture puis comparer les exports génériques. En cas de différence, vérifier les rejets de la station et la période d’écoute UDP.

```bash
./build/stgs_ground_station --replay sol.stgf --output rejeu.csv
cmp station.csv rejeu.csv
```

Copier tx.csv de A à côté de rx.csv sur B, par exemple sur clé USB. Utiliser une seule session sans redémarrage du satellite dans les deux fichiers. Si la station a déjà capté une émission avant le démarrage de A, relancer un essai propre avec B prêt et A débranché jusqu’au début du test. Sur Uno R3, pour éviter deux démarrages successifs, garder RESET appuyé sur TX pendant le branchement et l’ouverture de la passerelle TX, puis le relâcher.

```bash
python3 scripts/compare_uno.py tx.csv rx.csv
```

La comparaison associe séquence et temps embarqué. Une absence peut provenir de la radio, de l’USB ou d’une capture démarrée trop tard. Un ACK perdu peut coexister avec une réception réussie. Les deux horloges PC ne suffisent pas à mesurer la latence aller simple.

## 6. Comprendre les données

- Le satellite interroge le HC-SR04 toutes les 200 ms environ. Il attend au maximum 30 ms. La conversion approchée est distance en mm = durée en µs × 10 / 58, arrondie à l’entier. La vitesse du son varie avec la température.
- Le paquet radio AVR fait 12 octets, en petit-boutiste. Il contient la signature 0x5301 sur 2 octets, la séquence et les millisecondes depuis démarrage sur 4 octets chacune, puis la durée d’écho sur 2 octets. Adresse STG01, canal 76, 1 Mbit/s, puissance minimale, CRC radio 16 bits, ACK automatique et cinq nouvelles tentatives possibles.
- Sur USB, 115200 bauds, 8N1. Les champs ASCII sont rôle, séquence, temps embarqué, écho en µs, ACK et CRC décimal. Le CRC-16/CCITT-FALSE couvre les cinq premiers champs séparés par des virgules, sans la virgule finale ni CR/LF. Initialisation 0xFFFF, polynôme 0x1021. ACK vaut 1 si confirmé, 0 sans confirmation, 2 côté RX où cette information est inconnue.
- La passerelle écarte les lignes invalides et les doublons consécutifs. Dans tx.csv et rx.csv, pc_ms est l’heure Unix de lecture locale, uptime_ms vient de la carte TX. Une distance vide indique timeout (aucun écho) ou range (hors plage nominale 2–400 cm). missing compte les trous de séquence depuis le dernier relevé accepté, toutes causes confondues. Il reste vide au départ ou en cas de rupture détectée. Un redémarrage et un débordement de compteur peuvent être ambigus.
- Le PC construit les trames STGS v1 avec CRC32 et charge utile texte STGA. La radio transporte le paquet compact. Les champs obligatoires température et batterie valent zéro par convention, tous deux indisponibles. L’état Warning signale un écho invalide ou un ACK manquant côté TX. Utiliser rx.csv pour tracer la distance. station.csv conserve le format historique avec la charge utile en hexadécimal. Les fichiers STGF contiennent les trames validées et converties au PC, pas les erreurs série rejetées.

## 7. Essai de réception et dépannage

Commencer avec les radios à environ un mètre. Maintenir une cible large, plane et perpendiculaire au capteur pendant 20 secondes à chaque distance. Mesurer depuis la face des transducteurs. Conserver un relevé de référence pour une présentation.

| Cible | Durée | Valeur médiane observée | Échos invalides | TX absents en RX |
|---|---:|---|---|---|
| 30 cm | 20 s | à relever | à relever | à relever |
| 60 cm | 20 s | à relever | à relever | à relever |
| 100 cm | 20 s | à relever | à relever | à relever |

| Symptôme | Vérification |
|---|---|
| Port occupé | Fermer le moniteur série, l’IDE ou l’autre passerelle. |
| # ERROR radio.begin | Débrancher puis vérifier VCC, masse, orientation, CE, CSN et SPI. |
| ACK toujours à 0 | Vérifier le firmware RX, les condensateurs et les paramètres communs. Éloigner les antennes de toute surface métallique. |
| timeout systématique | Vérifier 5 V, D6, D7, GND et l’orientation de la cible. |
| Rejet de ligne | Vérifier le rôle tx/rx et les 115200 bauds. Une première ligne partielle peut être rejetée à la connexion. |
| RX correct mais station vide | Vérifier --udp, l’adresse locale et le port 9000. |
| USB débranché | La passerelle quitte en erreur. Rechercher le port et relancer avec de nouveaux fichiers. |

## Références techniques

[Brochage Uno R3](https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf) - [Spécification nRF24L01+](https://docs-be.nordicsemi.com/bundle/nRF24L01P_PS_v1.0/raw/resource/enus/nRF24L01P_PS_v1.0.pdf) - [Dépannage RF24](https://rf24.readthedocs.io/en/stable/md_COMMON__ISSUES.html) - [Fiche HC-SR04](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf) - [Arduino CLI](https://arduino.github.io/arduino-cli/latest/commands/arduino-cli_upload/)
