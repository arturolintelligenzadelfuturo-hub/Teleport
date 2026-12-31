"""Teleport - motore di trasferimento senza fili.

Copyright (C) 2026 Arturo Project Studio. Licenza GPL-3.0-or-later (vedi LICENSE).

Il PC VECCHIO invia (server TLS + annuncio mDNS), il PC NUOVO riceve (client).
Sicurezza:
  * chiave e certificato usa-e-getta, creati a ogni sessione;
  * il codice a schermo e' casuale (6 cifre) e non passa mai in rete: i due PC lo
    verificano con SPAKE2, legato al certificato TLS del PC vecchio. Chi ascolta o
    si mette in mezzo non puo' ricavarlo, e ogni prova sbagliata e' un tentativo:
    dopo 3 tentativi sbagliati il PC vecchio chiude tutto;
  * se il Wi-Fi cade, il PC nuovo si ricollega (stesso codice) e riprende da dove
    era arrivato; un file a meta' riprende solo se sul PC vecchio non e' cambiato;
  * una sola sessione: finito il trasferimento il PC vecchio chiude la porta,
    toglie l'annuncio mDNS e l'eventuale regola del firewall;
  * il PC nuovo estrae con il filtro "data" di tarfile (niente percorsi fuori
    dalla cartella, niente file speciali, niente permessi setuid).
"""
import base64
import hashlib
import hmac
import getpass
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import stat
import subprocess
import tarfile
import tempfile
import threading
import time
import zlib

from tr import D, T

VERSION = 3  # 2: codice con SPAKE2 e ripresa; 3: scelta dei singoli file
# Versione del programma (uguale al pacchetto .deb). Dalla 1.0.12 i due PC se la dicono
# dopo il codice: se il PC vecchio ha una versione piu' vecchia, prende quella nuova dal
# PC nuovo e riparte da solo (stesso codice, stessa porta).
VERSIONE_APP = "1.4.5"
MAX_AGGIORNAMENTO = 50 * 1024 * 1024
SERVICE = "_teleport-linux._tcp"
LIB = os.path.dirname(os.path.abspath(__file__))
MAX_TENTATIVI = 3
INATTIVITA = 15 * 60  # il PC vecchio aspetta il primo collegamento 15 minuti (dopo una caduta: ATTESA_RIPRESA)
# Wi-Fi caduto a meta' copia (es. un disco di VM da 60 GB): il PC vecchio aspetta un'ora,
# il PC nuovo riprova per 55 minuti, cosi' quando torna la rete trova ancora il vecchio.
ATTESA_RIPRESA = 60 * 60

# Cartelle della home che non si copiano mai
ESCLUDI_HOME = {
    ".cache", ".local/share/Trash", ".local/share/flatpak", ".var/app/*/cache",
    ".local/share/teleport-linux", ".local/share/bucky-teleport", ".config/dconf", ".config/monitors.xml",
    ".config/pulse", ".local/state/wireplumber", ".config/gnome-initial-setup-done",
    ".local/share/gvfs-metadata", ".local/share/recently-used.xbel",
    ".local/share/libvirt/images", ".local/share/gnome-boxes/images", ".config/libvirt",
    ".config/VirtualBox",
    ".local/share/tracker", ".local/share/baloo", ".thumbnails", ".dbus",
    ".gvfs", ".pki/nssdb/cert9.db-journal",
}
ESCLUDI_NOMI = {"Cache", "cache", "Code Cache", "GPUCache", "ShaderCache",
                "GrShaderCache", "Service Worker", "CacheStorage", "SingletonLock",
                "SingletonSocket", "SingletonCookie", "lock", ".parentlock"}

BROWSER = {
    "brave": ("Brave", [".config/BraveSoftware"]),
    "chromium": ("Chromium", [".config/chromium"]),
    "chrome": ("Google Chrome", [".config/google-chrome"]),
    "firefox": ("Firefox", [".mozilla"]),
    "thunderbird": ("Thunderbird (posta)", [".thunderbird"]),
}
CHIAVI = [".ssh", ".gnupg", ".local/share/keyrings"]
XDG = ["DESKTOP", "DOCUMENTS", "DOWNLOAD", "MUSIC", "PICTURES", "VIDEOS",
       "TEMPLATES", "PUBLICSHARE"]
XDG_NOMI = {"DESKTOP": "Scrivania", "DOCUMENTS": "Documenti", "DOWNLOAD": "Scaricati",
            "MUSIC": "Musica", "PICTURES": "Immagini", "VIDEOS": "Video",
            "TEMPLATES": "Modelli", "PUBLICSHARE": "Pubblica"}

# Servizi di rete: non si reinstallano da soli (aprirebbero porte sul PC nuovo)
PKG_SERVER = ("openssh-server", "apache2", "nginx", "lighttpd", "samba", "vsftpd", "proftpd",
              "pure-ftpd", "postfix", "exim4", "sendmail", "dovecot", "rpcbind",
              "nfs-kernel-server", "xrdp", "x11vnc", "tigervnc-standalone-server",
              "tightvncserver", "telnetd", "inetutils-telnetd", "mariadb-server", "mysql-server",
              "postgresql", "docker", "containerd", "podman", "cockpit", "bind9", "dnsmasq",
              "squid", "tor", "i2p", "transmission-daemon", "minidlna", "snmpd", "openvpn-as",
              "wireguard-tools-server", "nginx-", "php-fpm", "redis-server", "mongodb",
              "rsync-daemon", "tftpd", "atftpd", "ollama", "rustdesk-server", "jellyfin",
              "plexmediaserver", "nextcloud", "syncthing")

# Pacchetti legati all'hardware o al sistema: non si reinstallano
PKG_NO = ("linux-image", "linux-headers", "linux-modules", "firmware-", "intel-microcode",
          "amd64-microcode", "grub", "shim", "nvidia", "xserver-xorg-video",
          "live-", "calamares", "efibootmgr", "os-prober", "initramfs", "dracut",
          "systemd-boot", "cryptsetup")


class Errore(Exception):
    pass


class Caduta(Errore):
    """La connessione si e' interrotta (Wi-Fi caduto, PC sospeso): si puo' riprendere."""


class RiavvioRicevente(Errore):
    """Il PC nuovo (questo) aveva una versione piu' vecchia: ha ricevuto quella del PC vecchio
    e deve ripartire con lei, poi si ricollega da solo con lo stesso codice."""

    def __init__(self, percorso, versione):
        super().__init__(versione)
        self.percorso, self.versione = percorso, versione


class CodiceDiverso(Errore):
    """Il PC vecchio ha un altro codice (Teleport riaperto): la ripresa non e' possibile."""


_LOG_LOCK = threading.Lock()


def registro(msg):
    """Registro per capire cosa e' successo: ~/.local/share/teleport-linux/teleport.log.
    Solo eventi (niente codici, password o contenuti dei file); al massimo 1 MB + 1 MB."""
    try:
        with _LOG_LOCK:
            d = os.path.join(home(), ".local/share/teleport-linux")
            os.makedirs(d, mode=0o700, exist_ok=True)
            p = os.path.join(d, "teleport.log")
            try:
                if os.lstat(p).st_size > 1024 * 1024:
                    os.replace(p, p + ".1")
            except FileNotFoundError:
                pass
            fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                riga = " ".join(str(msg).split())[:2000]
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + riga + "\n")
    except OSError:
        pass


def file_registro():
    return os.path.join(home(), ".local/share/teleport-linux/teleport.log")


def tieni_viva(sock):
    """Keepalive TCP: se il Wi-Fi cade ce ne accorgiamo in meno di un minuto."""
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        for nome, v in (("TCP_KEEPIDLE", 15), ("TCP_KEEPINTVL", 5), ("TCP_KEEPCNT", 6)):
            if hasattr(socket, nome):
                sock.setsockopt(socket.IPPROTO_TCP, getattr(socket, nome), v)
    except OSError:
        pass


