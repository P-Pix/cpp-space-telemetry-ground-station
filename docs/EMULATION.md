# Émulation embarquée • Wokwi et AVR8js

Le mode embarqué permet d’essayer la chaîne série sans monter les deux cartes. La [fiche d’essai](STGS_Essais_embarques.pdf) résume les résultats. Les commandes partent de la racine du dépôt sous Linux, avec Python 3.10+ et le port UDP local 9000 libre.

| Usage | Carte et capteur | Liaison | Programme PC |
|---|---|---|---|
| Démonstration Wokwi | Une Uno virtuelle, HC-SR04 réglable | File d’un paquet entre les fonctions TX et RX | Moniteur série ou RFC2217 vers STGS |
| Essai hors ligne avr | Deux ATmega328P sous AVR8js, impulsions GPIO | Modèle partiel nRF24L01+ sur SPI | Deux pseudo-terminaux, deux stgs_uno, station C++ |
| Essai hors ligne sketch | Binaire du projet Wokwi sous AVR8js | Même file que dans le projet Wokwi | Même traitement C++ |

Le [simulateur historique](../README.md#essayer-le-projet) et le [montage physique](ARDUINO.md) restent indépendants. Le fichier Cirkit est le plan de câblage du matériel. Ne pas téléverser le programme de démonstration Wokwi sur les cartes du banc réel.

## 1. Démonstration visuelle

Le dossier [emulation/wokwi](../emulation/wokwi/) contient un projet autonome. L’archive inclut les fichiers HEX et ELF de la démonstration. Après un clonage Git, générer ces fichiers avec les commandes de compilation ci-dessous.

1. Ouvrir le dossier emulation/wokwi comme racine dans VS Code avec l’extension Wokwi installée et activée.
2. Ouvrir diagram.json et lancer **Wokwi: Start Simulator** depuis la palette. Le moniteur série doit afficher les bannières puis des lignes T et R.
3. Cliquer sur le HC-SR04 et déplacer le curseur de distance. La valeur de départ est 100 cm. L’écho attendu est proche de 5 800 µs. L’Uno utilise D6 pour TRIG et D7 pour ECHO.
4. Basculer l’interrupteur pour mettre D4 à la masse. Sur chaque groupe de 20 séquences, la séquence de reste 3 disparaît côté RX. Celle de reste 5 arrive sans confirmation côté TX. Remettre D4 en entrée tirée au niveau haut pour revenir au fonctionnement normal.

Depuis le navigateur, créer un [projet Uno](https://wokwi.com/projects/new/arduino-uno), copier le contenu de wokwi.ino dans sketch.ino, ajouter un onglet Bench.h et remplacer diagram.json. La connexion locale à STGS décrite ci-dessous utilise l’extension VS Code.

### Raccorder le logiciel natif

Sur le même PC Linux, ouvrir un terminal à la racine du dépôt. Arrêter toute autre instance de la station qui utilise le port 9000. Le script démarre et arrête sa propre station. Choisir un répertoire de résultats neuf à chaque fois.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
ctest --test-dir build --output-on-failure
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pyserial==3.5
python emulation/run.py live emulation/runs/demo-01 --seconds 30
```

Le projet déclare rfc2217ServerPort = 4000 dans wokwi.toml. Le client s’adresse uniquement à 127.0.0.1. Il sépare T et R et transmet les lignes sans recalculer leur CRC à deux pseudo-terminaux. Chaque pseudo-terminal alimente le véritable exécutable stgs_uno. Côté sol, la passerelle émet en UDP 127.0.0.1:9000 et écrit rx.stgf. À la fin, le programme rejoue cette capture et compare les deux CSV octet par octet.

- Connexion refusée : vérifier que la simulation tourne sur le même hôte, que la racine VS Code contient wokwi.toml et que le port est libre. En cas de conflit, modifier le port dans le TOML et passer --port au script. Redémarrer la simulation.
- Échec de négociation RFC2217 : fermer tout autre client TCP du port 4000 et vérifier la version de l’extension. Le protocole est testé ici contre un serveur local pySerial. L’interopérabilité avec l’extension reste à confirmer.
- Aucune ligne : vérifier les bannières, les fichiers UART et les journaux. Ne pas réinitialiser la carte pendant la capture. Une capture ouverte au milieu d’une paire T/R peut donner un écart de bord. Pour un bilan exact, comparer une période commune.
- La commande live utilise le temps du PC. Une simulation ralentie peut produire moins de lignes. Aucun seuil de débit réel n’est déduit de ces essais.

## 2. Essai automatisé hors ligne

Après la compilation C++ et l’activation de l’environnement Python ci-dessus, utiliser Node.js 22 récent et npm. La dépendance AVR8js 0.21.0 est verrouillée par package-lock.json. Le téléchargement des dépendances nécessite Internet. Les essais suivants fonctionnent ensuite sans compte Wokwi.

```bash
npm ci --prefix emulation/avr --ignore-scripts
# Si les fichiers HEX manquent, suivre la section 3 avant la vérification.
bash emulation/verify.sh
```

Le script affiche un nouveau répertoire temporaire contenant cinq séries de résultats. Pour conserver une session particulière directement dans le dépôt local, utiliser par exemple la commande suivante.

```bash
python emulation/run.py avr emulation/runs/duo-01 --case faults
python emulation/run.py sketch emulation/runs/uno-01 --case normal
```

Le banc avr exécute les deux binaires compilés pour le matériel avec RF24. Le récepteur démarre 100 ms avant le satellite en temps simulé. Le pilote de test dans [bench.cjs](../emulation/avr/bench.cjs) lit les transitions de TRIG et produit sur ECHO des impulsions de 1 740, 3 480 et 5 800 µs. Il observe CE et CSN et répond aux transactions SPI des deux firmwares. Le modèle prend en charge les registres utilisés, l’adresse, le canal, la taille du paquet, la file de réception et le résultat final de l’ACK. Il ne reproduit ni la modulation, ni les collisions, ni les temporisations des retransmissions.

En mode sketch, le même moteur AVR exécute le binaire destiné à Wokwi. [generate.py](../emulation/generate.py) reprend les deux boucles réelles, la structure Packet et la fonction report. Il remplace l’accès au module radio par une file logicielle. Sur cette carte unique, RX traite le paquet après la fin de la boucle TX. L’ACK est une décision du modèle, sans mesure de délai. Pour les deux essais hors ligne, les lignes UART sont d’abord enregistrées puis injectées dans les pseudo-terminaux. Les dates PC correspondent donc à cette injection. Ne pas s’en servir pour déduire une latence radio.

## 3. Recompiler les firmwares

Installer [Arduino CLI](https://arduino.github.io/arduino-cli/latest/installation/) puis exécuter les commandes suivantes. Le modèle Wokwi seul ne dépend pas de RF24.

```bash
arduino-cli core update-index
arduino-cli core install arduino:avr@1.8.8
bash emulation/build.sh
arduino-cli lib update-index
arduino-cli lib install RF24@1.6.2
bash emulation/build.sh --all
```

Après modification des firmwares, lancer python3 emulation/generate.py et examiner le changement de Bench.h. Le générateur dépend des délimitations du code dans StgsLink.h. La vérification de synchronisation évite de tester une ancienne copie. Les exécutables PC et les firmwares physiques n’ont pas été modifiés pour l’émulation.

## 4. Résultats obtenus

| Exécution | TX | RX | Sans ACK | Reçu sans ACK | Écarts d’écho entre TX et RX | CSV direct et rejeu |
|---|---:|---:|---:|---:|---:|---|
| [Deux AVR, référence](essais_avr/avr-normal/report.txt) | 12 | 12 | 0 | 0 | 0 | identiques |
| [Deux AVR, incidents](essais_avr/avr-faults/report.txt) | 12 | 11 | 2 | 1 | 0 | identiques |
| [Binaire Wokwi sous AVR8js, référence](essais_avr/sketch-normal/report.txt) | 12 | 12 | 0 | 0 | 0 | identiques |
| [Binaire Wokwi sous AVR8js, incidents](essais_avr/sketch-faults/report.txt) | 12 | 11 | 2 | 1 | 0 | identiques |
| [Relecture RFC2217 locale](essais_avr/rfc2217/report.txt) | 12 | 11 | 2 | 1 | 0 | identiques |

La dernière ligne réutilise la transcription du quatrième essai. Elle teste le transport et ne représente pas de nouvelles mesures. Chaque scénario avec incidents sur AVR injecte une ligne RX au CRC invalide avant la première paire. La passerelle la rejette. La séquence 3 est perdue, la 5 perd uniquement son ACK et la 7 arrive sans écho. Le modèle de capteur impose le timeout de la séquence 7 hors ligne seulement. Le bouton Wokwi pilote uniquement les deux défauts de liaison.

Les essais comparent les durées des paires reçues. Zéro écart signifie que la durée transmise est conservée. La conversion ne donne pas systématiquement la distance cible exacte. Par exemple, la première mesure du banc à deux AVR vaut 287 mm pour une consigne de 300 mm. Le test vérifie un écart inférieur à 30 mm pour les impulsions valides. Ce seuil est une tolérance de test logiciel. Le fonctionnement physique du capteur et la portée radio restent hors périmètre.

La configuration a été contrôlée avec wokwi-cli lint 0.29.1 sans avertissement. L’exécution dans Wokwi CLI nécessite un jeton qui n’était pas disponible. L’exécution AVR et le test RFC2217 local sont distincts de cette simulation en ligne. Pour refaire le contrôle et le démarrage Wokwi sur un poste configuré, exécuter dans emulation/wokwi les commandes suivantes.

```bash
wokwi-cli lint
wokwi-cli --timeout 10000 --expect-text "R,1,"
```

[Configuration Wokwi](https://docs.wokwi.com/vscode/project-config) · [HC-SR04](https://docs.wokwi.com/parts/wokwi-hc-sr04) · [AVR8js](https://github.com/wokwi/avr8js)
