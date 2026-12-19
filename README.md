<p align="center"><img src="docs/logo.png" alt="Teleport Linux" width="272"></p>

# Teleport Linux

**Dal vecchio PC al nuovo, senza fili.** Teleport Linux porta file, impostazioni, browser, reti Wi-Fi, chiavi e macchine virtuali da un vecchio PC Linux a un nuovo PC Linux, sulla rete di casa.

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
- Se i due PC hanno **versioni diverse**, quello più vecchio si aggiorna da solo dal più nuovo.

## Sicurezza

- Il codice non passa mai in rete: i due PC lo verificano con **SPAKE2**, legato al certificato **TLS 1.3** usa e getta del PC vecchio. Chi si mette in mezzo (man-in-the-middle) non passa.
- Dopo 3 codici sbagliati il PC vecchio chiude tutto.
- Solo rete di casa (indirizzi privati); il firewall si apre solo per Teleport e si richiude alla fine.
- I file arrivati vengono estratti in modo sicuro (niente percorsi fuori dalla home, niente file speciali).
- Nessun dato va su Internet.

## Installazione

| Sistema | Pacchetto |
|---|---|
| Debian, Ubuntu e derivate | `sudo apt install ./teleport-linux_1.1.0_all.deb` |
| Qualunque Linux, senza installare | `python3 -I teleport-linux.pyz` |
| Fedora, Arch e altri | AppImage e Flatpak in preparazione |

Requisiti: Python 3.11+, GTK 4, libadwaita, openssl, Avahi (per trovare il PC da solo).

## Compilare

```sh
./build.sh        # crea dist/teleport-linux_<versione>_all.deb e dist/teleport-linux.pyz
```

## Licenza

Codice: [GNU GPL 3.0 o successiva](LICENSE). Nome e logo di Teleport Linux, nome e mascotte Bucky: marchi di Arturo Project Studio, non coperti dalla licenza ([TRADEMARKS.md](TRADEMARKS.md)).

<img src="docs/arturo-project.png" alt="Arturo Project Studio" width="64"><br>
© 2026 Arturo Project Studio · [YouTube](https://www.youtube.com/@ArturoProjectStudio) · [Dona con PayPal](https://paypal.me/ArturoDelFuturo)
