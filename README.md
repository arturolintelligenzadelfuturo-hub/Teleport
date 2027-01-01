<p align="center"><img src="docs/logo.png" alt="Teleport Linux" width="272"></p>

# Teleport Linux

**Dal vecchio PC al nuovo, senza fili.** Teleport Linux porta file, impostazioni, browser, reti Wi-Fi, chiavi e macchine virtuali da un vecchio PC Linux a un nuovo PC Linux, sulla rete di casa.

**Scarica / Download / Télécharger 1.4.5:** [teleport-linux_1.4.5_all.deb](releases/1.4.5/teleport-linux_1.4.5_all.deb) · [teleport-linux.pyz](releases/1.4.5/teleport-linux.pyz) · [SHA256SUMS](releases/1.4.5/SHA256SUMS) · [note](releases/1.4.5/NOTE.md)

<p align="center"><img src="docs/schermate.png" alt="Teleport Linux" width="820"></p>

## Come si usa

1. Apri Teleport sui due PC, collegati alla stessa rete di casa.
2. Sul PC nuovo scegli **«Questo è il PC NUOVO»**, sul vecchio **«Questo è il PC VECCHIO»**.
3. Il PC nuovo trova il vecchio da solo. Scrivi il **codice di 6 cifre** che vedi sul PC vecchio: si collega appena scrivi l'ultima cifra.
4. Tutto è già selezionato. Puoi togliere intere categorie, oppure premere **«Scegli i file»** per scegliere file e cartelle uno per uno (con **Seleziona tutto / Deseleziona tutto**).
5. Premi **«Trasferisci»**.

Il PC vecchio non ha Teleport? Dal PC nuovo: «Il PC vecchio non ha Teleport?» › «Prepara Teleport per il PC vecchio». Il vecchio scarica un solo file (`teleport-linux.pyz`) e lo avvia senza installare niente.

## Durante il trasferimento

- Barra a quadretti che passa dal rosso al verde, con percentuale, GB, velocità e tempo che manca.
- **Il PC non va in sospensione** (né lo schermo, né il Wi-Fi) finché la copia non finisce.
- **Se la rete cade, riprende da sola** da dove era arrivata, anche a metà di un file grande.
- Se i due PC hanno **versioni diverse**, quello più vecchio si aggiorna da solo dal più nuovo, in tutti e due i versi (dalla 1.4.0).

## Aggiornamenti automatici (novità 1.4.0)

All'avvio Teleport controlla se su GitHub c'è una versione nuova. Se c'è, la scarica e ne controlla la **firma digitale** di Arturo Project Studio e il codice SHA-256; poi in alto compare «Installa e riavvia». Serve solo la password di amministratore, e non succede mai durante un trasferimento. Senza internet Teleport funziona come sempre.

## Cavo di rete diretto (novità 1.3.0)

Più veloce del Wi-Fi: collega i due PC con un normale cavo di rete (Cat5e o superiore, senza router) e attiva **«Cavo di rete diretto»** su tutti e due i PC. Teleport imposta da solo gli indirizzi e alla fine rimette la rete com'era. Il Wi-Fi resta acceso, quindi il PC nuovo non perde internet. L'impostazione è temporanea: sparisce anche se l'app si chiude male o il PC si riavvia, e i profili di rete esistenti non vengono toccati.

## Lingue

Italiano e francese partono da soli quando il sistema è in quella lingua; per tutte le altre lingue Teleport è in inglese.

## Sicurezza

- Il codice non passa mai in rete: i due PC lo verificano con **SPAKE2**, legato al certificato **TLS 1.3** usa e getta del PC vecchio. Chi si mette in mezzo (man-in-the-middle) non passa.
- Dopo 3 codici sbagliati il PC vecchio chiude tutto.
- Solo rete di casa (indirizzi privati); il firewall si apre solo per Teleport e si richiude alla fine.
- I file arrivati vengono estratti in modo sicuro (niente percorsi fuori dalla home, niente file speciali).
- Nessun dato tuo va su Internet. All'avvio Teleport controlla solo se c'è una versione nuova su GitHub (si disattiva con `TELEPORT_NO_AGGIORNA=1`).

## Installazione

| Sistema | Pacchetto |
|---|---|
| Debian, Ubuntu e derivate | `sudo apt install ./teleport-linux_1.4.5_all.deb` |
| Qualunque Linux, senza installare | `python3 -I teleport-linux.pyz` |
| Fedora, Arch e altri | AppImage e Flatpak in preparazione |

