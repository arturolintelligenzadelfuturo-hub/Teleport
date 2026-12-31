"""Traduzioni di Teleport (italiano di base, inglese e francese)."""
import locale
import os

_L = (os.environ.get("LANGUAGE") or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
      or os.environ.get("LANG") or "").split(":")[0][:2].lower()
if not _L:
    try:
        _L = (locale.getlocale()[0] or "en")[:2].lower()
    except ValueError:
        _L = "en"

EN, FR = 0, 1
D = {
    "Porta file, app, impostazioni e reti Wi-Fi dal vecchio PC a questo, senza fili. Tieni i due PC accesi e collegati alla stessa rete.": (
        "Move files, apps, settings and Wi-Fi networks from your old PC to this one, wirelessly. Keep both PCs on and connected to the same network.",
        "Transférez fichiers, applis, réglages et réseaux Wi-Fi de l'ancien PC vers celui-ci, sans fil. Gardez les deux PC allumés et sur le même réseau."),
    "Questo è il PC NUOVO": ("This is the NEW PC", "Ceci est le NOUVEAU PC"),
    "Ricevi i dati": ("Receive data", "Recevoir les données"),
    "Questo è il PC VECCHIO": ("This is the OLD PC", "Ceci est l'ANCIEN PC"),
    "Invia i dati": ("Send data", "Envoyer les données"),
    "Il trasferimento è cifrato e parte solo con il codice mostrato sul PC vecchio. Finito il trasloco, la connessione si chiude da sola.": (
        "The transfer is encrypted and starts only with the code shown on the old PC. When it is done, the connection closes by itself.",
        "Le transfert est chiffré et ne démarre qu'avec le code affiché sur l'ancien PC. À la fin, la connexion se ferme toute seule."),
    "Sul PC nuovo apri Teleport, scegli\n«Questo è il PC NUOVO» e scrivi questo codice:": (
        "On the new PC open Teleport, choose\n“This is the NEW PC” and type this code:",
        "Sur le nouveau PC, ouvrez Teleport, choisissez\n« Ceci est le NOUVEAU PC » et tapez ce code :"),
    "In attesa del PC nuovo…": ("Waiting for the new PC…", "En attente du nouveau PC…"),
    "Questo PC si chiama «{nome}» · indirizzo {ind}": (
        "This PC is called “{nome}” · address {ind}", "Ce PC s'appelle « {nome} » · adresse {ind}"),
    "Preparo la connessione sicura…": ("Preparing the secure connection…", "Préparation de la connexion sécurisée…"),
    "Collegato a «{nome}». Sul PC nuovo scegli cosa portare.": (
        "Connected to “{nome}”. On the new PC choose what to bring.",
        "Connecté à « {nome} ». Sur le nouveau PC, choisissez quoi transférer."),
    "{a} di {b}": ("{a} of {b}", "{a} sur {b}"),
    "Invio in corso… non spegnere i PC.": ("Sending… don't turn off the PCs.", "Envoi en cours… n'éteignez pas les PC."),
    "Fatto! Tutto è arrivato sul PC nuovo.\nSu questo PC la connessione è chiusa.": (
        "Done! Everything arrived on the new PC.\nThe connection on this PC is closed.",
        "Terminé ! Tout est arrivé sur le nouveau PC.\nLa connexion sur ce PC est fermée."),
    "Cerco il PC vecchio…": ("Looking for the old PC…", "Recherche de l'ancien PC…"),
    "Sul PC vecchio apri Teleport e scegli «Questo è il PC VECCHIO».": (
        "On the old PC open Teleport and choose “This is the OLD PC”.",
        "Sur l'ancien PC, ouvrez Teleport et choisissez « Ceci est l'ANCIEN PC »."),
    "Cerca di nuovo": ("Search again", "Chercher à nouveau"),
    "Non lo trovi? Inserisci l'indirizzo a mano": ("Can't find it? Enter the address by hand", "Introuvable ? Saisissez l'adresse à la main"),
    "es. 192.168.1.20:41234": ("e.g. 192.168.1.20:41234", "ex. 192.168.1.20:41234"),
    "Continua": ("Continue", "Continuer"),
    "Ricerca in corso…": ("Searching…", "Recherche…"),
    "Nessun PC trovato": ("No PC found", "Aucun PC trouvé"),
    "Controlla che il PC vecchio mostri il codice e sia sulla stessa rete.": (
        "Check that the old PC shows the code and is on the same network.",
        "Vérifiez que l'ancien PC affiche le code et est sur le même réseau."),
    "Scrivi indirizzo e porta, come appare sul PC vecchio.": (
        "Type address and port, as shown on the old PC.", "Tapez l'adresse et le port, comme sur l'ancien PC."),
    "Scrivi il codice che vedi sullo schermo del PC vecchio:": (
        "Type the code you see on the old PC's screen:", "Tapez le code affiché sur l'écran de l'ancien PC :"),
    "Collega": ("Connect", "Connecter"),
    "Collegamento a «{nome}»": ("Connecting to “{nome}”", "Connexion à « {nome} »"),
    "I tuoi file": ("Your files", "Vos fichiers"),
    "App e browser": ("Apps and browsers", "Applis et navigateurs"),
    "Impostazioni e sicurezza": ("Settings and security", "Réglages et sécurité"),
    "Inizia il Teleport": ("Start Teleport", "Lancer le Teleport"),
    "Cosa porto da «{nome}»?": ("What should I bring from “{nome}”?", "Que dois-je transférer depuis « {nome} » ?"),
    "Dati riservati: viaggiano cifrati": ("Private data: sent encrypted", "Données privées : envoyées chiffrées"),
    "Da trasferire: {a} · spazio libero qui: {b}": ("To transfer: {a} · free space here: {b}", "À transférer : {a} · espace libre ici : {b}"),
    "Teleport in corso…": ("Teleport in progress…", "Teleport en cours…"),
    "Non spegnere i PC e non chiudere il coperchio.": ("Don't turn off the PCs or close the lid.", "N'éteignez pas les PC et ne fermez pas l'écran."),
    "Scegli almeno una cosa da portare.": ("Choose at least one thing to bring.", "Choisissez au moins un élément."),
    "Metto tutto al suo posto…": ("Putting everything in place…", "Je range tout à sa place…"),
    "App del vecchio PC": ("Apps from the old PC", "Applis de l'ancien PC"),
    "Installa": ("Install", "Installer"),
    "Da installare a mano": ("Install by hand", "À installer à la main"),
    "Chiudi": ("Close", "Fermer"),
    "Teleport completato!\nArrivati: {x}.": ("Teleport complete!\nArrived: {x}.", "Teleport terminé !\nArrivé : {x}."),
    "niente": ("nothing", "rien"),
    "{n} elementi non sicuri sono stati saltati.": ("{n} unsafe items were skipped.", "{n} éléments non sûrs ont été ignorés."),
    "{n} app da reinstallare": ("{n} apps to reinstall", "{n} applis à réinstaller"),
    "{n} non sono nei repository di Bucky Linux": ("{n} are not in the Bucky Linux repositories", "{n} ne sont pas dans les dépôts de Bucky Linux"),
    "Esci e rientra (o riavvia) per vedere tutte le impostazioni.": (
        "Log out and back in (or restart) to see all settings.", "Déconnectez-vous puis reconnectez-vous (ou redémarrez) pour voir tous les réglages."),
    "I file che c'erano già sono salvati in {p}.": ("Files that were already here are saved in {p}.", "Les fichiers déjà présents sont sauvegardés dans {p}."),
    "Installazione in corso… può volerci un po'.": ("Installing… this may take a while.", "Installation… cela peut prendre un moment."),
    "App installate.": ("Apps installed.", "Applis installées."),
    "Alcune app non si sono installate: riprova da Software.": (
        "Some apps did not install: try again from Software.", "Certaines applis ne se sont pas installées : réessayez depuis Logiciels."),
    # motore
    "Scrivania": ("Desktop", "Bureau"), "Documenti": ("Documents", "Documents"),
    "Scaricati": ("Downloads", "Téléchargements"), "Musica": ("Music", "Musique"),
    "Immagini": ("Pictures", "Images"), "Video": ("Videos", "Vidéos"),
    "Modelli": ("Templates", "Modèles"), "Pubblica": ("Public", "Public"),
    "{n} file": ("{n} files", "{n} fichiers"),
    "File nella cartella Home": ("Files in the Home folder", "Fichiers du dossier personnel"),
    "Impostazioni di GNOME": ("GNOME settings", "Réglages de GNOME"),
    "Sfondo, barra, tastiera, scorciatoie, aspetto": ("Wallpaper, dock, keyboard, shortcuts, appearance", "Fond d'écran, barre, clavier, raccourcis, apparence"),
    "Preferiti, cronologia, estensioni, accessi salvati": ("Bookmarks, history, extensions, saved logins", "Favoris, historique, extensions, identifiants"),
    "Thunderbird (posta)": ("Thunderbird (mail)", "Thunderbird (courriel)"),
    "Impostazioni delle app": ("App settings", "Réglages des applis"),
    "{n} app e programmi": ("{n} apps and programs", "{n} applis et programmes"),
    "Elenco delle app installate": ("List of installed apps", "Liste des applis installées"),
    "{a} pacchetti, {b} Flatpak: vengono reinstallati": ("{a} packages, {b} Flatpaks: they get reinstalled", "{a} paquets, {b} Flatpak : ils seront réinstallés"),
    "Reti Wi-Fi": ("Wi-Fi networks", "Réseaux Wi-Fi"),
    "{n} reti con le password": ("{n} networks with passwords", "{n} réseaux avec mots de passe"),
    "Chiavi e password": ("Keys and passwords", "Clés et mots de passe"),
    "Chiavi SSH e GPG, portachiavi GNOME": ("SSH and GPG keys, GNOME keyring", "Clés SSH et GPG, trousseau GNOME"),
    "Non riesco a creare la chiave di sicurezza (openssl).": ("Cannot create the security key (openssl).", "Impossible de créer la clé de sécurité (openssl)."),
    "La connessione si e' chiusa.": ("The connection was closed.", "La connexion s'est fermée."),
    "Apro il firewall solo per il Teleport: inserisci la password.": (
        "Opening the firewall just for Teleport: enter your password.", "J'ouvre le pare-feu juste pour le Teleport : saisissez le mot de passe."),
    "Senza la password il nuovo PC non puo' collegarsi.": ("Without the password the new PC cannot connect.", "Sans le mot de passe, le nouveau PC ne peut pas se connecter."),
    "Nessun PC si e' collegato in 15 minuti: ho chiuso.": ("No PC connected within 15 minutes: closed.", "Aucun PC connecté en 15 minutes : fermé."),
    "Codice sbagliato 3 volte: per sicurezza ho chiuso.": ("Wrong code 3 times: closed for safety.", "Code erroné 3 fois : fermé par sécurité."),
    "Trasferimento interrotto: {e}": ("Transfer interrupted: {e}", "Transfert interrompu : {e}"),
    "Non riesco a raggiungere il PC vecchio ({e}).": ("Cannot reach the old PC ({e}).", "Impossible de joindre l'ancien PC ({e})."),
    "Il codice non corrisponde. Controlla le lettere sullo schermo del PC vecchio.": (
        "The code does not match. Check the letters on the old PC's screen.", "Le code ne correspond pas. Vérifiez les lettres sur l'écran de l'ancien PC."),
    "Versione di Teleport diversa sui due PC: aggiorna tutti e due.": (
        "Different Teleport versions on the two PCs: update both.", "Versions de Teleport différentes : mettez les deux à jour."),
    "Il PC vecchio ha rifiutato il codice.": ("The old PC rejected the code.", "L'ancien PC a refusé le code."),
    "Spazio insufficiente: servono {a}, liberi {b}.": ("Not enough space: {a} needed, {b} free.", "Espace insuffisant : {a} nécessaires, {b} libres."),
    "Sistemo {x}...": ("Placing {x}...", "Je range {x}..."),
    "Applico le impostazioni di GNOME...": ("Applying GNOME settings...", "J'applique les réglages de GNOME..."),
    "Aggiungo le reti Wi-Fi...": ("Adding Wi-Fi networks...", "J'ajoute les réseaux Wi-Fi..."),
    "cartelle personali": ("personal folders", "dossiers personnels"),
    "file e impostazioni delle app": ("files and app settings", "fichiers et réglages des applis"),
    "impostazioni di GNOME": ("GNOME settings", "réglages de GNOME"),
    "{n} reti Wi-Fi": ("{n} Wi-Fi networks", "{n} réseaux Wi-Fi"),
    "Installo {n} app (serve la password)...": ("Installing {n} apps (password needed)...", "Installation de {n} applis (mot de passe requis)..."),
    "Installo {x}...": ("Installing {x}...", "Installation de {x}..."),
    "dal vecchio PC": ("from old PC", "de l'ancien PC"),
    "Servizi di rete non reinstallati": ("Network services not reinstalled", "Services réseau non réinstallés"),
    "Per sicurezza: installali a mano solo se ti servono": ("For safety: install them by hand only if you need them", "Par sécurité : installez-les à la main seulement si besoin"),
    "Macchine virtuali": ("Virtual machines", "Machines virtuelles"),
    "Possono essere molto grandi: scegli tu se portarle.": ("They can be very large: you choose whether to bring them.", "Elles peuvent être très volumineuses : à vous de choisir."),
    "Spazio insufficiente: togli qualcosa (servono almeno {c} in meno).": ("Not enough space: untick something (at least {c} less needed).", "Espace insuffisant : décochez quelque chose (au moins {c} de moins)."),
    "Accesa: spegnila sul PC vecchio e cerca di nuovo": ("Running: shut it down on the old PC and search again", "Allumée : éteignez-la sur l'ancien PC et cherchez à nouveau"),
    "Macchina virtuale · dischi: {n}": ("Virtual machine · disks: {n}", "Machine virtuelle · disques : {n}"),
    "Macchine VirtualBox: spegnile prima": ("VirtualBox machines: shut them down first", "Machines VirtualBox : éteignez-les d'abord"),
    "Per copiare la VM «{nome}» serve la password.": ("Copying the VM “{nome}” needs your password.", "Copier la VM « {nome} » demande le mot de passe."),
    "Non riesco a leggere il disco della VM «{nome}».": ("Cannot read the disk of VM “{nome}”.", "Impossible de lire le disque de la VM « {nome} »."),
    "{n} macchine virtuali": ("{n} virtual machines", "{n} machines virtuelles"),
    "{n} macchine virtuali salvate in «Macchine virtuali»": ("{n} virtual machines saved in “Virtual machines”", "{n} machines virtuelles enregistrées dans « Machines virtuelles »"),
    "Sistemo la VM «{nome}»...": ("Setting up VM “{nome}”...", "Je prépare la VM « {nome} »..."),
    "Macchina virtuale arrivata dal vecchio PC. Installa Virtual Machine Manager (virt-manager) e importa il disco, oppure usa: virsh define {x}": (
        "Virtual machine from the old PC. Install Virtual Machine Manager (virt-manager) and import the disk, or use: virsh define {x}",
        "Machine virtuelle de l'ancien PC. Installez Virtual Machine Manager (virt-manager) et importez le disque, ou utilisez : virsh define {x}"),
    # --- 1.0.5: Teleport portatile
    "Il PC vecchio ha preso Teleport. Lo cerco da solo…": (
        "The old PC got Teleport. Looking for it automatically…",
        "L'ancien PC a reçu Teleport. Je le cherche automatiquement…"),
    "Il PC vecchio non ha Teleport? Nessun problema": (
        "The old PC doesn't have Teleport? No problem",
        "L'ancien PC n'a pas Teleport ? Aucun problème"),
    "Prepara Teleport per il PC vecchio": ("Prepare Teleport for the old PC", "Préparer Teleport pour l'ancien PC"),
    "Se il PC nuovo non trova questo PC: sul PC nuovo apri «Inserisci l'indirizzo a mano» e scrivi:": (
        "If the new PC can't find this PC: on the new PC open “Enter the address by hand” and type:",
        "Si le nouveau PC ne trouve pas ce PC : sur le nouveau PC ouvrez « Saisissez l'adresse à la main » et tapez :"),
    "Non serve installarlo. Scegli un modo:": ("No need to install it. Pick one way:", "Inutile de l'installer. Choisissez une méthode :"),
    "Sul PC vecchio apri il browser e scrivi questo indirizzo:": (
        "On the old PC open the web browser and type this address:",
        "Sur l'ancien PC ouvrez le navigateur et tapez cette adresse :"),
    "Segui i 3 passi della pagina: comparirà un codice. Questo PC poi trova il vecchio da solo (oppure premi «Cerca di nuovo»).": (
        "Follow the 3 steps on that page: a code will appear. This PC then finds the old one by itself (or press “Search again”).",
        "Suivez les 3 étapes de la page : un code apparaîtra. Ce PC trouve ensuite l'ancien tout seul (ou appuyez sur « Chercher à nouveau »)."),
    "Per questa VM installa Teleport sul PC vecchio": (
        "For this VM, install Teleport on the old PC",
        "Pour cette VM, installez Teleport sur l'ancien PC"),
    "Teleport portatile non trovato su questo PC.": ("Portable Teleport not found on this PC.", "Teleport portable introuvable sur ce PC."),
    "Tre passi su questo PC (quello VECCHIO):": ("Three steps on this PC (the OLD one):", "Trois étapes sur ce PC (l'ANCIEN) :"),
    "Premi il pulsante per copiare il comando.": ("Press the button to copy the command.", "Appuyez sur le bouton pour copier la commande."),
    "Copia": ("Copy", "Copier"),
    "Apri il Terminale (cercalo tra le app), incolla con Ctrl+Maiusc+V e premi Invio.": (
        "Open the Terminal (look for it in your apps), paste with Ctrl+Shift+V and press Enter.",
        "Ouvrez le Terminal (cherchez-le dans les applis), collez avec Ctrl+Maj+V et appuyez sur Entrée."),
    "Compare un codice: scrivilo sul PC nuovo. Fatto!": (
        "A code appears: type it on the new PC. Done!",
        "Un code apparaît : tapez-le sur le nouveau PC. C'est tout !"),
    "Il comando controlla che il file sia arrivato intero (sha256) prima di avviarlo. Non installa niente: alla fine non resta nulla.": (
        "The command checks the file arrived complete (sha256) before starting it. It installs nothing and leaves nothing behind.",
        "La commande vérifie que le fichier est arrivé complet (sha256) avant de le lancer. Elle n'installe rien et ne laisse rien derrière elle."),
    "Il codice di controllo deve iniziare con {x}, come sul PC nuovo. Se la rete non è tua (ufficio, hotel), usa la chiavetta.": (
        "The check code must start with {x}, as shown on the new PC. If the network isn't yours (office, hotel), use the USB stick.",
        "Le code de contrôle doit commencer par {x}, comme sur le nouveau PC. Si le réseau n'est pas le vôtre (bureau, hôtel), utilisez la clé USB."),
    "Codice di controllo: {x}": ("Check code: {x}", "Code de contrôle : {x}"),
    "Senza la password il vecchio PC non puo' scaricare Teleport.": (
        "Without the password the old PC can't download Teleport.",
        "Sans le mot de passe, l'ancien PC ne peut pas télécharger Teleport."),
    "A) Il più semplice: questo PC lo passa al vecchio sulla rete di casa.": (
        "A) The easiest way: this PC hands it to the old one over your home network.",
        "A) Le plus simple : ce PC le transmet à l'ancien via le réseau de la maison."),
    "B) Con la chiavetta di Bucky Linux: se il PC vecchio la apre, nella cartella «teleport» il file LEGGIMI spiega come fare.": (
        "B) With the Bucky Linux USB stick: if the old PC opens it, the LEGGIMI file in the “teleport” folder explains what to do.",
        "B) Avec la clé USB Bucky Linux : si l'ancien PC l'ouvre, le fichier LEGGIMI du dossier « teleport » explique comment faire."),
    "cavo di rete": ("network cable", "câble réseau"),
    "Rete: {rete}. Il PC nuovo deve essere sulla stessa rete.": (
        "Network: {rete}. The new PC must be on the same network.",
        "Réseau : {rete}. Le nouveau PC doit être sur le même réseau."),
    "Questo PC è sulla rete {rete}: il PC vecchio deve essere sulla stessa rete (non quella «ospiti»).": (
        "This PC is on the network {rete}: the old PC must be on the same network (not the “guest” one).",
        "Ce PC est sur le réseau {rete} : l'ancien PC doit être sur le même réseau (pas le réseau « invités »)."),
    "Collega a questo indirizzo": ("Connect to this address", "Se connecter à cette adresse"),
    "Trovato! Clicca sul nome del tuo PC vecchio": ("Found it! Click the name of your old PC",
                                                   "Trouvé ! Cliquez sur le nom de votre ancien PC"),
    "Poi scrivi il codice che vedi sul PC vecchio.": ("Then type the code you see on the old PC.",
                                                      "Puis tapez le code affiché sur l'ancien PC."),
    "Clicca qui": ("Click here", "Cliquez ici"),
    "Maiuscole o minuscole vanno bene: il trattino si mette da solo.": (
        "Upper or lower case is fine: the dash is added for you.",
        "Majuscules ou minuscules, peu importe : le tiret s'ajoute tout seul."),
    "Già copiato la volta scorsa": ("Already copied last time", "Déjà copié la dernière fois"),
    "mancano {t}": ("{t} left", "reste {t}"),
    "Puoi copiare altro anche più tardi (per esempio le macchine virtuali): riapri Teleport sui due PC. Quello già copiato è segnato e non si ricopia.": (
        "You can copy more later too (for example virtual machines): open Teleport again on both PCs. What was already copied is marked and not copied again.",
        "Vous pouvez copier d'autres choses plus tard (par exemple les machines virtuelles) : rouvrez Teleport sur les deux PC. Ce qui a déjà été copié est indiqué et n'est pas recopié."),
    "Collegato: sul PC nuovo scegli cosa portare.": ("Connected: choose what to bring on the new PC.",
                                                     "Connecté : choisissez quoi transférer sur le nouveau PC."),
    "Copio le macchine virtuali… non spegnere i PC.": ("Copying the virtual machines… don't turn off the PCs.",
                                                      "Copie des machines virtuelles… n'éteignez pas les PC."),
    "Disco di macchina virtuale in {x}": ("Virtual machine disk in {x}", "Disque de machine virtuelle dans {x}"),
    "Le macchine virtuali di sistema non sono piu' disponibili: riapri Teleport.": (
        "The system virtual machines are no longer available: open Teleport again.",
        "Les machines virtuelles système ne sont plus disponibles : rouvrez Teleport."),
    "Macchina virtuale · dischi: {n} · {m} dischi speciali restano qui": (
        "Virtual machine · disks: {n} · {m} special disks stay here",
        "Machine virtuelle · disques : {n} · {m} disques spéciaux restent ici"),
    "Macchina virtuale · dischi: {n} · {x}": ("Virtual machine · disks: {n} · {x}",
                                             "Machine virtuelle · disques : {n} · {x}"),
    "Macchina virtuale · dischi: {n} · {x} · Windows: tieni pronta la chiave BitLocker": (
        "Virtual machine · disks: {n} · {x} · Windows: keep your BitLocker key at hand",
        "Machine virtuelle · disques : {n} · {x} · Windows : gardez votre clé BitLocker à portée de main"),
    "Macchine virtuali di sistema": ("System virtual machines", "Machines virtuelles système"),
    "Mostra": ("Show", "Afficher"),
    "Nessuna macchina virtuale di sistema su quel PC.": ("No system virtual machines on that PC.",
                                                         "Aucune machine virtuelle système sur ce PC."),
    "Non riesco a leggere le macchine virtuali di sistema (sono ancora spente?).": (
        "I can't read the system virtual machines (are they still off?).",
        "Impossible de lire les machines virtuelles système (sont-elles toujours éteintes ?)."),
    "Password annullata o non accettata: le macchine virtuali di sistema restano qui.": (
        "Password cancelled or not accepted: the system virtual machines stay here.",
        "Mot de passe annulé ou refusé : les machines virtuelles système restent ici."),
    "Per leggere le macchine virtuali serve la tua password (finestra di sistema).": (
        "Your password is needed to read the virtual machines (system window).",
        "Votre mot de passe est nécessaire pour lire les machines virtuelles (fenêtre système)."),
    "Per vederle serve la password del PC vecchio": ("The old PC's password is needed to see them",
                                                     "Le mot de passe de l'ancien PC est nécessaire pour les voir"),
    "Per vederle serve la password: comparirà sul PC VECCHIO.": (
        "A password is needed to see them: it will be asked on the OLD PC.",
        "Un mot de passe est nécessaire : il sera demandé sur l'ANCIEN PC."),
    "Riprova": ("Try again", "Réessayer"),
    "Sto copiando il disco della macchina virtuale «{x}»…": (
        "Copying the disk of the virtual machine “{x}”…", "Je copie le disque de la machine virtuelle « {x} »…"),
    "Comincio il teletrasporto…": ("Starting the teleport…", "Je commence le téléportage…"),
    "Sto copiando i tuoi file…": ("Copying your files…", "Je copie vos fichiers…"),
    "Più di metà fatta, continua così…": ("More than halfway there…", "Plus de la moitié, ça avance…"),
    "Quasi finito…": ("Almost done…", "Presque fini…"),
    "Ultimi ritocchi…": ("Final touches…", "Dernières retouches…"),
    "Non spegnere i PC.": ("Don't turn off the PCs.", "N'éteignez pas les PC."),
    "La VM «{nome}» c'e' gia' su questo PC: la metto in una cartella.": (
        "The VM “{nome}” already exists on this PC: I'm putting it in a folder.",
        "La VM « {nome} » existe déjà sur ce PC : je la mets dans un dossier."),
    "Il TPM della VM «{nome}» non e' stato installato: la metto in una cartella.": (
        "The TPM of the VM “{nome}” was not installed: I'm putting it in a folder.",
        "Le TPM de la VM « {nome} » n'a pas été installé : je la mets dans un dossier."),
    "La VM «{nome}» non si poteva leggere (accesa o disco mancante): saltata.": (
        "The VM “{nome}” could not be read (running or missing disk): skipped.",
        "La VM « {nome} » n'a pas pu être lue (allumée ou disque manquant) : ignorée."),
    "Password chiesta gia' 2 volte: le macchine virtuali di sistema restano qui. Potrai copiarle piu' tardi riaprendo Teleport.": (
        "Password already asked twice: the system virtual machines stay here. You can copy them later by opening Teleport again.",
        "Mot de passe déjà demandé 2 fois : les machines virtuelles système restent ici. Vous pourrez les copier plus tard en rouvrant Teleport."),
    "Il servizio delle macchine virtuali (libvirt) non risponde su questo PC.": (
        "The virtual machine service (libvirt) is not responding on this PC.",
        "Le service des machines virtuelles (libvirt) ne répond pas sur ce PC."),
    "La finestra può dire «python3»: è Teleport.": (
        "The window may say “python3”: that's Teleport.",
        "La fenêtre peut indiquer « python3 » : c'est Teleport."),
    "Non disponibili": ("Not available", "Non disponibles"),
    "Risposta inattesa dal PC vecchio.": ("Unexpected answer from the old PC.", "Réponse inattendue de l'ancien PC."),
    "Risposta non valida dall'aiutante delle VM.": ("Invalid answer from the VM helper.",
                                                    "Réponse non valide de l'assistant des VM."),
    "Scrivi la password sul PC vecchio…": ("Type the password on the old PC…", "Tapez le mot de passe sur l'ancien PC…"),
    "Su questo PC non posso leggere le macchine virtuali di sistema.": (
        "I can't read the system virtual machines on this PC.",
        "Impossible de lire les machines virtuelles système sur ce PC."),
    "Tastiera attiva: {x}. Se non è quella giusta premi Super+Spazio.": (
        "Active keyboard: {x}. If it's not the right one press Super+Space.",
        "Clavier actif : {x}. Si ce n'est pas le bon, appuyez sur Super+Espace."),
    "Il PC vecchio ha Windows o macOS? Arriverà in una prossima versione di Teleport.": (
        "Is the old PC on Windows or macOS? It's coming in a future version of Teleport.",
        "L'ancien PC est sous Windows ou macOS ? Ce sera possible dans une prochaine version de Teleport."),
    "portatile": ("laptop", "portable"),
    "PC fisso": ("desktop PC", "PC fixe"),
    # 1.0.13
    "Il PC nuovo non si è ricollegato entro un'ora: ho chiuso. Riapri Teleport sui due PC per continuare.": (
        "The new PC didn't reconnect within an hour: I closed. Reopen Teleport on both PCs to continue.",
        "Le nouveau PC ne s'est pas reconnecté en une heure : j'ai fermé. Rouvrez Teleport sur les deux PC pour continuer."),
    "Il PC vecchio non risponde da quasi un'ora. Controlla che sia acceso e sulla stessa rete, poi riapri Teleport sui due PC e riprova.": (
        "The old PC hasn't answered for almost an hour. Check that it is on and on the same network, then reopen Teleport on both PCs and try again.",
        "L'ancien PC ne répond plus depuis presque une heure. Vérifiez qu'il est allumé et sur le même réseau, puis rouvrez Teleport sur les deux PC et réessayez."),
    # 1.0.12
    "Seleziona tutto": ("Select all", "Tout sélectionner"),
    "Deseleziona tutto": ("Deselect all", "Tout désélectionner"),
    "Il PC vecchio ha una versione più vecchia di Teleport: lo aggiorno alla {v} e si ricollega da solo (meno di un minuto)…": (
        "The old PC has an older version of Teleport: I'm updating it to {v} and it will reconnect by itself (less than a minute)…",
        "L'ancien PC a une version plus ancienne de Teleport : je le mets à jour en {v} et il se reconnecte tout seul (moins d'une minute)…"),
    "Aggiornamento di Teleport non valido.": (
        "Invalid Teleport update.",
        "Mise à jour de Teleport non valide."),
    "Aggiornamento di Teleport rovinato durante il trasferimento.": (
        "The Teleport update was damaged during the transfer.",
        "La mise à jour de Teleport a été abîmée pendant le transfert."),
    "Non riesco a salvare l'aggiornamento di Teleport.": (
        "I can't save the Teleport update.",
        "Impossible d'enregistrer la mise à jour de Teleport."),
    "Versione di Teleport diversa sui due PC: aggiorna il PC nuovo (Software → Aggiornamenti) e riprova.": (
        "Different Teleport versions on the two PCs: update the new PC (Software → Updates) and try again.",
        "Versions de Teleport différentes sur les deux PC : mettez à jour le nouveau PC (Logiciels → Mises à jour) et réessayez."),
    "Il PC nuovo ha Teleport {v}: aggiorno questo PC…": (
        "The new PC has Teleport {v}: updating this PC…",
        "Le nouveau PC a Teleport {v} : je mets à jour ce PC…"),
    "Non riesco a far ripartire Teleport aggiornato: chiudilo e riaprilo sui due PC.": (
        "I can't restart the updated Teleport: close it and reopen it on both PCs.",
        "Impossible de relancer Teleport mis à jour : fermez-le et rouvrez-le sur les deux PC."),
    # 1.0.10
    'Registro: {p}': ('Log: {p}',
        'Journal : {p}'),
    'Teleport sta copiando i dati': ('Teleport is copying data',
        'Teleport copie les données'),
    'Cosa puoi fare:\n• Tieni i due PC accesi, vicini al router e sulla stessa rete Wi-Fi.\n• Riapri Teleport sui due PC e riprova.\n• Se si ferma ancora, manda il registro a chi ti aiuta.': ('What you can do:\n• Keep both PCs on, close to the router and on the same Wi-Fi network.\n• Reopen Teleport on both PCs and try again.\n• If it stops again, send the log to whoever is helping you.',
        "Que faire :\n• Gardez les deux PC allumés, près du routeur et sur le même réseau Wi-Fi.\n• Rouvrez Teleport sur les deux PC et réessayez.\n• Si cela s'arrête encore, envoyez le journal à la personne qui vous aide."),
    'Apri il registro': ('Open the log',
        'Ouvrir le journal'),
    'Ricomincia': ('Start over',
        'Recommencer'),
    'Tempo previsto: circa {t} ({rete}). Il PC non va in sospensione durante la copia.': ("Estimated time: about {t} ({rete}). The PC won't go to sleep during the copy.",
        'Durée prévue : environ {t} ({rete}). Le PC ne se met pas en veille pendant la copie.'),
    'Dove trovi le macchine virtuali': ('Where to find the virtual machines',
        'Où trouver les machines virtuelles'),
    'Il Teleport si è fermato': ('The Teleport has stopped',
        "Le Teleport s'est arrêté"),
    'Apri la cartella': ('Open the folder',
        'Ouvrir le dossier'),
    'Ricollegato a «{nome}»: riprendo da dove ero arrivato…': ('Reconnected to “{nome}”: resuming where I left off…',
        "Reconnecté à « {nome} » : je reprends là où j'en étais…"),
    'È in Virtual Machine Manager, pronta da avviare. Disco in {p}': ("It's in Virtual Machine Manager, ready to start. Disk in {p}",
        'Elle est dans Gestionnaire de machines virtuelles, prête à démarrer. Disque dans {p}'),
    'Apri Virtual Machine Manager': ('Open Virtual Machine Manager',
        'Ouvrir le Gestionnaire de machines virtuelles'),
    'È nella cartella {p} (leggi LEGGIMI.txt)': ("It's in the folder {p} (read LEGGIMI.txt)",
        'Elle est dans le dossier {p} (lisez LEGGIMI.txt)'),
    'Collegamento perso con il PC nuovo (Wi-Fi?). Aspetto che si ricolleghi da solo: lascia aperto Teleport su tutti e due i PC.': ('Connection to the new PC lost (Wi-Fi?). Waiting for it to reconnect by itself: keep Teleport open on both PCs.',
        "Connexion perdue avec le nouveau PC (Wi-Fi ?). J'attends qu'il se reconnecte tout seul : laissez Teleport ouvert sur les deux PC."),
    'Non riesco a leggere tutte le macchine virtuali di sistema.': ("I can't read all the system virtual machines.",
        'Impossible de lire toutes les machines virtuelles système.'),
    'Collegamento perso. Riprovo da solo e riprendo da dove ero arrivato… ({m} min rimasti)': ('Connection lost. Retrying by myself and resuming where I left off… ({m} min left)',
        "Connexion perdue. Je réessaie tout seul et je reprends là où j'en étais… ({m} min restantes)"),
    'Il PC vecchio non risponde più da 10 minuti. Controlla che sia acceso e sulla stessa rete, poi riapri Teleport sui due PC e riprova.': ("The old PC hasn't answered for 10 minutes. Check that it's on and on the same network, then reopen Teleport on both PCs and try again.",
        "L'ancien PC ne répond plus depuis 10 minutes. Vérifiez qu'il est allumé et sur le même réseau, puis rouvrez Teleport sur les deux PC et réessayez."),
    'Ricollegato! Riprendo da dove ero arrivato…': ('Reconnected! Resuming where I left off…',
        "Reconnecté ! Je reprends là où j'en étais…"),
    'Il disco della VM «{nome}» non è un formato sicuro (raw/qcow2 senza file collegati): la metto in una cartella.': ("The disk of VM “{nome}” is not a safe format (raw/qcow2 without linked files): I'm putting it in a folder.",
        "Le disque de la VM « {nome} » n'est pas dans un format sûr (raw/qcow2 sans fichiers liés) : je la mets dans un dossier."),
    'Teleport sul PC vecchio è stato chiuso o riaperto: ricomincia dal PC vecchio.': ('Teleport was closed or reopened on the old PC: start again from the old PC.',
        "Teleport a été fermé ou rouvert sur l'ancien PC : recommencez depuis l'ancien PC."),
    'Il PC nuovo non si è ricollegato in 15 minuti: ho chiuso. Riapri Teleport sui due PC per continuare.': ("The new PC didn't reconnect within 15 minutes: I closed. Reopen Teleport on both PCs to continue.",
        "Le nouveau PC ne s'est pas reconnecté en 15 minutes : j'ai fermé. Rouvrez Teleport sur les deux PC pour continuer."),
    'Il collegamento cade troppo spesso: avvicina i PC al router e riprova.': ('The connection drops too often: move the PCs closer to the router and try again.',
        'La connexion se coupe trop souvent : rapprochez les PC du routeur et réessayez.'),
    "Errore: {e}": ("Error: {e}", "Erreur : {e}"),
    "Risposta inattesa dal PC nuovo.": ("Unexpected answer from the new PC.", "Réponse inattendue du nouveau PC."),
    "Il codice ha 8 lettere e numeri: copialo dallo schermo del PC vecchio.": (
        "The code has 8 letters and numbers: copy it from the old PC's screen.",
        "Le code comporte 8 lettres et chiffres : recopiez-le depuis l'écran de l'ancien PC."),
    "Un file è cambiato durante la copia: lo rimando.": ("A file changed during the copy: sending it again.",
        "Un fichier a changé pendant la copie : je le renvoie."),
    "Errore interno di Teleport: guarda il registro.": ("Teleport internal error: see the log.",
        "Erreur interne de Teleport : consultez le journal."),
    'Annulla': ('Cancel', 'Annuler'),
    'B) Con una chiavetta: copia sul PC vecchio il file teleport-linux.pyz e avvialo con «python3 teleport-linux.pyz».': ('B) With a USB stick: copy teleport-linux.pyz to the old PC and start it with “python3 teleport-linux.pyz”.', "B) Avec une clé USB : copiez teleport-linux.pyz sur l'ancien PC et lancez-le avec « python3 teleport-linux.pyz »."),
    'Canale YouTube': ('YouTube channel', 'Chaîne YouTube'),
    'Crediti': ('Credits', 'Crédits'),
    'Aggiornamento installato: riapri Teleport quando hai finito.': ('Update installed: reopen Teleport when you are done.', 'Mise à jour installée : rouvrez Teleport quand vous avez terminé.'),
    'Il PC nuovo ha Teleport {v}: gli mando la versione {w}…': ('The new PC has Teleport {v}: sending it version {w}…', 'Le nouveau PC a Teleport {v} : je lui envoie la version {w}…'),
    'Il PC vecchio ha una versione più nuova di Teleport: aggiorno questo PC alla {v} e mi ricollego da solo…': ('The old PC has a newer version of Teleport: updating this PC to {v}, then reconnecting by itself…', "L'ancien PC a une version plus récente de Teleport : je mets ce PC à jour vers la {v} et je me reconnecte tout seul…"),
    'Installa e riavvia': ('Install and restart', 'Installer et redémarrer'),
    'È pronta la nuova versione {v} di Teleport.': ('Teleport version {v} is ready.', 'La nouvelle version {v} de Teleport est prête.'),
    'Installo la versione {v}…': ('Installing version {v}…', 'Installation de la version {v}…'),
    'Aggiornamento non installato. Riprova più tardi.': ('Update not installed. Try again later.', 'Mise à jour non installée. Réessayez plus tard.'),
    "La porta di rete via cavo di questo PC è già collegata alla rete di casa: usa la stessa rete per i due PC, oppure scollegala dal router e collega il cavo all'altro PC.": ("This PC's wired port is already connected to the home network: put both PCs on the same network, or unplug it from the router and connect the cable to the other PC.", "Le port réseau filaire de ce PC est déjà relié au réseau de la maison : mettez les deux PC sur le même réseau, ou débranchez-le du routeur et branchez le câble sur l'autre PC."),
    'Cavo di rete diretto': ('Direct network cable', 'Câble réseau direct'),
    'Più veloce: collega i due PC con un cavo di rete, senza router. Attivalo su tutti e due i PC.': ('Faster: connect the two PCs with a network cable, no router needed. Turn it on on both PCs.', 'Plus rapide : reliez les deux PC avec un câble réseau, sans routeur. Activez-le sur les deux PC.'),
    'Collegato via cavo: questo PC è {ip}.': ('Connected by cable: this PC is {ip}.', 'Connecté par câble : ce PC est {ip}.'),
    "Per il cavo diretto serve NetworkManager. Imposta a mano l'indirizzo {ip} (maschera 255.255.255.0, senza gateway) sulla scheda di rete via cavo.": ('The direct cable needs NetworkManager. Set the address {ip} by hand (mask 255.255.255.0, no gateway) on the wired network card.', "Le câble direct nécessite NetworkManager. Définissez à la main l'adresse {ip} (masque 255.255.255.0, sans passerelle) sur la carte réseau filaire."),
    'Questo PC non ha una porta di rete via cavo (o non è attiva).': ('This PC has no wired network port (or it is not active).', "Ce PC n'a pas de port réseau filaire (ou il n'est pas actif)."),
    'Non sento il cavo: collegalo bene ai due PC e riprova.': ('No cable detected: plug it firmly into both PCs and try again.', 'Câble non détecté : branchez-le bien sur les deux PC et réessayez.'),
    'Collega il cavo di rete tra i due PC…': ('Connect the network cable between the two PCs…', 'Branchez le câble réseau entre les deux PC…'),
    'Preparo il collegamento via cavo…': ('Setting up the cable connection…', 'Préparation de la connexion par câble…'),
    "Non riesco a preparare il cavo. Imposta a mano l'indirizzo {ip} (maschera 255.255.255.0, senza gateway) sulla scheda di rete via cavo.": ("I can't set up the cable. Set the address {ip} by hand (mask 255.255.255.0, no gateway) on the wired network card.", "Impossible de préparer le câble. Définissez à la main l'adresse {ip} (masque 255.255.255.0, sans passerelle) sur la carte réseau filaire."),
    "Non riesco ad attivare il cavo. Imposta a mano l'indirizzo {ip} (maschera 255.255.255.0, senza gateway) sulla scheda di rete via cavo.": ("I can't activate the cable. Set the address {ip} by hand (mask 255.255.255.0, no gateway) on the wired network card.", "Impossible d'activer le câble. Définissez à la main l'adresse {ip} (masque 255.255.255.0, sans passerelle) sur la carte réseau filaire."),
    'Sito web': ('Website', 'Site web'),
    'Social e link': ('Social and links', 'Réseaux et liens'),
    'PayPal · sostieni il progetto': ('PayPal · support the project', 'PayPal · soutenir le projet'),
    'Cartella sopra': ('Up one folder', 'Dossier parent'),
    'Cartella vuota': ('Empty folder', 'Dossier vide'),
    'Cifrata e protetta da intercettazioni': ('Encrypted and protected against eavesdropping', "Chiffré et protégé contre l'interception"),
    'Dona con PayPal': ('Donate with PayPal', 'Faire un don avec PayPal'),
    'Fatto': ('Done', 'Terminé'),
    'Il codice ha 6 cifre: copialo dallo schermo del PC vecchio.': ("The code has 6 digits: copy it from the old PC's screen.", "Le code comporte 6 chiffres : recopiez-le depuis l'écran de l'ancien PC."),
    'Leggo la cartella sul PC vecchio…': ('Reading the folder on the old PC…', "Lecture du dossier sur l'ancien PC…"),
    'Porta file, app e impostazioni dal vecchio PC al nuovo, senza fili.': ('Move files, apps and settings from your old PC to the new one, wirelessly.', "Transférez fichiers, applis et réglages de l'ancien PC vers le nouveau, sans fil."),
    'Scegli i file': ('Choose files', 'Choisir les fichiers'),
    'Se si blocca, riprende da solo': ('If it stalls, it resumes by itself', "S'il se bloque, il reprend tout seul"),
    'Software libero con licenza GNU GPL 3.0 o successiva: puoi usarlo, studiarlo, modificarlo e condividerlo. Il nome Teleport Linux e il logo sono di Arturo Project Studio e non sono coperti dalla licenza.': ('Free software under the GNU GPL 3.0 or later: you can use, study, change and share it. The Teleport Linux name and logo belong to Arturo Project Studio and are not covered by the license.', "Logiciel libre sous licence GNU GPL 3.0 ou ultérieure : vous pouvez l'utiliser, l'étudier, le modifier et le partager. Le nom Teleport Linux et le logo appartiennent à Arturo Project Studio et ne sont pas couverts par la licence."),
    'Software libero, licenza GPL 3.0': ('Free software, GPL 3.0 license', 'Logiciel libre, licence GPL 3.0'),
    "Sono 6 cifre: appena scrivi l'ultima, si collega da solo.": ('6 digits: as soon as you type the last one, it connects by itself.', '6 chiffres : dès que vous tapez le dernier, la connexion démarre toute seule.'),
    'Sospensione disattivata finché non finisce': ('Sleep is off until it finishes', "Mise en veille désactivée jusqu'à la fin"),
    'Ti è stato utile? Offrimi un caffè.': ('Was it useful? Buy me a coffee.', 'Ça vous a été utile ? Offrez-moi un café.'),
    'Trasferisci': ('Transfer', 'Transférer'),
    'Versione {v}': ('Version {v}', 'Version {v}'),
    '{a} di {b} scelti · {c}': ('{a} of {b} selected · {c}', '{a} sur {b} sélectionnés · {c}'),
    '{n} non sono nei repository di questo sistema': ("{n} are not in this system's repositories", '{n} ne sont pas dans les dépôts de ce système'),
}


def T(s, **kw):
    t = D.get(s)
    # italiano e francese se il sistema e' in quelle lingue, inglese per tutte le altre
    if t and _L == "fr":
        s = t[FR]
    elif t and _L != "it":
        s = t[EN]
    return s.format(**kw) if kw else s
