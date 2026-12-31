# Teleport Linux 1.4.5

**IT** All'inizio del trasferimento parte il video del logo (senza audio), poi le icone dei file (documenti, foto, musica, video, cartelle) escono dal PC vecchio, girano nel vortice e arrivano nel PC nuovo, secondo il tipo di file che si sta copiando. Il pinguino ha due piedi. Macchine virtuali: quelle UEFI (disco + .fd) si registrano anche quando il firmware del PC nuovo è diverso; se manca ovmf non si tocca niente e «Aggiungi» lo installa. Le VM rimaste nella cartella «Macchine virtuali» (anche da versioni vecchie) si aggiungono a Virtual Machine Manager dalla pagina iniziale, senza rifare il trasferimento.
**EN** The transfer opens with the logo video (muted), then typed file icons (documents, photos, music, videos, folders) leave the old PC, turn in the swirl and land in the new one, matching the kind of file being copied. The penguin has two feet. Virtual machines: UEFI ones (disk + .fd) are registered even when the new PC's firmware differs; if ovmf is missing nothing is touched and "Add" installs it. VMs left in the "Virtual machines" folder (also from older versions) can be added to Virtual Machine Manager from the start page, without repeating the transfer.
**FR** Le transfert commence par la vidéo du logo (sans son), puis des icônes de fichiers (documents, photos, musique, vidéos, dossiers) quittent l'ancien PC, tournent dans le tourbillon et arrivent dans le nouveau, selon le type de fichier copié. Le pingouin a deux pieds. Machines virtuelles : celles en UEFI (disque + .fd) sont enregistrées même si le firmware du nouveau PC est différent ; si ovmf manque, rien n'est touché et « Ajouter » l'installe. Les VM restées dans le dossier « Machines virtuelles » (même d'anciennes versions) s'ajoutent à Virtual Machine Manager depuis la page d'accueil, sans refaire le transfert.

## 1.4.4

**IT** Torna l'animazione con il portale tra i due PC: il vortice del logo gira insieme ai file che passano dal PC vecchio al nuovo, il pinguino al centro sta fermo.
**EN** The portal animation between the two PCs is back: the logo's swirl turns with the files moving from the old PC to the new one, while the penguin in the middle stays still.
**FR** L'animation du portail entre les deux PC revient : le tourbillon du logo tourne avec les fichiers qui passent de l'ancien PC au nouveau, le pingouin au centre reste immobile.

## 1.4.3

**IT** Le macchine virtuali copiate compaiono subito in Virtual Machine Manager, anche quelle dell'utente, con il pulsante «Apri» nella pagina finale. Se il tipo di macchina del vecchio PC non c'è, si usa quello generico; la rete «default» viene accesa. Se una VM non si può registrare, la pagina finale dice perché; se mancava Virtual Machine Manager, «Aggiungi» lo installa e registra le VM.
**EN** Copied virtual machines show up in Virtual Machine Manager right away, user VMs too, with an "Open" button on the final page. Missing machine types fall back to the generic one and the "default" network is started. If a VM cannot be registered the final page says why; if Virtual Machine Manager was missing, "Add" installs it and registers the VMs.
**FR** Les machines virtuelles copiées apparaissent tout de suite dans Virtual Machine Manager, y compris celles de l'utilisateur, avec un bouton « Ouvrir » sur la page finale. Un type de machine absent est remplacé par le type générique et le réseau « default » est démarré. Si une VM ne peut pas être enregistrée, la page finale explique pourquoi ; si Virtual Machine Manager manquait, « Ajouter » l'installe et enregistre les VM.

## 1.4.2

**IT** Il giocoliere dell'animazione ora è proprio il pinguino del logo ufficiale di Teleport Linux.
**EN** The juggler in the transfer animation is now the penguin from the official Teleport Linux logo.
**FR** Le jongleur de l'animation est maintenant le pingouin du logo officiel de Teleport Linux.

## 1.4.1

**IT** Icona nuova con fondo chiaro: si vede bene anche su sfondi scuri (GNOME). Nuova animazione durante il trasferimento: un pinguino fa il giocoliere con i file, li prende dal PC vecchio e li lancia nel PC nuovo. Prima versione che arriva con l'aggiornamento automatico.
**EN** New icon with a light background, clearly visible on dark backgrounds too (GNOME). New transfer animation: a penguin juggles the files, taking them from the old PC and throwing them into the new one.
**FR** Nouvelle icône sur fond clair, bien visible aussi sur fond sombre (GNOME). Nouvelle animation pendant le transfert : un pingouin jongle avec les fichiers, les prend sur l'ancien PC et les lance dans le nouveau.

## 1.4.0

**IT**
- Aggiornamenti automatici da internet: Teleport controlla GitHub all'avvio, scarica la versione nuova, ne verifica la firma digitale e lo SHA-256 e chiede solo «Installa e riavvia» (password di amministratore). Mai durante un trasferimento.
- Aggiornamento tra i due PC in tutti e due i versi: anche se è il PC nuovo ad avere la versione più vecchia, si aggiorna dall'altro e si ricollega da solo.
- Questa versione va installata a mano una volta su ogni PC; dalle prossime si aggiorna da sola.
- Dalla 1.3.0: cavo di rete diretto, lingua automatica (italiano, francese, inglese per le altre).

**EN**
- Automatic updates from the internet: Teleport checks GitHub at startup, downloads the new version, verifies its digital signature and SHA-256, and only asks “Install and restart” (administrator password). Never during a transfer.
- PC-to-PC update in both directions: even when the new PC has the older version, it updates from the other one and reconnects by itself.
- Install this version by hand once on each PC; later versions update themselves.

**FR**
- Mises à jour automatiques depuis Internet : Teleport vérifie GitHub au démarrage, télécharge la nouvelle version, contrôle sa signature numérique et son SHA-256, puis demande seulement « Installer et redémarrer » (mot de passe administrateur). Jamais pendant un transfert.
- Mise à jour entre les deux PC dans les deux sens : même si c'est le nouveau PC qui a la version la plus ancienne, il se met à jour depuis l'autre et se reconnecte tout seul.
- Installez cette version à la main une fois sur chaque PC ; les suivantes se mettront à jour toutes seules.
