"""Teleport portatile: parte dal file .pyz (chiavetta o download dal PC nuovo)
senza installare niente sul PC vecchio. Fa solo da PC VECCHIO (invia i dati)."""
import atexit
import os
import shutil
import signal
import sys
import tempfile
import threading
import zipfile

QUI = os.path.dirname(os.path.abspath(__file__))  # il file .pyz
if QUI not in sys.path:
    sys.path.insert(0, QUI)

import engine  # noqa: E402
from tr import T  # noqa: E402

# ripartito dopo un aggiornamento? prendo subito porta e codice di prima
CONTINUA = engine.tieni_continua()


def prendi_ricevi():
    """«--ricevi-continua N»: ripartito aggiornato come PC NUOVO. Dal tubo N leggo indirizzo,
    porta e codice per ricollegarmi da solo (l'argomento resta, cosi' il cavo diretto resta)."""
    a = sys.argv
    if "--ricevi-continua" not in a:
        return None
    try:
        fd = int(a[a.index("--ricevi-continua") + 1])
        with os.fdopen(fd, "rb") as t:
            import json
            d = json.loads(t.read(4096))
        ip, porta, codice = str(d["ip"]), int(d["porta"]), engine.normalizza_codice(str(d["codice"]))
        if not (engine._rete_casa(ip) and 0 < porta < 65536 and engine.codice_valido(codice)):
            return None
        return {"ip": ip, "porta": porta, "codice": codice}
    except (ValueError, OSError, KeyError, TypeError, IndexError):
        return None


RICEVI = prendi_ricevi()

ARGS = sys.argv[1:]
TMP = tempfile.mkdtemp(prefix="teleport-linux-")
atexit.register(shutil.rmtree, TMP, True)


def pulisci_scaricato():
    """Scaricato dal PC nuovo in una cartella temporanea: alla fine lo cancello."""
    cartella = os.path.dirname(QUI)
    if (os.path.basename(QUI) == engine.NOME_PYZ
            and os.path.dirname(cartella) == tempfile.gettempdir()
            and os.path.basename(cartella).startswith("tmp")):
        try:
            os.remove(QUI)
            os.rmdir(cartella)
        except OSError:
            pass


if "--temporaneo" in ARGS:
    atexit.register(pulisci_scaricato)
    engine.PRIMA_DI_RIAVVIARE.append(pulisci_scaricato)
# se riparto aggiornato (stesso processo, altro programma) atexit non gira: pulisco prima
engine.PRIMA_DI_RIAVVIARE.append(lambda: shutil.rmtree(TMP, True))


def icona():
    """Mette l'icona del Teleport in una cartella temporanea (il PC vecchio non ce l'ha)."""
    try:
        with zipfile.ZipFile(QUI) as z:
            dati = z.read("teleport-linux.png")
            with open(os.path.join(TMP, "teleport-linux.png"), "wb") as f:
                f.write(dati)
            # suoni, banner e logo Arturo: se mancano, l'app va avanti senza
            for nome in ("teleport-linux-logo.png", "inizio.ogg", "fine.ogg", "banner.jpg", "arturo-project.png", "pinguino-logo.png", "vortice-logo.png", "intro-video.jpg"):
                try:
                    dati = z.read(nome)  # prima leggo: se manca, nessun file vuoto in TMP
                    with open(os.path.join(TMP, nome), "wb") as f:
                        f.write(dati)
                except (KeyError, OSError):
                    pass
        return TMP
    except (OSError, KeyError, zipfile.BadZipFile):
        return None


def schermo():
    return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))


def adw_moderno():
    """GTK 4 + libadwaita >= 1.4? Lo provo in un processo a parte, cosi' se manca
    posso ancora caricare GTK 3 in questo."""
    import subprocess
    prova = ("import gi;gi.require_version('Gtk','4.0');gi.require_version('Adw','1');"
             "from gi.repository import Adw;print(Adw.MAJOR_VERSION,Adw.MINOR_VERSION)")
    try:
        r = subprocess.run([sys.executable, "-I", "-c", prova], capture_output=True, text=True, timeout=30)
        return tuple(int(x) for x in r.stdout.split()) >= (1, 4)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def gtk3():
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F401
        return True
    except (ImportError, ValueError):
        return False


