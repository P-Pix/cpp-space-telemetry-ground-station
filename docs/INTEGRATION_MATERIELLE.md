# Du montage au code

![Montage Cirkit Designer fourni par l'auteur : TX à gauche, RX à droite](STGS_Cirkit.png)

Le banc est une maquette terrestre de télémétrie, pas un satellite qualifié. Les deux PC sont reliés chacun à leur Uno par USB (non représenté sur la capture). Aucun câble ne relie les deux segments. La liaison intersegment est radio à 2,4 GHz. Le HC-SR04 mesure une distance dans l'air ; il ne transmet pas les données à la station sol et ne fonctionnerait pas dans le vide.

## Correspondance électrique et logicielle

| Connexion | Fonction | Code responsable |
|---|---|---|
| TX D6 -> TRIG | Impulsion de 10 µs | `satellite.ino`, `loop()` |
| TX D7 ← ECHO | Durée de retour, timeout 30 ms | `pulseIn()` |
| TX 5 V et GND | Alimentation HC-SR04 | Matériel uniquement |
| D9 -> CE, D10 -> CSN | Commande radio | `RF24 radio(9, 10)` |
| D11 MOSI, D12 MISO, D13 SCK | Bus SPI matériel des Uno R3 | `SPI.h`, bibliothèque RF24 |
| 3V3 et GND | Alimentation de chaque radio | Matériel uniquement |
| 10 µF en parallèle | Découplage local, + sur 3V3 | Matériel uniquement |
| USB de chaque Uno | Journal série 115200 bauds | `report()`, `configure()` |

Le tableau de brochage d'ARDUINO.md fait foi : contrôler les inscriptions du module réel avant alimentation. Ne jamais connecter VCC de la radio nue au 5 V. Les deux masses restent indépendantes. IRQ est inutilisée, D0/D1 restent libres.

## Chemin d'une mesure

1. `hardware/satellite/satellite.ino` déclenche le capteur et mesure la durée de l'écho. La boucle vise une période de 200 ms. Un timeout produit zéro, pas une distance nulle valide.
2. `hardware/libraries/StgsLink/StgsLink.h` définit le paquet AVR de 12 octets : signature 16 bits, séquence 32 bits, uptime 32 bits, écho 16 bits, en little-endian. Les radios partagent adresse STG01, canal 76, débit 1 Mbit/s, CRC radio 16 bits et ACK automatique. La modulation est assurée par le composant, pas par STGS.
3. Le TX appelle `radio.write()` puis `report('T', ...)`. Le PC satellite reçoit le résultat de la tentative, même sans récepteur. Un ACK manquant ne prouve pas que le paquet n'est pas arrivé.
4. `hardware/ground/ground.ino` interroge `radio.available()`, lit le paquet et contrôle signature et durée. `report('R', ..., 2)` indique que l'état de l'ACK côté TX est inconnu.
5. `apps/uno.cpp` ouvre le port Linux, configure termios, lit par `poll()` et `read()`, reconstitue les lignes, puis `parse()` vérifie rôle, champs et CRC16. Les lignes invalides sont rejetées.
6. `Sink::push()` détecte les doublons consécutifs et les trous de séquence, convertit l'écho en millimètres et écrit le CSV. La plage acceptée est 116–23200 µs ; 5800 µs donnent 1000 mm. Les trous ne distinguent pas perte radio, perte série et démarrage tardif.
7. Si demandé, `encodeTextMessagePayload()` et `encodeFrame()` construisent une trame STGS avec CRC32. `FrameFileWriter` l'enregistre en STGF et/ou `sendto()` l'envoie en UDP local au port 9000. Température et batterie ne sont pas mesurées : les champs numériques historiques restent à zéro, le texte indique NA.
8. La station sol existante reçoit cette trame comme celles du simulateur, avec son pipeline de décodage et de restitution ordonnée. Le rejeu STGF permet de reproduire le traitement sans matériel.

## Trois intégrités distinctes

Le CRC radio est géré par le nRF24L01+, le CRC16/CCITT-FALSE protège la ligne série, et le CRC32 protège la trame STGS créée sur le PC. Aucun de ces CRC ne constitue une authentification. Les captures STGF ne contiennent ni le signal RF brut ni les lignes série rejetées.

## Essais à présenter

Commencer à un mètre entre les radios, puis mesurer une cible à 30, 60 et 100 cm. Comparer les CSV TX/RX sur une même session, sans reset. Déplacer ensuite la main devant le capteur : la distance doit varier. Placer la main entre les antennes sans toucher le capteur : la distance ne doit pas changer pour cette seule raison, mais les pertes ou ACK peuvent varier. À courte distance, aucun effet radio visible est également plausible. Les retransmissions peuvent masquer une perturbation. Aucun RSSI continu n'est enregistré par cette version.

Voir [montage et commandes](ARDUINO.md) et [incidents](INCIDENTS_ARDUINO.md). Les essais physiques restent à réaliser ; la capture Cirkit ne constitue pas une preuve de fonctionnement électrique ou radio.