Requisiti: Python 3.11+, GTK 4, libadwaita, openssl, Avahi (per trovare il PC da solo).


# Teleport Linux

**From your old PC to your new one, wirelessly.** Teleport Linux transfers files, settings, browsers, Wi-Fi networks, keys, and virtual machines from an old Linux PC to a new Linux PC over your home network.

## How to use it

1. Open Teleport on both PCs, connected to the same home network.
2. On the new PC, select **"This is the NEW PC"**; on the old one, select **"This is the OLD PC"**.
3. The new PC automatically discovers the old one. Enter the **6-digit code** displayed on the old PC. The connection is established as soon as you enter the last digit.
4. Everything is selected by default. You can deselect entire categories or click **"Choose files"** to select individual files and folders (with **Select all / Deselect all**).
5. Click **"Transfer"**.

Does the old PC not have Teleport? From the new PC: "Does the old PC not have Teleport?" › "Prepare Teleport for the old PC". The old PC downloads a single file (`teleport-linux.pyz`) and runs it without installing anything.

## During the transfer

- A segmented progress bar transitions from red to green, displaying the percentage, GB transferred, transfer speed, and estimated time remaining.
- **Your PC will not go into suspend mode** (including the screen and Wi-Fi) until the transfer is complete.
- **If the network connection drops, the transfer automatically resumes** from where it stopped, even in the middle of a large file.
- If the two PCs have **different versions**, the older one automatically updates itself from the newer one, in both directions (since 1.4.0).

## Automatic updates (new in 1.4.0)

At startup Teleport checks GitHub for a new version. If there is one, it downloads it and checks Arturo Project Studio's **digital signature** and the SHA-256 code; then “Install and restart” appears at the top. It only needs the administrator password, and it never happens during a transfer. Without internet Teleport works as usual.

## Direct network cable (new in 1.3.0)

Faster than Wi-Fi: connect the two PCs with a regular network cable (Cat5e or better, no router) and turn on **“Direct network cable”** on both PCs. Teleport sets the addresses by itself and restores the network as it was at the end. Wi-Fi stays on, so the new PC keeps its internet connection. The setting is temporary: it disappears even if the app closes unexpectedly or the PC restarts, and existing network profiles are never changed.

## Languages

Italian and French start automatically when the system uses them; in any other language Teleport is in English.

## Security

- The code is never transmitted over the network: both PCs verify it using **SPAKE2**, bound to the old PC's one-time **TLS 1.3** certificate. Man-in-the-middle attacks are prevented.
- After 3 incorrect codes, the old PC terminates the session.
- Home network only (private IP addresses); the firewall opens only for Teleport and closes again when the transfer finishes.
- Received files are extracted securely (no paths outside the home directory and no special files).
- None of your data is sent to the Internet. At startup Teleport only checks GitHub for a new version (turn it off with `TELEPORT_NO_AGGIORNA=1`).

## Installation

| **System** | **Package** |
| --- | --- |
| Debian, Ubuntu and derivatives | `sudo apt install ./teleport-linux_1.4.5_all.deb` |
| Any Linux distribution, no installation required | `python3 -I teleport-linux.pyz` |
| Fedora, Arch and others | AppImage and Flatpak in preparation |

Requirements: Python 3.11+, GTK 4, libadwaita, openssl, Avahi (for automatic PC discovery).

# Teleport Linux

**De votre ancien PC vers votre nouveau PC, sans fil.** Teleport Linux transfère les fichiers, les paramètres, les navigateurs, les réseaux Wi-Fi, les clés et les machines virtuelles d'un ancien PC Linux vers un nouveau PC Linux, via votre réseau domestique.

## Comment l'utiliser

1. Ouvrez Teleport sur les deux PC, connectés au même réseau domestique.
2. Sur le nouveau PC, sélectionnez **« Ceci est le NOUVEAU PC »** ; sur l'ancien, sélectionnez **« Ceci est l'ANCIEN PC »**.
3. Le nouveau PC détecte automatiquement l'ancien. Saisissez le **code à 6 chiffres** affiché sur l'ancien PC : la connexion s'établit dès que vous saisissez le dernier chiffre.
4. Tout est sélectionné par défaut. Vous pouvez désélectionner des catégories entières ou cliquer sur **« Choisir les fichiers »** pour sélectionner individuellement des fichiers et des dossiers (avec **Tout sélectionner / Tout désélectionner**).
5. Cliquez sur **« Transférer »**.