# ------------------------------------------------------------ finestra semplice (GTK 3)
def finestra_gtk3():
    from gi.repository import GLib, Gtk, Pango
    ic = icona()
    w = Gtk.Window(title="Teleport Linux")
    w.set_default_size(560, 460)
    w.set_border_width(24)
    if ic:
        w.set_icon_from_file(os.path.join(ic, "teleport-linux.png"))
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    w.add(box)
    if ic:
        from gi.repository import GdkPixbuf
        pb = GdkPixbuf.Pixbuf.new_from_file_at_size(os.path.join(ic, "teleport-linux.png"), 96, 96)
        box.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)

    def lab(testo="", markup=False, sel=False):
        l = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, selectable=sel)
        l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        (l.set_markup if markup else l.set_text)(testo)
        box.pack_start(l, False, False, 0)
        return l
    lab(T("Sul PC nuovo apri Teleport, scegli\n«Questo è il PC NUOVO» e scrivi questo codice:"))
    codice = lab("<span size='xx-large' weight='heavy' font_family='monospace'>··· ···</span>", True)
    nome = lab("", sel=True)
    stato = lab(T("Preparo la connessione sicura…"))
    bar = Gtk.ProgressBar(show_text=True, no_show_all=True)
    box.pack_start(bar, False, False, 0)
    inv = [None]
    sveglio = engine.Sveglio()

    def evento(ev, dati):
        if ev == "stato":
            stato.set_text(dati)
        elif ev == "manuale":
            nome.set_markup(GLib.markup_escape_text(
                T("Se il PC nuovo non trova questo PC: sul PC nuovo apri «Inserisci l'indirizzo a mano» e scrivi:"))
                + f"\n<span size='x-large' weight='bold' font_family='monospace'>{GLib.markup_escape_text(dati)}</span>")
        elif ev == "collegato":
            sveglio.su()
            stato.set_text(T("Collegato a «{nome}». Sul PC nuovo scegli cosa portare.", nome=dati))
        elif ev == "ripreso":
            sveglio.su()
            stato.set_text(T("Ricollegato a «{nome}»: riprendo da dove ero arrivato…", nome=dati))
        elif ev == "perso":
            stato.set_text(T("Collegamento perso con il PC nuovo (Wi-Fi?). Aspetto che si ricolleghi da solo: lascia aperto Teleport su tutti e due i PC."))
        elif ev == "progresso":
            fatti, tot, _ = dati
            bar.show()
            bar.set_fraction(min(1.0, fatti / max(tot, 1)))
            bar.set_text(T("{a} di {b}", a=engine.umano(fatti), b=engine.umano(tot)))
            stato.set_text(T("Invio in corso… non spegnere i PC."))
        elif ev == "fatto":
            inv[0] = None
            sveglio.giu()
            stato.set_text(T("Fatto! Tutto è arrivato sul PC nuovo.\nSu questo PC la connessione è chiusa."))
        elif ev == "errore":
            inv[0] = None
            sveglio.giu()
            stato.set_text(dati + "\n" + T("Registro: {p}", p=engine.file_registro()))
        return False

    def lavora():
        try:
            i = engine.Invio(lambda ev, d: GLib.idle_add(evento, ev, d))
        except engine.Errore as e:
            GLib.idle_add(evento, "errore", str(e))
            return
        inv[0] = i
        GLib.idle_add(lambda: codice.set_markup(
            f"<span size='xx-large' weight='heavy' font_family='monospace'>{i.codice[:3]} {i.codice[3:]}</span>") and False)
        GLib.idle_add(lambda: nome.set_text(T("Questo PC si chiama «{nome}» · indirizzo {ind}",
                                              nome=engine.nome_pc(), ind=f"{engine.ip_invio()}:{i.porta}")) and False)
        GLib.idle_add(evento, "stato", T("In attesa del PC nuovo…"))
        i.avvia()

    w.connect("destroy", lambda *_: Gtk.main_quit())
    w.show_all()
    threading.Thread(target=lavora, daemon=True).start()
    try:
        Gtk.main()
    finally:
        sveglio.giu()
        if inv[0]:
            inv[0].chiudi()