class Sveglio:
    """Tiene sveglio il PC durante il Teleport (anche col coperchio chiuso) con systemd-inhibit:
    vale con qualunque finestra (GTK 4, GTK 3, terminale). Senza systemd-inhibit non fa niente.
    In piu', per tutta la copia: profilo energetico «prestazioni» (power-profiles-daemon,
    tenuto solo finche' Teleport e' aperto) e, se Teleport e' installato, Wi-Fi senza
    risparmio energetico (rimesso com'era alla fine). Nessuna impostazione salvata cambia."""

    def __init__(self):
        self.p = None
        self.wifi = []  # schede Wi-Fi a cui abbiamo tolto il risparmio energetico
        self.lock = threading.Lock()

    def _tieni(self, comando):
        try:
            self.p.append(subprocess.Popen(
                comando + ["tail", f"--pid={os.getpid()}", "-f", "/dev/null"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        except (OSError, subprocess.SubprocessError):
            pass

    def su(self):
        if self.p is not None:
            return
        self.p = []
        if shutil.which("systemd-inhibit"):
            # il coperchio a parte: se il sistema non lo concede, il resto vale lo stesso
            for cosa in ("sleep:idle", "handle-lid-switch"):
                # finisce da solo quando Teleport si chiude (anche di colpo): tail --pid
                self._tieni(["systemd-inhibit", "--what=" + cosa, "--who=Teleport",
                             "--why=" + T("Teleport sta copiando i dati"), "--mode=block"])
        if shutil.which("powerprofilesctl"):
            # niente «risparmio energetico» durante la copia (vale finche' Teleport e' aperto)
            self._tieni(["powerprofilesctl", "launch", "--profile", "performance",
                         "--reason", "Teleport", "--appid", "teleport-linux", "--"])
        threading.Thread(target=self._wifi_su, daemon=True).start()

    def _wifi_su(self):
        aiuto = aiutante_installato("wifi-sveglio")
        if not (aiuto and shutil.which("pkexec")):
            return
        try:
            schede = sorted(d for d in os.listdir("/sys/class/net")
                            if os.path.isdir(f"/sys/class/net/{d}/wireless"))
        except OSError:
            return
        for d in schede:
            r = run(["pkexec", aiuto, "spegni", d], timeout=30)
            if r and r.returncode == 0:
                with self.lock:
                    if self.p is not None:
                        era = "era:on" in (r.stdout or "")
                        guardia = None
                        if era:
                            # se Teleport si chiude di colpo, il risparmio torna da solo
                            try:
                                guardia = subprocess.Popen(
                                    ["/bin/sh", "-c", 'tail --pid="$1" -f /dev/null; exec pkexec "$2" accendi "$3"',
                                     "wifi-sveglio", str(os.getpid()), aiuto, d],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
                            except (OSError, subprocess.SubprocessError):
                                guardia = None
                        self.wifi.append((d, era, guardia))
                        registro(f"Wi-Fi {d}: risparmio energetico spento per la copia")
                        continue
                # copia gia' finita mentre lo spegnevo: lo rimetto subito com'era
                if "era:on" in (r.stdout or ""):
                    run(["pkexec", aiuto, "accendi", d], timeout=30)
                continue

    def giu(self):
        with self.lock:
            ps, self.p = self.p or [], None
            schede, self.wifi = self.wifi, []
        for p in ps:
            p.terminate()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        for _d, _era, guardia in schede:
            if guardia:
                try:
                    os.killpg(guardia.pid, 15)  # chiusura normale: lo rimetto io qui sotto
                    guardia.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
        accendi = [d for d, era_acceso, _g in schede if era_acceso]
        if accendi:
            aiuto = aiutante_installato("wifi-sveglio")
            threading.Thread(target=lambda: [run(["pkexec", aiuto, "accendi", d], timeout=30)
                                             for d in accendi], daemon=False).start()


ATTESA_DATI = 120       # secondi senza dati durante la copia = collegamento perso
RIPROVA_PER = 55 * 60   # il PC nuovo riprova a collegarsi per 55 minuti (il vecchio aspetta 60)


# ---------------------------------------------------------------- utilita'
def home():
    return os.path.expanduser("~")


def nome_pc():
    return socket.gethostname()


# ------------------------------------------------------------ cavo diretto
# I due PC collegati con un cavo di rete, senza router: nessuno da' gli indirizzi, quindi
# Teleport aggiunge un profilo di rete TEMPORANEO (save no: sparisce anche al riavvio del PC),
# solo per questo utente, senza gateway (internet resta sul Wi-Fi). Alla fine lo cancella e
# riattiva il profilo che c'era sulla scheda. I profili dell'utente non si modificano mai.
# Un guardiano staccato lo cancella comunque se Teleport muore senza poterlo fare.
CAVO_NOME = "teleport-linux-cavo"
# due reti: se una e' gia' usata da questo PC (es. la rete di casa) si usa l'altra
CAVO_RETI = (("192.168.77.0/24", {"nuovo": "192.168.77.1", "vecchio": "192.168.77.2"}),
             ("10.177.77.0/24", {"nuovo": "10.177.77.1", "vecchio": "10.177.77.2"}))
_cavo = {"ip": None, "uuid": None, "prima": None, "gen": 0}
_cavo_lock = threading.Lock()


class Annullato(Exception):
    pass


def cavo_richiesta():
    """Ogni accensione/spegnimento chiede un nuovo turno: le operazioni vecchie ancora in corso
    non toccano piu' niente (niente gare tra thread)."""
    _cavo["gen"] += 1
    return _cavo["gen"]


def _nmcli(*args, timeout=20):
    return run(["nmcli", *args], timeout=timeout)


def _ipv4_della_scheda(scheda):
    r = run(["ip", "-4", "-o", "addr", "show", "dev", scheda], timeout=5)
    return re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", r.stdout) if r and r.returncode == 0 else []


def _schede_cavo():
    """Schede di rete via cavo gestite da NetworkManager: [(nome, cavo_inserito, gia_in_rete)]."""
    r = _nmcli("-t", "-f", "DEVICE,TYPE,STATE", "device", timeout=10)
    if not r or r.returncode != 0:
        return []
    schede = []
    for riga in r.stdout.splitlines():
        p = riga.split(":")
        if len(p) >= 3 and p[1] == "ethernet" and p[2] != "unmanaged" and re.fullmatch(r"[\w.-]{1,15}", p[0]):
            try:
                with open(f"/sys/class/net/{p[0]}/carrier") as f:
                    dentro = f.read().strip() == "1"
            except OSError:
                dentro = False
            # gia' in rete: ha un indirizzo che non e' del cavo diretto (es. cavo verso il router)
            in_rete = any(not _nel_cavo(x) and not x.startswith("169.254.") for x in _ipv4_della_scheda(p[0]))
            schede.append((p[0], dentro, in_rete))
    return schede


def _uuid_cavo():
    r = _nmcli("-t", "-f", "UUID,NAME", "connection", "show", timeout=10)
    if not r or r.returncode != 0:
        return []
    return [x.split(":", 1)[0] for x in r.stdout.splitlines() if x.split(":", 1)[-1] == CAVO_NOME]


def cavo_presente():
    """Il nostro profilo temporaneo c'e' ancora (es. dopo un riavvio per aggiornamento)?"""
    return bool(_uuid_cavo())


def cavo_ip():
    """Indirizzo di questo PC sul cavo diretto, se attivo."""
    if _cavo["ip"] is None:
        u = _uuid_cavo()
        ip = ""
        if u:
            r = _nmcli("-g", "ipv4.addresses", "connection", "show", "uuid", u[0], timeout=10)
            prima = (r.stdout.strip().split(",")[0].split("/")[0].strip() if r and r.returncode == 0 else "")
            ip = prima if _nel_cavo(prima) else ""
            _cavo["uuid"] = u[0]
        _cavo["ip"] = ip
    return _cavo["ip"] or None


def ip_invio():
    """Indirizzo da mostrare sul PC vecchio: quello del cavo, se attivo."""
    return cavo_ip() or ip_locale()


def _reti_occupate():
    """Reti gia' usate da questo PC (indirizzi e rotte), escluso il nostro profilo."""
    import ipaddress
    occ = []
    r = run(["ip", "-4", "-o", "route", "show"], timeout=5)
    for riga in (r.stdout.splitlines() if r and r.returncode == 0 else []):
        x = riga.split()[0]
        if x != "default":
            try:
                occ.append(ipaddress.ip_network(x, strict=False))
            except ValueError:
                pass
    return occ


def _guardiano(uuid):
    """Processo staccato: quando Teleport muore (anche male) cancella il profilo del cavo.
    Dopo un aggiornamento il PID resta lo stesso (execv), quindi il cavo resta attivo."""
    nmcli = shutil.which("nmcli")
    if not nmcli or not re.fullmatch(r"[0-9a-f-]{36}", uuid):
        return
    script = 'while kill -0 "$1" 2>/dev/null; do sleep 2; done; "$2" connection delete uuid "$3" >/dev/null 2>&1'
    try:
        subprocess.Popen(["/bin/sh", "-c", script, "teleport-guardiano", str(os.getpid()), nmcli, uuid],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass


def _a_mano(ip):
    return T("Non riesco a preparare il cavo. Imposta a mano l'indirizzo {ip} "
             "(maschera 255.255.255.0, senza gateway) sulla scheda di rete via cavo.", ip=ip)


def cavo_su(ruolo, turno, stato=lambda s: None, attesa=90):
    """Prepara il cavo diretto per il PC «nuovo» o «vecchio». Aspetta che il cavo sia inserito.
    Restituisce l'indirizzo di questo PC; Errore se non riesce, Annullato se nel frattempo
    l'utente ha spento l'interruttore."""
    import ipaddress
    import pwd
    if ruolo not in ("nuovo", "vecchio"):
        raise Errore("ruolo")
    if not shutil.which("nmcli"):
        raise Errore(T("Per il cavo diretto serve NetworkManager. Imposta a mano l'indirizzo {ip} "
                       "(maschera 255.255.255.0, senza gateway) sulla scheda di rete via cavo.",
                       ip=CAVO_RETI[0][1][ruolo]))
    fine = time.monotonic() + attesa
    while True:
        if turno != _cavo["gen"]:
            raise Annullato()
        schede = _schede_cavo()
        libere = [n for n, c, rete in schede if c and not rete]
        if libere:
            break
        if not schede:
            raise Errore(T("Questo PC non ha una porta di rete via cavo (o non è attiva)."))
        if time.monotonic() > fine:
            if any(c for _n, c, _r in schede):
                raise Errore(T("La porta di rete via cavo di questo PC è già collegata alla rete di casa: "
                               "usa la stessa rete per i due PC, oppure scollegala dal router e collega il cavo all'altro PC."))
            raise Errore(T("Non sento il cavo: collegalo bene ai due PC e riprova."))
        stato(T("Collega il cavo di rete tra i due PC…"))
        time.sleep(1)
    scheda = libere[0]
    with _cavo_lock:
        if turno != _cavo["gen"]:
            raise Annullato()
        stato(T("Preparo il collegamento via cavo…"))
        _cavo_togli()  # un profilo rimasto da prima
        occ = _reti_occupate()
        indirizzi = [f"{ipm[ruolo]}/24" for rete, ipm in CAVO_RETI
                     if not any(ipaddress.ip_network(rete).overlaps(o) for o in occ)]
        if not indirizzi:
            raise Errore(_a_mano(CAVO_RETI[0][1][ruolo]))
        r = _nmcli("-t", "-f", "UUID,DEVICE", "connection", "show", "--active", timeout=10)
        prima = [x.split(":", 1)[0] for x in (r.stdout.splitlines() if r and r.returncode == 0 else [])
                 if x.split(":", 1)[-1] == scheda]
        utente = pwd.getpwuid(os.getuid()).pw_name
        r = _nmcli("connection", "add", "save", "no", "type", "ethernet", "con-name", CAVO_NOME,
                   "ifname", scheda, "connection.autoconnect", "no", "connection.permissions", f"user:{utente}",
                   "ipv4.method", "manual", "ipv4.addresses", ",".join(indirizzi), "ipv4.never-default", "yes",
                   "ipv6.method", "ignore", timeout=30)
        uuid = re.search(r"\(([0-9a-f-]{36})\)", r.stdout or "") if r and r.returncode == 0 else None
        if not uuid:
            registro(f"cavo: add non riuscito: {(r.stderr if r else '').strip()[:200]}")
            raise Errore(_a_mano(indirizzi[0].split("/")[0]))
        _cavo.update(uuid=uuid.group(1), prima=prima[0] if prima else None)
        _guardiano(_cavo["uuid"])
        r = _nmcli("connection", "up", "uuid", _cavo["uuid"], "ifname", scheda, timeout=40)
        if not r or r.returncode != 0:
            registro(f"cavo: up non riuscito: {(r.stderr if r else '').strip()[:200]}")
            _cavo_togli()
            raise Errore(_a_mano(indirizzi[0].split("/")[0]))
        if turno != _cavo["gen"]:  # spento mentre si attivava
            _cavo_togli()
            raise Annullato()
        _cavo["ip"] = indirizzi[0].split("/")[0]
        registro(f"cavo: attivo su {scheda} come {', '.join(indirizzi)}")
        return _cavo["ip"]


def _cavo_togli():
    """(con il lock) cancella il nostro profilo e riattiva quello di prima sulla scheda."""
    for u in set(_uuid_cavo() + ([_cavo["uuid"]] if _cavo["uuid"] else [])):
        _nmcli("connection", "delete", "uuid", u, timeout=30)
        registro("cavo: profilo temporaneo tolto")
    prima, _cavo["prima"] = _cavo["prima"], None
    if prima and re.fullmatch(r"[0-9a-f-]{36}", prima):
        # in sottofondo: se la scheda non ha rete (cavo diretto) non deve far aspettare nessuno
        try:
            subprocess.Popen(["nmcli", "connection", "up", "uuid", prima], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass
    _cavo.update(ip=None, uuid=None)


def cavo_giu(turno=None):
    """Toglie il profilo temporaneo del cavo: la rete torna com'era. Sicuro da chiamare sempre.
    Con un turno vecchio (l'utente ha gia' riacceso) non fa niente."""
    if not shutil.which("nmcli"):
        return
    with _cavo_lock:
        if turno is not None and turno != _cavo["gen"]:
            return
        _cavo_togli()


def in_continua():
    """Ripartito dopo un aggiornamento (il cavo, se c'era, va tenuto)."""
    import sys
    return bool(_CONTINUA) or "--continua" in sys.argv or "--ricevi-continua" in sys.argv


def ip_locale():
    """Indirizzo di questo PC sulla rete di casa (nessun pacchetto inviato)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.255.255", 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def nome_rete():
    """Nome della rete a cui e' collegato questo PC (Wi-Fi o cavo), per confrontarla
    con quella dell'altro PC. Solo lettura locale tramite NetworkManager."""
    r = run(["nmcli", "-t", "-f", "TYPE,NAME", "connection", "show", "--active"], timeout=5)
    if not r or r.returncode != 0:
        return ""
    cavo = ""
    for riga in r.stdout.splitlines():
        tipo, _, nome = riga.partition(":")
        nome = nome.replace("\\:", ":").strip()
        if tipo.endswith("wireless") and nome:
            return nome
        if tipo.endswith("ethernet") and not cavo:
            cavo = T("cavo di rete")
    return cavo


def stima_velocita():
    """Velocita' utile stimata (byte/s) dal collegamento di questo PC, e la sua descrizione.
    Il Wi-Fi rende circa il 40% della velocita' di collegamento. (None, "") se non si sa."""
    r = run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device"], timeout=5)
    if not r or r.returncode != 0:
        return None, ""
    for riga in r.stdout.splitlines():
        parti = riga.split(":")
        if len(parti) < 3 or not parti[2].startswith("connected") or "externally" in parti[2]:
            continue
        dev, tipo = parti[0], parti[1]
        if tipo == "ethernet":
            try:
                with open(f"/sys/class/net/{os.path.basename(dev)}/speed") as f:
                    mbit = int(f.read().strip())
            except (OSError, ValueError):
                continue
            if mbit > 0:
                return mbit * 1e6 / 8 * 0.9, f"{mbit} Mbit/s"
        elif tipo == "wifi":
            w = run(["nmcli", "-t", "-f", "IN-USE,RATE", "device", "wifi", "list", "ifname", dev,
                     "--rescan", "no"], timeout=8)
            for x in (w.stdout.splitlines() if w and w.returncode == 0 else []):
                if x.startswith("*:"):
                    m = re.search(r"(\d+)", x[2:])
                    if m and int(m.group(1)) > 0:
                        mbit = int(m.group(1))
                        return mbit * 1e6 / 8 * 0.4, f"Wi-Fi {mbit} Mbit/s"
    return None, ""


def durata(secondi):
    secondi = int(max(secondi, 60))
    m = (secondi + 59) // 60
    h, m = divmod(m, 60)
    return f"{h} h {m} min" if h else f"{m} min"


def descrivi_rete():
    """Es. «Casa-WiFi» (192.168.5.x): il nome e l'inizio dell'indirizzo."""
    ip = ip_locale()
    pref = ip.rsplit(".", 1)[0] + ".x" if ip.count(".") == 3 and ip != "127.0.0.1" else ""
    nome = nome_rete()
    if nome and pref:
        return f"«{nome}» ({pref})"
    return f"«{nome}»" if nome else pref


def run(cmd, timeout=60, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)
    except (OSError, subprocess.SubprocessError):
        return None


def xdg_dir(chiave, h=None):
    h = h or home()
    r = run(["xdg-user-dir", chiave], timeout=5)
    if r and r.returncode == 0:
        p = r.stdout.strip()
        if p and p != h and p.startswith(h + "/"):
            return p
    return None


# Dischi di VM e file NVRAM nella home: viaggiano solo come «Macchine virtuali», non dentro
# le cartelle (cosi' non si copiano due volte e il totale dello spazio e' giusto)
FILE_VM = set()


def escluso(rel):
    if rel in ESCLUDI_HOME or rel in FILE_VM:
        return True
    parti = rel.split("/")
    if parti[-1] in ESCLUDI_NOMI:
        return True
    if len(parti) >= 4 and parti[0] == ".var" and parti[1] == "app" and parti[3] == "cache":
        return True
    return False


def dimensione(path, base):
    """Byte e numero di file sotto path (stessa logica dell'invio)."""
    tot, n = 0, 0
    if os.path.isfile(path) and not os.path.islink(path):
        return os.path.getsize(path), 1
    for radice, dirs, files in os.walk(path):
        rel_r = os.path.relpath(radice, base)
        dirs[:] = [d for d in dirs if not escluso(os.path.normpath(os.path.join(rel_r, d)))
                   and not os.path.islink(os.path.join(radice, d))]
        for f in files:
            p = os.path.join(radice, f)
            if escluso(os.path.normpath(os.path.join(rel_r, f))):
                continue
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if os.path.islink(p) or not os.path.isfile(p):
                n += 1
                continue
            tot += st.st_size
            n += 1
    return tot, n


def umano(b):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024 or u == "TB":
            return (f"{b:.0f} {u}" if u == "B" else f"{b:.1f} {u}").replace(".", ",")
        b /= 1024


# ---------------------------------------------------------------- inventario
def _K(chiave, **kw):
    """Testo da tradurre sul PC NUOVO, nella sua lingua."""
    return {"k": chiave, "a": kw}


def testo(x):
    if isinstance(x, dict):
        chiave = str(x.get("k", ""))[:200]
        if chiave not in D:
            return chiave  # testo sconosciuto: mostrato com'e', senza format
        a = {k: v for k, v in dict(x.get("a", {})).items() if isinstance(v, (int, str))}
        try:
            return T(str(x.get("k", "")), **a)
        except (KeyError, IndexError, ValueError):
            return str(x.get("k", ""))
    return str(x)


def inventario(h=None):
    """Cosa c'e' da trasferire su questo PC (il vecchio)."""
    h = h or home()
    voci = []
    usati = set()
    FILE_VM.clear()
    vm_utente = elenco_vm()
    noti = set()
    for vm in vm_utente:
        for p in vm["dischi"] + ([vm["nvram"]] if vm.get("nvram") else []):
            noti.add(p)
            if p.startswith(h + "/"):
                FILE_VM.add(os.path.relpath(p, h))
    sparsi = dischi_sparsi(h, noti)
    for rel, vicini, _b in sparsi:
        FILE_VM.add(rel)
        FILE_VM.update(vicini)
    for k in XDG:
        p = xdg_dir(k, h)
        if p and os.path.isdir(p):
            rel = os.path.relpath(p, h)
            usati.add(rel)
            b, n = dimensione(p, h)
            voci.append({"id": "xdg:" + k, "gruppo": "file", "titolo": _K(XDG_NOMI.get(k, k)),
                         "sotto": _K("{n} file", n=n), "byte": b, "percorsi": [rel]})
    for e in sorted(os.listdir(h)):
        p = os.path.join(h, e)
        if e.startswith(".") or e in usati or os.path.islink(p):
            continue
        if os.path.isdir(p):
            b, n = dimensione(p, h)
            if e == VBOX:
                voci.append({"id": "dir:" + e, "gruppo": "vm", "titolo": "VirtualBox",
                             "sotto": _K("Macchine VirtualBox: spegnile prima"), "byte": b,
                             "percorsi": [e, ".config/VirtualBox"], "predefinito": False})
                continue
            voci.append({"id": "dir:" + e, "gruppo": "file", "titolo": e,
                         "sotto": _K("{n} file", n=n), "byte": b, "percorsi": [e]})
    sciolti = [e for e in os.listdir(h) if not e.startswith(".")
               and os.path.isfile(os.path.join(h, e)) and not os.path.islink(os.path.join(h, e))]
    if sciolti:
        b = sum(os.path.getsize(os.path.join(h, e)) for e in sciolti)
        voci.append({"id": "sciolti", "gruppo": "file", "titolo": _K("File nella cartella Home"),
                     "sotto": _K("{n} file", n=len(sciolti)), "byte": b, "percorsi": sorted(sciolti)})

    voci.append({"id": "impostazioni", "gruppo": "sistema", "titolo": _K("Impostazioni di GNOME"),
                 "sotto": _K("Sfondo, barra, tastiera, scorciatoie, aspetto"), "byte": 0,
                 "percorsi": []})

    for k, (titolo, rels) in BROWSER.items():
        presenti = [r for r in rels if os.path.isdir(os.path.join(h, r))]
        if presenti:
            b = sum(dimensione(os.path.join(h, r), h)[0] for r in presenti)
            voci.append({"id": "browser:" + k, "gruppo": "app", "titolo": _K(titolo),
                         "sotto": _K("Preferiti, cronologia, estensioni, accessi salvati"),
                         "byte": b, "percorsi": presenti})

    conf = []
    vietati = set(r for _, rs in BROWSER.values() for r in rs) | set(CHIAVI)
    for base in (".config", ".local/share", ".var/app"):
        bp = os.path.join(h, base)
        if not os.path.isdir(bp):
            continue
        for e in sorted(os.listdir(bp)):
            rel = os.path.normpath(os.path.join(base, e))
            if rel in vietati or escluso(rel) or os.path.islink(os.path.join(h, rel)):
                continue
            conf.append(rel)
    for e in sorted(os.listdir(h)):
        rel = e
        if (e.startswith(".") and e not in (".cache", ".config", ".local", ".var", ".ssh",
                                            ".gnupg", ".mozilla", ".thunderbird", ".pki",
                                            ".dbus", ".gvfs", ".thumbnails")
                and not os.path.islink(os.path.join(h, e))):
            conf.append(rel)
    if conf:
        b = sum(dimensione(os.path.join(h, r), h)[0] for r in conf)
        voci.append({"id": "appconfig", "gruppo": "app", "titolo": _K("Impostazioni delle app"),
                     "sotto": _K("{n} app e programmi", n=len(conf)), "byte": b, "percorsi": conf})

    apt, flat = app_installate()
    if apt or flat:
        voci.append({"id": "app", "gruppo": "app", "titolo": _K("Elenco delle app installate"),
                     "sotto": _K("{a} pacchetti, {b} Flatpak: vengono reinstallati", a=len(apt), b=len(flat)),
                     "byte": 0, "percorsi": []})

    wifi = reti_wifi(segreti=False)
    if wifi:
        voci.append({"id": "wifi", "gruppo": "sistema", "titolo": _K("Reti Wi-Fi"),
                     "sotto": _K("{n} reti con le password", n=len(wifi)), "byte": 0, "percorsi": []})

    for vm in vm_utente:
        voci.append(voce_vm(vm))
    if libvirt_sistema_presente() and shutil.which("virsh") and comando_vm_sistema():
        voci.append({"id": "vmsys", "gruppo": "vm", "titolo": _K("Macchine virtuali di sistema"),
                     "sotto": _K("Per vederle serve la password del PC vecchio"), "byte": 0,
                     "percorsi": [], "predefinito": False, "bloccato": True, "chiedi": True})
    for rel, vicini, b in sparsi:
        voci.append({"id": "vmfile:" + rel, "gruppo": "vm", "titolo": os.path.basename(rel),
                     "sotto": _K("Disco di macchina virtuale in {x}", x=os.path.dirname(rel) or "~"),
                     "byte": b, "percorsi": [rel] + vicini, "predefinito": False,
                     "dischi": [os.path.join(h, rel)]})
    chiavi = [r for r in CHIAVI if os.path.isdir(os.path.join(h, r))]
    if chiavi:
        b = sum(dimensione(os.path.join(h, r), h)[0] for r in chiavi)
        voci.append({"id": "chiavi", "gruppo": "sistema", "titolo": _K("Chiavi e password"),
                     "sotto": _K("Chiavi SSH e GPG, portachiavi GNOME"), "byte": b,
                     "percorsi": chiavi, "delicato": True})
    return voci


def app_installate():
    apt = []
    r = run(["apt-mark", "showmanual"], timeout=60)
    if r and r.returncode == 0:
        apt = sorted(p for p in r.stdout.split() if not p.startswith(PKG_NO))
    flat = []
    r = run(["flatpak", "list", "--app", "--columns=application,origin"], timeout=60)
    if r and r.returncode == 0:
        for riga in r.stdout.splitlines():
            parti = riga.split("\t")
            if parti and parti[0]:
                flat.append({"id": parti[0], "origine": parti[1] if len(parti) > 1 else "flathub"})
    return apt, flat


def reti_wifi(segreti=True):
    r = run(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"], timeout=20)
    if not r or r.returncode != 0:
        return []
    reti = []
    for riga in r.stdout.splitlines():
        nome, _, tipo = riga.rpartition(":")
        nome = nome.replace("\\:", ":")
        if tipo != "802-11-wireless" or not nome:
            continue
        rete = {"nome": nome}
        if segreti:
            q = run(["nmcli", "-s", "-g",
                     "802-11-wireless.ssid,802-11-wireless-security.key-mgmt,"
                     "802-11-wireless-security.psk", "connection", "show", "id", nome],
                    timeout=20)
            if q and q.returncode == 0:
                v = q.stdout.splitlines() + ["", "", ""]
                rete.update(ssid=v[0] or nome, key_mgmt=v[1], psk=v[2])
        reti.append(rete)
    return reti


# ---------------------------------------------------------------- macchine virtuali
URI = {"system": "qemu:///system", "session": "qemu:///session"}
VBOX = "VirtualBox VMs"


def _virsh(uri, *args, timeout=60, **kw):
    if not shutil.which("virsh"):
        return None
    kw.setdefault("env", dict(os.environ, LC_ALL="C", LANG="C"))  # stato VM sempre in inglese
    return run(["virsh", "-q", "-c", URI[uri]] + list(args), timeout=timeout, **kw)


def dischi_vm(xml):
    import xml.etree.ElementTree as ET
    try:
        radice = ET.fromstring(xml)
    except ET.ParseError:
        return []
    out = []
    for d in radice.findall("./devices/disk"):
        if d.get("device", "disk") != "disk" or d.get("type", "file") != "file":
            continue
        s = d.find("source")
        if s is not None and s.get("file"):
            out.append(s.get("file"))
    return out


def elenco_vm():
    """VM dell'utente (qemu:///session): si leggono senza password."""
    if not shutil.which("virsh") or "elenco" not in vmh():
        return []
    swtpm = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home(), ".config"),
                         "libvirt", "qemu", "swtpm")
    out = vmh()["elenco"](URI["session"], swtpm) or []
    for v in out:
        v["uri"] = "session"
    return out


def voce_vm(vm):
    """La riga «Macchine virtuali» per una VM (sistema o utente)."""
    nome = vm["nome"]
    if not vm.get("os") and nome.lower().startswith("win"):
        vm = dict(vm, os="Windows")
    extra = " + ".join(x for x, c in (("UEFI", vm.get("nvram")), ("TPM", vm.get("tpm"))) if c)
    n = len(vm["dischi"])
    if vm["acceso"]:
        sotto = _K("Accesa: spegnila sul PC vecchio e cerca di nuovo")
    elif vm.get("saltati"):
        sotto = _K("Macchina virtuale · dischi: {n} · {m} dischi speciali restano qui",
                   n=n, m=len(vm["saltati"]))
    elif "windows" in (vm.get("os") or "").lower() and vm.get("tpm"):
        sotto = _K("Macchina virtuale · dischi: {n} · {x} · Windows: tieni pronta la chiave BitLocker",
                   n=n, x=extra)
    elif extra:
        sotto = _K("Macchina virtuale · dischi: {n} · {x}", n=n, x=extra)
    else:
        sotto = _K("Macchina virtuale · dischi: {n}", n=n)
    titolo = nome + (f" ({vm['os']})" if vm.get("os") else "")
    return {"id": f"vm:{vm['uri']}:{nome}", "gruppo": "vm", "titolo": titolo, "sotto": sotto,
            "byte": vm["byte"], "percorsi": [], "predefinito": False, "bloccato": vm["acceso"],
            "dischi": list(vm["dischi"]), "windows": "windows" in (vm.get("os") or "").lower()}


def dconf_dump():
    r = run(["dconf", "dump", "/"], timeout=30)
    return r.stdout if r and r.returncode == 0 else ""


# ---------------------------------------------------------------- TLS e codice
def crea_certificato(cartella):
    chiave = os.path.join(cartella, "k.pem")
    cert = os.path.join(cartella, "c.pem")
    r = run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
             "-nodes", "-keyout", chiave, "-out", cert, "-days", "1",
             "-subj", "/CN=teleport-linux"], timeout=30)
    if not r or r.returncode != 0:
        raise Errore(T("Non riesco a creare la chiave di sicurezza (openssl)."))
    os.chmod(chiave, 0o600)
    return cert, chiave


CIFRE_CODICE = 6


def genera_codice():
    """Codice di 6 cifre a caso, mostrato solo sullo schermo del PC vecchio.
    Basta: con SPAKE2 non si puo' indovinare fuori linea e dopo 3 prove sbagliate
    il PC vecchio chiude (3 possibilita' su un milione)."""
    return "".join(secrets.choice("0123456789") for _ in range(CIFRE_CODICE))


def normalizza_codice(c):
    return "".join(ch for ch in str(c) if ch in "0123456789")[:CIFRE_CODICE]


def codice_valido(c):
    return len(normalizza_codice(c)) == CIFRE_CODICE and len("".join(ch for ch in str(c) if ch.isalnum())) == CIFRE_CODICE


# SPAKE2 sul gruppo ffdhe2048 (RFC 7919, primo sicuro p = 2q + 1): chi si collega non puo'
# provare codici "fuori linea"; ogni collegamento sbagliato e' un solo tentativo (massimo 3).
_P = int(
    "FFFFFFFFFFFFFFFFADF85458A2BB4A9AAFDC5620273D3CF1D8B9C583CE2D3695"
    "A9E13641146433FBCC939DCE249B3EF97D2FE363630C75D8F681B202AEC4617A"
    "D3DF1ED5D5FD65612433F51F5F066ED0856365553DED1AF3B557135E7F57C935"
    "984F0C70E0E68B77E2A689DAF3EFE8721DF158A136ADE73530ACCA4F483A797A"
    "BC0AB182B324FB61D108A94BB2C8E3FBB96ADAB760D7F4681D4F42A3DE394DF4"
    "AE56EDE76372BB190B07A7C8EE0A6D709E02FCE1CDF7E2ECC03404CD28342F61"
    "9172FE9CE98583FF8E4F1232EEF28183C3FE3B1B4C6FAD733BB5FCBC2EC22005"
    "C58EF1837D1683B2C6F34A26C1B2EFFA886B423861285C97FFFFFFFFFFFFFFFF", 16)
_Q = (_P - 1) // 2
_G = 4  # 2^2: genera il sottogruppo di ordine q


def _nel_gruppo(etichetta):
    """Elemento del sottogruppo di ordine q di cui nessuno conosce il logaritmo."""
    x, i = b"", 0
    while len(x) < 256 + 32:
        x += hashlib.sha512(b"bucky-teleport SPAKE2 " + etichetta + i.to_bytes(4, "big")).digest()
        i += 1
    return pow(int.from_bytes(x, "big") % _P, 2, _P)


_M = _nel_gruppo(b"M")
_N = _nel_gruppo(b"N")


def _b(n):
    return n.to_bytes(256, "big")


def _elemento(h):
    """Numero ricevuto dall'altro PC: deve stare nel sottogruppo giusto."""
    if not isinstance(h, str) or not 1 <= len(h) <= 520:
        raise ValueError("elemento non valido")
    z = int(h, 16)
    if not 1 < z < _P - 1 or pow(z, _Q, _P) != 1:
        raise ValueError("elemento non valido")
    return z


class Spake:
    """lato "A" = PC nuovo (chi scrive il codice), "B" = PC vecchio (chi lo mostra)."""

    def __init__(self, codice, lato):
        self.lato = lato
        self.w = int.from_bytes(hashlib.sha256(b"bucky-teleport w\0" + codice.encode()).digest(),
                                "big") % _Q or 1
        self.x = secrets.randbelow(_Q - 1) + 1
        self.pub = pow(_G, self.x, _P) * pow(_M if lato == "A" else _N, self.w, _P) % _P

    def esadecimale(self):
        return format(self.pub, "x")

    def conferme(self, altro_hex, der):
        """Chiavi di conferma (A, B), legate anche al certificato TLS del PC vecchio:
        chi si mette in mezzo con un altro certificato non passa."""
        altro = _elemento(altro_hex)
        base = _N if self.lato == "A" else _M
        k = pow(altro * pow(base, -self.w, _P) % _P, self.x, _P)
        if k in (0, 1):
            raise ValueError("chiave non valida")
        X, Y = (self.pub, altro) if self.lato == "A" else (altro, self.pub)
        parti = (b"bucky-teleport-2", bytes(der), _b(X), _b(Y), _b(k), _b(self.w))
        h = hashlib.sha256(b"".join(len(v).to_bytes(8, "big") + v for v in parti)).digest()
        return (hmac.new(h, b"conferma A", hashlib.sha256).hexdigest(),
                hmac.new(h, b"conferma B", hashlib.sha256).hexdigest())


def manda(f, obj):
    f.write((json.dumps(obj) + "\n").encode())
    f.flush()


def ricevi(f, limite=4 * 1024 * 1024):
    try:
        riga = f.readline(limite)
    except (OSError, ValueError) as e:
        raise Caduta(T("La connessione si e' chiusa.")) from e
    if not riga:
        raise Caduta(T("La connessione si e' chiusa."))
    m = json.loads(riga)
    if not isinstance(m, dict):
        raise ValueError("messaggio non valido")
    return m


# ---------------------------------------------------------------- firewall
def firewall_attivo():
    r = run(["systemctl", "is-active", "ufw"], timeout=5)
    return bool(r and r.stdout.strip() == "active" and shutil.which("pkexec"))


# ---------------------------------------------------------------- distributore (PC nuovo)
NOME_PYZ = "teleport-linux.pyz"


def _sorgente_aiutante(nome):
    """Codice di un aiutante: dal pacchetto installato o dal file .pyz di Teleport portatile."""
    p = os.path.join(LIB, nome)
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return p, f.read()
    if os.path.isfile(LIB):
        try:
            import zipfile
            with zipfile.ZipFile(LIB) as z:
                return None, z.read(nome).decode("utf-8")
        except (OSError, KeyError, ValueError):
            pass
    return None, None


_VMH = None


def vmh():
    """Funzioni comuni per leggere le VM (lo stesso codice dell'aiutante vm-sistema)."""
    global _VMH
    if _VMH is None:
        _, codice = _sorgente_aiutante("vm-sistema")
        ns = {"__name__": "bucky_vm"}
        if codice:
            exec(compile(codice, "vm-sistema", "exec"), ns)  # noqa: S102 - codice di Teleport stesso
        _VMH = ns
    return _VMH


def comando_vm_sistema():
    """Comando pkexec per elencare e leggere le VM di sistema con UNA sola password.
    Con Teleport portatile il codice passa a python3 come argomento (non da un file
    temporaneo che si potrebbe cambiare nel frattempo). None se non e' possibile."""
    if not shutil.which("pkexec"):
        return None
    p, codice = _sorgente_aiutante("vm-sistema")
    if p:
        return ["pkexec", p]
    if codice and os.path.isfile("/usr/bin/python3"):
        return ["pkexec", "/usr/bin/python3", "-I", "-c", codice]
    return None


def libvirt_sistema_presente():
    return any(os.path.exists(p) for p in ("/run/libvirt/libvirt-sock", "/run/libvirt/virtqemud-sock",
                                            "/var/run/libvirt/libvirt-sock"))


ESTENSIONI_VM = (".qcow2", ".vdi", ".vmdk", ".vhdx", ".vhd")


def dischi_sparsi(h, gia):
    """Dischi di VM nella home non legati a libvirt (es. VM avviate a mano con qemu)."""
    out = []
    for radice, dirs, files in os.walk(h):
        rel_r = os.path.relpath(radice, h)
        prof = 0 if rel_r == "." else rel_r.count("/") + 1
        dirs[:] = [d for d in dirs if not d.startswith(".") and prof < 5
                   and not os.path.islink(os.path.join(radice, d))]
        for f in files:
            if not f.lower().endswith(ESTENSIONI_VM):
                continue
            p = os.path.join(radice, f)
            if p in gia or os.path.islink(p):
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            if st.st_size < 50 * 1024 * 1024:
                continue  # dischi vuoti o di prova
            radice_nome = f.rsplit(".", 1)[0]
            vicini = sorted(x for x in files if x != f and x.lower().endswith(".fd")
                            and x.startswith(radice_nome))
            out.append((os.path.relpath(p, h), [os.path.normpath(os.path.join(rel_r, x)) for x in vicini],
                        st.st_size + sum(os.path.getsize(os.path.join(radice, x)) for x in vicini)))
    return sorted(out)


def sorgente_tastiera():
    """Nome della tastiera attiva se e' diversa dalla prima configurata (es. giapponese)."""
    r = run(["gsettings", "get", "org.gnome.desktop.input-sources", "mru-sources"], timeout=5)
    r2 = run(["gsettings", "get", "org.gnome.desktop.input-sources", "sources"], timeout=5)
    if not r or not r2 or r.returncode or r2.returncode:
        return ""
    import ast
    try:
        mru = ast.literal_eval(r.stdout.strip().replace("@a(ss) ", ""))
        src = ast.literal_eval(r2.stdout.strip().replace("@a(ss) ", ""))
    except (ValueError, SyntaxError):
        return ""
    if mru and src and tuple(mru[0]) != tuple(src[0]):
        return str(mru[0][1])
    if mru and mru[0][0] == "ibus":
        return str(mru[0][1])
    return ""


def utente_in_gruppo(nome):
    try:
        import grp
        g = grp.getgrnam(nome)
    except (KeyError, ImportError):
        return False
    return g.gr_gid in os.getgroups()


def _file_copiati():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(home(), ".local", "share")
    return os.path.join(base, "teleport-linux", "copiati.json")


def gia_copiati(nome_vecchio):
    """Voci gia' portate da questo PC vecchio in un Teleport precedente."""
    try:
        with open(_file_copiati(), encoding="utf-8") as f:
            d = json.load(f)
        v = d.get(str(nome_vecchio), [])
        return {x for x in v if isinstance(x, str)}
    except (OSError, ValueError, AttributeError):
        return set()


def segna_copiati(nome_vecchio, ids):
    p = _file_copiati()
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = {}
    d[str(nome_vecchio)[:64]] = sorted(set(d.get(str(nome_vecchio)[:64], [])) | set(ids))
    try:
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        tmp = p + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, p)
    except OSError:
        pass


def file_portatile():
    for p in (os.path.join(LIB, "teleport-linux-portatile.pyz"),):
        if os.path.isfile(p):
            return p
    return None


# ---------------------------------------------------------------- aggiornamento tra i due PC
def versione(s):
    """'1.0.12' -> (1, 0, 12); None se non e' una versione valida."""
    if not isinstance(s, str) or not re.fullmatch(r"\d{1,4}\.\d{1,4}\.\d{1,4}", s):
        return None
    return tuple(int(x) for x in s.split("."))


# ------------------------------------------------------------ aggiornamento da internet
# Una volta all'avvio Teleport legge releases/ULTIMA.json dal repository pubblico (solo HTTPS,
# nessun dato inviato), ne controlla la firma con la chiave pubblica installata, scarica il
# .deb, ne controlla lo SHA-256 e lo prepara. Lo installa solo quando l'utente preme il
# pulsante (serve la password di amministratore) e mai durante un trasferimento.
URL_ULTIMA = "https://raw.githubusercontent.com/arturolintelligenzadelfuturo-hub/Teleport/main/releases/ULTIMA.json"
URL_BASE = "https://raw.githubusercontent.com/arturolintelligenzadelfuturo-hub/Teleport/main/"
CHIAVE_AGGIORNAMENTI = os.path.join(LIB, "chiave-aggiornamenti.pem")


def _scarica_https(url, limite, dest=None):
    import urllib.request
    if not url.startswith("https://"):
        raise Errore("solo https")
    req = urllib.request.Request(url, headers={"User-Agent": f"teleport-linux/{VERSIONE_APP}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        if not r.geturl().startswith("https://"):
            raise Errore("rediretto fuori da https")
        if dest is None:
            dati = r.read(limite + 1)
            if len(dati) > limite:
                raise Errore("troppo grande")
            return dati
        h, n = hashlib.sha256(), 0
        with open(dest, "wb") as f:
            while (blocco := r.read(1 << 16)):
                n += len(blocco)
                if n > limite:
                    raise Errore("troppo grande")
                h.update(blocco)
                f.write(blocco)
        return h.hexdigest()


def firma_valida(dati_file, firma_file, chiave=None):
    chiave = chiave or CHIAVE_AGGIORNAMENTI
    if not os.path.isfile(chiave):
        return False  # senza chiave nessun aggiornamento: la firma e' obbligatoria
    r = run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", chiave, "-rawin",
             "-in", dati_file, "-sigfile", firma_file], timeout=20)
    return bool(r and r.returncode == 0)


def aggiornamento_possibile():
    """Solo il pacchetto installato si aggiorna da internet (non il Teleport portatile)."""
    return (os.path.realpath(LIB) == "/usr/lib/teleport-linux" and not os.environ.get("TELEPORT_NO_AGGIORNA")
            and os.path.isfile("/usr/lib/teleport-linux/aggiorna-teleport"))


def cerca_aggiornamento():
    """Se c'e' una versione piu' nuova, la scarica e la controlla. Restituisce
    {"versione", "deb", "json", "firma", "note"} oppure None. Mai eccezioni: senza internet
    Teleport va avanti come sempre."""
    try:
        cartella = os.path.join(os.path.expanduser("~"), ".cache", "teleport-linux", "aggiornamento")
        os.makedirs(cartella, mode=0o700, exist_ok=True)
        js, sig = os.path.join(cartella, "ULTIMA.json"), os.path.join(cartella, "ULTIMA.json.sig")
        with open(js, "wb") as f:
            f.write(_scarica_https(URL_ULTIMA, 64 * 1024))
        try:
            with open(sig, "wb") as f:
                f.write(_scarica_https(URL_ULTIMA + ".sig", 4096))
        except Exception:  # noqa: BLE001 - senza firma: va bene solo se non c'e' la chiave
            open(sig, "wb").close()
        ok = firma_valida(js, sig)
        if not ok:
            registro("aggiornamento: firma non valida, ignorato")
            return None
        with open(js) as f:
            d = json.load(f)
        v, deb, sha = d.get("versione"), d.get("deb", ""), d.get("sha256", "")
        if versione(v) is None or not versione(VERSIONE_APP) or versione(v) <= versione(VERSIONE_APP):
            return None
        if deb != f"releases/{v}/teleport-linux_{v}_all.deb" \
                or not re.fullmatch(r"[0-9a-f]{64}", sha):
            registro("aggiornamento: ULTIMA.json non valido")
            return None
        dest = os.path.join(cartella, os.path.basename(deb))
        for vecchio in os.listdir(cartella):  # niente .deb vecchi lasciati in giro
            if vecchio.endswith(".deb") and vecchio != os.path.basename(deb):
                os.unlink(os.path.join(cartella, vecchio))

        def sha_file(x):
            h = hashlib.sha256()
            with open(x, "rb") as fh:
                while (b := fh.read(1 << 20)):
                    h.update(b)
            return h.hexdigest()
        gia = os.path.isfile(dest) and sha_file(dest) == sha
        if not gia and _scarica_https(URL_BASE + deb, 200 * 1024 * 1024, dest) != sha:
            os.unlink(dest)
            registro("aggiornamento: SHA-256 diverso, scartato")
            return None
        note = d.get("note") if isinstance(d.get("note"), dict) else {}
        registro(f"aggiornamento: pronta la versione {v}")
        return {"versione": v, "deb": dest, "json": js, "firma": sig,
                "note": {k: _pulito(str(x), 300) for k, x in note.items() if k in ("it", "en", "fr")}}
    except Exception as e:  # noqa: BLE001 - nessuna rete, GitHub giu', disco pieno: niente aggiornamento
        registro(f"aggiornamento: non controllato ({type(e).__name__})")
        return None


def installa_aggiornamento(info):
    r = run(["pkexec", "/usr/lib/teleport-linux/aggiorna-teleport", info["deb"], info["json"], info["firma"]],
            timeout=900)
    if r and r.returncode == 0:
        registro(f"aggiornamento: installata la versione {info['versione']}")
        return True
    registro(f"aggiornamento: installazione non riuscita: {(r.stderr if r else '').strip()[-300:]}")
    return False


def mio_pyz():
    """Il Teleport portatile di questa versione: quello del pacchetto, o il .pyz da cui giro."""
    if os.path.isfile(LIB):
        return LIB
    return file_portatile()


def controlla_pyz(dati, ver):
    """Il file ricevuto e' davvero un Teleport portatile della versione annunciata?"""
    import io
    import zipfile
    try:
        with zipfile.ZipFile(io.BytesIO(dati)) as z:
            nomi = set(z.namelist())
            if not {"__main__.py", "engine.py", "app.py", "tr.py"} <= nomi:
                return False
            if any(n.startswith("/") or ".." in n.split("/") for n in nomi):
                return False
            if z.testzip() is not None:
                return False
            motore = z.read("engine.py").decode("utf-8")
    except Exception:  # noqa: BLE001 - qualunque archivio strano: rifiutato
        return False
    return f'\nVERSIONE_APP = "{ver}"\n' in motore


def salva_aggiornamento(dati, ver):
    """Salva il Teleport portatile nuovo in ~/.local/share/teleport-linux/aggiornamenti
    (cartella 700, file 600, niente collegamenti simbolici). Restituisce il percorso."""
    base = os.path.join(home(), ".local/share/teleport-linux")
    d = os.path.join(base, "aggiornamenti")
    for x in (base, d):
        os.makedirs(x, mode=0o700, exist_ok=True)
        st = os.lstat(x)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
            raise Errore(T("Non riesco a salvare l'aggiornamento di Teleport."))
    os.chmod(d, 0o700)
    fd, tmp = tempfile.mkstemp(prefix=".nuovo-", suffix=".pyz", dir=d)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dati)
        os.chmod(tmp, 0o600)
        finale = os.path.join(d, f"teleport-linux-{ver}.pyz")
        os.replace(tmp, finale)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return finale


def ricevi_aggiornamento(f, atteso):
    """Riceve dal PC nuovo il suo Teleport portatile (solo DOPO il codice: il canale e'
    autenticato con SPAKE2) e lo controlla: versione piu' nuova di questa, dimensione,
    sha256, archivio valido. Restituisce il percorso del file salvato."""
    m = ricevi(f, limite=64 * 1024)
    ver = m.get("app")
    n = m.get("byte")
    sha = m.get("sha256")
    if (m.get("t") != "aggiornamento" or ver != atteso or versione(ver) is None
            or versione(ver) <= versione(VERSIONE_APP)):
        raise Errore(T("Aggiornamento di Teleport non valido."))
    if not isinstance(n, int) or not 0 < n <= MAX_AGGIORNAMENTO or not isinstance(sha, str):
        raise Errore(T("Aggiornamento di Teleport non valido."))
    dati = bytearray()
    while len(dati) < n:
        pezzo = f.read(min(1024 * 1024, n - len(dati)))
        if not pezzo:
            raise Caduta(T("La connessione si e' chiusa."))
        dati += pezzo
    dati = bytes(dati)
    if not hmac.compare_digest(hashlib.sha256(dati).hexdigest(), sha.lower()):
        raise Errore(T("Aggiornamento di Teleport rovinato durante il trasferimento."))
    if not controlla_pyz(dati, ver):
        raise Errore(T("Aggiornamento di Teleport non valido."))
    try:
        return salva_aggiornamento(dati, ver)
    except OSError as e:
        raise Errore(T("Non riesco a salvare l'aggiornamento di Teleport.")) from e


def manda_aggiornamento(f):
    """Il PC nuovo manda il suo Teleport portatile al PC vecchio che ha una versione vecchia."""
    p = mio_pyz()
    if not p:
        raise Errore(T("Teleport portatile non trovato su questo PC."))
    with open(p, "rb") as x:
        dati = x.read(MAX_AGGIORNAMENTO + 1)
    if len(dati) > MAX_AGGIORNAMENTO:
        raise Errore(T("Teleport portatile non trovato su questo PC."))
    manda(f, {"t": "aggiornamento", "app": VERSIONE_APP, "byte": len(dati),
              "sha256": hashlib.sha256(dati).hexdigest()})
    f.write(dati)
    f.flush()


_CONTINUA = []
PRIMA_DI_RIAVVIARE = []  # cose da pulire prima di ripartire con la versione nuova


def prendi_continua():
    """Dopo l'aggiornamento il Teleport riparte con «--continua N»: dal tubo N legge
    porta, codice e firewall della sessione di prima (il codice non passa sulla riga
    di comando). Funziona una volta sola."""
    if _CONTINUA:
        return _CONTINUA.pop()
    import sys
    a = sys.argv
    if "--continua" not in a:
        return None
    d = {}
    try:
        i = a.index("--continua")
        fd = int(a[i + 1])
        del a[i:i + 2]
        with os.fdopen(fd, "rb") as t:
            d = json.loads(t.read(64 * 1024))
        sock = socket.socket(fileno=int(d["sock"]))
        sock.set_inheritable(False)
        return {"sock": sock, "porta": int(d["porta"]), "codice": normalizza_codice(d["codice"]),
                "fw": bool(d.get("fw"))}
    except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError):
        registro("aggiornamento: non riesco a continuare la sessione di prima")
        chiudi_continua(d)
        return None