Teleport n'est pas installé sur l'ancien PC ? Depuis le nouveau PC : « L'ancien PC n'a pas Teleport ? » › « Préparer Teleport pour l'ancien PC ». L'ancien PC télécharge un seul fichier (`teleport-linux.pyz`) et l'exécute sans rien installer.

## Pendant le transfert

- Une barre de progression segmentée passe du rouge au vert et affiche le pourcentage, les Go transférés, la vitesse et le temps restant estimé.
- **Le PC ne passe pas en mode veille** (ni l'écran, ni le Wi-Fi) tant que la copie n'est pas terminée.
- **Si la connexion réseau est interrompue, le transfert reprend automatiquement** là où il s'était arrêté, même au milieu d'un fichier volumineux.
- Si les deux PC utilisent des **versions différentes**, le plus ancien se met automatiquement à jour à partir du plus récent, dans les deux sens (depuis la 1.4.0).

## Mises à jour automatiques (nouveau dans la 1.4.0)

Au démarrage, Teleport vérifie sur GitHub s'il existe une nouvelle version. Si oui, il la télécharge et contrôle la **signature numérique** d'Arturo Project Studio et le code SHA-256 ; puis « Installer et redémarrer » apparaît en haut. Il suffit du mot de passe administrateur, et cela n'arrive jamais pendant un transfert. Sans Internet, Teleport fonctionne comme d'habitude.

## Câble réseau direct (nouveau dans la 1.3.0)

Plus rapide que le Wi-Fi : reliez les deux PC avec un câble réseau ordinaire (Cat5e ou mieux, sans routeur) et activez **« Câble réseau direct »** sur les deux PC. Teleport règle les adresses tout seul et remet le réseau comme avant à la fin. Le Wi-Fi reste allumé, le nouveau PC garde donc Internet. Le réglage est temporaire : il disparaît même si l'appli se ferme mal ou si le PC redémarre, et les profils réseau existants ne sont jamais modifiés.

## Langues

L'italien et le français se lancent tout seuls quand le système est dans cette langue ; pour toutes les autres langues, Teleport est en anglais.

## Sécurité

- Le code ne circule jamais sur le réseau : les deux PC le vérifient à l'aide de **SPAKE2**, lié au certificat temporaire **TLS 1.3** de l'ancien PC. Les attaques de type homme du milieu (man-in-the-middle) sont empêchées.
- Après 3 codes incorrects, l'ancien PC met fin à la session.
- Réseau domestique uniquement (adresses IP privées) ; le pare-feu n'autorise l'accès que pour Teleport et referme cet accès à la fin du transfert.
- Les fichiers reçus sont extraits de manière sécurisée (aucun chemin en dehors du répertoire personnel, aucun fichier spécial).
- Aucune de vos données n'est envoyée sur Internet. Au démarrage, Teleport vérifie seulement sur GitHub s'il existe une nouvelle version (désactivable avec `TELEPORT_NO_AGGIORNA=1`).

## Installation

| **Système** | **Paquet** |
| --- | --- |
| Debian, Ubuntu et dérivés | `sudo apt install ./teleport-linux_1.4.5_all.deb` |
| Toute distribution Linux, sans installation | `python3 -I teleport-linux.pyz` |
| Fedora, Arch et autres | AppImage et Flatpak en préparation |

Prérequis : Python 3.11+, GTK 4, libadwaita, openssl, Avahi (pour la détection automatique des PC).

## Compilation

## Building

## Compilare

```sh
./build.sh        # crea dist/teleport-linux_<versione>_all.deb e dist/teleport-linux.pyz
```

## Licenza

Codice: [GNU GPL 3.0 o successiva](LICENSE). Nome e logo di Teleport Linux, nome e mascotte Bucky: marchi di Arturo Project Studio, non coperti dalla licenza ([TRADEMARKS.md](TRADEMARKS.md)).

<img src="docs/arturo-project.png" alt="Arturo Project Studio" width="64"><br>
© 2026 Arturo Project Studio · [YouTube](https://www.youtube.com/@ArturoProjectStudio) · [arturoprojectstudio.com](https://arturoprojectstudio.com)<br>
☕ [Se vuoi, offrimi un caffè ristretto](https://www.paypal.com/paypalme/ArturoDelFuturo) · [If you like, buy me a ristretto](https://www.paypal.com/paypalme/ArturoDelFuturo) · [Si vous voulez, offrez-moi un café ristretto](https://www.paypal.com/paypalme/ArturoDelFuturo)