# ------------------------------------------------------------ solo terminale
def terminale():
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except AttributeError:
        pass
    print("\n  Teleport\n")
    fine = threading.Event()
    sveglio = engine.Sveglio()

    def evento(ev, dati):
        if ev in ("stato", "errore"):
            print("  " + dati)
        if ev == "errore":
            print("  " + T("Registro: {p}", p=engine.file_registro()))
        if ev in ("collegato", "ripreso"):
            sveglio.su()
        if ev == "perso":
            print("\n  " + T("Collegamento perso con il PC nuovo (Wi-Fi?). Aspetto che si ricolleghi da solo: lascia aperto Teleport su tutti e due i PC."))
        elif ev == "manuale":
            print("\n  " + T("Se il PC nuovo non trova questo PC: sul PC nuovo apri «Inserisci l'indirizzo a mano» e scrivi:"))
            print(f"      {dati}\n")
        elif ev == "collegato":
            print("  " + T("Collegato a «{nome}». Sul PC nuovo scegli cosa portare.", nome=dati))
        elif ev == "progresso":
            fatti, tot, _ = dati
            print(f"\r  {T('{a} di {b}', a=engine.umano(fatti), b=engine.umano(tot))}      ", end="", flush=True)
        elif ev == "fatto":
            print("\n  " + T("Fatto! Tutto è arrivato sul PC nuovo.\nSu questo PC la connessione è chiusa."))
        if ev in ("fatto", "errore"):
            sveglio.giu()
            fine.set()
    try:
        inv = engine.Invio(evento)
    except engine.Errore as e:
        print("  " + str(e))
        return 1
    print("  " + T("Sul PC nuovo apri Teleport, scegli\n«Questo è il PC NUOVO» e scrivi questo codice:").replace("\n", "\n  "))
    print(f"\n      {inv.codice[:3]} {inv.codice[3:]}\n")
    print("  " + T("Questo PC si chiama «{nome}» · indirizzo {ind}", nome=engine.nome_pc(),
                   ind=f"{engine.ip_invio()}:{inv.porta}") + "\n")
    try:
        inv.avvia()
        while not fine.wait(1):
            if inv.stop.is_set():
                break
    except KeyboardInterrupt:
        pass
    finally:
        sveglio.giu()
        inv.chiudi()
    return 0


def _esci(*_):
    raise SystemExit(0)  # chiude il Teleport (porta e firewall) e cancella i file temporanei


def main():
    signal.signal(signal.SIGTERM, _esci)
    if schermo() and adw_moderno():
        # la finestra resta aperta anche se si chiude il Terminale da cui e' partita
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        import app
        from gi.repository import GLib
        ic = icona()
        if ic:
            app.RISORSE.append(ic)
        a = app.App(invia=not RICEVI, icone=ic, ricevi=RICEVI)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (a.quit(), False)[1])
        return a.run([sys.argv[0]])
    if RICEVI:
        print(T("Teleport aggiornato: riaprilo dal menu delle app e scrivi di nuovo il codice."))
        return 1
    if schermo() and gtk3():
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        from gi.repository import GLib, Gtk
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (Gtk.main_quit(), False)[1])
        finestra_gtk3()
        return 0
    signal.signal(signal.SIGHUP, _esci)
    return terminale()


def avvia():
    try:
        return main()
    except Exception:
        # la versione nuova non riesce a partire: niente porta o firewall lasciati aperti
        if CONTINUA and engine._CONTINUA:
            engine.chiudi_continua(engine._CONTINUA.pop())
        engine.cavo_giu()
        raise


if __name__ == "__main__":
    sys.exit(avvia())