def tieni_continua():
    """Da chiamare all'avvio: prende subito la sessione di prima (cosi' porta e tubo non
    passano ad altri programmi) e la tiene per il primo Invio."""
    c = prendi_continua()
    if c:
        _CONTINUA.append(c)
    return c


def chiudi_continua(d):
    """La versione nuova non riesce a partire: chiude la porta e il firewall di prima."""
    try:
        if isinstance(d, dict) and d.get("fw"):
            firewall("chiudi", int(d["porta"]))
        s = d.get("sock") if isinstance(d, dict) else None
        if isinstance(s, socket.socket):
            s.close()
    except (OSError, ValueError, TypeError, KeyError):
        pass


class Distributore:
    """Pagina temporanea sul PC NUOVO da cui il vecchio scarica Teleport portatile.
    Solo rete di casa, solo due indirizzi (/ e il file), si chiude da sola dopo 30 minuti."""

    def __init__(self, scaricato=lambda ip: None, chiuso=lambda: None):
        import http.server
        self.pyz = file_portatile()
        if not self.pyz:
            raise Errore(T("Teleport portatile non trovato su questo PC."))
        with open(self.pyz, "rb") as f:
            self.dati = f.read()
        self.sha = hashlib.sha256(self.dati).hexdigest()
        self.fw = False
        self.timer = None
        self.avviato = False
        self.blocco = threading.Lock()
        self.scaricato = scaricato
        self.chiuso = chiuso
        dist = self

        class H(http.server.BaseHTTPRequestHandler):
            server_version = "Teleport"
            sys_version = ""

            def log_message(self, *a):
                pass

            def do_GET(self):
                ip = self.client_address[0]
                if not _rete_casa(ip):
                    self.send_error(403)
                    return
                if self.path == "/" + NOME_PYZ:
                    corpo, tipo = dist.dati, "application/octet-stream"
                    extra = {"Content-Disposition": f'attachment; filename="{NOME_PYZ}"'}
                elif self.path in ("/", "/index.html"):
                    # indirizzo con cui il PC vecchio ci ha raggiunto (giusto anche con 2 schede di rete)
                    mio = self.connection.getsockname()[0]
                    corpo, tipo = dist.pagina(f"http://{mio}:{dist.porta}").encode(), "text/html; charset=utf-8"
                    extra = {}
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
                for k, v in extra.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(corpo)
                if extra:
                    dist.scaricato(ip)

        self.server = http.server.ThreadingHTTPServer(("0.0.0.0", 0), H)
        self.porta = self.server.server_address[1]
        self.url = f"http://{ip_locale()}:{self.porta}"

    def comando(self, url=None):
        url = url or self.url
        return (f"python3 -I -c \"import urllib.request as u,hashlib as h,os,sys,tempfile;"
                f"d=u.build_opener(u.ProxyHandler({{}})).open('{url}/{NOME_PYZ}',timeout=60).read();"
                f"h.sha256(d).hexdigest()=='{self.sha}' or sys.exit('FILE ALTERATO: non avviato');"
                f"p=os.path.join(tempfile.mkdtemp(),'{NOME_PYZ}');open(p,'wb').write(d);"
                f"os.execv(sys.executable,[sys.executable,'-I',p,'--temporaneo'])\"")

    def pagina(self, url=None):
        import html
        cmd = html.escape(self.comando(url))
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Teleport</title><style>
body{{font:17px/1.5 system-ui,sans-serif;background:#062a31;color:#eaf6f7;max-width:760px;margin:auto;padding:28px}}
h1{{margin:.2em 0}} .p{{background:#0c3c44;border-radius:14px;padding:18px 22px;margin:18px 0}}
code{{display:block;background:#021a1f;padding:12px;border-radius:8px;word-break:break-all;font-size:13px}}
button{{background:#e8323c;color:#fff;border:0;border-radius:22px;padding:10px 22px;font-size:16px;cursor:pointer;margin-top:10px}}
small{{color:#9cc3c8}} #c{{user-select:all}}</style>
<script>function copia(b){{var t=document.getElementById('c').innerText;
if(navigator.clipboard&&window.isSecureContext){{navigator.clipboard.writeText(t).then(function(){{b.innerText='OK \u2713'}});return}}
var a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();
try{{document.execCommand('copy');b.innerText='OK \u2713'}}catch(e){{}}a.remove()}}</script></head><body>
<h1>Teleport</h1><p>{html.escape(T("Tre passi su questo PC (quello VECCHIO):"))}</p>
<div class="p"><b>1.</b> {html.escape(T("Premi il pulsante per copiare il comando."))}<code id="c">{cmd}</code>
<button onclick="copia(this)">{html.escape(T("Copia"))}</button></div>
<div class="p"><b>2.</b> {html.escape(T("Apri il Terminale (cercalo tra le app), incolla con Ctrl+Maiusc+V e premi Invio."))}</div>
<div class="p"><b>3.</b> {html.escape(T("Compare un codice: scrivilo sul PC nuovo. Fatto!"))}</div>
<small>{html.escape(T("Il comando controlla che il file sia arrivato intero (sha256) prima di avviarlo. Non installa niente: alla fine non resta nulla."))}<br>
{html.escape(T("Il codice di controllo deve iniziare con {x}, come sul PC nuovo. Se la rete non è tua (ufficio, hotel), usa la chiavetta.", x=self.sha[:8]))}<br>sha256 {self.sha}</small>
</body></html>"""

    def avvia(self):
        if firewall_attivo():
            self.fw = firewall("apri", self.porta)
            if not self.fw:
                self.server.server_close()
                raise Errore(T("Senza la password il vecchio PC non puo' scaricare Teleport."))
        with self.blocco:
            self.avviato = True
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.timer = threading.Timer(30 * 60, lambda: (self.chiudi(), self.chiuso()))
        self.timer.daemon = True
        self.timer.start()

    def chiudi(self):
        with self.blocco:
            if self.timer:
                self.timer.cancel()
            avviato, self.avviato = self.avviato, False
            fw, self.fw = self.fw, False
        try:
            if avviato:
                self.server.shutdown()
            self.server.server_close()
        except Exception:
            pass
        if fw:
            firewall("chiudi", self.porta)


def _rete_casa(ip):
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    # stesse reti delle regole ufw (piu' il PC stesso)
    return a.is_loopback or any(a in ipaddress.ip_network(r) for r in RETI_CASA)


RETI_CASA = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")


def aiutante_installato(nome):
    """Aiutante da root del pacchetto: anche quando giro dal .pyz (dopo un aggiornamento)
    uso quello installato, con la sua regola polkit precisa."""
    for d in (LIB, "/usr/lib/teleport-linux"):
        p = os.path.join(d, nome)
        if os.path.isfile(p):
            return p
    return None


def firewall(azione, porta):
    porta = int(porta)
    if not 1024 <= porta <= 65535:
        return False
    helper = aiutante_installato("porta-firewall")
    if helper:
        r = run(["pkexec", helper, azione, str(porta)], timeout=120)
        return bool(r and r.returncode == 0)
    # Teleport portatile (vecchio PC senza il pacchetto): un solo pkexec con ufw e argomenti fissi
    ufw = "/usr/sbin/ufw"  # percorso fisso: niente $PATH dell'utente in una shell da root
    script = []
    for rete in RETI_CASA:
        if azione == "apri":
            script.append(f"{ufw} allow proto tcp from {rete} to any port {porta} comment teleport-linux")
        else:
            script.append(f"{{ {ufw} --force delete allow proto tcp from {rete} to any port {porta} || true; }}")
    r = run(["pkexec", "/bin/sh", "-c", " && ".join(script)], timeout=120)
    return bool(r and r.returncode == 0)


def _pulito(x, n=60):
    return "".join(c for c in str(x) if c.isalnum() or c in " ()./+-_")[:n].strip()


def info_pc():
    """Sistema e tipo di PC da mostrare sul PC nuovo (es. «Debian 13», portatile)."""
    campi = {}
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for riga in f:
                k, _, v = riga.strip().partition("=")
                campi[k] = v.strip().strip('"')
    except OSError:
        pass
    # nome breve, come lo direbbe una persona: «Debian 13», «Ubuntu 24.04», «Bucky Linux 1.0»
    nome = campi.get("NAME", "").replace("GNU/Linux", "").strip()
    ver = campi.get("VERSION_ID", "")
    nome_os = f"{nome} {ver}".strip() if nome else campi.get("PRETTY_NAME", "")
    tipo = ""
    try:
        with open("/sys/class/dmi/id/chassis_type") as f:
            c = int(f.read().strip() or 0)
        tipo = ("portatile" if c in (8, 9, 10, 14, 31, 32) else
                "fisso" if c in (3, 4, 5, 6, 7, 13, 15, 16, 35, 36) else "")
    except (OSError, ValueError):
        pass
    return _pulito(nome_os), tipo


def txt_annuncio():
    nome_os, tipo = info_pc()
    t = [f"v={VERSION}"]
    if nome_os:
        t.append(f"os={nome_os}")
    if tipo:
        t.append(f"tipo={tipo}")
    return t


class Annuncio:
    """Annuncia il PC vecchio sulla rete di casa (mDNS): avahi-publish-service se c'e',
    altrimenti il servizio Avahi via D-Bus (presente su quasi tutti i Linux con grafica)."""

    def __init__(self, porta):
        self.proc = None
        self.gruppo = None
        self.bus = None
        if shutil.which("avahi-publish-service"):
            self.proc = subprocess.Popen(
                ["avahi-publish-service", nome_pc(), SERVICE, str(porta)] + txt_annuncio(),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(0.7)
            if self.proc.poll() is None:
                return
            self.proc = None  # avahi-daemon spento: provo via D-Bus, poi indirizzo a mano
        try:
            import gi
            from gi.repository import Gio, GLib
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            r = self.bus.call_sync("org.freedesktop.Avahi", "/", "org.freedesktop.Avahi.Server",
                                   "EntryGroupNew", None, GLib.VariantType("(o)"),
                                   Gio.DBusCallFlags.NONE, 5000, None)
            self.gruppo = r.unpack()[0]
            self.bus.call_sync("org.freedesktop.Avahi", self.gruppo,
                               "org.freedesktop.Avahi.EntryGroup", "AddService",
                               GLib.Variant("(iiussssqaay)", (-1, 0, 0, nome_pc(), SERVICE, "", "",
                                                              porta, [list(x.encode()) for x in txt_annuncio()])),
                               None, Gio.DBusCallFlags.NONE, 5000, None)
            self.bus.call_sync("org.freedesktop.Avahi", self.gruppo,
                               "org.freedesktop.Avahi.EntryGroup", "Commit", None, None,
                               Gio.DBusCallFlags.NONE, 5000, None)
        except Exception:  # niente Avahi: il PC nuovo usera' l'indirizzo scritto a mano
            self.gruppo = None

    @property
    def attivo(self):
        return bool((self.proc and self.proc.poll() is None) or self.gruppo)

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc = None
        if self.gruppo and self.bus:
            try:
                from gi.repository import Gio
                self.bus.call_sync("org.freedesktop.Avahi", self.gruppo,
                                   "org.freedesktop.Avahi.EntryGroup", "Free", None, None,
                                   Gio.DBusCallFlags.NONE, 5000, None)
            except Exception:
                pass
            self.gruppo = None


# ---------------------------------------------------------------- PC VECCHIO
class _Contatore:
    """Conta i byte che passano davvero sulla rete, mentre passano: la percentuale
    avanza anche dentro un file grande (disco di una VM), su tutti e due i PC."""

    def __init__(self, f, totale, avvisa, stop=None, n0=0):
        self.f, self.totale, self.avvisa, self.stop = f, max(int(totale), 1), avvisa, stop
        self.n, self.nome, self.ultimo = max(0, int(n0)), "", -1e9

    def _conta(self, k):
        if self.stop is not None and self.stop.is_set():
            raise Errore("annullato")  # anche a meta' di un disco grande
        self.n += k
        ora = time.monotonic()
        if ora - self.ultimo > 0.3:
            self.ultimo = ora
            # sul filo passano anche le intestazioni del tar: il 100% lo diamo solo alla fine
            self.avvisa((min(self.n, self.totale - 1), self.totale, self.nome))

    def read(self, k=-1):
        try:
            b = self.f.read(k)
        except (OSError, ValueError) as e:  # Wi-Fi caduto, tempo scaduto, connessione chiusa
            raise Caduta(str(e) or type(e).__name__) from e
        self._conta(len(b))
        return b

    def write(self, b):
        try:
            r = self.f.write(b)
        except (OSError, ValueError) as e:
            raise Caduta(str(e) or type(e).__name__) from e
        self._conta(len(b))
        return r

    def flush(self):
        try:
            return self.f.flush()
        except (OSError, ValueError) as e:
            raise Caduta(str(e) or type(e).__name__) from e


class _Riempi:
    """Legge esattamente n byte; se lo stream finisce prima riempie di zeri e lo segna:
    cosi' il tar verso il PC nuovo resta valido e la VM rotta viene solo saltata."""

    def __init__(self, f, n):
        self.f, self.resto, self.troncato = f, n, False

    def read(self, k=-1):
        if self.resto <= 0:
            return b""
        k = self.resto if k < 0 else min(k, self.resto)
        b = b""
        if not self.troncato:
            try:
                b = self.f.read(k)
            except (OSError, ValueError, tarfile.TarError):
                b = b""
            if not b:
                self.troncato = True
        if not b:
            b = bytes(min(k, 1024 * 1024))
        self.resto -= len(b)
        return b


class _DaPezzi:
    """Legge la risposta a pezzi dell'aiutante delle VM (8 byte di lunghezza + dati;
    un pezzo vuoto chiude la risposta). Sa sempre dove finisce: dopo un'interruzione
    il resto si puo' scartare e l'aiutante (con la sua password) resta pronto."""

    def __init__(self, f):
        self.f, self.resto, self.finito = f, 0, False

    def _esatti(self, n):
        b = self.f.read(n)
        if b is None or len(b) != n:
            raise OSError("l'aiutante delle VM si e' chiuso")
        return b

    def read(self, k=-1):
        if self.finito or k == 0:
            return b""
        if self.resto == 0:
            n = int.from_bytes(self._esatti(8), "big")
            if n == 0:
                self.finito = True
                return b""
            if n > 64 * 1024 * 1024:
                raise OSError("pezzo troppo grande")
            self.resto = n
        k = self.resto if k is None or k < 0 else min(k, self.resto)
        b = self._esatti(k)
        self.resto -= k
        return b

    def drena(self):
        while not self.finito:
            self.read(1024 * 1024)


_NOME_FILE = re.compile(r"^[^/\x00]{1,255}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def coda_file(p, off):
    """sha256 dell'ultimo MB prima di off (lo controlla il PC vecchio prima di riprendere)."""
    n = min(off, 1024 * 1024)
    if n <= 0:
        return ""
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        fh.seek(off - n)
        dati = fh.read(n)
    return hashlib.sha256(dati).hexdigest() if len(dati) == n else ""


def ripresa_vuota():
    return {"fatti": set(), "parziale": None, "byte": 0}


def ripresa_da_messaggio(r):
    """Cosa e' gia' arrivato al PC nuovo, dal messaggio "prendi". Tutto controllato:
    in caso di dubbio si manda di nuovo (mai si salta qualcosa che non e' arrivato)."""
    out = ripresa_vuota()
    if not isinstance(r, dict):
        return out
    z = r.get("fatti")
    if isinstance(z, str) and z:
        try:
            d = zlib.decompressobj()
            testo = d.decompress(base64.b64decode(z, validate=True), 64 * 1024 * 1024)
            lista = json.loads(testo) if not d.unconsumed_tail else None
            if lista is None:
                registro("invio: elenco dei file gia' arrivati troppo grande: li rimando tutti")
            if isinstance(lista, list) and len(lista) <= 2_000_000:
                out["fatti"] = {x for x in lista if isinstance(x, str) and 0 < len(x) <= 4096}
        except (ValueError, UnicodeDecodeError, zlib.error, RecursionError):
            pass
    par = r.get("parziale")
    if (isinstance(par, dict) and isinstance(par.get("nome"), str) and 0 < len(par["nome"]) <= 4096
            and isinstance(par.get("byte"), int) and not isinstance(par.get("byte"), bool)
            and par["byte"] >= 0 and isinstance(par.get("coda"), str)
            and (_HEX64.match(par["coda"]) or (par["byte"] == 0 and par["coda"] == ""))
            and all(isinstance(par.get(k), int) and not isinstance(par.get(k), bool) and par[k] >= 0
                    for k in ("totale", "mtime"))):
        out["parziale"] = {k: par[k] for k in ("nome", "byte", "coda", "totale", "mtime")}
    b = r.get("byte")
    if isinstance(b, int) and not isinstance(b, bool) and b >= 0:
        out["byte"] = b
    return out


def ripresa_in_messaggio(fatti, parziale, byte):
    z = base64.b64encode(zlib.compress(json.dumps(sorted(fatti)).encode("utf-8"), 6)).decode()
    return {"fatti": z, "parziale": parziale, "byte": int(byte)}


MAX_ELENCO = 3000  # voci al massimo in una cartella mostrata al PC nuovo


def _rel_sicuro(rel):
    """Percorso relativo alla home, senza trucchi (niente .., niente assoluti)."""
    if not isinstance(rel, str) or not 0 < len(rel) <= 4096 or "\x00" in rel:
        return None
    n = os.path.normpath(rel)
    if n.startswith("/") or n == "." or n.split("/")[0] == "..":
        return None
    return n


def _dentro(rel, percorsi):
    return any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in percorsi)


def elenco_cartella(h, voce, rel=None):
    """Cosa c'e' in una cartella di una voce «file» (per scegliere i singoli file).
    rel None: il primo livello della voce."""
    if not voce or voce.get("gruppo") != "file":
        raise Errore(T("Risposta inattesa dal PC vecchio."))
    percorsi = [p for p in voce.get("percorsi", []) if _rel_sicuro(p)]
    if rel is None:
        if len(percorsi) == 1 and os.path.isdir(os.path.join(h, percorsi[0])):
            candidati = [os.path.join(percorsi[0], e) for e in sorted(os.listdir(os.path.join(h, percorsi[0])))]
        else:
            candidati = list(percorsi)
    else:
        rel = _rel_sicuro(rel)
        if not rel or not _dentro(rel, percorsi):
            raise Errore(T("Risposta inattesa dal PC vecchio."))
        p = os.path.join(h, rel)
        if os.path.islink(p) or not os.path.isdir(p):
            return []
        try:
            candidati = [os.path.join(rel, e) for e in sorted(os.listdir(p))]
        except OSError:
            return []
    fuori = []
    for c in candidati[:MAX_ELENCO]:
        c = os.path.normpath(c)
        p = os.path.join(h, c)
        if escluso(c) or os.path.islink(p) or not os.path.lexists(p):
            continue
        cartella = os.path.isdir(p)
        b, n = dimensione(p, h)
        fuori.append({"rel": c, "nome": os.path.basename(c), "dir": cartella, "byte": b, "n": n})
    fuori.sort(key=lambda x: (not x["dir"], x["nome"].lower()))
    return fuori


def esclusi_validi(h, voci_scelte, esclusi):
    """Dal PC nuovo: file e cartelle da NON portare, solo dentro le voci scelte."""
    if not isinstance(esclusi, list):
        return set()
    percorsi = [p for v in voci_scelte if v.get("gruppo") == "file" for p in v.get("percorsi", [])]
    fuori = set()
    for r in esclusi[:100000]:
        r = _rel_sicuro(r)
        if r and _dentro(r, percorsi):
            fuori.add(r)
    return fuori


def byte_esclusi(h, esclusi):
    tot = 0
    for r in esclusi:
        # una cartella dentro un'altra gia' esclusa non conta due volte
        if any(r != a and r.startswith(a + "/") for a in esclusi):
            continue
        tot += dimensione(os.path.join(h, r), h)[0]
    return tot


class Invio:
    """Server: annuncia il PC, aspetta il nuovo, invia quello che chiede.
    Se il Wi-Fi cade a meta', aspetta che il PC nuovo si ricolleghi e riprende."""

    def __init__(self, avvisa, continua=None):
        self.avvisa = avvisa          # avvisa(evento, dati)
        if continua is None:
            continua = prendi_continua()
        self.continua = continua      # ripartito dopo un aggiornamento: stessa porta e codice
        self.riavvio = None           # Teleport portatile nuovo con cui ripartire
        self.h = home()
        self.stop = threading.Event()
        self.tmp = tempfile.mkdtemp(prefix="teleport-")
        os.chmod(self.tmp, 0o700)
        self.cert, self.chiave = crea_certificato(self.tmp)
        with open(self.cert) as f:
            self.der = ssl.PEM_cert_to_DER_cert(f.read())
        if continua:
            self.codice = continua["codice"]
            self.sock = continua["sock"]
            self.porta = continua["porta"]
        else:
            self.codice = genera_codice()
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(("0.0.0.0", 0))
            self.porta = self.sock.getsockname()[1]
            self.sock.listen(2)
        self.sock.settimeout(1.0)
        self.annuncio = None
        self.fw = bool(continua and continua["fw"])  # firewall gia' aperto prima del riavvio
        self.vm_proc = None       # aiutante vm-sistema (root, via pkexec), aperto fino all'invio
        self.vm_sistema = {}      # nome -> descrizione, dall'aiutante
        self.vm_tentativi = 0     # password VM chieste (massimo 2)
        self.vm_drena = None      # thread che scarta il resto di una risposta interrotta
        self.voci_cache = None    # inventario gia' mandato: alla ripresa non si ricalcola
        self.fatale = None        # errore vero da comunicare al PC nuovo quando si ricollega

    def _chiedi_vm_sistema(self):
        """Una sola password: l'aiutante elenca le VM di sistema e resta in attesa
        di sapere quali mandare. Restituisce le voci da mostrare."""
        if self.vm_proc is None:
            cmd = comando_vm_sistema()
            if not cmd:
                raise Errore(T("Su questo PC non posso leggere le macchine virtuali di sistema."))
            if self.vm_tentativi >= 2:
                raise Errore(T("Password chiesta gia' 2 volte: le macchine virtuali di sistema restano qui. "
                               "Potrai copiarle piu' tardi riaprendo Teleport."))
            self.vm_tentativi += 1
            tastiera = sorgente_tastiera()
            msg = T("Per leggere le macchine virtuali serve la tua password (finestra di sistema).")
            if "-c" in cmd:
                msg += " " + T("La finestra può dire «python3»: è Teleport.")
            if tastiera:
                msg += " " + T("Tastiera attiva: {x}. Se non è quella giusta premi Super+Spazio.", x=tastiera)
            self.avvisa("stato", msg)
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL)
            self.vm_proc = p
            try:
                riga = p.stdout.readline(32 * 1024 * 1024)
            except (OSError, ValueError):
                riga = b""
            try:
                vms = json.loads(riga) if riga else None
            except ValueError:
                vms = None
            if not isinstance(vms, list):
                try:
                    rc = p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    rc = None
                self._chiudi_vm()
                self.avvisa("stato", T("In attesa del PC nuovo…"))
                if rc == 5:
                    raise Errore(T("Il servizio delle macchine virtuali (libvirt) non risponde su questo PC."))
                raise Errore(T("Password annullata o non accettata: le macchine virtuali di sistema restano qui."))
            if not all(_descr_valida(v, v.get("nome")) for v in vms if isinstance(v, dict)) \
                    or not all(isinstance(v, dict) for v in vms):
                self._chiudi_vm()
                raise Errore(T("Risposta non valida dall'aiutante delle VM."))
            for v in vms:
                v["uri"] = "system"
                self.vm_sistema[v["nome"]] = v
                casa = os.path.realpath(self.h)
                for p in v["dischi"] + ([v["nvram"]] if v.get("nvram") else []):
                    for q in {p, os.path.realpath(p)}:
                        if q.startswith(self.h + "/"):
                            FILE_VM.add(os.path.relpath(q, self.h))
                        elif q.startswith(casa + "/"):
                            FILE_VM.add(os.path.relpath(q, casa))
            self.avvisa("stato", T("Collegato: sul PC nuovo scegli cosa portare."))
        return [voce_vm(v) for v in self.vm_sistema.values()]

    def _dischi_sistema_reali(self):
        return {os.path.realpath(p) for v in self.vm_sistema.values()
                for p in v.get("dischi", []) + ([v["nvram"]] if v.get("nvram") else [])}

    def _chiudi_vm(self):
        """Chiude l'aiutante delle VM. Senza stdin esce da solo; chiudendo anche stdout
        smette di scrivere (BrokenPipe). L'attesa non blocca mai la finestra."""
        p, self.vm_proc = self.vm_proc, None
        if not p:
            return
        def aspetta():
            # stdin chiuso: l'aiutante finisce la risposta in corso (scartata) ed esce
            # close() aspetta un'eventuale lettura in corso: per questo sta nel thread
            for canale in (p.stdin, p.stdout):
                try:
                    canale.close()
                except (OSError, ValueError):
                    pass
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
        threading.Thread(target=aspetta, daemon=True).start()

    def avvia(self):
        if self.continua:
            registro(f"invio: ripartito con la versione {VERSIONE_APP} dopo l'aggiornamento")
        if not self.fw and firewall_attivo():
            self.avvisa("stato", T("Apro il firewall solo per il Teleport: inserisci la password."))
            self.fw = firewall("apri", self.porta)
            if not self.fw:
                self.avvisa("errore", T("Senza la password il nuovo PC non puo' collegarsi."))
                self.chiudi()
                return
            if self.stop.is_set():  # chiuso mentre chiedeva la password
                firewall("chiudi", self.porta)
                self.fw = False
                return
            self.avvisa("stato", T("In attesa del PC nuovo…"))
        self.annuncio = Annuncio(self.porta)
        # l'indirizzo si mostra sempre: se l'annuncio in rete non arriva, il PC nuovo lo scrive a mano
        self.avvisa("manuale", f"{ip_invio()}:{self.porta}")
        threading.Thread(target=self._ciclo, daemon=True).start()

    def _ciclo(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(self.cert, self.chiave)
        sbagliati = 0
        inizio = time.monotonic()
        perso = False
        try:
            while not self.stop.is_set():
                if time.monotonic() - inizio > (ATTESA_RIPRESA if perso else INATTIVITA):
                    registro(f"invio: nessun collegamento per {'60' if perso else '15'} minuti, chiudo")
                    self.avvisa("errore", T("Il PC nuovo non si è ricollegato entro un'ora: ho chiuso. "
                                            "Riapri Teleport sui due PC per continuare.") if perso
                                else T("Nessun PC si e' collegato in 15 minuti: ho chiuso."))
                    return
                try:
                    grezzo, ind = self.sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    return
                grezzo.settimeout(60)
                tieni_viva(grezzo)
                try:
                    conn = ctx.wrap_socket(grezzo, server_side=True)
                except (ssl.SSLError, OSError):
                    grezzo.close()
                    continue
                esito = self._sessione(conn, ind[0])
                if esito == "aggiorna":
                    self._riavvia()  # se va bene non torna: riparte la versione nuova
                    return
                if esito == "fatto":
                    return
                if esito == "perso":
                    perso = True
                    inizio = time.monotonic()  # un'ora per ricollegarsi
                    registro(f"invio: aspetto che il PC nuovo si ricolleghi (indirizzo di questo PC {ip_invio()})")
                if esito == "codice":
                    sbagliati += 1
                    if sbagliati >= MAX_TENTATIVI:
                        self.avvisa("errore", T("Codice sbagliato 3 volte: per sicurezza ho chiuso."))
                        return
        finally:
            self.chiudi()

    def _sessione(self, conn, ip):
        f = conn.makefile("rwb")
        autenticato = False
        try:
            spake = Spake(self.codice, "B")
            manda(f, {"t": "ciao", "v": VERSION, "app": VERSIONE_APP, "nome": nome_pc(),
                      "spake": spake.esadecimale()})
            m = ricevi(f, limite=64 * 1024)
            if m.get("t") != "auth":
                return "rete"
            try:
                conf_a, conf_b = spake.conferme(m.get("spake"), self.der)
            except ValueError:
                conf_a, conf_b = None, None
            if conf_a is None or not hmac.compare_digest(str(m.get("conferma", "")), conf_a):
                registro("invio: codice sbagliato")
                try:
                    manda(f, {"t": "no"})
                except (OSError, ValueError):
                    pass
                return "codice"  # conta sempre, anche se la risposta non arriva
            manda(f, {"t": "ok", "conferma": conf_b})
            autenticato = True
            # versioni diverse? (dalla 1.0.12; un PC nuovo piu' vecchio non manda "app")
            sua = versione(m.get("app"))
            if sua and sua > versione(VERSIONE_APP) and m.get("aggiorna") is True and not self.continua:
                self.avvisa("stato", T("Il PC nuovo ha Teleport {v}: aggiorno questo PC…", v=m["app"]))
                registro(f"invio: il PC nuovo ha la versione {m['app']}, mi aggiorno")
                manda(f, {"t": "aggiornami", "app": VERSIONE_APP})
                conn.settimeout(120)
                try:
                    self.riavvio = ricevi_aggiornamento(f, m["app"])
                except Errore as e:
                    registro(f"invio: aggiornamento non riuscito: {e}")
                    try:
                        manda(f, {"t": "errore", "msg": str(e)})
                    except (OSError, ValueError):
                        pass
                    self.avvisa("errore", str(e))
                    return "fatto"
                manda(f, {"t": "riavvio"})
                return "aggiorna"
            # al contrario: e' il PC nuovo ad avere la versione piu' vecchia (dalla 1.4.0 sa
            # riceverla): gli mando la mia, lui riparte e si ricollega con lo stesso codice
            if sua and sua < versione(VERSIONE_APP) and m.get("prendo") is True and not m.get("riprendi"):
                self.avvisa("stato", T("Il PC nuovo ha Teleport {v}: gli mando la versione {w}…",
                                       v=m["app"], w=VERSIONE_APP))
                registro(f"invio: il PC nuovo ha la versione {m['app']}, gli mando la mia")
                conn.settimeout(120)
                try:
                    manda(f, {"t": "aggiornati", "app": VERSIONE_APP})
                    manda_aggiornamento(f)
                    ricevi(f, limite=64 * 1024)  # «riavvio» o «errore»: in tutti e due i casi aspetto
                except (Errore, OSError, ValueError) as e:
                    registro(f"invio: aggiornamento del PC nuovo non riuscito: {e}")
                self.avvisa("stato", T("In attesa del PC nuovo…"))
                return "rete"
            if m.get("v", VERSION) != VERSION:
                msg = T("Versione di Teleport diversa sui due PC: aggiorna il PC nuovo "
                        "(Software → Aggiornamenti) e riprova.")
                manda(f, {"t": "errore", "msg": msg})
                self.avvisa("errore", msg)
                return "fatto"
            if self.fatale:
                # errore vero (non di rete) durante la copia: lo diciamo al PC nuovo e chiudiamo
                manda(f, {"t": "errore", "msg": self.fatale})
                self.avvisa("errore", self.fatale)
                return "fatto"
            ripresa = bool(m.get("riprendi")) and self.voci_cache is not None
            nuovo = _pulito(m.get("nome", ip), 64) or ip
            registro(f"invio: collegato {'(ripresa) ' if ripresa else ''}a {nuovo}")
            self.avvisa("ripreso" if ripresa else "collegato", nuovo)
            conn.settimeout(600)
            voci = self.voci_cache if ripresa else inventario(self.h)
            self.voci_cache = voci
            manda(f, {"t": "inventario", "voci": voci, "nome": nome_pc()})
            while True:
                m = ricevi(f, limite=64 * 1024 * 1024)
                if m.get("t") == "elenco":
                    # il PC nuovo vuole scegliere i singoli file di una cartella
                    voce = next((v for v in voci if v["id"] == m.get("voce")), None)
                    try:
                        manda(f, {"t": "elenco", "voci": elenco_cartella(self.h, voce, m.get("rel"))})
                    except (Errore, OSError) as e:
                        manda(f, {"t": "elenco", "errore": str(e)})
                    continue
                if m.get("t") != "vm_sistema":
                    break
                # il PC nuovo vuole vedere le VM di sistema: una sola password, qui
                try:
                    nuove = self._chiedi_vm_sistema()
                    reali = self._dischi_sistema_reali()
                    voci = [v for v in voci if v["id"] != "vmsys" and not v["id"].startswith("vm:system:")
                            and not (v["id"].startswith("vmfile:") and any(
                                os.path.realpath(os.path.join(self.h, r)) in reali for r in v["percorsi"]))] + nuove
                    self.voci_cache = voci
                    manda(f, {"t": "vm_sistema", "voci": nuove})
                except Errore as e:
                    manda(f, {"t": "vm_sistema", "errore": str(e)})
            if m.get("t") != "prendi":
                return "errore"
            scelte = set(x for x in m.get("voci", []) if isinstance(x, str))
            scelte_voci = [v for v in voci if v["id"] in scelte]
            self.esclusi = esclusi_validi(self.h, scelte_voci, m.get("esclusi"))
            totale = max(0, sum(v["byte"] for v in scelte_voci) - byte_esclusi(self.h, self.esclusi))
            rip = ripresa_da_messaggio(m.get("riprendi"))
            self._aspetta_drena()  # resto di una risposta VM interrotta: prima di ripartire
            registro(f"invio: {len(scelte_voci)} voci, {totale} byte, "
                     f"gia' arrivati {len(rip['fatti'])} elementi"
                     + (f", riprendo un file da {rip['parziale']['byte']} byte" if rip["parziale"] else ""))
            manda(f, {"t": "via", "byte": totale})
            conn.settimeout(ATTESA_DATI)
            self._invia_tar(f, scelte_voci, totale, rip)
            try:
                f.flush()
            except (OSError, ValueError) as e:
                raise Caduta(str(e)) from e
            # "finito" solo quando il PC nuovo dice di aver ricevuto tutto
            if ricevi(f).get("t") != "ricevuto":
                raise Caduta(T("Risposta inattesa dal PC nuovo."))
            conn.settimeout(3600)  # il PC nuovo ora mette tutto a posto
            try:
                fine = ricevi(f)
            except (Errore, ValueError):
                fine = {}  # tutto arrivato: se l'ultimo saluto si perde va bene lo stesso
            registro("invio: finito")
            self._chiudi_vm()
            self.avvisa("fatto", str(fine.get("riassunto", "")) if isinstance(fine, dict) else "")
            return "fatto"
        except (OSError, ValueError, Errore, ssl.SSLError, tarfile.TarError, AttributeError,
                TypeError, KeyError) as e:
            if not autenticato:
                return "rete"  # caduto prima del codice: non conta come tentativo sbagliato
            if self.stop.is_set():
                return "fatto"
            if not isinstance(e, (Caduta, OSError, ValueError)):
                # non e' il Wi-Fi: riprovare non serve. Lo diciamo al PC nuovo quando si ricollega
                self.fatale = (str(e) if isinstance(e, Errore) and str(e)
                               else T("Errore interno di Teleport: guarda il registro."))
                registro(f"invio: errore {type(e).__name__}: {e}")
                self.avvisa("stato", T("Errore: {e}", e=self.fatale))
                return "perso"
            registro(f"invio: collegamento perso ({type(e).__name__}: {e})")
            self.avvisa("perso", str(e))
            return "perso"
        finally:
            try:
                f.close()
                conn.close()
            except OSError:
                pass

    def _aspetta_drena(self):
        t = self.vm_drena
        while t is not None and t.is_alive() and not self.stop.is_set():
            t.join(1)
        self.vm_drena = None

    def _drena_dopo(self, sorgente, p):
        """Il PC nuovo si e' scollegato a meta' di una VM: scartiamo il resto della risposta
        dell'aiutante in sottofondo, cosi' resta pronto (senza chiedere di nuovo la password)."""
        try:
            p.stdin.write(b"annulla\n")  # l'aiutante smette di leggere il disco e chiude la risposta
            p.stdin.flush()
        except (OSError, ValueError):
            pass

        def lavora():
            try:
                sorgente.drena()
            except (OSError, ValueError):
                if self.vm_proc is p:
                    self._chiudi_vm()
        self.vm_drena = threading.Thread(target=lavora, daemon=True)
        self.vm_drena.start()

    @staticmethod
    def _ripresa_cartella(rip, cartella):
        """Per una VM: i file gia' arrivati e quello arrivato a meta' (per l'aiutante)."""
        pre = cartella + "/"
        fatti = [n[len(pre):] for n in rip["fatti"] if n.startswith(pre) and _NOME_FILE.match(n[len(pre):])]
        r = {}
        if fatti:
            r["fatti"] = sorted(fatti)[:64]
        par = rip["parziale"]
        if par and par["nome"].startswith(pre) and _NOME_FILE.match(par["nome"][len(pre):]) and par["byte"] > 0:
            base = par["nome"][len(pre):]
            r["da"] = {base: par["byte"]}
            r["coda"] = {base: par["coda"]}
            r["info"] = {base: [par["totale"], par["mtime"]]}
        return r

    def _invia_tar(self, f, voci, totale, rip=None):
        h = self.h
        rip = rip or ripresa_vuota()
        fatti = rip["fatti"]

        rete = _Contatore(f, totale, lambda p: self.avvisa("progresso", p), self.stop, n0=rip["byte"])

        def conta(ti):
            if self.stop.is_set():
                raise Errore("annullato")
            rete.nome = ti.name  # i byte li conta _Contatore mentre partono
            return ti

        def salta_fatti(ti):
            if ti.name in fatti:
                return None  # gia' arrivato al PC nuovo prima dell'interruzione
            return conta(ti)

        with tarfile.open(fileobj=rete, mode="w|", format=tarfile.PAX_FORMAT) as tar:
            def aggiungi_mem(nome, testo):
                if nome in fatti and nome != "meta/voci.json":
                    return
                dati = testo.encode()
                ti = tarfile.TarInfo(nome)
                ti.size = len(dati)
                ti.mtime = int(time.time())
                ti.mode = 0o600
                import io
                tar.addfile(conta(ti), io.BytesIO(dati))

            sistema = [v["id"] for v in voci if v["id"].startswith("vm:system:")]
            for v in voci:
                if self.stop.is_set():
                    raise Errore("annullato")
                vid = v["id"]
                if vid.startswith("vm:system:") or vid == "vmsys":
                    continue
                if vid.startswith("vmfile:"):
                    reali = self._dischi_sistema_reali()
                    for rel in v["percorsi"]:
                        p = os.path.join(h, rel)
                        if os.path.realpath(p) in reali:
                            continue  # disco di una VM di sistema: arriva con la sua VM
                        if os.path.isfile(p) and not os.path.islink(p):
                            try:
                                self._metti(tar, p, "home/" + rel, rip, conta, salta_fatti)
                            except OSError:
                                continue  # non si apre: lo saltiamo (prima di scrivere qualcosa)
                    continue
                if vid == "impostazioni":
                    if "meta/dconf.ini" not in fatti:
                        aggiungi_mem("meta/dconf.ini", dconf_dump())
                elif vid == "app":
                    if "meta/app.json" not in fatti:
                        apt, flat = app_installate()
                        aggiungi_mem("meta/app.json", json.dumps({"apt": apt, "flatpak": flat}))
                elif vid == "wifi":
                    if "meta/wifi.json" not in fatti:
                        aggiungi_mem("meta/wifi.json", json.dumps(reti_wifi(segreti=True)))
                elif vid.startswith("vm:"):
                    self._invia_vm(tar, vid, aggiungi_mem, conta, rip)
                else:
                    if vid.startswith("xdg:"):
                        prefisso = "xdg/" + vid[4:]
                        p = os.path.join(h, v["percorsi"][0])
                        self._aggiungi(tar, p, prefisso, h, rip, conta, salta_fatti)
                    else:
                        for rel in v["percorsi"]:
                            self._aggiungi(tar, os.path.join(h, rel), "home/" + rel, h, rip, conta, salta_fatti)
            # VM di sistema per ultime: se qualcosa va storto, il resto e' gia' arrivato
            self._invia_vm_sistema(tar, sistema, aggiungi_mem, conta, rip)
            # sempre per ultimo: per il PC nuovo vuol dire "e' arrivato tutto"
            aggiungi_mem("meta/voci.json", json.dumps([v["id"] for v in voci]))
        self.avvisa("progresso", (totale, totale, ""))

    def _metti(self, tar, percorso, nome, rip, conta, salta_fatti):
        """Un file o una cartella nel tar: salta quello gia' arrivato, riprende quello a meta'."""
        par = rip["parziale"]
        prima = tar.offset
        try:
            if par and par["nome"] == nome and self._riprendi_file(tar, percorso, nome, par, conta):
                return
            tar.add(percorso, arcname=nome, recursive=False, filter=salta_fatti)
        except OSError as e:
            if tar.offset != prima:
                # il file si e' accorciato o non si legge piu' a meta' (disco rovinato, file che
                # cambia): l'intestazione e' gia' partita. Chiudiamo il collegamento, cosi' il
                # PC nuovo non lo tiene come buono e alla ripresa lo chiede di nuovo intero.
                registro(f"invio: {nome} cambiato durante la copia ({e})")
                raise Caduta(T("Un file è cambiato durante la copia: lo rimando.")) from e
            raise

    @staticmethod
    def _riprendi_file(tar, percorso, nome, par, conta):
        """Manda solo la parte che manca, se l'ultimo MB arrivato e' uguale a quello di qui."""
        try:
            fd = os.open(percorso, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            return False
        with os.fdopen(fd, "rb") as fh:
            st = os.fstat(fd)
            off = par["byte"]
            # solo se il file non e' cambiato: stessa dimensione, stessa data, stesso ultimo MB
            if not stat.S_ISREG(st.st_mode) or not 0 < off <= st.st_size \
                    or st.st_size != par["totale"] or int(st.st_mtime) != par["mtime"] \
                    or not vmh()["coda_ok"](fh, off, par["coda"]):
                return False
            fh.seek(off)
            ti = tarfile.TarInfo(nome)
            ti.size = st.st_size - off
            ti.mode = stat.S_IMODE(st.st_mode)
            ti.mtime = int(st.st_mtime)
            ti.pax_headers = {"BUCKY.offset": str(off), "BUCKY.totale": str(st.st_size)}
            registro(f"invio: riprendo {nome} da {off} byte")
            tar.addfile(conta(ti), fh)
        return True

    @staticmethod
    def _cartella_vm(vid):
        return "vm/" + hashlib.sha256(vid.encode()).hexdigest()[:12]

    @staticmethod
    def _vm_json(vid, vm, arc_dischi, cartella):
        dischi = [{"arc": a, "orig": o} for a, o in zip(arc_dischi, vm["dischi"])]
        return json.dumps({"uri": vm["uri"], "nome": vm["nome"], "xml": vm["xml"], "dischi": dischi,
                           "uuid": vm.get("uuid", ""),
                           "nvram": ({"arc": f"{cartella}/nvram-{os.path.basename(vm['nvram'])}",
                                      "orig": vm["nvram"]} if vm.get("nvram") else None),
                           "tpm": f"{cartella}/tpm-stato.tar" if vm.get("tpm") else None})

    def _invia_vm(self, tar, vid, aggiungi_mem, conta, rip):
        """VM dell'utente: la legge Teleport stesso, senza password."""
        _, uri, nome = vid.split(":", 2)
        cartella = self._cartella_vm(vid)
        if f"{cartella}/vm.json" in rip["fatti"]:
            return  # arrivata tutta prima dell'interruzione
        vm = next((v for v in elenco_vm() if v["uri"] == uri and v["nome"] == nome), None)
        if not vm or vm["acceso"]:
            return
        prima = tar.offset
        try:
            vmh()["manda_vm"](tar, cartella, vm, conta, self._ripresa_cartella(rip, cartella))
        except OSError as e:
            if tar.offset != prima:
                registro(f"invio: disco della VM cambiato durante la copia ({e})")
                raise Caduta(T("Un file è cambiato durante la copia: lo rimando.")) from e
            # il disco non si apre: saltiamo solo questa VM, il resto continua
            registro(f"invio: VM utente saltata ({e})")
            self.avvisa("stato", T("La VM «{nome}» non si poteva leggere (accesa o disco mancante): saltata.",
                                   nome=nome))
            return
        arc = [f"{cartella}/disco{i}-{os.path.basename(p)}" for i, p in enumerate(vm["dischi"])]
        aggiungi_mem(f"{cartella}/vm.json", self._vm_json(vid, vm, arc, cartella))

    def _invia_vm_sistema(self, tar, ids, aggiungi_mem, conta, rip):
        """VM di sistema: le legge l'aiutante aperto con la password data prima.
        L'aiutante resta aperto fino alla fine: se il Wi-Fi cade si riprende senza password."""
        if not ids:
            return
        self._aspetta_drena()
        p = self.vm_proc
        if p is None or p.poll() is not None:
            raise Errore(T("Le macchine virtuali di sistema non sono piu' disponibili: riapri Teleport."))
        chieste = []
        for vid in ids:
            nome = vid.split(":", 2)[2]
            cartella = self._cartella_vm(vid)
            if nome in self.vm_sistema and f"{cartella}/vm.json" not in rip["fatti"]:
                r = self._ripresa_cartella(rip, cartella)
                chieste.append([nome, cartella] + ([r] if r else []))
        if not chieste:
            return
        self.avvisa("stato", T("Copio le macchine virtuali… non spegnere i PC."))
        per_cartella = {c[1]: c[0] for c in chieste}
        descr = {}
        # quello arrivato prima dell'interruzione conta come arrivato
        arrivati = {c[1]: set(c[2].get("fatti", [])) if len(c) == 3 else set() for c in chieste}
        nome_ok = re.compile(r"^vm/[0-9a-f]{12}/(descr\.json|tpm-stato\.tar|disco\d+-[^/]+|nvram-[^/]+)$")
        rotte = set()  # VM arrivate a meta': il loro vm.json non lo mandiamo
        ok = False
        sorgente = _DaPezzi(p.stdout)
        try:
            p.stdin.write((json.dumps(chieste) + "\n").encode())
            p.stdin.flush()
            with tarfile.open(fileobj=sorgente, mode="r|") as dentro:
                for ti in dentro:
                    if self.stop.is_set():
                        raise Errore("annullato")
                    m = nome_ok.match(ti.name)
                    cartella = ti.name.rsplit("/", 1)[0]
                    if not ti.isfile() or not m or cartella not in per_cartella:
                        raise Errore(T("Risposta non valida dall'aiutante delle VM."))
                    if m.group(1) == "descr.json":
                        if ti.size > 8 * 1024 * 1024:
                            raise Errore(T("Risposta non valida dall'aiutante delle VM."))
                        try:
                            d = json.loads(dentro.extractfile(ti).read())
                        except ValueError:
                            d = None
                        if not _descr_valida(d, per_cartella[cartella]):
                            raise Errore(T("Risposta non valida dall'aiutante delle VM."))
                        descr[cartella] = d
                        continue
                    if cartella not in descr:
                        raise Errore(T("Risposta non valida dall'aiutante delle VM."))
                    off = ti.pax_headers.get("BUCKY.offset")
                    if off is not None and not (rip["parziale"] and rip["parziale"]["nome"] == ti.name
                                                and str(rip["parziale"]["byte"]) == off):
                        raise Errore(T("Risposta non valida dall'aiutante delle VM."))
                    sorgente_file = _Riempi(dentro.extractfile(ti), ti.size)
                    tar.addfile(conta(ti), sorgente_file)
                    if sorgente_file.troncato:
                        rotte.add(cartella)
                        break  # lo stream dell'aiutante e' finito: il tar verso il PC nuovo resta valido
                    arrivati[cartella].add(m.group(1))
            sorgente.drena()
            ok = True
        except Caduta:
            if not self.stop.is_set():
                self._drena_dopo(sorgente, p)  # il PC nuovo tornera': l'aiutante resta pronto
            raise
        except (tarfile.TarError, OSError, Errore):
            if self.stop.is_set():
                raise
            self._chiudi_vm()  # aiutante in uno stato strano: meglio chiuderlo
        if not ok:
            self.avvisa("stato", T("Non riesco a leggere tutte le macchine virtuali di sistema."))
        for nome, cartella in ((c[0], c[1]) for c in chieste):
            vm = descr.get(cartella)
            arc = [f"{cartella}/disco{i}-{os.path.basename(x)}" for i, x in enumerate(vm["dischi"])] if vm else []
            servono = [a.rsplit("/", 1)[1] for a in arc]
            if vm and vm.get("nvram"):
                servono.append("nvram-" + os.path.basename(vm["nvram"]))
            if vm and vm.get("tpm"):
                servono.append("tpm-stato.tar")
            if (not vm or cartella in rotte
                    or not all(x in arrivati.get(cartella, ()) for x in servono)):
                registro(f"invio: VM di sistema saltata ({nome})")
                self.avvisa("stato", T("La VM «{nome}» non si poteva leggere (accesa o disco mancante): saltata.",
                                       nome=nome))
                continue
            vm["uri"] = "system"
            aggiungi_mem(f"{cartella}/vm.json", self._vm_json("vm:system:" + nome, vm, arc, cartella))

    def _aggiungi(self, tar, percorso, nome, h, rip, conta, salta_fatti):
        if not os.path.lexists(percorso):
            return
        rel = os.path.relpath(percorso, h)
        if escluso(rel) or rel in getattr(self, "esclusi", ()):
            return  # escluso sempre, o tolto a mano dal PC nuovo
        if os.path.islink(percorso):
            dest = os.readlink(percorso)
            if os.path.isabs(dest) or ".." in dest.split("/"):
                return  # niente link che puntano fuori
        try:
            self._metti(tar, percorso, nome, rip, conta, salta_fatti)
        except OSError:
            return
        if os.path.isdir(percorso) and not os.path.islink(percorso):
            try:
                figli = sorted(os.listdir(percorso))
            except OSError:
                return
            for e in figli:
                self._aggiungi(tar, os.path.join(percorso, e), nome + "/" + e, h, rip, conta, salta_fatti)

    def _riavvia(self):
        """Riparte con il Teleport portatile nuovo, tenendo porta aperta, firewall e codice:
        il PC nuovo si ricollega da solo con lo stesso codice."""
        import sys
        if self.annuncio:
            self.annuncio.stop()
            self.annuncio = None
        for f in PRIMA_DI_RIAVVIARE:
            try:
                f()
            except Exception:  # noqa: BLE001 - pulizia: non deve fermare il riavvio
                pass
        try:
            r, w = os.pipe()
            os.write(w, json.dumps({"sock": self.sock.fileno(), "porta": self.porta,
                                    "codice": self.codice, "fw": self.fw}).encode())
            os.close(w)
            os.set_inheritable(r, True)
            self.sock.set_inheritable(True)
            registro(f"invio: riparto con {self.riavvio}")
            shutil.rmtree(self.tmp, ignore_errors=True)
            argv = ["/usr/bin/python3", "-I", self.riavvio, "--continua", str(r)]
            os.execv(argv[0], argv)
        except OSError as e:
            registro(f"invio: riavvio non riuscito: {e}")
            self.avvisa("errore", T("Non riesco a far ripartire Teleport aggiornato: "
                                    "chiudilo e riaprilo sui due PC."))

    def chiudi(self):
        if self.stop.is_set() and self.annuncio is None and not self.fw:
            return
        self.stop.set()
        try:
            self.sock.close()
        except OSError:
            pass
        if self.annuncio:
            self.annuncio.stop()
            self.annuncio = None
        if self.fw:
            firewall("chiudi", self.porta)
            self.fw = False
        if self.vm_proc:
            self._chiudi_vm()
        shutil.rmtree(self.tmp, ignore_errors=True)


# ---------------------------------------------------------------- PC NUOVO
def _nel_cavo(ip):
    import ipaddress
    try:
        return any(ipaddress.ip_address(ip) in ipaddress.ip_network(r) for r, _ in CAVO_RETI)
    except ValueError:
        return False


def cerca_pc(secondi=4):
    """PC vecchi annunciati sulla rete locale (mDNS)."""
    if not shutil.which("avahi-browse"):
        return []
    r = run(["avahi-browse", "-rtpk", SERVICE], timeout=secondi + 6)
    trovati = {}
    if not r:
        return []
    for riga in r.stdout.splitlines():
        p = riga.split(";")
        if len(p) >= 9 and p[0] == "=" and p[2] == "IPv4":
            nome = re.sub(r"\\(\d{3})", lambda x: chr(int(x.group(1))), p[3])
            txt = {}
            for x in re.findall(r'"([^"]*)"', ";".join(p[9:])):
                k, _, v = x.replace("\\032", " ").partition("=")
                txt[k] = _pulito(v)
            chiave = (nome, p[8])
            if chiave in trovati and _nel_cavo(trovati[chiave]["ip"]) and not _nel_cavo(p[7]):
                continue  # stesso PC visto anche dal Wi-Fi: resta l'indirizzo del cavo, piu' veloce
            trovati[chiave] = {"nome": nome, "ip": p[7], "porta": int(p[8]),
                                     "os": txt.get("os", ""),
                                     "tipo": txt.get("tipo") if txt.get("tipo") in ("portatile", "fisso") else ""}
    return list(trovati.values())


class Ricezione:
    def __init__(self, ip, porta, codice):
        self.ip, self.porta = ip, int(porta)
        self.codice = normalizza_codice(codice)
        self.f = None
        self.conn = None
        self.nome_vecchio = ""
        self.stop = threading.Event()
        # per riprendere dopo un'interruzione
        self.fatti, self.parziale, self.ricevuti, self.corrente = set(), None, 0, None
        self.aggiornato = False                     # gia' mandato un aggiornamento al PC vecchio
        self.su_aggiornamento = lambda versione: None  # per la finestra
        self.su_aggiornamento_mio = lambda versione: None
        self.esclusi = []  # file e cartelle tolti a mano (scelta dei singoli file)

    def collega(self, riprendi=False):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # il PC vecchio lo verifichiamo col codice (SPAKE2)
        try:
            grezzo = socket.create_connection((self.ip, self.porta), timeout=15)
        except OSError as e:
            raise Caduta(T("Non riesco a raggiungere il PC vecchio ({e}).", e=e.strerror or e))
        tieni_viva(grezzo)
        try:
            self.conn = ctx.wrap_socket(grezzo)
            der = self.conn.getpeercert(binary_form=True)
            self.f = self.conn.makefile("rwb")
            m = ricevi(self.f, limite=64 * 1024)
        except (OSError, ssl.SSLError) as e:
            grezzo.close()
            raise Caduta(T("Non riesco a raggiungere il PC vecchio ({e}).", e=e)) from e
        # dalla 1.0.12 il PC vecchio dice la sua versione e, se e' piu' vecchia, si aggiorna
        # da solo dopo il codice: allora va bene anche un protocollo diverso
        if m.get("t") != "ciao" or (m.get("v") != VERSION and versione(m.get("app")) is None):
            self.chiudi()
            raise CodiceDiverso(T("Versione di Teleport diversa sui due PC: aggiorna tutti e due."))
        self.nome_vecchio = _pulito(m.get("nome", ""), 64)
        spake = Spake(self.codice, "A")
        try:
            conf_a, conf_b = spake.conferme(m.get("spake"), der)
        except ValueError:
            self.chiudi()
            raise CodiceDiverso(T("Risposta inattesa dal PC vecchio."))
        manda(self.f, {"t": "auth", "spake": spake.esadecimale(), "conferma": conf_a,
                       "nome": nome_pc(), "riprendi": bool(riprendi),
                       "v": VERSION, "app": VERSIONE_APP, "aggiorna": True, "prendo": True})
        r = ricevi(self.f, limite=64 * 1024)
        if r.get("t") != "ok":
            self.chiudi()
            raise CodiceDiverso(T("Il PC vecchio ha rifiutato il codice."))
        if not hmac.compare_digest(str(r.get("conferma", "")), conf_b):
            # chi risponde non conosce il codice: non e' il PC vecchio vero
            self.chiudi()
            raise CodiceDiverso(T("Il codice non corrisponde. Controlla le lettere sullo schermo del PC vecchio."))
        self.conn.settimeout(600)
        m = ricevi(self.f, limite=64 * 1024 * 1024)
        if m.get("t") == "aggiornami":
            return self._aggiorna_vecchio(riprendi)
        if m.get("t") == "aggiornati":
            return self._aggiorna_me(m)
        if m.get("t") == "errore":
            self.chiudi()
            msg = "".join(c for c in str(m.get("msg", "")) if c.isprintable())[:300].strip()
            raise CodiceDiverso(msg or T("Risposta inattesa dal PC vecchio."))
        if m.get("t") != "inventario" or not isinstance(m.get("voci"), list):
            raise Caduta(T("Risposta inattesa dal PC vecchio."))
        return m["voci"]

    def _aggiorna_me(self, m):
        """Il PC vecchio ha una versione piu' nuova: la ricevo (canale gia' autenticato col
        codice, stessi controlli del verso opposto) e riparto con lei."""
        registro(f"ricevo: il PC vecchio ha la versione {m.get('app')}, mi aggiorno")
        self.su_aggiornamento_mio(str(m.get("app")))
        try:
            self.conn.settimeout(120)
            percorso = ricevi_aggiornamento(self.f, m.get("app"))
        except Errore as e:
            try:
                manda(self.f, {"t": "errore", "msg": str(e)})
            except (OSError, ValueError):
                pass
            self.chiudi()
            raise
        except (OSError, ValueError) as e:
            self.chiudi()
            raise Caduta(T("La connessione si e' chiusa.")) from e
        try:
            manda(self.f, {"t": "riavvio"})
        except (OSError, ValueError):
            pass
        self.chiudi()
        raise RiavvioRicevente(percorso, m.get("app"))

    def _aggiorna_vecchio(self, riprendi):
        """Il PC vecchio ha una versione piu' vecchia: gli mandiamo la nostra (il canale e'
        gia' autenticato con il codice), lui riparte e noi ci ricolleghiamo da soli."""
        if self.aggiornato:
            self.chiudi()
            raise CodiceDiverso(T("Aggiornamento di Teleport non valido."))
        self.aggiornato = True
        registro("ricevo: il PC vecchio ha una versione piu' vecchia, gli mando la mia")
        self.su_aggiornamento(VERSIONE_APP)
        try:
            self.conn.settimeout(120)
            manda_aggiornamento(self.f)
            r = ricevi(self.f, limite=64 * 1024)
        except Errore:
            self.chiudi()
            raise
        except (OSError, ValueError) as e:
            self.chiudi()
            raise Caduta(T("La connessione si e' chiusa.")) from e
        self.chiudi()
        if r.get("t") == "errore":
            msg = "".join(c for c in str(r.get("msg", "")) if c.isprintable())[:300].strip()
            raise CodiceDiverso(msg or T("Aggiornamento di Teleport non valido."))
        if r.get("t") != "riavvio":
            raise Caduta(T("Risposta inattesa dal PC vecchio."))
        # il PC vecchio riparte con la versione nuova sulla stessa porta: riproviamo per 90 s
        limite = time.monotonic() + 90
        while True:
            if self.stop.is_set():
                raise Errore("annullato")
            time.sleep(2)
            try:
                return self.collega(riprendi)
            except Caduta:
                if time.monotonic() > limite:
                    raise

    def chiudi(self):
        for x in (self.f, self.conn):
            try:
                if x:
                    x.close()
            except OSError:
                pass

    def vm_sistema(self):
        """Chiede al PC vecchio le VM di sistema (li' compare la richiesta di password)."""
        manda(self.f, {"t": "vm_sistema"})
        m = ricevi(self.f, limite=32 * 1024 * 1024)
        if m.get("t") != "vm_sistema":
            raise Errore(T("Risposta inattesa dal PC vecchio."))
        if m.get("errore"):
            raise Errore(str(m["errore"]))
        return m.get("voci", [])

    def elenco(self, voce, rel=None):
        """Chiede al PC vecchio cosa c'e' in una cartella (per scegliere i singoli file)."""
        manda(self.f, {"t": "elenco", "voce": voce, "rel": rel})
        m = ricevi(self.f, limite=16 * 1024 * 1024)
        if m.get("t") != "elenco":
            raise Errore(T("Risposta inattesa dal PC vecchio."))
        if m.get("errore"):
            raise Errore(str(m["errore"]))
        fuori = []
        for x in m.get("voci", [])[:MAX_ELENCO]:
            if isinstance(x, dict) and _rel_sicuro(x.get("rel")):
                fuori.append({"rel": _rel_sicuro(x["rel"]), "nome": "".join(c for c in str(x.get("nome", "")) if c.isprintable())[:255],
                              "dir": bool(x.get("dir")), "byte": max(0, int(x.get("byte", 0) or 0)),
                              "n": max(0, int(x.get("n", 0) or 0))})
        return fuori

    def _prendi(self, scelte, riprendi=None):
        msg = {"t": "prendi", "voci": list(scelte), "esclusi": list(self.esclusi)}
        if riprendi is not None:
            msg["riprendi"] = riprendi
        manda(self.f, msg)
        m = ricevi(self.f)
        if m.get("t") != "via":
            raise Caduta(T("Risposta inattesa dal PC vecchio."))
        self.conn.settimeout(ATTESA_DATI)
        return int(m.get("byte", 0))

    def scarica(self, scelte, avvisa, stato=lambda s: None):
        """Scarica in una cartella di arrivo e restituisce il suo percorso.
        Se il collegamento cade, si ricollega da solo e riprende da dove era arrivato."""
        self.fatti, self.parziale, self.ricevuti, self.corrente = set(), None, 0, None
        try:
            totale = self._prendi(scelte)
        except (OSError, ValueError) as e:
            raise Caduta(str(e)) from e
        h = home()
        libero = shutil.disk_usage(h).free
        if totale > libero - 2 * 1024 ** 3:
            raise Errore(T("Spazio insufficiente: servono {a}, liberi {b}.", a=umano(totale), b=umano(libero)))
        base = os.path.join(h, ".local/share/teleport-linux")
        os.makedirs(base, exist_ok=True)
        arrivo = tempfile.mkdtemp(prefix="arrivo-", dir=base)
        registro(f"ricevo: {len(scelte)} voci, {totale} byte da {self.nome_vecchio}")
        interruzioni = 0
        try:
            while True:
                try:
                    esito = self._scarica_in(arrivo, totale, avvisa)
                    registro(f"ricevo: finito ({interruzioni} interruzioni)")
                    return esito
                except Caduta as e:
                    if self.stop.is_set():
                        raise Errore("annullato")
                    interruzioni += 1
                    self._segna_parziale(arrivo)
                    registro(f"ricevo: collegamento perso dopo {self.ricevuti} byte ({e}); "
                             f"arrivati {len(self.fatti)} elementi"
                             + (f", file a meta' {self.parziale['byte']} byte" if self.parziale else ""))
                    if interruzioni > 30:
                        raise Errore(T("Il collegamento cade troppo spesso: avvicina i PC al router e riprova."))
                    self._ricollega(scelte, stato)
        except BaseException:
            shutil.rmtree(arrivo, ignore_errors=True)  # niente password Wi-Fi lasciate in giro
            raise

    def _segna_parziale(self, arrivo):
        """Il file che stava arrivando: quanti byte ci sono e l'impronta dell'ultimo MB."""
        corrente, self.corrente = self.corrente, None
        self.parziale = None
        if not corrente:
            return
        nome, totale, mtime = corrente
        p = os.path.join(arrivo, nome)
        try:
            st = os.lstat(p)
            if stat.S_ISREG(st.st_mode) and os.path.realpath(p).startswith(os.path.realpath(arrivo) + "/"):
                self.parziale = {"nome": nome, "byte": st.st_size, "coda": coda_file(p, st.st_size),
                                 "totale": totale, "mtime": mtime}
        except OSError:
            pass

    def _ricollega(self, scelte, stato):
        self.chiudi()
        limite = time.monotonic() + RIPROVA_PER
        tentativo = 0
        if not hasattr(self, "ip_orig"):
            self.ip_orig = self.ip      # l'indirizzo con cui il codice e' gia' stato provato
            self.ip_buoni = {self.ip}   # indirizzi che hanno gia' dimostrato di conoscere il codice
            self.ip_scartati = set()    # trovati in rete ma non erano il PC vecchio
        while True:
            resto = int(limite - time.monotonic())
            if resto <= 0:
                registro(f"ricevo: il PC vecchio non risponde da {RIPROVA_PER // 60} minuti, rinuncio")
                raise Errore(T("Il PC vecchio non risponde da quasi un'ora. Controlla che sia acceso e sulla "
                               "stessa rete, poi riapri Teleport sui due PC e riprova."))
            stato(T("Collegamento perso. Riprovo da solo e riprendo da dove ero arrivato… ({m} min rimasti)",
                    m=max(1, (resto + 59) // 60)))
            if self.stop.wait(5 if tentativo else 3):
                raise Errore("annullato")
            tentativo += 1
            if tentativo % 3 == 0:
                self._ritrova()  # il PC vecchio puo' aver cambiato indirizzo dopo il Wi-Fi
                if self.stop.is_set():
                    raise Errore("annullato")
            try:
                self.collega(riprendi=True)
                self.ip_buoni.add(self.ip)  # ha passato il codice: e' davvero il PC vecchio
                self._prendi(scelte, ripresa_in_messaggio(self.fatti, self.parziale, self.ricevuti))
                registro(f"ricevo: ricollegato al tentativo {tentativo}")
                stato(T("Ricollegato! Riprendo da dove ero arrivato…"))
                return
            except CodiceDiverso as e:
                if self.ip not in self.ip_buoni:
                    # indirizzo trovato in rete che non conosce il codice: non e' il PC vecchio
                    registro(f"ricevo: {self.ip} non e' il PC vecchio, lo ignoro")
                    self.ip_scartati.add(self.ip)
                    self.ip = self.ip_orig
                    self.chiudi()
                    continue
                if str(e) in (T("Il PC vecchio ha rifiutato il codice."),
                              T("Il codice non corrisponde. Controlla le lettere sullo schermo del PC vecchio.")):
                    raise Errore(T("Teleport sul PC vecchio è stato chiuso o riaperto: "
                                   "ricomincia dal PC vecchio."))
                raise Errore(str(e))
            except (Caduta, OSError, ValueError, ssl.SSLError) as e:
                self.chiudi()
                if tentativo == 1 or tentativo % 12 == 0:  # circa una riga al minuto
                    registro(f"ricevo: tentativo {tentativo} verso {self.ip}:{self.porta} non riuscito "
                             f"({_pulito(e, 120)}); questo PC {ip_locale()}")
                continue

    def _ritrova(self):
        """Cerca di nuovo il PC vecchio in rete (mDNS): stesso nome e stessa porta, anche se
        ha un indirizzo nuovo. Chi si spaccia per lui non passa comunque il codice (SPAKE2)."""
        try:
            simili = [t["ip"] for t in cerca_pc(3)
                      if t.get("porta") == self.porta and t.get("ip")
                      and _pulito(t.get("nome", ""), 64) == self.nome_vecchio]
        except Exception:  # noqa: BLE001 - la ricerca e' solo un aiuto in piu'
            return
        if self.ip in simili:
            return  # l'indirizzo che usiamo c'e' ancora: niente cambi avanti e indietro
        nuovi = [ip for ip in simili if ip not in self.ip_scartati]
        if nuovi:
            registro(f"ricevo: il PC vecchio forse ora ha l'indirizzo {nuovi[0]} (prima {self.ip})")
            self.ip = nuovi[0]

    def _accoda(self, tar, ti, arrivo, off):
        """Riprende un file arrivato a meta': aggiunge in fondo solo la parte che mancava."""
        par = self.parziale
        try:
            totale = int(ti.pax_headers.get("BUCKY.totale", "-1"))
        except ValueError:
            totale = -1
        if not (par and par["nome"] == ti.name and par["byte"] == off and ti.isreg()
                and totale == par["totale"] == off + ti.size):
            raise Errore(T("Risposta inattesa dal PC vecchio."))
        tarfile.data_filter(ti, arrivo)  # stesso controllo del nome di tutti gli altri file
        p = os.path.join(arrivo, ti.name)
        if not os.path.realpath(p).startswith(os.path.realpath(arrivo) + "/"):
            raise Errore(T("Risposta inattesa dal PC vecchio."))
        fd = os.open(p, os.O_WRONLY | os.O_NOFOLLOW)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise Errore(T("Risposta inattesa dal PC vecchio."))
            os.ftruncate(fd, off)
            os.lseek(fd, off, os.SEEK_SET)
            self.corrente = (ti.name, totale, int(ti.mtime))
            src = tar.extractfile(ti)
            while True:
                b = src.read(1024 * 1024)
                if not b:
                    break
                while b:
                    n = os.write(fd, b)
                    b = b[n:]
            if os.fstat(fd).st_size != totale:
                raise Errore(T("Risposta inattesa dal PC vecchio."))
        finally:
            os.close(fd)

    def _scarica_in(self, arrivo, totale, avvisa):
        saltati = 0
        finito = False
        rete = _Contatore(self.f, totale, avvisa, self.stop, n0=self.ricevuti)
        try:
            with tarfile.open(fileobj=rete, mode="r|") as tar:
                for ti in tar:
                    if self.stop.is_set():
                        raise Errore("annullato")
                    rete.nome = ti.name
                    self.corrente = None
                    if not (ti.name.startswith(("home/", "xdg/", "meta/", "vm/"))):
                        saltati += 1
                        self.fatti.add(ti.name)
                        continue
                    off = ti.pax_headers.get("BUCKY.offset")
                    non_salvato = False
                    if off is not None:
                        try:
                            self._accoda(tar, ti, arrivo, int(off))
                        except (tarfile.FilterError, ValueError) as e:
                            raise Errore(T("Risposta inattesa dal PC vecchio.")) from e
                    else:
                        if ti.isreg():
                            self.corrente = (ti.name, ti.size, int(ti.mtime))
                        try:
                            tar.extract(ti, arrivo, filter="data")
                        except (tarfile.FilterError, OSError):
                            saltati += 1
                            non_salvato = True
                            if ti.isreg():  # es. disco pieno: niente file tronchi applicati come buoni
                                q = os.path.join(arrivo, ti.name)
                                if os.path.realpath(q).startswith(os.path.realpath(arrivo) + "/") \
                                        and os.path.isfile(q) and not os.path.islink(q):
                                    try:
                                        os.remove(q)
                                    except OSError:
                                        pass
                    self.corrente = None
                    if self.parziale and self.parziale["nome"] == ti.name:
                        self.parziale = None
                    if not non_salvato:
                        self.fatti.add(ti.name)  # se non si e' salvato (disco pieno) alla ripresa torna
                    if ti.name == "meta/voci.json":
                        finito = True
                        break  # l'ultimo elemento: e' arrivato tutto
        except (tarfile.ReadError, tarfile.StreamError) as e:
            raise Caduta(str(e)) from e  # flusso interrotto a meta'
        finally:
            self.ricevuti = rete.n
        if not finito:
            raise Caduta(T("La connessione si e' chiusa."))
        try:
            manda(self.f, {"t": "ricevuto"})  # il PC vecchio sa che e' arrivato tutto
        except (OSError, ValueError):
            pass
        if self.parziale:
            # il file a meta' non e' piu' arrivato (cancellato sul PC vecchio): niente file tronchi
            q = os.path.join(arrivo, self.parziale["nome"])
            if os.path.realpath(q).startswith(os.path.realpath(arrivo) + "/") and os.path.isfile(q) \
                    and not os.path.islink(q):
                os.remove(q)
            self.parziale = None
        avvisa((max(int(totale), 1), max(int(totale), 1), ""))
        return arrivo, saltati

    def concludi(self, riassunto):
        try:
            manda(self.f, {"t": "fine", "riassunto": riassunto})
        except (OSError, ValueError):
            pass
        self.chiudi()


# ---------------------------------------------------------------- applicazione
def _sposta(src, dst, sostituisci, backup):
    """Sposta src in dst. File utente: se c'e' gia' e differisce, tiene tutti e due.
    Configurazioni: salva la vecchia in backup e mette quella nuova."""
    if os.path.isdir(src) and not os.path.islink(src):
        if os.path.lexists(dst) and not os.path.isdir(dst):
            if sostituisci:
                _metti_in_backup(dst, backup)
            else:
                dst = _nome_libero(dst)
        os.makedirs(dst, exist_ok=True)
        for e in os.listdir(src):
            _sposta(os.path.join(src, e), os.path.join(dst, e), sostituisci, backup)
        return
    if os.path.lexists(dst):
        try:
            a, b = os.lstat(src), os.lstat(dst)
            if a.st_size == b.st_size and int(a.st_mtime) == int(b.st_mtime):
                return
        except OSError:
            pass
        if sostituisci:
            _metti_in_backup(dst, backup)
        else:
            dst = _nome_libero(dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst)


def _metti_in_backup(dst, backup):
    rel = os.path.relpath(dst, home())
    b = os.path.join(backup, rel)
    os.makedirs(os.path.dirname(b), exist_ok=True)
    shutil.move(dst, b)


def _nome_libero(dst):
    radice, est = os.path.splitext(dst)
    i = 1
    while True:
        cand = f"{radice} ({T('dal vecchio PC')}{'' if i == 1 else ' ' + str(i)}){est}"
        if not os.path.lexists(cand):
            return cand
        i += 1


def applica(arrivo, avvisa=lambda s: None):
    """Mette al loro posto file e impostazioni. Restituisce un riassunto e le app da installare."""
    h = home()
    backup = os.path.join(h, ".local/share/teleport-linux",
                          "backup-" + time.strftime("%Y%m%d-%H%M%S"))
    fatto = []
    # 1) cartelle utente, mappate con xdg-user-dirs del PC nuovo
    xdg = os.path.join(arrivo, "xdg")
    if os.path.isdir(xdg):
        for k in os.listdir(xdg):
            dest = xdg_dir(k, h) or os.path.join(h, XDG_NOMI.get(k, k))
            avvisa(T("Sistemo {x}...", x=os.path.basename(dest)))
            _sposta(os.path.join(xdg, k), dest, False, backup)
        fatto.append("cartelle personali")
    # 2) resto della home
    hp = os.path.join(arrivo, "home")
    if os.path.isdir(hp):
        for e in os.listdir(hp):
            src = os.path.join(hp, e)
            config = e.startswith(".")
            avvisa(T("Sistemo {x}...", x=e))
            _sposta(src, os.path.join(h, e), config, backup)
        fatto.append("file e impostazioni delle app")
    for p in (".ssh", ".gnupg"):
        d = os.path.join(h, p)
        if os.path.isdir(d):
            os.chmod(d, 0o700)
            for radice, dirs, files in os.walk(d):
                for x in files:
                    os.chmod(os.path.join(radice, x), 0o600 if not x.endswith(".pub") else 0o644)
    # 3) impostazioni GNOME
    meta = os.path.join(arrivo, "meta")
    di = os.path.join(meta, "dconf.ini")
    if os.path.isfile(di):
        avvisa(T("Applico le impostazioni di GNOME..."))
        if carica_dconf(di):
            fatto.append("impostazioni di GNOME")
    # 4) Wi-Fi
    wj = os.path.join(meta, "wifi.json")
    if os.path.isfile(wj):
        avvisa(T("Aggiungo le reti Wi-Fi..."))
        try:
            with open(wj) as f:
                n = aggiungi_wifi(json.load(f))
        except (OSError, ValueError, TypeError, AttributeError) as e:
            registro(f"reti Wi-Fi non importate: {type(e).__name__}")
            n = 0
        finally:
            os.remove(wj)  # contiene password: non lo lasciamo in giro, neanche dopo un errore
        if n:
            fatto.append(T("{n} reti Wi-Fi", n=n))
    # 5) macchine virtuali
    vmd = os.path.join(arrivo, "vm")
    vms = []
    if os.path.isdir(vmd):
        nvm, salvate = 0, 0
        for c in sorted(os.listdir(vmd)):
            esito = importa_vm(os.path.join(vmd, c), avvisa, vms)
            nvm += esito == "definita"
            salvate += esito == "salvata"
        if nvm:
            fatto.append(T("{n} macchine virtuali", n=nvm))
        if salvate:
            fatto.append(T("{n} macchine virtuali salvate in «Macchine virtuali»", n=salvate))
    # 6) app
    app = {"apt": [], "flatpak": [], "mancanti": [], "server": []}
    aj = os.path.join(meta, "app.json")
    if os.path.isfile(aj):
        with open(aj) as f:
            app = app_da_installare(json.load(f))
    shutil.rmtree(arrivo, ignore_errors=True)
    registro("applicato: " + ", ".join(str(x) for x in fatto))
    return fatto, app, backup if os.path.isdir(backup) else None, vms


def _nome_sicuro(s):
    s = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(s))[:80].strip("._")
    return s or "vm"


def _descr_valida(d, nome):
    """Descrizione di una VM mandata dall'aiutante di root: solo i campi che usiamo."""
    if not isinstance(d, dict) or not isinstance(nome, str) or d.get("nome") != nome:
        return False
    if not isinstance(d.get("dischi"), list) or not all(isinstance(x, str) for x in d["dischi"]):
        return False
    return (isinstance(d.get("xml"), str) and isinstance(d.get("nvram") or "", str)
            and isinstance(d.get("tpm") or "", str) and isinstance(d.get("uuid") or "", str))


UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
TPM_NOME_RE = re.compile(r"^tpm2/[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


def estrai_tpm(archivio, dest, uid=None, gid=None):
    """Estrae lo stato del TPM: solo file normali tpm2/<nome>, piccoli, senza link.
    Stesso controllo usato dall'aiutante di root per le VM di sistema."""
    with tarfile.open(archivio, "r:") as t:
        membri = []
        for m in t.getmembers():
            if not m.isfile() or not TPM_NOME_RE.match(m.name) or m.size > 4 * 1024 * 1024:
                continue
            if any(x.name == m.name for x in membri) or len(membri) >= 64:
                continue
            membri.append(m)
        if not membri:
            return False
        os.makedirs(os.path.join(dest, "tpm2"), mode=0o700)
        for m in membri:
            p = os.path.join(dest, m.name)
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as out:
                shutil.copyfileobj(t.extractfile(m), out)
    return True


# Cosa teniamo dell'XML che arriva dall'altro PC. Tutto il resto viene tolto: una VM
# definita qui non deve poter leggere dischi/cartelle/USB/file di questo PC, lanciare
# programmi (emulator, qemu:commandline), avviare un kernel esterno, scrivere log
# dove vuole, bloccare il PC (priorita' real-time) o aprire porte.
XML_RADICE_OK = {"name", "uuid", "title", "description", "memory", "currentMemory",
                 "vcpu", "vcpus", "iothreads", "os", "features", "cpu", "clock", "on_poweroff",
                 "on_reboot", "pm", "devices", "genid"}
XML_OS_OK = {"type", "loader", "nvram", "boot", "bootmenu", "bios"}
XML_DEV_OK = {"disk", "controller", "interface", "input", "graphics", "video", "sound",
              "console", "serial", "channel", "tpm", "memballoon", "rng", "watchdog", "hub",
              "panic", "iommu"}
FIRMWARE_OK = ("/usr/share/OVMF/", "/usr/share/qemu/", "/usr/share/edk2/", "/usr/share/AAVMF/",
               "/usr/share/ovmf/")
DISCO_FIGLI_OK = {"driver", "source", "target", "boot", "address", "readonly", "shareable",
                  "serial", "wwn", "blockio", "iotune", "alias"}
DISCO_DRIVER_OK = {"name", "type", "cache", "discard", "io", "detect_zeroes"}


def _firmware_ok(p):
    p = (p or "").strip()
    return (p.startswith(FIRMWARE_OK) and os.path.isfile(p)
            and os.path.realpath(p).startswith(FIRMWARE_OK))


def _tieni_figli(el, ammessi):
    for x in list(el):
        if x.tag not in ammessi:
            el.remove(x)


def _tieni_attr(el, ammessi):
    for k in list(el.attrib):
        if k not in ammessi:
            del el.attrib[k]


def formato_disco(p):
    """'raw' o 'qcow2' se il disco e' sicuro da dare a libvirt, altrimenti None.
    Un qcow2 puo' nominare nella sua intestazione un altro file del PC (backing file,
    data-file): quelli li rifiutiamo, anche se l'XML e' pulito."""
    if not shutil.which("qemu-img") or not os.path.isfile(p) or os.path.islink(p):
        return None
    r = run(["qemu-img", "info", "-U", "--output=json", "--", p], timeout=120)
    try:
        info = json.loads(r.stdout) if r and r.returncode == 0 else None
    except ValueError:
        info = None
    if not isinstance(info, dict) or info.get("format") not in ("raw", "qcow2"):
        return None
    if info.get("backing-filename") or info.get("full-backing-filename"):
        return None
    spec = info.get("format-specific") or {}
    if isinstance(spec, dict) and isinstance(spec.get("data"), dict) and spec["data"].get("data-file"):
        return None
    return info["format"]


def pulisci_xml_vm(radice, nuovi, nvram_nuovo, formati=None, rete="network"):
    """Toglie dall'XML della VM tutto quello che tocca questo PC. Modifica radice.
    formati: disco originale -> 'raw'/'qcow2' controllato con qemu-img.
    rete: "network" (rete «default» di libvirt) o "user" (VM dell'utente, senza permessi)."""
    for el in list(radice):
        if el.tag not in XML_RADICE_OK:  # anche qemu:commandline, sysinfo, cputune, on_crash
            radice.remove(el)
    os_el = radice.find("os")
    if os_el is not None:
        _tieni_attr(os_el, {"firmware"})
        _tieni_figli(os_el, XML_OS_OK)  # kernel, initrd, cmdline, dtb, acpi, smbios...
        for el in os_el.findall("loader"):
            if not _firmware_ok(el.text):
                os_el.remove(el)
                if el.get("type") == "pflash":
                    os_el.set("firmware", "efi")  # libvirt sceglie l'UEFI di questo PC
            else:
                _tieni_attr(el, {"type", "secure"})
                el.set("readonly", "yes")
                _tieni_figli(el, set())
        for el in os_el.findall("nvram"):
            t = el.get("template")
            el.attrib.clear()
            _tieni_figli(el, set())
            if t and _firmware_ok(t):
                el.set("template", t)
            if nvram_nuovo:
                el.text = nvram_nuovo
            else:
                os_el.remove(el)  # libvirt ne crea una nuova dal modello
    if radice.find("pm") is not None:
        _tieni_figli(radice.find("pm"), {"suspend-to-mem", "suspend-to-disk"})
    dev = radice.find("devices")
    if dev is None:
        return
    for el in list(dev):
        tipo = el.get("type", "")
        via = el.tag not in XML_DEV_OK
        if via:
            pass  # hostdev, filesystem, redirdev, shmem, smartcard, vsock, audio, memory...
        elif el.tag == "disk":
            s = el.find("source")
            if tipo == "file" and el.get("device", "disk") == "disk" and s is not None \
                    and s.get("file") in nuovi:
                orig = s.get("file")
                nuovo = nuovi[orig]
                if formati is not None:
                    if not formati.get(orig):
                        dev.remove(el)
                        continue
                    if el.find("driver") is None:
                        ET_SubElement(el, "driver").set("name", "qemu")
                    el.find("driver").set("type", formati[orig])
                _tieni_figli(el, DISCO_FIGLI_OK)
                s.attrib.clear()
                s.set("file", nuovo)
                _tieni_figli(s, set())
                for d in el.findall("driver"):
                    _tieni_attr(d, DISCO_DRIVER_OK)
                    if d.get("type", "raw") not in ("raw", "qcow2"):
                        via = True
                    _tieni_figli(d, set())
                ET_SubElement(el, "backingStore")  # vuoto: nessun file "sotto" al disco
            elif el.get("device") in ("cdrom", "floppy"):
                _tieni_figli(el, {"driver", "target", "address", "readonly", "boot", "alias"})
                el.set("type", "file")  # lettore vuoto
            else:
                via = True  # disco non trasferito, blocco, rete, volume, cartella
        elif el.tag == "interface":
            _tieni_figli(el, {"mac", "model", "address", "boot", "link", "mtu"})
            el.attrib.clear()
            if rete == "user":  # in qemu:///session la rete «default» non c'e'
                el.set("type", "user")
            else:
                el.set("type", "network")
                ET_SubElement(el, "source").set("network", "default")
        elif el.tag == "graphics":
            if tipo not in ("spice", "vnc"):
                via = True
            else:
                _tieni_attr(el, {"type", "keymap", "passwd", "defaultMode"})
                _tieni_figli(el, set())  # niente listen esterni, niente gl rendernode
                el.set("autoport", "yes")
                l = ET_SubElement(el, "listen")
                l.set("type", "address")
                l.set("address", "127.0.0.1")
        elif el.tag == "video":
            _tieni_figli(el, {"model", "address", "alias"})
            for m in el.findall("model"):
                _tieni_attr(m, {"type", "heads", "vram", "ram", "vgamem", "primary"})
                _tieni_figli(m, set())  # niente acceleration/rendernode
        elif el.tag in ("serial", "console", "channel"):
            if tipo in ("pty", "spicevmc") or (tipo == "unix" and el.tag == "channel"):
                _tieni_figli(el, {"target", "address", "alias"})  # via log, source...
            elif tipo == "spiceport":
                _tieni_figli(el, {"target", "address", "alias", "source"})
                for s in el.findall("source"):
                    _tieni_attr(s, {"channel"})
                    _tieni_figli(s, set())
            else:
                via = True  # file, tcp, udp, dev, pipe...
            for t in el.findall("target"):
                _tieni_attr(t, {"type", "name", "port"})
                _tieni_figli(t, {"model"})
        elif el.tag == "input":
            via = tipo not in ("tablet", "mouse", "keyboard")
            _tieni_figli(el, {"address", "alias"})
        elif el.tag == "tpm":
            b = el.find("backend")
            via = b is None or b.get("type") != "emulator"
            if not via:
                _tieni_figli(el, {"backend", "alias"})
                _tieni_attr(b, {"type", "version"})
                _tieni_figli(b, {"active_pcr_banks"})
        elif el.tag == "rng":
            b = el.find("backend")
            via = (b is None or b.get("model") != "random"
                   or (b.text or "/dev/urandom").strip() not in ("/dev/urandom", "/dev/random"))
        elif el.tag == "sound":
            _tieni_figli(el, {"codec", "address", "alias"})  # via <audio id=...>
        elif el.tag == "watchdog":
            if el.get("action") == "dump":
                el.set("action", "reset")
        elif el.tag == "memballoon":
            _tieni_figli(el, {"address", "alias", "stats"})
        if via:
            dev.remove(el)
    for padre in list(dev.iter()):
        for x in list(padre):
            if x.tag == "seclabel" or x.tag.startswith("{"):
                padre.remove(x)


def ET_SubElement(padre, tag):
    from xml.etree.ElementTree import SubElement
    return SubElement(padre, tag)


def importa_vm(cartella, avvisa, dove=None, ripresa=False):
    """Ricrea la VM e la registra in libvirt, cosi' compare in Virtual Machine Manager.
    Restituisce 'definita', 'salvata' o 'errore'. In dove (lista) aggiunge dove trovarla:
    {"nome", "esito", "cartella", "uri", "motivo", "codice"}. Con ripresa=True la cartella
    e' gia' quella in «Macchine virtuali» (nuovo tentativo dopo aver installato libvirt)."""
    dove = dove if dove is not None else []
    try:
        with open(os.path.join(cartella, "vm.json")) as f:
            info = json.load(f)
        if not isinstance(info, dict):
            raise ValueError
    except (OSError, ValueError):
        return "errore"
    perche = {"codice": "", "motivo": ""}

    def motivo(codice, testo):
        if not perche["codice"]:
            perche["codice"], perche["motivo"] = codice, testo
    uri = info.get("uri") if info.get("uri") in URI else "session"
    nome = _nome_sicuro(info.get("nome"))
    xml = str(info.get("xml", ""))
    import xml.etree.ElementTree as ET
    try:
        radice = ET.fromstring(xml)
        if radice.tag != "domain":
            raise ET.ParseError("non e' una VM")
    except ET.ParseError:
        radice = None
    # l'uuid giusto e' quello dell'XML (serve per il TPM)
    uuid = ((radice.findtext("uuid") if radice is not None else "") or "").strip()
    avvisa(T("Sistemo la VM «{nome}»...", nome=nome))
    h = home()
    nuovi, formati = {}, {}
    spostati = []  # (da, a) dei file spostati tra le VM dell'utente: se libvirt rifiuta, tornano indietro
    def libvirt_vivo(u):
        r = _virsh(u, "uri", timeout=20)
        return bool(r and r.returncode == 0 and r.stdout.strip())
    # al nuovo tentativo i file sono in «Macchine virtuali» e l'aiutante di sistema non li accetta:
    # la VM va tra quelle dell'utente (compare lo stesso in Virtual Machine Manager)
    if uri == "system" and not ripresa and libvirt_vivo("system"):
        dest_dir = "/var/lib/libvirt/images"
    else:
        dest_dir = os.path.join(h, ".local/share/libvirt/images")
        uri = "session"
    # virsh da solo non basta (nella lite c'e' libvirt-clients ma non il servizio)
    ok_virsh = radice is not None and libvirt_vivo(uri)
    if radice is None:
        motivo("xml", T("La descrizione della VM non è leggibile."))
    elif not ok_virsh:
        motivo("manca", T("Su questo PC manca Virtual Machine Manager (libvirt), oppure il servizio è spento."))
    if ok_virsh:
        # c'e' gia' una VM con lo stesso nome o uuid: non la sovrascriviamo
        nome_xml = (radice.findtext("name") or "").strip()
        dove_cerco = [uri] + (["system"] if ripresa and uri != "system" else [])
        for chi, u in ((c, u) for c in (nome_xml, uuid) for u in dove_cerco):
            r = _virsh(u, "domuuid", "--", chi, timeout=20) if chi else None
            if r and r.returncode == 0:
                avvisa(T("La VM «{nome}» c'e' gia' su questo PC: la metto in una cartella.", nome=nome))
                motivo("doppia", T("Su questo PC c'è già una VM con lo stesso nome: non l'ho sovrascritta."))
                ok_virsh = False
                break
    if ok_virsh and _vuole_efi(radice) and not efi_presente():
        # niente firmware UEFI su questo PC: non tocchiamo i file, si registra dopo aver installato ovmf
        motivo("uefi", T("Manca il firmware UEFI per le VM (pacchetto ovmf)."))
        ok_virsh = False
    if ok_virsh and ripresa and any(not os.path.isfile(os.path.join(cartella, os.path.basename(str(d.get("arc", "")))))
                                    for d in info.get("dischi", [])):
        # al nuovo tentativo tutti i dischi devono essere ancora nella cartella, se no la VM nascerebbe vuota
        motivo("disco-via", T("Un disco della VM non è più nella cartella."))
        ok_virsh = False
    if ok_virsh:
        for d in info.get("dischi", []):
            src = os.path.join(cartella, os.path.basename(str(d.get("arc", ""))))
            if not os.path.isfile(src):
                continue
            base = _nome_sicuro(os.path.basename(str(d.get("orig", "disco"))))
            fmt = formato_disco(src)
            if not fmt:
                avvisa(T("Il disco della VM «{nome}» non è un formato sicuro (raw/qcow2 senza file collegati): "
                         "la metto in una cartella.", nome=nome))
                motivo("disco", T("Il disco non è in un formato sicuro (raw o qcow2 senza file collegati)."))
                ok_virsh = False
                break
            formati[str(d.get("orig"))] = fmt
            if uri == "system":
                r = run(["pkexec", os.path.join(LIB, "installa-disco-vm"), src, base], timeout=3600)
                if not r or r.returncode != 0 or not r.stdout.strip().startswith(dest_dir + "/"):
                    motivo("permesso", T("Il disco non è stato copiato tra le VM di sistema (password non data?)."))
                    ok_virsh = False
                    break
                if os.path.lexists(src):
                    os.remove(src)  # copiato (non spostato) da root: togliamo la copia di arrivo
                nuovi[str(d.get("orig"))] = r.stdout.strip()
            else:
                os.makedirs(dest_dir, exist_ok=True)
                dst = os.path.join(dest_dir, base)
                if os.path.exists(dst):
                    dst = _nome_libero(dst)
                shutil.move(src, dst)
                spostati.append((src, dst))
                nuovi[str(d.get("orig"))] = dst
    nvram_nuovo = ""
    nv = info.get("nvram") if isinstance(info.get("nvram"), dict) else None
    if ok_virsh and nv:
        src = os.path.join(cartella, os.path.basename(str(nv.get("arc", ""))))
        if os.path.isfile(src) and not nvram_compatibile(src):
            # NVRAM fatta per un altro firmware (es. 2 MB contro 4 MB): con quella la VM non parte.
            # Senza, libvirt ne crea una nuova; Windows e Linux ripartono dal loro avvio di riserva.
            registro("NVRAM della VM non compatibile con l'UEFI di questo PC: ne uso una nuova")
            src = ""  # non si usa: con questo firmware non servirebbe (in «Macchine virtuali» resta)
        if src and os.path.isfile(src):
            base = _nome_sicuro(nome + "_VARS.fd")
            if uri == "system":
                r = run(["pkexec", os.path.join(LIB, "installa-disco-vm"), src, base], timeout=600)
                if r and r.returncode == 0 and r.stdout.strip().startswith(dest_dir + "/"):
                    nvram_nuovo = r.stdout.strip()
                    if os.path.lexists(src):
                        os.remove(src)
            else:
                d = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(h, ".config"),
                                 "libvirt", "qemu", "nvram")
                os.makedirs(d, exist_ok=True)
                dst = os.path.join(d, base)
                if os.path.exists(dst):
                    dst = _nome_libero(dst)
                shutil.move(src, dst)
                spostati.append((src, dst))
                nvram_nuovo = dst
    tpm = os.path.join(cartella, "tpm-stato.tar") if info.get("tpm") else ""
    if ok_virsh and tpm and os.path.isfile(tpm) and UUID_RE.match(uuid):
        tpm_ok = False
        if uri == "system":
            r = run(["pkexec", os.path.join(LIB, "installa-disco-vm"), "--tpm", tpm, uuid.lower()], timeout=600)
            tpm_ok = bool(r and r.returncode == 0)
        else:
            d = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(h, ".config"),
                             "libvirt", "qemu", "swtpm", uuid.lower())
            if not os.path.exists(d):
                try:
                    tpm_ok = estrai_tpm(tpm, d)
                except (OSError, tarfile.TarError):
                    tpm_ok = False
        if tpm_ok and os.path.lexists(tpm):
            os.remove(tpm)
        elif not tpm_ok:
            # senza il TPM giusto Windows non parte (BitLocker): non definiamo, salviamo in cartella
            avvisa(T("Il TPM della VM «{nome}» non e' stato installato: la metto in una cartella.", nome=nome))
            motivo("tpm", T("Il TPM della VM non è stato installato (serve swtpm): senza, Windows non parte."))
            ok_virsh = False
    import copy
    def xml_pulito(mappa, nv, fm=None):
        if radice is None:
            return ""
        r2 = copy.deepcopy(radice)
        pulisci_xml_vm(r2, mappa, nv, fm, "user" if uri == "session" else "network")
        if ok_virsh:
            sistema_macchina(r2, uri)
        return ET.tostring(r2, encoding="unicode")
    testo = xml_pulito(nuovi, nvram_nuovo, formati)
    if ok_virsh:
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
            f.write(testo)
        r = _virsh(uri, "define", f.name)
        os.unlink(f.name)
        if r and r.returncode == 0:
            registro(f"VM definita in libvirt ({uri})")
            nome_vm = (radice.findtext("name") or nome).strip()
            if uri == "system" and radice.find("devices/interface") is not None:
                rete_default_attiva()
            if uri == "session":
                virt_manager_vede_session()
            if ripresa:  # i dischi sono andati tra le VM: togliamo quello che resta nella cartella
                for x in ("vm.json", ".teleport-vm.json", "LEGGIMI.txt", nome + ".xml"):
                    if os.path.lexists(os.path.join(cartella, x)):
                        os.remove(os.path.join(cartella, x))
                try:
                    os.rmdir(cartella)
                except OSError:
                    pass
            dove.append({"nome": nome_vm, "esito": "definita", "uri": URI[uri], "motivo": "", "codice": "",
                         "cartella": os.path.dirname(next(iter(nuovi.values()), "")) or dest_dir})
            return "definita"
        errore = ((r.stderr if r else "") or "").strip().splitlines()
        errore = errore[-1][:200] if errore else ""
        registro(f"virsh define non riuscito ({uri}): {errore}")
        for da, a in reversed(spostati):  # i file tornano nella cartella, dove si possono riprovare
            if os.path.isfile(a) and not os.path.lexists(da):
                shutil.move(a, da)
                nuovi = {k: v for k, v in nuovi.items() if v != a}
                if nvram_nuovo == a:
                    nvram_nuovo = ""
        e_min = errore.lower()
        if "firmware" in e_min and ("unable to find" in e_min or "no firmware" in e_min or "not found" in e_min):
            motivo("define", T("Manca il firmware UEFI per le VM (pacchetto ovmf)."))
        else:
            motivo("define", T("libvirt non ha accettato la VM: {e}", e=errore or "?"))
    # niente virt-manager (es. Bucky Linux lite) o errore: salviamo tutto in una cartella
    if ripresa:
        dest = cartella
    else:
        dest = os.path.join(h, T("Macchine virtuali"), nome)
        if os.path.exists(dest):
            dest = _nome_libero(dest)
        os.makedirs(dest, exist_ok=True)
        for x in os.listdir(cartella):
            if x != "vm.json":
                shutil.move(os.path.join(cartella, x), os.path.join(dest, x))
        try:  # per riprovare a registrarla piu' tardi (per esempio dopo aver installato libvirt)
            with open(os.path.join(dest, ".teleport-vm.json"), "w") as f:
                json.dump(info, f)
        except OSError:
            pass
    # XML ripulito che punta ai file in questa cartella
    mappa = dict(nuovi)
    for d in info.get("dischi", []):
        q = os.path.join(dest, os.path.basename(str(d.get("arc", ""))))
        if str(d.get("orig")) not in mappa and os.path.isfile(q):
            mappa[str(d.get("orig"))] = q
    nv_q = nvram_nuovo
    if not nv_q and nv:
        q = os.path.join(dest, os.path.basename(str(nv.get("arc", ""))))
        nv_q = q if os.path.isfile(q) else ""
    testo = xml_pulito(mappa, nv_q)
    if testo:
        with open(os.path.join(dest, nome + ".xml"), "w") as f:
            f.write(testo)
    with open(os.path.join(dest, "LEGGIMI.txt"), "w") as f:
        f.write(T("Macchina virtuale arrivata dal vecchio PC. Installa Virtual Machine Manager "
                  "(virt-manager) e importa il disco, oppure usa: virsh define {x}", x=nome + ".xml") + "\n")
    if ripresa and os.path.lexists(os.path.join(dest, "vm.json")):
        os.remove(os.path.join(dest, "vm.json"))
    registro(f"VM salvata in una cartella ({perche['codice'] or '?'})")
    dove.append({"nome": nome, "esito": "salvata", "cartella": dest, "uri": "",
                 "motivo": perche["motivo"], "codice": perche["codice"]})
    return "salvata"


FIRMWARE_CODICE = ("/usr/share/qemu/firmware/*.json", "/usr/share/OVMF/OVMF_CODE*.fd",
                   "/usr/share/edk2/*/OVMF_CODE*.fd", "/usr/share/edk2-ovmf/*CODE*.fd",
                   "/usr/share/AAVMF/AAVMF_CODE*.fd", "/usr/share/qemu/edk2-*-code.fd")
FIRMWARE_VARS = ("/usr/share/OVMF/OVMF_VARS*.fd", "/usr/share/edk2/*/OVMF_VARS*.fd",
                 "/usr/share/edk2/*/*VARS*.fd", "/usr/share/edk2-ovmf/*VARS*.fd",
                 "/usr/share/AAVMF/AAVMF_VARS*.fd", "/usr/share/qemu/edk2-*-vars.fd")


def efi_presente():
    import glob
    return any(glob.glob(p) for p in FIRMWARE_CODICE)


def nvram_compatibile(p):
    """La NVRAM ricevuta ha la grandezza di un modello UEFI di questo PC? (se non si sa: si')"""
    import glob
    misure = {os.path.getsize(f) for pat in FIRMWARE_VARS for f in glob.glob(pat) if os.path.isfile(f)}
    try:
        return not misure or os.path.getsize(p) in misure
    except OSError:
        return False


def _vuole_efi(radice):
    os_el = radice.find("os")
    return os_el is not None and (os_el.get("firmware") == "efi"
                                  or any(l.get("type") == "pflash" for l in os_el.findall("loader")))


CARTELLE_VM = ("Macchine virtuali", "Virtual machines", "Machines virtuelles")
EST_DISCO = (".qcow2", ".qcow", ".img", ".raw")


def _dischi_in(c):
    try:
        nomi = sorted(os.listdir(c))
    except OSError:
        return []
    return [x for x in nomi if x.lower().endswith(EST_DISCO)
            and os.path.isfile(os.path.join(c, x)) and not os.path.islink(os.path.join(c, x))]


def _dischi_usati():
    """Dischi gia' usati da VM registrate (utente e, se si puo' leggere, sistema)."""
    usati = set()
    import xml.etree.ElementTree as ET
    for u in ("session", "system"):
        r = _virsh(u, "list", "--all", "--name", timeout=20)
        if not r or r.returncode != 0:
            continue
        for nome in r.stdout.split("\n"):
            nome = nome.strip()
            if not nome:
                continue
            x = _virsh(u, "dumpxml", "--", nome, timeout=20)
            try:
                rad = ET.fromstring(x.stdout) if x and x.returncode == 0 else None
            except ET.ParseError:
                rad = None
            for s in (rad.iter("source") if rad is not None else ()):
                if s.get("file"):
                    usati.add(os.path.realpath(s.get("file")))
    return usati


def cartelle_vm_da_recuperare():
    """VM copiate da Teleport (anche da versioni vecchie) rimaste in «Macchine virtuali».
    Solo cartelle fatte da Teleport (LEGGIMI, XML o NVRAM) con dischi che nessuna VM usa gia'."""
    h, fuori = home(), []
    usati = None
    for nome in dict.fromkeys((T("Macchine virtuali"),) + CARTELLE_VM):
        base = os.path.join(h, nome)
        if not os.path.isdir(base) or os.path.islink(base):
            continue
        for c in sorted(os.listdir(base)):
            p = os.path.join(base, c)
            if not os.path.isdir(p) or os.path.islink(p) or not _dischi_in(p):
                continue
            try:
                nomi = os.listdir(p)
            except OSError:
                continue
            if not any(x in ("LEGGIMI.txt", ".teleport-vm.json") or x.lower().endswith((".xml", ".fd"))
                       for x in nomi):
                continue  # dischi messi li' dall'utente: non sono nostri
            if usati is None:
                usati = _dischi_usati()
            if any(os.path.realpath(os.path.join(p, d)) in usati for d in _dischi_in(p)):
                continue  # gia' importata a mano in Virtual Machine Manager: non spostiamo niente
            fuori.append(p)
    return fuori


def _xml_minimo(nome, dischi, efi):
    """Una VM semplice per un disco arrivato senza descrizione: dischi SATA (partono anche con
    Windows senza driver virtio), rete, schermo, tablet; UEFI se c'era una NVRAM."""
    import platform
    import uuid as _uuid
    import xml.etree.ElementTree as ET
    d = ET.Element("domain", type="kvm" if os.path.exists("/dev/kvm") else "qemu")
    ET.SubElement(d, "name").text = nome
    ET.SubElement(d, "uuid").text = str(_uuid.uuid4())
    ET.SubElement(d, "memory", unit="MiB").text = "4096"
    ET.SubElement(d, "vcpu").text = "2"
    os_el = ET.SubElement(d, "os")
    if efi:
        os_el.set("firmware", "efi")
    arm = platform.machine() in ("aarch64", "arm64")
    ET.SubElement(os_el, "type", arch="aarch64" if arm else "x86_64", machine="virt" if arm else "q35").text = "hvm"
    f = ET.SubElement(d, "features")
    ET.SubElement(f, "acpi")
    if not arm:
        ET.SubElement(f, "apic")
    if os.path.exists("/dev/kvm"):
        ET.SubElement(d, "cpu", mode="host-passthrough")
    dev = ET.SubElement(d, "devices")
    for i, p in enumerate(dischi):
        k = ET.SubElement(dev, "disk", type="file", device="disk")
        ET.SubElement(k, "driver", name="qemu", type="qcow2")
        ET.SubElement(k, "source", file=p)
        ET.SubElement(k, "target", dev="sd" + "abcdefghij"[i % 10], bus="sata")
    i = ET.SubElement(dev, "interface", type="network")
    ET.SubElement(i, "source", network="default")
    ET.SubElement(i, "model", type="e1000e")
    ET.SubElement(dev, "graphics", type="vnc")  # c'e' in ogni QEMU (spice non sempre)
    v = ET.SubElement(dev, "video")
    ET.SubElement(v, "model", type="virtio")
    ET.SubElement(dev, "input", type="tablet", bus="usb")
    return ET.tostring(d, encoding="unicode")


def info_da_cartella(cartella):
    """Ricostruisce vm.json di una VM rimasta in cartella: dall'XML che Teleport ci ha lasciato,
    oppure (se manca) una VM semplice con i dischi trovati."""
    import xml.etree.ElementTree as ET
    nome = _nome_sicuro(os.path.basename(cartella.rstrip("/")))
    dischi = _dischi_in(cartella)
    if not dischi:
        return None
    fd = [x for x in sorted(os.listdir(cartella)) if x.lower().endswith(".fd")
          and os.path.isfile(os.path.join(cartella, x)) and not os.path.islink(os.path.join(cartella, x))]
    xml, usati, nv = "", [], None
    for x in sorted(os.listdir(cartella)):
        p = os.path.join(cartella, x)
        if not x.lower().endswith(".xml") or os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) > 1 << 20:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                testo = f.read()
            r = ET.fromstring(testo)
        except (OSError, ValueError, ET.ParseError):
            continue
        if r.tag != "domain":
            continue
        for s in r.iter("source"):
            b = os.path.basename(s.get("file") or "")
            if b in dischi and b not in usati:
                usati.append(b)
        n = r.find("os/nvram")
        if n is not None and os.path.basename((n.text or "").strip()) in fd:
            nv = os.path.basename(n.text.strip())
        if usati:
            xml = testo
            break
    if xml:
        r = ET.fromstring(xml)
        info_dischi = [{"arc": b, "orig": s.get("file")} for s in r.iter("source")
                       for b in [os.path.basename(s.get("file") or "")] if b in usati]
    else:
        percorsi = [os.path.join(cartella, b) for b in dischi]
        xml = _xml_minimo(nome, percorsi, bool(fd))
        info_dischi = [{"arc": b, "orig": p} for b, p in zip(dischi, percorsi)]
        nv = fd[0] if len(fd) == 1 else None
    info = {"uri": "session", "nome": nome, "xml": xml, "dischi": info_dischi}
    if nv:
        info["nvram"] = {"arc": nv}
    if os.path.isfile(os.path.join(cartella, "tpm-stato.tar")):
        info["tpm"] = True  # senza il suo TPM Windows chiede la chiave di BitLocker
    return info


def recupera_vm(cartella, avvisa, dove):
    """Registra in Virtual Machine Manager una VM rimasta in «Macchine virtuali», senza rifare
    il trasferimento (anche quelle copiate con versioni vecchie di Teleport)."""
    j = os.path.join(cartella, ".teleport-vm.json")
    if os.path.islink(j):
        return "errore"
    if not os.path.isfile(j):
        info = info_da_cartella(cartella)
        if not info:
            return "errore"
        with open(j, "w") as f:
            json.dump(info, f)
    return riprova_vm(cartella, avvisa, dove)


def riprova_vm(cartella, avvisa, dove):
    """Nuovo tentativo di registrare in libvirt una VM rimasta in «Macchine virtuali»."""
    j = os.path.join(cartella, ".teleport-vm.json")
    if not os.path.isfile(j) or os.path.islink(j):
        return "errore"
    v = os.path.join(cartella, "vm.json")
    if os.path.lexists(v):
        os.remove(v)  # mai scrivere attraverso un link
    shutil.copyfile(j, v)
    return importa_vm(cartella, avvisa, dove, ripresa=True)


def _macchine(uri):
    """Tipi di macchina che il QEMU di questo PC conosce (da virsh capabilities)."""
    r = _virsh(uri, "capabilities", timeout=30)
    if not r or r.returncode != 0:
        return None
    import xml.etree.ElementTree as ET
    try:
        cap = ET.fromstring(r.stdout)
    except ET.ParseError:
        return None
    nomi = set()
    for m in cap.iter("machine"):
        if m.text:
            nomi.add(m.text.strip())
        if m.get("canonical"):
            nomi.add(m.get("canonical"))
    return nomi


def sistema_macchina(radice, uri):
    """Se il tipo di macchina della VM (es. pc-q35-8.2) non c'e' nel QEMU di questo PC,
    usa il nome generico (q35 o pc): altrimenti la VM non si registra o non parte."""
    t = radice.find("os/type")
    if t is None or not t.get("machine"):
        return
    nomi = _macchine(uri)
    if not nomi or t.get("machine") in nomi:
        return
    m = t.get("machine")
    nuovo = "q35" if "q35" in m else "pc" if m.startswith("pc") else ""
    if nuovo and nuovo in nomi:
        t.set("machine", nuovo)
    else:
        del t.attrib["machine"]  # sceglie libvirt
    registro(f"tipo di macchina {m} non disponibile: uso {nuovo or 'quello predefinito'}")


def rete_default_attiva():
    """La rete «default» di libvirt deve essere accesa (e partire da sola), se no la VM non si avvia."""
    r = _virsh("system", "net-info", "default", timeout=20)
    if not r or r.returncode != 0:
        return False
    if re.search(r"^Active:\s+yes", r.stdout, re.M | re.I) is None:
        _virsh("system", "net-start", "default", timeout=30)
    if re.search(r"^Autostart:\s+yes", r.stdout, re.M | re.I) is None:
        _virsh("system", "net-autostart", "default", timeout=20)
    return True


def virt_manager_vede_session():
    """Virtual Machine Manager di solito mostra solo le VM di sistema: aggiungiamo la
    connessione «QEMU/KVM utente», cosi' le VM dell'utente compaiono nell'elenco."""
    if not shutil.which("gsettings"):
        return False
    schema = "org.virt-manager.virt-manager.connections"
    r = run(["gsettings", "list-schemas"], timeout=20)
    if not r or schema not in r.stdout.split():
        return False
    ok = True
    for chiave in ("uris", "autoconnect"):
        r = run(["gsettings", "get", schema, chiave], timeout=20)
        if not r or r.returncode != 0:
            return False
        if "\\" in r.stdout:
            return False  # valori con caratteri speciali: non li tocchiamo
        valori = re.findall(r"'([^']*)'", r.stdout)
        if "qemu:///session" in valori:
            continue
        if chiave == "uris" and not valori and libvirt_sistema_presente():
            valori.append("qemu:///system")  # elenco vuoto: senza, sparirebbero le VM di sistema
        valori.append("qemu:///session")
        r = run(["gsettings", "set", schema, chiave, "[" + ", ".join("'%s'" % v for v in valori) + "]"],
                timeout=20)
        ok = ok and bool(r and r.returncode == 0)
    return ok


def pacchetti_vm():
    """Pacchetti che servono per registrare e avviare le VM (Debian/Ubuntu), solo quelli che mancano."""
    if not shutil.which("dpkg-query") or not shutil.which("apt-get"):
        return []
    import platform
    serve = ["virt-manager", "libvirt-daemon-system", "qemu-utils", "swtpm-tools"]
    if platform.machine() in ("x86_64", "i686"):
        serve += ["qemu-system-x86", "ovmf"]
    elif platform.machine() in ("aarch64", "arm64"):
        serve += ["qemu-system-arm", "qemu-efi-aarch64"]
    else:
        serve.append("qemu-system")
    manca = []
    for p in serve:
        r = run(["dpkg-query", "-W", "-f=${Status}", p], timeout=20)
        if not r or "install ok installed" not in r.stdout:
            manca.append(p)
    return manca


SEZIONI_DCONF_NO = ("system/", "org/gnome/settings-daemon/plugins/power",
                    "org/gnome/desktop/peripherals/touchpad", "org/gnome/mutter/keybindings",
                    "org/gnome/shell/extensions/bucky", "org/gnome/evolution-data-server",
                    "org/gnome/desktop/app-folders/folders/ARTURO")


def carica_dconf(percorso):
    with open(percorso, encoding="utf-8", errors="replace") as f:
        testo = f.read()
    righe, salta = [], False
    for r in testo.splitlines():
        if r.startswith("[") and r.endswith("]"):
            sez = r[1:-1]
            salta = sez.startswith(SEZIONI_DCONF_NO)
        if salta:
            continue
        # sfondo che punta a un file che qui non c'e': lo saltiamo
        if r.startswith(("picture-uri=", "picture-uri-dark=")):
            uri = r.split("=", 1)[1].strip().strip("'")
            if uri.startswith("file://") and not os.path.exists(uri[7:].replace("%20", " ")):
                continue
        righe.append(r)
    r = run(["dconf", "load", "/"], timeout=60, input="\n".join(righe) + "\n")
    return bool(r and r.returncode == 0)


def aggiungi_wifi(reti):
    r = run(["nmcli", "-t", "-f", "NAME", "connection", "show"], timeout=20)
    esistenti = set(r.stdout.splitlines()) if r and r.returncode == 0 else set()
    n = 0
    for w in reti:
        nome = str(w.get("nome", ""))[:64]
        # l'SSID è al massimo 32 byte (non caratteri)
        ssid = str(w.get("ssid") or nome).encode("utf-8", "replace")[:32].decode("utf-8", "ignore")
        if not nome or nome in esistenti:
            continue
        cmd = ["nmcli", "connection", "add", "type", "wifi", "con-name", nome,
               "ifname", "*", "ssid", ssid, "connection.autoconnect", "yes"]
        km, psk = w.get("key_mgmt", ""), w.get("psk", "")
        if km in ("wpa-psk", "sae") and psk:
            cmd += ["wifi-sec.key-mgmt", km, "wifi-sec.psk", psk]
        elif km and km != "none":
            continue  # reti aziendali (802.1x): si configurano a mano
        aggiunta = _wifi_dbus(nome, ssid, km, psk)
        if aggiunta is None:  # niente GObject (caso raro): nmcli come prima
            q = run(cmd, timeout=30)
            aggiunta = bool(q and q.returncode == 0)
        if aggiunta:
            n += 1
    return n


def _wifi_dbus(nome, ssid, km, psk):
    """Aggiunge la rete parlando direttamente con NetworkManager (D-Bus): la password non
    finisce sulla riga di comando, dove altri utenti del PC potrebbero vederla.
    True/False = fatto/non fatto; None = D-Bus non disponibile da Python."""
    try:
        import uuid
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError):
        return None
    V = GLib.Variant
    try:
        impostazioni = {
            "connection": {"id": V("s", nome), "uuid": V("s", str(uuid.uuid4())),
                           "type": V("s", "802-11-wireless"), "autoconnect": V("b", True)},
        }
        impostazioni["802-11-wireless"] = {"ssid": V("ay", ssid.encode("utf-8")),
                                           "mode": V("s", "infrastructure")}
        impostazioni["ipv4"] = {"method": V("s", "auto")}
        impostazioni["ipv6"] = {"method": V("s", "auto")}
        if km in ("wpa-psk", "sae") and psk:
            impostazioni["802-11-wireless"]["security"] = V("s", "802-11-wireless-security")
            impostazioni["802-11-wireless-security"] = {"key-mgmt": V("s", km), "psk": V("s", str(psk))}
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        bus.call_sync("org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager/Settings",
                      "org.freedesktop.NetworkManager.Settings", "AddConnection",
                      V("(a{sa{sv}})", (impostazioni,)), GLib.VariantType.new("(o)"),
                      Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 60000, None)
        return True
    except GLib.Error as e:
        registro(f"rete Wi-Fi non aggiunta: {e.message}")
        return False
    except Exception as e:  # dati strani nel file (es. caratteri non validi): rete saltata
        registro(f"rete Wi-Fi non aggiunta: {type(e).__name__}")
        return False


def app_da_installare(dati):
    r = run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Abbrev}\n"], timeout=60)
    installati = set()
    if r and r.returncode == 0:
        for riga in r.stdout.splitlines():
            p = riga.split()
            if len(p) >= 2 and p[1].startswith("ii"):
                installati.add(p[0].split(":")[0])
    r = run(["apt-cache", "pkgnames"], timeout=120)
    disponibili = set(r.stdout.split()) if r and r.returncode == 0 else set()
    apt, mancanti, server = [], [], []
    for p in dati.get("apt", []):
        p = str(p)
        if not p.replace("-", "").replace(".", "").replace("+", "").isalnum():
            continue
        if p in installati or p.startswith(PKG_NO):
            continue
        if p.startswith(PKG_SERVER):
            server.append(p)
            continue
        (apt if p in disponibili else mancanti).append(p)
    flat = []
    r = run(["flatpak", "list", "--app", "--columns=application"], timeout=60)
    gia = set(r.stdout.split()) if r and r.returncode == 0 else set()
    for x in dati.get("flatpak", []):
        i = str(x.get("id", ""))
        if i and i not in gia and all(c.isalnum() or c in "._-" for c in i):
            flat.append(i)
    return {"apt": sorted(apt), "flatpak": flat, "mancanti": sorted(mancanti),
            "server": sorted(server)}


def installa_app(apt, flatpak, avvisa=lambda s: None):
    ok = True
    if apt:
        avvisa(T("Installo {n} app (serve la password)...", n=len(apt)))
        helper = os.path.join(LIB, "installa-pacchetti")
        r = run(["pkexec", helper] + list(apt), timeout=3 * 3600)
        ok = bool(r and r.returncode == 0)
    if flatpak and shutil.which("flatpak"):
        run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
             "https://dl.flathub.org/repo/flathub.flatpakrepo"], timeout=120)
        for i in flatpak:
            avvisa(T("Installo {x}...", x=i))
            r = run(["flatpak", "install", "-y", "--user", "--noninteractive", "flathub", i],
                    timeout=3600)
            ok = ok and bool(r and r.returncode == 0)
    return ok
