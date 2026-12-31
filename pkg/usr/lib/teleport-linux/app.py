#!/usr/bin/python3
"""Teleport - porta file, app e impostazioni dal vecchio PC al nuovo, senza fili.

Copyright (C) 2026 Arturo Project Studio.
Questo programma e' software libero: puoi ridistribuirlo e/o modificarlo secondo i termini
della GNU General Public License versione 3 o successiva (vedi LICENSE). Il nome e il logo
di Teleport non sono coperti dalla licenza: vedi TRADEMARKS.md."""
import os
import sys
import tarfile
import threading

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402
try:  # per l'animazione del pinguino; senza, si vede il logo fermo
    gi.require_foreign("cairo")
    import cairo
    CAIRO = True
except ImportError:
    CAIRO = False

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402
from tr import T  # noqa: E402

APP_ID = "org.arturo.TeleportLinux"
ICONA = "teleport-linux"   # icona dell'app (con il fondo chiaro, si vede anche su sfondi scuri)
LOGO = "teleport-linux-logo"  # logo senza fondo, dentro la finestra
# Link per le donazioni (crediti). Vuoto: il pulsante PayPal non compare.
PAYPAL_URL = "https://paypal.me/ArturoDelFuturo"
YOUTUBE_URL = "https://www.youtube.com/@ArturoProjectStudio"
# sito internet di Arturo Project Studio (crediti e menu in basso). Vuoto: la voce non compare.
SITO_URL = "https://arturoprojectstudio.com"


def dominio(url):
    """https://www.esempio.it/ -> esempio.it (per mostrarlo nei crediti)."""
    d = url.split("://", 1)[-1].split("/", 1)[0]
    return d[4:] if d.startswith("www.") else d


# social nel menu del pie' di pagina: (testo, link). Per aggiungerne uno basta una riga.
SOCIAL = [("Sito web", SITO_URL),
          ("YouTube · @ArturoProjectStudio", YOUTUBE_URL),
          ("PayPal · sostieni il progetto", PAYPAL_URL)]
LIB = os.path.dirname(os.path.abspath(__file__))
# dove cercare suoni, banner e loghi (Teleport portatile aggiunge la sua cartella temporanea)
RISORSE = [LIB, os.path.join(LIB, "..", "..", "share", "icons", "hicolor", "256x256", "apps")]


def risorsa(nome):
    for d in RISORSE:
        f = os.path.join(d, nome)
        if os.path.isfile(f):
            return f
    return None


def suona(nome):
    """Suono di inizio o fine Teleport. Senza audio non succede niente."""
    f = risorsa(nome)
    if not f or os.environ.get("TELEPORT_MUTO"):
        return
    import shutil
    import subprocess
    # paplay va sia con PulseAudio sia con PipeWire (pipewire-pulse); pw-play solo con PipeWire
    for cmd in ("paplay", "pw-play"):
        exe = shutil.which(cmd)
        if exe:
            try:
                p = subprocess.Popen([exe, f], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
                GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda *_: p.poll())  # niente zombie
                return
            except OSError:
                pass
    try:  # ultima strada: il lettore di GTK (serve il backend GStreamer)
        m = Gtk.MediaFile.new_for_filename(f)
        m.play()
        suona._tieni = m  # resta vivo finche' suona
    except Exception:  # noqa: BLE001 - un suono non deve mai fermare il Teleport
        pass

CSS = b"""
@define-color accent_bg_color #1e6fe0;
@define-color accent_color #1e6fe0;
@define-color accent_fg_color #ffffff;
@define-color window_bg_color #dde2e8;
@define-color window_fg_color #1f2937;
@define-color headerbar_bg_color #ccd3dc;
@define-color card_bg_color #f4f6f9;
window.teleport { background: #dde2e8; color: #1f2937; }
window.teleport headerbar { background: #ccd3dc; box-shadow: inset 0 -1px #b9c2ce; color: #0b2a55; }
window.teleport .boxed-list { border-radius: 14px; border: 1px solid #c3ccd8; box-shadow: none; }
window.teleport .card { background: #f4f6f9; border: 1px solid #c3ccd8; border-radius: 18px; box-shadow: none; }
.scelta { padding: 24px 18px; border-radius: 20px; background: #f4f6f9; border: 1px solid #c7d3e3; transition: all 150ms; }
.scelta:hover { border: 2px solid #1e6fe0; background: #f0f6ff; }
.scelta image { margin-bottom: 8px; color: #1e6fe0; }
.scelta .heading { color: #0b2a55; font-size: 1.1em; }
.codice { font-size: 46px; font-weight: 800; letter-spacing: 10px; font-family: monospace; color: #0b2a55;
          background: #f4f6f9; border-radius: 18px; padding: 12px 26px; border: 1px solid #c7d3e3; }
entry.codice { caret-color: #1e6fe0; }
.indirizzo { font-size: 24px; font-weight: 800; font-family: monospace; color: #0b2a55; }
.titolone { font-size: 30px; font-weight: 800; color: #0b2a55; }
.title-1, .title-2, .title-3 { color: #0b2a55; }
.marchio { font-size: 11px; color: #4b5563; letter-spacing: 1px; }
button.link-piede { font-size: 11px; font-weight: 700; padding: 0 4px; min-height: 0; color: #1e6fe0; }
window.teleport .dim-label { color: #4b5563; opacity: 1; }
button.suggested-action { background: linear-gradient(90deg, #1e6fe0, #1aa7e8); color: #ffffff; }
button.suggested-action:hover { background: linear-gradient(90deg, #1a63c9, #1796d0); }
button.suggested-action:disabled { background: #c7d3e3; color: #ffffff; }
.trovato { background: #f4f6f9; border: 2px solid #1e6fe0; border-radius: 14px; }
.trovato:hover { background: #f0f6ff; }
.sistema-os { font-weight: 800; background: #e6f0fd; color: #0b2a55; border-radius: 999px; padding: 4px 12px; }
.rete { font-size: 13px; color: #1e6fe0; }
.quadretto { min-height: 18px; min-width: 8px; border-radius: 4px; background: #c3ccd8; }
.pct { font-size: 15px; font-weight: 800; }
.etichetta { background: #f4f6f9; border: 1px solid #c3ccd8; border-radius: 999px; padding: 6px 12px; font-size: 13px; color: #4b5563; }
.etichetta image { color: #1e6fe0; }
.crediti { background: #f4f6f9; border: 1px solid #c3ccd8; border-radius: 16px; padding: 14px 16px; }
button.paypal { background: #0b2a55; color: #ffffff; }
button.paypal:hover { background: #12386f; }
menubutton.marchio-menu > button { font-size: 11px; font-weight: 700; letter-spacing: 1px; color: #0b2a55;
                                   padding: 2px 8px; min-height: 0; background: none; }
menubutton.marchio-menu > button:hover { background: #ccd3dc; }
.banner { border-radius: 14px; }
"""


def Portale(**kw):  # noqa: N802 - si usa come un widget
    """Il portale animato se c'e' cairo per Python, altrimenti il logo fermo."""
    return PortaleAnimato(**kw) if CAIRO else Gtk.Image(icon_name=LOGO, pixel_size=128, **kw)


class PortaleAnimato(Gtk.DrawingArea):
    """Animazione durante il Teleport: i file saltano dal PC vecchio nel portale ed escono nel PC
    nuovo. Il portale e' il logo ufficiale: il vortice gira insieme ai file, il pinguino sta fermo."""

    NAVY = (0.043, 0.165, 0.333)
    BLU, AZZURRO = (0.118, 0.435, 0.878), (0.133, 0.827, 0.933)
    VIAGGIO = 2.8  # secondi per il viaggio di un'icona dal PC vecchio al nuovo
    N_ICONE = 4
    # mezzo giro nel vortice dura 0.4 del viaggio: il vortice gira alla stessa velocita' delle icone
    GIRO = 0.8 * VIAGGIO
    TIPI = ("documento", "foto", "musica", "video", "cartella")
    ESTENSIONI = {
        "foto": {"jpg", "jpeg", "png", "gif", "webp", "heic", "heif", "bmp", "tif", "tiff", "svg", "raw",
                 "cr2", "nef", "arw", "dng"},
        "musica": {"mp3", "flac", "ogg", "oga", "opus", "m4a", "aac", "wav", "wma", "aiff"},
        "video": {"mp4", "mkv", "avi", "mov", "webm", "m4v", "wmv", "mpg", "mpeg", "3gp"},
    }
    _img = {}
    # filmato di Giorgio (fotogrammi in un'unica striscia JPEG, senza audio): "intro" = una volta
    # all'inizio e poi l'animazione in ciclo; "video" = solo il filmato, avanti e indietro; "" = niente
    FILMATO = os.environ.get("TELEPORT_FILMATO", "intro")
    FILM_FPS, FILM_N = 15, 76
    SFUMA = 0.6  # secondi di dissolvenza tra filmato e animazione

    def __init__(self, **kw):
        super().__init__(content_height=150, content_width=360, halign=Gtk.Align.CENTER,
                         accessible_role=Gtk.AccessibleRole.IMG, **kw)
        self.t = 0.0
        self.tipo = None  # tipo del file che si sta copiando (None: icone di tutti i tipi a turno)
        self._tipi_icone = {}
        self.t0 = None  # quando e' comparsa (il filmato riparte a ogni trasferimento)
        self._film = None
        self.set_draw_func(self.disegna)
        self.add_tick_callback(self.tic)
        self.connect("map", self._ricomincia)

    def _ricomincia(self, *_):
        self.t0 = None
        self._film = None

    def film(self):
        """La striscia dei fotogrammi, caricata solo quando serve. False se manca."""
        if self._film is None:
            self._film = False
            f = risorsa("intro-video.jpg") if self.FILMATO else None
            if f:
                try:
                    from gi.repository import GdkPixbuf
                    pb = GdkPixbuf.Pixbuf.new_from_file(f)
                    if pb.get_height() % self.FILM_N == 0:
                        self._film = pb
                except Exception:  # noqa: BLE001 - senza filmato resta l'animazione
                    self._film = False
        return self._film

    @staticmethod
    def _maschera(w, h, alfa):
        """Maschera con i bordi che sfumano a zero (12% ai lati, 8% sopra e sotto)."""
        m = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
        c = cairo.Context(m)
        g = cairo.LinearGradient(0, 0, w, 0)
        for pos, a in ((0, 0), (0.12, alfa), (0.88, alfa), (1, 0)):
            g.add_color_stop_rgba(pos, 0, 0, 0, a)
        c.set_source(g)
        c.paint()
        v = cairo.LinearGradient(0, 0, 0, h)
        for pos, a in ((0, 0), (0.08, 1), (0.92, 1), (1, 0)):
            v.add_color_stop_rgba(pos, 0, 0, 0, a)
        c.set_operator(cairo.OPERATOR_DEST_IN)
        c.set_source(v)
        c.paint()
        return m

    def disegna_film(self, cr, u, alfa):
        """Fotogramma del filmato al tempo u (secondi), fuso con lo sfondo grigio (moltiplica)."""
        pb = self.film()
        if not pb:
            return False
        n = self.FILM_N
        if self.FILMATO == "video":  # avanti e indietro: nessuno stacco quando ricomincia
            k = int(u * self.FILM_FPS) % (2 * n - 2)
            k = k if k < n else 2 * n - 2 - k
        else:
            k = min(n - 1, int(u * self.FILM_FPS))
        fw, fh = pb.get_width(), pb.get_height() // n
        if getattr(self, "_film_k", None) != k:  # solo il fotogramma che serve, una volta
            self._film_k, self._film_pb = k, pb.new_subpixbuf(0, k * fh, fw, fh)
        scala = 150 / fh
        from gi.repository import Gdk
        cr.save()
        cr.translate(180 - fw * scala / 2, 0)
        cr.scale(scala, scala)
        cr.rectangle(0, 0, fw, fh)
        cr.clip()
        # sotto, il grigio della finestra: col «moltiplica» il bianco del filmato diventa quel grigio
        cr.push_group()
        cr.set_source_rgb(0xdd / 255, 0xe2 / 255, 0xe8 / 255)
        cr.paint()
        Gdk.cairo_set_source_pixbuf(cr, self._film_pb, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.set_operator(cairo.OPERATOR_MULTIPLY)
        cr.paint()
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_OVER)
        if getattr(self, "_masch1", None) is None or self._masch1.get_width() != fw:
            self._masch1 = self._maschera(fw, fh, 1.0)
        cr.push_group()
        cr.mask_surface(self._masch1, 0, 0)  # bordi sfumati: niente riquadro
        cr.pop_group_to_source()
        cr.paint_with_alpha(alfa)
        cr.restore()
        return True

    def set_file(self, nome):
        """Le icone che partono da adesso mostrano il tipo del file che si sta copiando."""
        n = (nome or "").lower()
        if n.startswith("vm/"):
            self.tipo = "cartella"
            return
        est = n.rsplit(".", 1)[-1] if "." in n.rsplit("/", 1)[-1] else ""
        self.tipo = next((k for k, v in self.ESTENSIONI.items() if est in v), "documento" if est else None)

    def tic(self, _w, clock):
        if Gtk.Settings.get_default().get_property("gtk-enable-animations"):
            self.t = clock.get_frame_time() / 1e6
            if self.t0 is None:
                self.t0 = self.t
            self.queue_draw()
        return True

    @classmethod
    def immagine(cls, nome):
        """Pezzi del logo ritagliati (disegnati al doppio della grandezza, per gli schermi HiDPI)."""
        if nome not in cls._img:
            cls._img[nome] = None
            f = risorsa(nome)
            if f:
                try:
                    cls._img[nome] = cairo.ImageSurface.create_from_png(f)
                except Exception:  # noqa: BLE001 - senza immagine si disegna il portale semplice
                    cls._img[nome] = None
        return cls._img[nome]

    @classmethod
    def monitor(cls, cr, x, y):
        cr.set_source_rgb(*cls.NAVY)  # navy del logo
        cr.rectangle(x, y, 92, 64)
        cr.fill()
        cr.set_source_rgb(0.957, 0.965, 0.976)
        cr.rectangle(x + 4, y + 4, 84, 56)
        cr.fill()
        cr.set_source_rgb(*cls.NAVY)
        cr.rectangle(x + 39, y + 64, 14, 12)
        cr.rectangle(x + 28, y + 75, 36, 4)
        cr.fill()

    @staticmethod
    def disegna_a_meta(cr, img, x, y):
        """Disegna img (fatta al doppio) a meta' grandezza con l'angolo in alto a sinistra in (x, y)."""
        cr.save()
        cr.translate(x, y)
        cr.scale(0.5, 0.5)
        cr.set_source_surface(img, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()

    def disegna(self, _a, cr, w, h):
        cr.translate((w - 360) / 2, (h - 150) / 2)
        if self.t0 is None:  # animazioni spente (o non ancora partita): niente filmato fermo
            self.disegna_ciclo(cr)
            return
        u = self.t - self.t0
        durata = self.FILM_N / self.FILM_FPS
        if self.FILMATO == "video" and self.disegna_film(cr, u, 1.0):
            return
        if self.FILMATO == "intro" and u < durata and self.film():
            a = max(0.0, min(1.0, (durata - u) / self.SFUMA))  # 1 fino alla dissolvenza finale
            self.disegna_film(cr, u, a)
            if a < 1:
                cr.push_group()
                self.disegna_ciclo(cr)
                cr.pop_group_to_source()
                cr.paint_with_alpha(1 - a)
            return
        if self._film:
            self._film = False  # filmato finito: liberiamo la memoria
            self._film_pb = self._film_k = None
        self.disegna_ciclo(cr)

    def disegna_ciclo(self, cr):
        import math
        self.monitor(cr, 0, 36)
        self.monitor(cr, 268, 36)
        cx, cy, t = 180, 72, self.t
        giro = 2 * math.pi * ((t / self.GIRO) % 1)
        vortice = self.immagine("vortice-logo.png")
        cr.save()
        cr.translate(cx, cy)
        cr.rotate(giro)  # in senso orario, come i file che passano sopra
        if vortice:
            lato = vortice.get_width() / 2
            self.disegna_a_meta(cr, vortice, -lato / 2, -lato / 2)
        else:
            cr.set_line_width(7)
            for i in range(6):
                a0 = i * math.pi / 3
                cr.set_source_rgb(*((0.118, 0.435, 0.878) if i % 2 else (0.133, 0.827, 0.933)))
                cr.arc(0, 0, 48, a0, a0 + math.pi / 4)
                cr.stroke()
        cr.restore()
        # il pinguino del logo, fermo al centro (stessa posizione che ha nel logo)
        pinguino = self.immagine("pinguino-logo.png")
        if pinguino:
            self.disegna_a_meta(cr, pinguino, cx - 23.56, cy - 30.55)
        # icone dei file: escono dal PC vecchio, fanno mezzo giro nel vortice sopra il pinguino
        # (lontane dal viso) e scendono nel PC nuovo
        raggio = 49
        for k in range(self.N_ICONE):
            fase = t / self.VIAGGIO + k / self.N_ICONE
            giro_n, p = int(fase), fase % 1
            chiave = (k, giro_n)
            if chiave not in self._tipi_icone:  # il tipo si sceglie alla partenza e non cambia in volo
                self._tipi_icone[chiave] = self.tipo or self.TIPI[(giro_n * self.N_ICONE + k) % len(self.TIPI)]
                for vecchia in [c for c in self._tipi_icone if c[0] == k and c[1] < giro_n - 1]:
                    del self._tipi_icone[vecchia]
            tipo = self._tipi_icone[chiave]
            if p < 0.3:  # dal PC vecchio all'ingresso del vortice (a sinistra)
                q = p / 0.3
                x0, y0, x1, y1 = 46, 68, cx - raggio, cy
                x = x0 + (x1 - x0) * q
                y = y0 + (y1 - y0) * q - 26 * math.sin(math.pi * q)
                sc, alfa = 0.6 + 0.4 * q, min(1, q / 0.25)
            elif p < 0.7:  # mezzo giro in senso orario, passando sopra la testa
                q = (p - 0.3) / 0.4
                ang = math.pi + math.pi * q
                x, y = cx + raggio * math.cos(ang), cy + raggio * math.sin(ang)
                sc, alfa = 1.0, 1.0
            else:  # dall'uscita del vortice (a destra) dentro il PC nuovo
                q = (p - 0.7) / 0.3
                x0, y0, x1, y1 = cx + raggio, cy, 314, 68
                x = x0 + (x1 - x0) * q
                y = y0 + (y1 - y0) * q - 26 * math.sin(math.pi * q)
                sc, alfa = 1.0 - 0.4 * q, min(1, (1 - q) / 0.25)
            self.icona(cr, tipo, x, y, sc, alfa, k)

    def icona(self, cr, tipo, x, y, s, alfa, k):
        """Icona riconoscibile del tipo di file, nei colori del logo, centrata in (x, y)."""
        import math
        colore = (self.BLU, self.NAVY, self.AZZURRO)[k % 3] if tipo == "documento" else {
            "foto": self.AZZURRO, "musica": self.BLU, "video": self.NAVY, "cartella": self.BLU}[tipo]
        cr.save()
        cr.translate(x, y)
        cr.scale(s, s)
        cr.push_group()
        bianco = (1, 1, 1)
        if tipo == "cartella":
            cr.move_to(-10, -6)
            cr.line_to(-3, -6)
            cr.line_to(-1, -3.5)
            cr.line_to(10, -3.5)
            cr.line_to(10, 8)
            cr.line_to(-10, 8)
            cr.close_path()
            cr.set_source_rgb(*colore)
            cr.fill_preserve()
            cr.set_source_rgb(*bianco)
            cr.set_line_width(1.2)
            cr.stroke()
            cr.move_to(-10, -1)
            cr.line_to(10, -1)
            cr.stroke()
        elif tipo == "documento":
            cr.move_to(-7.5, -9.5)
            cr.line_to(2.5, -9.5)
            cr.line_to(7.5, -4.5)
            cr.line_to(7.5, 9.5)
            cr.line_to(-7.5, 9.5)
            cr.close_path()
            cr.set_source_rgb(*colore)
            cr.fill_preserve()
            cr.set_source_rgb(*bianco)
            cr.set_line_width(1.2)
            cr.stroke()
            for i in range(3):
                cr.move_to(-4.5, -2.5 + 4 * i)
                cr.line_to(4.5, -2.5 + 4 * i)
            cr.stroke()
        else:  # foto, musica, video: riquadro arrotondato con il simbolo bianco
            r = 3
            cr.new_sub_path()
            cr.arc(-9 + r, -8 + r, r, math.pi, 1.5 * math.pi)
            cr.arc(9 - r, -8 + r, r, 1.5 * math.pi, 2 * math.pi)
            cr.arc(9 - r, 8 - r, r, 0, 0.5 * math.pi)
            cr.arc(-9 + r, 8 - r, r, 0.5 * math.pi, math.pi)
            cr.close_path()
            cr.set_source_rgb(*colore)
            cr.fill_preserve()
            cr.set_source_rgb(*bianco)
            cr.set_line_width(1.2)
            cr.stroke()
            if tipo == "foto":  # montagne e sole
                cr.move_to(-7, 6)
                cr.line_to(-2.5, -0.5)
                cr.line_to(0.5, 3)
                cr.line_to(3, 0.5)
                cr.line_to(7, 6)
                cr.close_path()
                cr.fill()
                cr.arc(4, -3.5, 1.8, 0, 2 * math.pi)
                cr.fill()
            elif tipo == "musica":  # nota
                cr.set_line_width(1.6)
                cr.move_to(1.5, 3.5)
                cr.line_to(1.5, -5.5)
                cr.line_to(5.5, -4)
                cr.stroke()
                cr.save()
                cr.translate(-0.6, 3.8)
                cr.scale(2.6, 2)
                cr.arc(0, 0, 1, 0, 2 * math.pi)
                cr.restore()
                cr.fill()
            else:  # video: tasto play
                cr.move_to(-3, -4.5)
                cr.line_to(4.5, 0)
                cr.line_to(-3, 4.5)
                cr.close_path()
                cr.fill()
        cr.pop_group_to_source()
        cr.paint_with_alpha(max(0.0, min(1.0, alfa)))
        cr.restore()


class Velocita:
    """Percentuale, velocita' (media degli ultimi ~10 s) e tempo che manca."""

    def __init__(self):
        self.punti = []

    def testo(self, fatti, tot):
        import time
        ora = time.monotonic()
        self.punti.append((ora, fatti))
        while len(self.punti) > 2 and ora - self.punti[0][0] > 10:
            self.punti.pop(0)
        pct = int(100 * fatti / tot) if tot > 0 else 0
        t0, b0 = self.punti[0]
        vel = (fatti - b0) / (ora - t0) if ora - t0 >= 1 else 0
        parti = [f"{min(pct, 100)}%", T("{a} di {b}", a=engine.umano(fatti), b=engine.umano(tot))]
        if vel > 0:
            parti.append(engine.umano(vel) + "/s")
            resto = (tot - fatti) / vel
            if resto >= 1:
                m, sec = divmod(int(resto), 60)
                h, m = divmod(m, 60)
                parti.append(T("mancano {t}", t=(f"{h} h {m} min" if h else f"{m} min {sec:02d} s" if m
                                                 else f"{sec} s")))
        return " · ".join(parti)


TAPPE = [(0, (0xd7, 0x26, 0x3d)), (35, (0xe8, 0x73, 0x0c)), (65, (0xc9, 0x9a, 0x00)), (100, (0x1e, 0x9e, 0x50))]


def colore_pct(pct):
    """Dal rosso all'arancione al giallo al verde, man mano che cresce (leggibile su bianco)."""
    pct = max(0, min(100, pct))
    for (a, ca), (b, cb) in zip(TAPPE, TAPPE[1:]):
        if pct <= b:
            t = (pct - a) / (b - a)
            return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(ca, cb))
    return "#1e9e50"


class BarraQuadretti(Gtk.Box):
    """Barra a quadretti: ogni quadretto acceso prende il suo colore (dal rosso al verde),
    sopra il testo in grassetto (percentuale, GB, velocita', tempo) del colore attuale."""
    N = 20

    def __init__(self, **kw):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, **kw)
        self.lbl = Gtk.Label(css_classes=["pct"], wrap=True, justify=Gtk.Justification.CENTER)
        self.append(self.lbl)
        riga = Gtk.Box(spacing=4, homogeneous=True)
        self.quadretti = []
        self.css = Gtk.CssProvider()
        self._display = None
        for i in range(self.N):
            q = Gtk.Box(css_classes=["quadretto", f"q{id(self)}-{i}"], hexpand=True)
            riga.append(q)
            self.quadretti.append(q)
        self.append(riga)
        self.accesi = -1
        self.testo = ""
        self.frazione = 0.0

    def _css(self, dati):
        if self._display is None:
            self._display = self.get_display()
            Gtk.StyleContext.add_provider_for_display(self._display, self.css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        if hasattr(self.css, "load_from_string"):
            self.css.load_from_string(dati)
        else:
            self.css.load_from_data(dati.encode())

    def set_fraction(self, f):
        self.frazione = max(0.0, min(1.0, f))
        accesi = int(round(self.frazione * self.N))
        pct = int(100 * self.frazione)
        col = colore_pct(pct)
        if accesi == self.accesi and getattr(self, "_col", None) == col:
            return
        self.accesi, self._col = accesi, col
        # colori calcolati qui (sempre #rrggbb): niente testo esterno nel CSS
        regole = [f".q{id(self)}-{i} {{ background: {colore_pct(100 * (i + 0.5) / self.N)}; }}" for i in range(accesi)]
        regole.append(f"label.pct.barra-{id(self)} {{ color: {col}; }}")
        self.lbl.add_css_class(f"barra-{id(self)}")
        self._css("\n".join(regole))

    def set_text(self, t):
        self.testo = t
        self.lbl.set_label(t)

    def get_text(self):
        return self.testo


def metti_pct(barra, fatti, tot):
    """Compatibilita': la barra a quadretti si colora da sola in set_fraction."""
    if barra is not None:
        barra.set_fraction(min(1.0, fatti / tot) if tot > 0 else 0)


def testo_fase(fatti, tot, nome):
    """Messaggio che cambia durante il trasferimento (nella lingua del sistema)."""
    pct = int(100 * fatti / tot) if tot > 0 else 0
    base = nome.rsplit("/", 1)[-1]
    if nome.startswith("vm/") and base.startswith("disco") and "-" in base:
        x = os.path.splitext(base.split("-", 1)[1])[0]  # win11.qcow2 -> win11
        return T("Sto copiando il disco della macchina virtuale «{x}»…", x=x)
    if pct < 5:
        return T("Comincio il teletrasporto…")
    if pct < 50:
        return T("Sto copiando i tuoi file…")
    if pct < 90:
        return T("Più di metà fatta, continua così…")
    if pct < 100:
        return T("Quasi finito…")
    return T("Ultimi ritocchi…")


def ui(fn, *a):
    GLib.idle_add(lambda: (fn(*a), False)[1])


class Finestra(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Teleport Linux")
        self.add_css_class("teleport")
        self.set_default_size(640, 720)
        self.invio = None
        self.ricezione = None
        self.distributore = None
        self.ricerca_in_corso = False
        self.trovati = []
        self.giri_ricerca = 0
        self.voci = []
        self.app_da_installare = None
        self.biscotto = 0          # blocco della sospensione durante il Teleport
        self.velocita = (None, "")  # stima della velocita' della rete, per il tempo previsto
        self.cavi = []             # interruttori «cavo diretto» (pagina PC vecchio e PC nuovo)
        self._cavo_fermo = threading.Event()

        self.toast = Adw.ToastOverlay()
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        self.indietro = Gtk.Button(icon_name="go-previous-symbolic", visible=False)
        self.indietro.connect("clicked", lambda *_: self.torna())
        hb.pack_start(self.indietro)
        info = Gtk.Button(icon_name="help-about-symbolic", tooltip_text=T("Crediti"))
        info.update_property([Gtk.AccessibleProperty.LABEL], [T("Crediti")])
        info.connect("clicked", lambda *_: self.mostra_crediti())
        hb.pack_end(info)
        tv.add_top_bar(hb)
        # aggiornamento da internet pronto: si installa solo con un clic, mai durante un trasferimento
        self.aggiornamento = None
        self.banner = Adw.Banner(revealed=False, button_label=T("Installa e riavvia"))
        self.banner.connect("button-clicked", self.installa_aggiornamento)
        tv.add_top_bar(self.banner)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        tv.set_content(self.stack)
        # la versione si vede sempre, in fondo alla finestra
        tv.add_bottom_bar(self.piede())
        self.toast.set_child(tv)
        self.set_content(self.toast)
        if engine.aggiornamento_possibile():
            GLib.timeout_add_seconds(5, self.cerca_aggiornamento)
        if engine.in_continua():
            # ripartito aggiornato: il cavo diretto preparato prima resta attivo (lettura veloce)
            ip = engine.cavo_ip()
            if ip:
                GLib.idle_add(lambda: (self.cavo_mostra(ip), False)[1])
        else:
            t = engine.cavo_richiesta()  # profilo rimasto da una chiusura forzata
            threading.Thread(target=engine.cavo_giu, args=(t,)).start()

        self.stack.add_named(self.pagina_inizio(), "inizio")
        self.stack.add_named(self.pagina_invio(), "invio")
        self.stack.add_named(self.pagina_cerca(), "cerca")
        self.stack.add_named(self.pagina_codice(), "codice")
        self.stack.add_named(self.pagina_scelta(), "scelta")
        self.stack.add_named(self.pagina_progresso(), "progresso")
        self.stack.add_named(self.pagina_finito(), "finito")
        self.stack.add_named(self.pagina_errore(), "errore")
        self.stack.add_named(self.pagina_singoli(), "singoli")
        self.stack.add_named(self.pagina_crediti(), "crediti")
        self.connect("close-request", self.chiudendo)
        if app.invia_subito:
            self.btn_nuovo.set_visible(False)  # Teleport portatile: fa solo da PC vecchio

    # ------------------------------------------------------------ helper
    def pagina(self, figlio):
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        cl = Adw.Clamp(maximum_size=560, margin_top=24, margin_bottom=24,
                       margin_start=18, margin_end=18)
        cl.set_child(figlio)
        sc.set_child(cl)
        return sc

    def piede(self):
        """Riga in fondo, sempre visibile: versione, link (YouTube, PayPal) e logo Arturo Project."""
        riga = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER, margin_bottom=8, margin_top=2)
        # la scritta si clicca e apre i social con i loro link
        menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        pop = Gtk.Popover(child=menu)
        for testo, url in SOCIAL:
            if url:
                etichetta = T(testo) + (" · " + dominio(url) if url == SITO_URL else "")
                b = Gtk.Button(label=etichetta, css_classes=["flat"], tooltip_text=url)
                b.get_child().set_xalign(0)
                b.connect("clicked", lambda _b, u=url: (pop.popdown(), self.apri_uri(u)))
                menu.append(b)
        crediti = Gtk.Button(label=T("Crediti"), css_classes=["flat"])
        crediti.get_child().set_xalign(0)
        crediti.connect("clicked", lambda *_: (pop.popdown(), self.mostra_crediti()))
        menu.append(crediti)
        riga.append(Gtk.MenuButton(label=f"TELEPORT LINUX {engine.VERSIONE_APP} · ARTURO PROJECT STUDIO",
                                   popover=pop, css_classes=["marchio-menu"], direction=Gtk.ArrowType.UP,
                                   tooltip_text=T("Social e link")))
        logo = risorsa("arturo-project.png")
        if logo:
            img = Gtk.Image.new_from_file(logo)
            img.set_pixel_size(28)
            img.set_tooltip_text("Arturo Project Studio")
            img.set_margin_start(4)
            riga.append(img)
        return riga

    def mostra(self, nome):
        self.stack.set_visible_child_name(nome)
        self.mostra_banner()
        self.indietro.set_visible(nome in ("invio", "cerca", "codice", "scelta", "singoli", "crediti"))

    def torna(self):
        """Freccia indietro: dai crediti e dai singoli file si torna dove si era."""
        ora = self.stack.get_visible_child_name()
        if ora == "crediti":
            self.mostra(getattr(self, "_prima_crediti", "inizio"))
        elif ora == "singoli":
            self.chiudi_singoli()
        else:
            self.vai_inizio()

    # ------------------------------------------------------------ crediti
    def pagina_crediti(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.append(Gtk.Image(icon_name=LOGO, pixel_size=160))
        box.append(Gtk.Label(label="Teleport Linux", css_classes=["titolone"]))
        box.append(Gtk.Label(label=T("Versione {v}", v=engine.VERSIONE_APP), css_classes=["heading"]))
        box.append(Gtk.Label(label=T("Porta file, app e impostazioni dal vecchio PC al nuovo, senza fili."),
                             wrap=True, justify=Gtk.Justification.CENTER))
        logo = risorsa("arturo-project.png")
        if logo:
            img = Gtk.Image.new_from_file(logo)
            img.set_pixel_size(150)
            img.set_margin_top(10)
            img.set_tooltip_text("Arturo Project Studio")
            box.append(img)
            box.append(Gtk.Label(label="Arturo Project Studio", css_classes=["title-3"]))
        banner = risorsa("banner.jpg")
        if banner:
            pic = Gtk.Picture.new_for_filename(banner)
            pic.set_content_fit(Gtk.ContentFit.CONTAIN)
            pic.set_can_shrink(True)
            pic.set_size_request(-1, 250)
            pic.add_css_class("banner")
            pic.set_alternative_text("Arturo Project Studio")
            box.append(pic)
        box.append(Gtk.Label(label="© 2026 Arturo Project Studio", css_classes=["dim-label"]))
        if SITO_URL:
            box.append(Gtk.LinkButton(uri=SITO_URL, label=dominio(SITO_URL), halign=Gtk.Align.CENTER,
                                      tooltip_text=T("Sito web")))
        riga = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=6)
        if YOUTUBE_URL:
            b = Gtk.Button(label=T("Canale YouTube"), css_classes=["pill"])
            b.connect("clicked", lambda *_: self.apri_uri(YOUTUBE_URL))
            riga.append(b)
        if PAYPAL_URL:
            b = Gtk.Button(label=T("Dona con PayPal"), css_classes=["pill", "paypal"])
            b.connect("clicked", lambda *_: self.apri_uri(PAYPAL_URL))
            riga.append(b)
        if riga.get_first_child():
            box.append(Gtk.Label(label=T("Ti è stato utile? Offrimi un caffè."), css_classes=["dim-label"],
                                 margin_top=6))
            box.append(riga)
        box.append(Gtk.Label(
            label=T("Software libero con licenza GNU GPL 3.0 o successiva: puoi usarlo, studiarlo, "
                    "modificarlo e condividerlo. Il nome Teleport Linux e il logo sono di Arturo Project "
                    "Studio e non sono coperti dalla licenza."),
            wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label", "caption"], margin_top=12))
        return self.pagina(box)

    def mostra_crediti(self):
        ora = self.stack.get_visible_child_name()
        if ora == "crediti":
            return
        self._prima_crediti = ora
        self.mostra("crediti")
        # dove non c'e' la freccia (es. durante la copia) si torna col pulsante crediti
        self.indietro.set_visible(True)

    # ------------------------------------------------------------ aggiornamento
    def cerca_aggiornamento(self):
        def lavora():
            info = engine.cerca_aggiornamento()
            if info:
                ui(self.aggiornamento_pronto, info)
        threading.Thread(target=lavora, daemon=True).start()
        return False

    def aggiornamento_pronto(self, info):
        self.aggiornamento = info
        self.banner.set_title(GLib.markup_escape_text(T("È pronta la nuova versione {v} di Teleport.", v=info["versione"])))
        self.mostra_banner()

    def trasferimento_in_corso(self):
        return bool(self.biscotto or self.invio)

    def mostra_banner(self):
        ok = (self.aggiornamento is not None and not self.trasferimento_in_corso()
              and not getattr(self, "_installo_app", False)
              and self.stack.get_visible_child_name() in ("inizio", "finito", "errore", "crediti"))
        self.banner.set_revealed(ok)

    def installa_aggiornamento(self, *_):
        info = self.aggiornamento
        if not info or self.trasferimento_in_corso():
            return
        self.banner.set_button_label(None)
        self.banner.set_title(T("Installo la versione {v}…", v=info["versione"]))

        def lavora():
            ok = engine.installa_aggiornamento(info)
            ui(self.aggiornamento_finito, ok)
        threading.Thread(target=lavora, daemon=True).start()

    def aggiornamento_finito(self, ok):
        if ok and self.trasferimento_in_corso():
            # partito un Teleport mentre si installava: non lo interrompo
            self.banner.set_title(T("Aggiornamento installato: riapri Teleport quando hai finito."))
            self.aggiornamento = None
            return
        if not ok:
            self.banner.set_button_label(T("Installa e riavvia"))
            self.banner.set_title(GLib.markup_escape_text(
                T("È pronta la nuova versione {v} di Teleport.", v=self.aggiornamento["versione"])))
            self.avviso(T("Aggiornamento non installato. Riprova più tardi."))
            return
        import subprocess
        # riapro Teleport aggiornato appena questa finestra si e' chiusa
        try:
            subprocess.Popen(["/bin/sh", "-c", 'while kill -0 "$1" 2>/dev/null; do sleep 0.5; done; '
                              'exec /usr/bin/teleport-linux', "teleport-riapri", str(os.getpid())],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass
        self.get_application().quit()

    # ------------------------------------------------------------ cavo diretto
    def riga_cavo(self, ruolo):
        """Interruttore «cavo diretto»: i due PC collegati con un cavo di rete, senza router."""
        r = Gtk.Box(spacing=12, css_classes=["card"])
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, margin_top=10,
                    margin_bottom=10, margin_start=14)
        t.append(Gtk.Label(label=T("Cavo di rete diretto"), xalign=0, css_classes=["heading"]))
        sotto = Gtk.Label(label=T("Più veloce: collega i due PC con un cavo di rete, senza router. "
                                  "Attivalo su tutti e due i PC."), xalign=0, wrap=True,
                          css_classes=["dim-label", "caption"])
        t.append(sotto)
        r.append(t)
        sw = Gtk.Switch(valign=Gtk.Align.CENTER, margin_end=14)
        sw.update_property([Gtk.AccessibleProperty.LABEL], [T("Cavo di rete diretto")])
        sw._ruolo, sw._sotto, sw._blocca = ruolo, sotto, False
        sw.connect("notify::active", self.cavo_cambiato)
        r.append(sw)
        self.cavi.append(sw)
        return r

    def _cavo_imposta(self, attivo, testo=None):
        for sw in self.cavi:
            sw._blocca = True
            sw.set_active(attivo)
            sw._blocca = False
            sw.set_sensitive(True)
            sw._sotto.set_label(testo or T("Più veloce: collega i due PC con un cavo di rete, senza router. "
                                           "Attivalo su tutti e due i PC."))

    def cavo_cambiato(self, sw, _p):
        if sw._blocca:
            return
        turno = engine.cavo_richiesta()  # le operazioni di prima non toccano piu' niente
        if not sw.get_active():
            self._cavo_imposta(False)
            threading.Thread(target=engine.cavo_giu, args=(turno,)).start()
            return
        self._cavo_imposta(True, T("Preparo il collegamento via cavo…"))
        ruolo = sw._ruolo

        def stato(t):
            ui(lambda: turno == engine._cavo["gen"] and [x._sotto.set_label(t) for x in self.cavi])

        def lavora():
            try:
                ip = engine.cavo_su(ruolo, turno, stato)
            except engine.Annullato:
                return
            except engine.Errore as e:
                ui(lambda: turno == engine._cavo["gen"] and self._cavo_errore(str(e)))
                return
            ui(lambda: turno == engine._cavo["gen"] and self.cavo_mostra(ip))
        threading.Thread(target=lavora, daemon=True).start()

    def _cavo_errore(self, testo):
        self._cavo_imposta(False)
        self.avviso(testo)

    def cavo_mostra(self, ip):
        self._cavo_imposta(True, T("Collegato via cavo: questo PC è {ip}.", ip=ip))
        if self.invio:  # PC vecchio: l'indirizzo da scrivere a mano ora e' quello del cavo
            self.lbl_man.set_label(f"{ip}:{self.invio.porta}")
            self.lbl_nome.set_label(T("Questo PC si chiama «{nome}» · indirizzo {ind}",
                                      nome=engine.nome_pc(), ind=f"{ip}:{self.invio.porta}"))
        if self.stack.get_visible_child_name() in ("cerca", "codice") and not self.ricezione:
            # PC nuovo: cerco di nuovo, cosi' prendo l'indirizzo del cavo e non quello del Wi-Fi
            self.trovati = []
            self._scelto_da_solo = False
            self.mostra("cerca")
            self.cerca()

    def cavo_in_uso(self):
        return any(sw.get_active() for sw in self.cavi)

    def cavo_chiudi(self):
        """Fine del Teleport (o chiusura): la rete torna com'era."""
        turno = engine.cavo_richiesta()
        if self.cavo_in_uso():
            self._cavo_imposta(False)
        # non daemon: finisce anche se la finestra si chiude
        threading.Thread(target=engine.cavo_giu, args=(turno,)).start()

    def avviso(self, testo):
        self.toast.add_toast(Adw.Toast(title=GLib.markup_escape_text(str(testo)), timeout=6))

    def sveglio(self, si):
        """Durante il Teleport il PC non va in sospensione e lo schermo non si spegne."""
        app = self.get_application()
        if not hasattr(self, "_sveglio"):
            self._sveglio = engine.Sveglio()
        (self._sveglio.su if si else self._sveglio.giu)()  # anche col coperchio chiuso
        if si and not self.biscotto:
            self.biscotto = app.inhibit(self, Gtk.ApplicationInhibitFlags.SUSPEND
                                        | Gtk.ApplicationInhibitFlags.IDLE,
                                        T("Teleport sta copiando i dati"))
            engine.registro(f"sospensione bloccata ({'ok' if self.biscotto else 'non riuscito'})")
        elif not si and self.biscotto:
            app.uninhibit(self.biscotto)
            self.biscotto = 0

    # ------------------------------------------------------------ errore
    def pagina_errore(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER)
        box.append(Gtk.Image(icon_name="dialog-warning-symbolic", pixel_size=96))
        box.append(Gtk.Label(label=T("Il Teleport si è fermato"), css_classes=["title-2"], wrap=True,
                             justify=Gtk.Justification.CENTER))
        self.lbl_errore = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        box.append(self.lbl_errore)
        consigli = Gtk.Label(wrap=True, justify=Gtk.Justification.LEFT, css_classes=["card"],
                             label=T("Cosa puoi fare:\n"
                                     "• Tieni i due PC accesi, vicini al router e sulla stessa rete Wi-Fi.\n"
                                     "• Riapri Teleport sui due PC e riprova.\n"
                                     "• Se si ferma ancora, manda il registro a chi ti aiuta."))
        consigli.set_margin_top(6)
        box.append(consigli)
        self.lbl_registro = Gtk.Label(css_classes=["dim-label", "caption"], wrap=True,
                                      justify=Gtk.Justification.CENTER)
        box.append(self.lbl_registro)
        riga = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        b = Gtk.Button(label=T("Apri il registro"), css_classes=["pill"])
        b.connect("clicked", lambda *_: self.apri_uri("file://" + engine.file_registro()))
        riga.append(b)
        b = Gtk.Button(label=T("Ricomincia"), css_classes=["suggested-action", "pill"])
        b.connect("clicked", lambda *_: self.vai_inizio())
        riga.append(b)
        box.append(riga)
        return self.pagina(box)

    def errore(self, testo):
        """Errore che ferma il Teleport: pagina chiara, non un messaggio che sparisce."""
        self.sveglio(False)
        self.cavo_chiudi()
        engine.registro(f"errore mostrato: {testo}")
        if self.invio:
            self.invio.chiudi()
            self.invio = None
        if self.ricezione:
            self.ricezione.chiudi()
            self.ricezione = None
        self.ferma_distributore()
        self.lbl_errore.set_label(str(testo))
        self.lbl_registro.set_label(T("Registro: {p}", p=engine.file_registro().replace(os.path.expanduser("~"), "~")))
        self.mostra("errore")

    def apri_uri(self, uri):
        try:
            Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error as e:
            self.avviso(e.message)

    def ferma_distributore(self):
        if self.distributore:
            d, self.distributore = self.distributore, None
            # non daemon: se la finestra si chiude, il processo aspetta che il firewall sia richiuso
            threading.Thread(target=d.chiudi).start()
        self.box_dist_url.set_visible(False)
        self.btn_dist.set_visible(True)

    def vai_inizio(self):
        self.sveglio(False)
        self.cavo_chiudi()
        self.ferma_distributore()
        if self.get_application().invia_subito:
            self.btn_nuovo.set_visible(False)  # Teleport portatile: fa solo da PC vecchio
        if self.invio:
            self.invio.chiudi()
            self.invio = None
        if self.ricezione:
            self.ricezione.stop.set()
            self.ricezione.chiudi()
        self.ricezione = None
        self.mostra("inizio")

    def chiudendo(self, *_):
        self.sveglio(False)
        self.cavo_chiudi()
        if self.ricezione:
            self.ricezione.stop.set()
        if self.invio:
            self.invio.chiudi()
        self.ferma_distributore()
        return False

    # ------------------------------------------------------------ inizio
    def pagina_inizio(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        logo = Gtk.Image(icon_name=LOGO, pixel_size=128)
        box.append(logo)
        t = Gtk.Label(label="Teleport Linux", css_classes=["titolone"])
        box.append(t)
        box.append(Gtk.Label(
            label=T("Porta file, app, impostazioni e reti Wi-Fi dal vecchio PC a questo, senza fili. Tieni i due PC accesi e collegati alla stessa rete."),
            wrap=True, justify=Gtk.Justification.CENTER))
        riga = Gtk.Box(spacing=12, homogeneous=True, margin_top=12)
        for icona, titolo, sotto, cb in (
                ("computer-symbolic", T("Questo è il PC NUOVO"), T("Ricevi i dati"),
                 self.inizia_ricezione),
                ("network-transmit-symbolic", T("Questo è il PC VECCHIO"), T("Invia i dati"),
                 self.inizia_invio)):
            b = Gtk.Button(css_classes=["card", "scelta"])
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.append(Gtk.Image(icon_name=icona, pixel_size=48))
            v.append(Gtk.Label(label=titolo, css_classes=["heading"], wrap=True))
            v.append(Gtk.Label(label=sotto, css_classes=["dim-label"]))
            b.set_child(v)
            b.connect("clicked", lambda *_, c=cb: c())
            riga.append(b)
            if cb == self.inizia_ricezione:
                self.btn_nuovo = b
        box.append(riga)
        box.append(Gtk.Label(
            label=T("Il trasferimento è cifrato e parte solo con il codice mostrato sul PC vecchio. Finito il trasloco, la connessione si chiude da sola."),
            wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label", "caption"],
            margin_top=12))
        # VM gia' copiate (anche da versioni vecchie) rimaste in «Macchine virtuali»
        self.grp_recupero = Adw.PreferencesGroup(visible=False, margin_top=6)
        self.row_recupero = Adw.ActionRow(title="", subtitle=T(
            "Le aggiungo a Virtual Machine Manager senza rifare il trasferimento."))
        self.btn_recupero = Gtk.Button(label=T("Aggiungi"), valign=Gtk.Align.CENTER,
                                       css_classes=["suggested-action"])
        self._vm_aperta = None
        self.btn_recupero.connect("clicked", self._clic_recupero)
        self.row_recupero.add_suffix(self.btn_recupero)
        self.grp_recupero.add(self.row_recupero)
        box.append(self.grp_recupero)
        threading.Thread(target=self.cerca_vm_da_recuperare, daemon=True).start()
        return self.pagina(box)

    def cerca_vm_da_recuperare(self):
        try:
            c = engine.cartelle_vm_da_recuperare()
        except OSError:
            c = []
        if c:
            def mostra():
                self.row_recupero.set_title(GLib.markup_escape_text(T(
                    "Una macchina virtuale in «Macchine virtuali» non è in Virtual Machine Manager")
                    if len(c) == 1 else T(
                    "{n} macchine virtuali in «Macchine virtuali» non sono in Virtual Machine Manager",
                    n=len(c))))
                self.grp_recupero.set_visible(True)
            ui(mostra)

    def _clic_recupero(self, *_):
        v = self._vm_aperta
        if v:
            self.apri_virt(v.get("uri", ""), str(v.get("nome", "")))
        else:
            self.recupera_vm()

    def recupera_vm(self):
        if getattr(self, "_recupero_attivo", False):
            return
        self._recupero_attivo = True
        self.btn_recupero.set_sensitive(False)

        def dici(t):
            ui(self.row_recupero.set_subtitle, t)

        def lavora():
            fatte, no, primo = [], [], None
            try:
                manca = engine.pacchetti_vm()
                if manca:
                    dici(T("Installazione in corso… può volerci un po'."))
                    engine.installa_app(manca, [], dici)
                for c in engine.cartelle_vm_da_recuperare():
                    d = []
                    try:
                        esito = engine.recupera_vm(c, dici, d)
                    except OSError as e:
                        engine.registro(f"recupero VM non riuscito: {type(e).__name__}")
                        esito = "errore"
                    nome = d[-1]["nome"] if d else os.path.basename(c)
                    if esito == "definita":
                        fatte.append(nome)
                        primo = primo or d[-1]
                    else:
                        no.append(nome + (": " + d[-1]["motivo"] if d and d[-1].get("motivo") else ""))
            finally:
                def fine():
                    self._recupero_attivo = False
                    righe = []
                    if fatte:
                        righe.append(T("Aggiunte a Virtual Machine Manager: {x}", x=", ".join(fatte)))
                    if no:
                        righe.append(T("Non aggiunte: {x}", x="; ".join(no)))
                    self.row_recupero.set_subtitle(GLib.markup_escape_text("\n".join(righe) or T("niente")))
                    if primo:
                        self.btn_recupero.set_label(T("Apri"))
                        self.btn_recupero.set_tooltip_text(T("Apri in Virtual Machine Manager"))
                        self._vm_aperta = primo
                    self.btn_recupero.set_sensitive(True)
                ui(fine)
        threading.Thread(target=lavora, daemon=True).start()


    # ------------------------------------------------------------ PC vecchio
    def pagina_invio(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.img_invio = Gtk.Image(icon_name=LOGO, pixel_size=96)
        box.append(self.img_invio)
        self.portale_invio = Portale(visible=False)
        box.append(self.portale_invio)
        box.append(Gtk.Label(label=T("Sul PC nuovo apri Teleport, scegli\n«Questo è il PC NUOVO» e scrivi questo codice:"),
                             justify=Gtk.Justification.CENTER, wrap=True))
        self.lbl_codice = Gtk.Label(label="··· ···", css_classes=["codice"])
        box.append(self.lbl_codice)
        self.lbl_nome = Gtk.Label(css_classes=["dim-label"], wrap=True,
                                  justify=Gtk.Justification.CENTER)
        box.append(self.lbl_nome)
        self.box_man = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                               css_classes=["card"], visible=False)
        self.box_man.append(Gtk.Label(
            label=T("Se il PC nuovo non trova questo PC: sul PC nuovo apri «Inserisci l'indirizzo a mano» e scrivi:"),
            wrap=True, justify=Gtk.Justification.CENTER, margin_top=12, margin_start=12, margin_end=12))
        self.lbl_man = Gtk.Label(css_classes=["indirizzo"], selectable=True, margin_bottom=12)
        self.box_man.append(self.lbl_man)
        box.append(self.box_man)
        box.append(self.riga_cavo("vecchio"))
        self.spin_invio = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        box.append(self.spin_invio)
        self.lbl_stato_invio = Gtk.Label(label=T("In attesa del PC nuovo…"), wrap=True,
                                         justify=Gtk.Justification.CENTER)
        box.append(self.lbl_stato_invio)
        self.bar_invio = BarraQuadretti(visible=False)
        box.append(self.bar_invio)
        self.etichette_invio = self.etichette()
        self.etichette_invio.set_visible(False)
        box.append(self.etichette_invio)
        return self.pagina(box)

    def inizia_invio(self):
        self.mostra("invio")
        self.lbl_codice.set_label("··· ···")
        self.lbl_nome.set_label("")
        self.box_man.set_visible(False)
        self.lbl_stato_invio.set_label(T("Preparo la connessione sicura…"))
        self.bar_invio.set_visible(False)
        self.etichette_invio.set_visible(False)
        self.img_invio.set_visible(True)
        self.portale_invio.set_visible(False)
        self.vel_invio = None

        def avvisa(evento, dati):
            ui(self.evento_invio, evento, dati)

        def lavora():
            try:
                inv = engine.Invio(avvisa)
            except engine.Errore as e:
                ui(self.avviso, str(e))
                ui(self.vai_inizio)
                return
            self.invio = inv
            ui(self.lbl_codice.set_label, inv.codice[:3] + " " + inv.codice[3:])
            testo = T("Questo PC si chiama «{nome}» · indirizzo {ind}",
                      nome=engine.nome_pc(), ind=f"{engine.ip_invio()}:{inv.porta}")
            rete = engine.descrivi_rete()
            if rete:
                testo += "\n" + T("Rete: {rete}. Il PC nuovo deve essere sulla stessa rete.", rete=rete)
            ui(self.lbl_nome.set_label, testo)
            ui(self.lbl_stato_invio.set_label, T("In attesa del PC nuovo…"))
            inv.avvia()
        threading.Thread(target=lavora, daemon=True).start()

    def evento_invio(self, evento, dati):
        if evento == "stato":
            self.lbl_stato_invio.set_label(dati)
        elif evento == "manuale":
            self.lbl_man.set_label(dati)
            self.box_man.set_visible(True)
        elif evento == "collegato":
            self.sveglio(True)
            self.lbl_stato_invio.set_label(T("Collegato a «{nome}». Sul PC nuovo scegli cosa portare.", nome=dati))
        elif evento == "ripreso":
            self.sveglio(True)
            self.lbl_stato_invio.set_label(T("Ricollegato a «{nome}»: riprendo da dove ero arrivato…", nome=dati))
        elif evento == "perso":
            self.lbl_stato_invio.set_label(T("Collegamento perso con il PC nuovo (Wi-Fi?). Aspetto che si ricolleghi "
                                             "da solo: lascia aperto Teleport su tutti e due i PC."))
        elif evento == "progresso":
            fatti, tot, nome = dati
            if not self.portale_invio.get_visible():
                suona("inizio.ogg")
                self.img_invio.set_visible(False)
                self.portale_invio.set_visible(True)
            self.bar_invio.set_visible(True)
            self.etichette_invio.set_visible(True)
            self.bar_invio.set_fraction(min(1.0, fatti / max(tot, 1)))
            if not getattr(self, "vel_invio", None):
                self.vel_invio = Velocita()
            self.bar_invio.set_text(self.vel_invio.testo(fatti, tot))
            metti_pct(self.bar_invio, fatti, tot)
            self.lbl_stato_invio.set_label(testo_fase(fatti, tot, nome) + "\n" + T("Non spegnere i PC."))
        elif evento == "fatto":
            self.sveglio(False)
            self.cavo_chiudi()
            suona("fine.ogg")
            self.invio = None
            self.lbl_finito.set_label(T("Fatto! Tutto è arrivato sul PC nuovo.\nSu questo PC la connessione è chiusa."))
            self.mostra("finito")
        elif evento == "errore":
            self.invio = None
            self.errore(dati)

    # ------------------------------------------------------------ PC nuovo
    def pagina_cerca(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.lbl_cerca_tit = Gtk.Label(label=T("Cerco il PC vecchio…"), css_classes=["title-2"], wrap=True,
                                       justify=Gtk.Justification.CENTER)
        box.append(self.lbl_cerca_tit)
        self.lbl_cerca_sotto = Gtk.Label(label=T("Sul PC vecchio apri Teleport e scegli «Questo è il PC VECCHIO»."),
                                         wrap=True, justify=Gtk.Justification.CENTER)
        box.append(self.lbl_cerca_sotto)
        self.lbl_rete_cerca = Gtk.Label(css_classes=["rete"], wrap=True, justify=Gtk.Justification.CENTER,
                                        visible=False)
        box.append(self.lbl_rete_cerca)
        self.lista_pc = Gtk.ListBox(css_classes=["boxed-list"],
                                    selection_mode=Gtk.SelectionMode.NONE)
        box.append(self.lista_pc)
        agg = Gtk.Button(label=T("Cerca di nuovo"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        agg.connect("clicked", lambda *_: self.cerca())
        box.append(agg)
        esp = Gtk.Expander(label=T("Non lo trovi? Inserisci l'indirizzo a mano"))
        man = Gtk.Box(spacing=6, margin_top=8)
        self.ent_ip = Gtk.Entry(placeholder_text=T("es. 192.168.1.20:41234"), hexpand=True)
        bm = Gtk.Button(label=T("Collega a questo indirizzo"))
        bm.connect("clicked", self.manuale)
        man.append(self.ent_ip)
        man.append(bm)
        esp.set_child(man)
        box.append(esp)
        box.append(self.riga_cavo("nuovo"))

        aiuto = Gtk.Expander(label=T("Il PC vecchio non ha Teleport? Nessun problema"))
        ab = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=8)
        ab.append(Gtk.Label(label=T("Non serve installarlo. Scegli un modo:"), xalign=0, wrap=True,
                            css_classes=["heading"]))
        ab.append(Gtk.Label(label=T("A) Il più semplice: questo PC lo passa al vecchio sulla rete di casa."),
                            xalign=0, wrap=True))
        self.btn_dist = Gtk.Button(label=T("Prepara Teleport per il PC vecchio"),
                                   css_classes=["suggested-action", "pill"], halign=Gtk.Align.START)
        self.btn_dist.connect("clicked", self.avvia_distributore)
        ab.append(self.btn_dist)
        self.box_dist_url = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                                    css_classes=["card"], visible=False)
        self.box_dist_url.append(Gtk.Label(label=T("Sul PC vecchio apri il browser e scrivi questo indirizzo:"),
                                           wrap=True, margin_top=12, margin_start=12, margin_end=12))
        self.lbl_dist_url = Gtk.Label(css_classes=["indirizzo"], selectable=True, wrap=True)
        self.box_dist_url.append(self.lbl_dist_url)
        self.lbl_dist_sha = Gtk.Label(css_classes=["dim-label"])
        self.box_dist_url.append(self.lbl_dist_sha)
        self.lbl_dist_rete = Gtk.Label(css_classes=["rete"], wrap=True, justify=Gtk.Justification.CENTER,
                                       margin_start=12, margin_end=12)
        self.box_dist_url.append(self.lbl_dist_rete)
        self.box_dist_url.append(Gtk.Label(label=T("Segui i 3 passi della pagina: comparirà un codice. Questo PC poi trova il vecchio da solo (oppure premi «Cerca di nuovo»)."),
                                           wrap=True, justify=Gtk.Justification.CENTER,
                                           css_classes=["dim-label"], margin_bottom=12,
                                           margin_start=12, margin_end=12))
        ab.append(self.box_dist_url)
        ab.append(Gtk.Label(label=T("B) Con una chiavetta: copia sul PC vecchio il file teleport-linux.pyz e avvialo con «python3 teleport-linux.pyz»."),
                            xalign=0, wrap=True, margin_top=6))
        ab.append(Gtk.Label(label=T("Il PC vecchio ha Windows o macOS? Arriverà in una prossima versione di Teleport."),
                            xalign=0, wrap=True, margin_top=6, css_classes=["dim-label"]))
        aiuto.set_child(ab)
        box.append(aiuto)
        return self.pagina(box)

    def avvia_distributore(self, *_):
        self.btn_dist.set_sensitive(False)
        try:
            d = engine.Distributore(lambda ip: ui(self.scaricato_da_vecchio, ip),
                                    lambda: ui(self.ferma_distributore))
        except engine.Errore as e:
            self.avviso(str(e))
            self.btn_dist.set_sensitive(True)
            return
        self.distributore = d  # subito: se si torna indietro durante la password, si chiude

        def lavora():
            try:
                d.avvia()
            except engine.Errore as e:
                ui(self.avviso, str(e))
                ui(self.btn_dist.set_sensitive, True)
                if self.distributore is d:
                    self.distributore = None
                return

            rete = self.testo_rete()  # nmcli: fuori dalla finestra

            def mostra():
                self.btn_dist.set_sensitive(True)
                if self.distributore is not d:  # pagina lasciata nel frattempo
                    threading.Thread(target=d.chiudi).start()
                    return
                self.btn_dist.set_visible(False)
                self.lbl_dist_url.set_label(d.url)
                self.lbl_dist_sha.set_label(T("Codice di controllo: {x}", x=d.sha[:8]))
                self.lbl_dist_rete.set_label(rete)
                self.box_dist_url.set_visible(True)
            ui(mostra)
        threading.Thread(target=lavora, daemon=True).start()

    def testo_rete(self):
        rete = engine.descrivi_rete()
        if not rete:
            return ""
        return T("Questo PC è sulla rete {rete}: il PC vecchio deve essere sulla stessa rete (non quella «ospiti»).",
                 rete=rete)

    def inizia_ricezione(self):
        self._scelto_da_solo = False
        self.mostra("cerca")
        self.lbl_rete_cerca.set_visible(False)

        def rete():
            t = self.testo_rete()
            def mostra():
                self.lbl_rete_cerca.set_label(t)
                self.lbl_rete_cerca.set_visible(bool(t))
            ui(mostra)
        threading.Thread(target=rete, daemon=True).start()
        self.cerca()

    def cerca(self):
        self.ricerca_in_corso = True
        if not self.lista_pc.get_first_child() or not getattr(self, "trovati", None):
            while (r := self.lista_pc.get_first_child()):
                self.lista_pc.remove(r)
            self.lista_pc.append(Adw.ActionRow(title=T("Ricerca in corso…")))

        def lavora():
            trovati = engine.cerca_pc()
            self.ricerca_in_corso = False
            ui(self.mostra_trovati, trovati)
        threading.Thread(target=lavora, daemon=True).start()

    def mostra_trovati(self, trovati):
        self.trovati = trovati
        if trovati and getattr(self, "giri_ricerca", 0):
            self.giri_ricerca = 0  # trovato: basta cercare da solo
        while (r := self.lista_pc.get_first_child()):
            self.lista_pc.remove(r)
        if not trovati:
            self.lbl_cerca_tit.set_label(T("Cerco il PC vecchio…"))
            self.lbl_cerca_sotto.set_label(T("Sul PC vecchio apri Teleport e scegli «Questo è il PC VECCHIO»."))
            self.lista_pc.append(Adw.ActionRow(
                title=T("Nessun PC trovato"),
                subtitle=T("Controlla che il PC vecchio mostri il codice e sia sulla stessa rete.")))
            return
        if len(trovati) == 1 and not getattr(self, "_scelto_da_solo", False) \
                and not (self.cavo_in_uso() and not engine._nel_cavo(trovati[0]["ip"])) \
                and self.stack.get_visible_child_name() == "cerca":
            # un solo PC vecchio in rete: niente clic, si passa subito al codice
            self._scelto_da_solo = True
            t = trovati[0]
            self.chiedi_codice(t["ip"], t["porta"], t["nome"])
        self.lbl_cerca_tit.set_label(T("Trovato! Clicca sul nome del tuo PC vecchio"))
        self.lbl_cerca_sotto.set_label(T("Poi scrivi il codice che vedi sul PC vecchio."))
        for t in trovati:
            sotto = " · ".join(x for x in (T("portatile") if t.get("tipo") == "portatile"
                                           else T("PC fisso") if t.get("tipo") == "fisso" else "", t["ip"]) if x)
            row = Adw.ActionRow(title=GLib.markup_escape_text(t["nome"]),
                                subtitle=GLib.markup_escape_text(sotto), activatable=True,
                                css_classes=["trovato"])
            icona = "computer-laptop-symbolic" if t.get("tipo") == "portatile" else "computer-symbolic"
            row.add_prefix(Gtk.Image(icon_name=icona, pixel_size=32))
            if t.get("os"):
                # il sistema scritto per esteso: «Debian 13», «Windows 11», «macOS 15»
                row.add_suffix(Gtk.Label(label=t["os"], css_classes=["sistema-os"],
                                         valign=Gtk.Align.CENTER))
            b = Gtk.Button(label=T("Clicca qui"), css_classes=["suggested-action", "pill"],
                           valign=Gtk.Align.CENTER)
            b.connect("clicked", lambda *_, x=t: self.chiedi_codice(x["ip"], x["porta"], x["nome"]))
            row.add_suffix(b)
            row.set_activatable_widget(b)
            self.lista_pc.append(row)

    def manuale(self, *_):
        testo = self.ent_ip.get_text().strip()
        ip, _, porta = testo.rpartition(":")
        if not ip or not porta.isdigit():
            self.avviso(T("Scrivi indirizzo e porta, come appare sul PC vecchio."))
            return
        self.chiedi_codice(ip, int(porta), ip)

    def pagina_codice(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.lbl_verso = Gtk.Label(css_classes=["title-2"], wrap=True)
        box.append(self.lbl_verso)
        box.append(Gtk.Label(label=T("Scrivi il codice che vedi sullo schermo del PC vecchio:"),
                             wrap=True))
        self.ent_codice = Gtk.Entry(placeholder_text="000 000", max_length=7,
                                    halign=Gtk.Align.CENTER, width_chars=9,
                                    input_purpose=Gtk.InputPurpose.DIGITS,
                                    css_classes=["codice"])
        self.ent_codice.connect("activate", self.collega)
        self.ent_codice.connect("changed", self.formatta_codice)
        box.append(self.ent_codice)
        box.append(Gtk.Label(label=T("Sono 6 cifre: appena scrivi l'ultima, si collega da solo."),
                             css_classes=["dim-label", "caption"], wrap=True,
                             justify=Gtk.Justification.CENTER))
        b = Gtk.Button(label=T("Collega"), css_classes=["suggested-action", "pill"],
                       halign=Gtk.Align.CENTER)
        b.connect("clicked", self.collega)
        box.append(b)
        return self.pagina(box)

    def formatta_codice(self, ent):
        """Tiene solo le cifre, mette lo spazio dopo le prime 3 e, alla sesta, si collega da solo."""
        if getattr(self, "_formatto", False):
            return
        testo = ent.get_text()
        c = engine.normalizza_codice(testo)
        nuovo = c[:3] + " " + c[3:] if len(c) > 3 else c
        if nuovo != testo:
            self._formatto = True
            try:
                ent.set_text(nuovo)
                ent.set_position(-1)
            finally:
                self._formatto = False
        if len(c) == engine.CIFRE_CODICE and c != getattr(self, "_ultimo_provato", None):
            self._ultimo_provato = c  # stesso codice: niente secondo tentativo da solo
            GLib.idle_add(lambda: (self.collega(), False)[1])

    def scaricato_da_vecchio(self, ip):
        """Il PC vecchio ha preso Teleport: cerco da solo ogni 4 secondi per 3 minuti."""
        if self.giri_ricerca <= 0:
            self.avviso(T("Il PC vecchio ha preso Teleport. Lo cerco da solo…"))
        attivo = self.giri_ricerca > 0
        self.giri_ricerca = 45
        if attivo:
            return  # il giro e' gia' in corso: riparte solo il conteggio

        def giro():
            if self.stack.get_visible_child_name() != "cerca" or self.giri_ricerca <= 0:
                return False
            self.giri_ricerca -= 1
            if not self.ricerca_in_corso:
                self.cerca()
            return True
        GLib.timeout_add_seconds(4, giro)

    def chiedi_codice(self, ip, porta, nome):
        self.ferma_distributore()
        self.destinazione = (ip, porta)
        self.lbl_verso.set_label(T("Collegamento a «{nome}»", nome=nome))
        self._ultimo_provato = None
        self.ent_codice.set_text("")
        self.mostra("codice")
        self.ent_codice.grab_focus()

    def collega(self, *_):
        ip, porta = self.destinazione
        if not engine.codice_valido(self.ent_codice.get_text()):
            self.avviso(T("Il codice ha 6 cifre: copialo dallo schermo del PC vecchio."))
            return  # niente tentativo sprecato (il PC vecchio ne accetta 3)
        if getattr(self, "_collego", False) or self.ricezione \
                or self.stack.get_visible_child_name() != "codice":
            return  # gia' in corso o gia' collegato (Invio + collegamento automatico)
        self._collego = True
        r = engine.Ricezione(ip, porta, self.ent_codice.get_text())
        r.su_aggiornamento = lambda v: ui(self.avviso, T(
            "Il PC vecchio ha una versione più vecchia di Teleport: lo aggiorno alla {v} "
            "e si ricollega da solo (meno di un minuto)…", v=v))
        r.su_aggiornamento_mio = lambda v: ui(self.avviso, T(
            "Il PC vecchio ha una versione più nuova di Teleport: aggiorno questo PC alla {v} "
            "e mi ricollego da solo…", v=v))

        def lavora():
            try:
                voci = r.collega()
            except engine.RiavvioRicevente as e:
                ui(self.riparti_ricevente, e.percorso, ip, porta, r.codice)
                return
            except (engine.Errore, OSError, ValueError, KeyError) as e:
                ui(self.avviso, str(e))
                return
            finally:
                self._collego = False
            self.ricezione = r
            ui(self.mostra_scelta, voci)
        threading.Thread(target=lavora, daemon=True).start()

    def riparti_ricevente(self, percorso, ip, porta, codice):
        """Riparto con il Teleport piu' nuovo ricevuto dal PC vecchio: indirizzo e codice
        passano in un tubo (non sulla riga di comando) e mi ricollego da solo."""
        import json
        engine.registro(f"ricevo: riparto con {percorso}")
        self.sveglio(False)
        try:
            r, w = os.pipe()
            os.write(w, json.dumps({"ip": ip, "porta": int(porta), "codice": codice}).encode())
            os.close(w)
            os.set_inheritable(r, True)
            argv = ["/usr/bin/python3", "-I", percorso, "--ricevi-continua", str(r)]
            os.execv(argv[0], argv)
        except OSError as e:
            engine.registro(f"ricevo: riavvio non riuscito: {e}")
            self.errore(T("Non riesco a far ripartire Teleport aggiornato: chiudilo e riaprilo sui due PC."))

    def riprendi_ricezione(self, d):
        """Dopo l'aggiornamento: torno da solo al PC vecchio con lo stesso codice."""
        self.chiedi_codice(d["ip"], d["porta"], d["ip"])
        self.ent_codice.set_text(d["codice"])  # alla sesta cifra si collega da solo

    def pagina_scelta(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.lbl_scelta = Gtk.Label(css_classes=["title-2"], wrap=True)
        box.append(self.lbl_scelta)
        riga = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        self.btn_tutto = Gtk.Button(label=T("Seleziona tutto"), css_classes=["pill"])
        self.btn_tutto.connect("clicked", lambda *_: self.seleziona_tutto(True))
        riga.append(self.btn_tutto)
        self.btn_niente = Gtk.Button(label=T("Deseleziona tutto"), css_classes=["pill"])
        self.btn_niente.connect("clicked", lambda *_: self.seleziona_tutto(False))
        riga.append(self.btn_niente)
        self.riga_tutto = riga
        box.append(riga)
        self.gruppi = {}
        for k, t in (("file", T("I tuoi file")), ("app", T("App e browser")),
                     ("sistema", T("Impostazioni e sicurezza")), ("vm", T("Macchine virtuali"))):
            g = Adw.PreferencesGroup(title=t)
            if k == "vm":
                g.set_description(T("Possono essere molto grandi: scegli tu se portarle."))
            box.append(g)
            self.gruppi[k] = g
        self.lbl_totale = Gtk.Label(css_classes=["dim-label"], wrap=True,
                                    justify=Gtk.Justification.CENTER)
        box.append(self.lbl_totale)
        b = Gtk.Button(label=T("Trasferisci"), css_classes=["suggested-action", "pill"],
                       halign=Gtk.Align.CENTER)
        b.connect("clicked", self.scarica)
        self.btn_via = b
        box.append(b)
        return self.pagina(box)

    def mostra_scelta(self, voci):
        def misura():
            v = engine.stima_velocita()
            def metti():
                self.velocita = v
                if self.stack.get_visible_child_name() == "scelta":
                    self.aggiorna_totale()
            ui(metti)
        threading.Thread(target=misura, daemon=True).start()
        self._vm_tentativi = 0
        self._vm_in_corso = False
        self.voci = voci
        self.esclusi = {}  # rel -> (voce, byte): file e cartelle tolti a mano
        self.lbl_scelta.set_label(T("Cosa porto da «{nome}»?", nome=self.ricezione.nome_vecchio))
        for k, g in self.gruppi.items():
            for r in list(getattr(self, "_righe_" + k, [])):
                g.remove(r)
            setattr(self, "_righe_" + k, [])
        self.check = {}
        gia = engine.gia_copiati(self.ricezione.nome_vecchio)
        for v in voci:
            sotto = engine.testo(v["sotto"]) + (f" · {engine.umano(v['byte'])}" if v["byte"] else "")
            if v["id"] in gia:
                sotto = T("Già copiato la volta scorsa") + " · " + sotto
            row = Adw.ActionRow(title=GLib.markup_escape_text(engine.testo(v["titolo"])),
                                subtitle=GLib.markup_escape_text(sotto))
            cb = Gtk.CheckButton(active=v.get("predefinito", True) and not v.get("bloccato")
                                 and v["id"] not in gia,
                                 sensitive=not v.get("bloccato"), valign=Gtk.Align.CENTER)
            cb.connect("toggled", lambda *_: self.aggiorna_totale())
            row.add_prefix(cb)
            if v.get("chiedi"):
                cb.set_visible(False)
                bm = Gtk.Button(label=T("Mostra"), css_classes=["suggested-action", "pill"],
                                valign=Gtk.Align.CENTER)
                bm.connect("clicked", lambda b, rr=row: self.chiedi_vm_sistema(b, rr))
                row.add_suffix(bm)
                row.set_subtitle(GLib.markup_escape_text(
                    T("Per vederle serve la password: comparirà sul PC VECCHIO.")))
            else:
                row.set_activatable_widget(cb)
            if v["gruppo"] == "file" and v.get("percorsi"):
                bs = Gtk.Button(label=T("Scegli i file"), valign=Gtk.Align.CENTER, css_classes=["flat"])
                bs.connect("clicked", lambda _b, vid=v["id"]: self.apri_singoli(vid))
                cb.bind_property("active", bs, "sensitive", 2)  # SYNC_CREATE
                row.add_suffix(bs)
            if v.get("delicato"):
                row.add_suffix(Gtk.Image(icon_name="dialog-password-symbolic",
                                         tooltip_text=T("Dati riservati: viaggiano cifrati")))
            gk = v["gruppo"] if v["gruppo"] in self.gruppi else "sistema"
            self.gruppi[gk].add(row)
            getattr(self, "_righe_" + gk).append(row)
            self.check[v["id"]] = cb
        self.gruppi["vm"].set_visible(any(v["gruppo"] == "vm" for v in voci))
        self.aggiorna_totale()
        self.mostra("scelta")

    def chiedi_vm_sistema(self, bottone, riga):
        bottone.set_sensitive(False)
        bottone.set_label(T("Scrivi la password sul PC vecchio…"))
        # mentre il PC vecchio chiede la password la connessione e' occupata
        self._vm_in_corso = True
        self.btn_via.set_sensitive(False)
        self.indietro.set_sensitive(False)
        r = self.ricezione

        def lavora():
            try:
                nuove = r.vm_sistema()
            except (engine.Errore, OSError, ValueError, KeyError) as e:
                def errore(msg=str(e)):
                    self._vm_in_corso = False
                    self.avviso(msg)
                    self.indietro.set_sensitive(True)
                    self.aggiorna_totale()
                    # dopo 2 tentativi il PC vecchio non chiede piu': niente «Riprova»
                    riprova = getattr(self, "_vm_tentativi", 0) < 1
                    self._vm_tentativi = getattr(self, "_vm_tentativi", 0) + 1
                    bottone.set_sensitive(riprova)
                    bottone.set_label(T("Riprova") if riprova else T("Non disponibili"))
                ui(errore)
                return

            def fatto():
                self._vm_in_corso = False
                self.indietro.set_sensitive(True)
                self.aggiungi_vm_sistema(riga, nuove)
            ui(fatto)
        threading.Thread(target=lavora, daemon=True).start()

    def aggiungi_vm_sistema(self, riga, nuove):
        """Mette le VM di sistema al posto della riga «Mostra» e toglie i doppioni."""
        dischi = {d for v in nuove for d in v.get("dischi", [])}
        g = self.gruppi["vm"]
        g.remove(riga)
        self._righe_vm.remove(riga)
        self.check.pop("vmsys", None)
        tolti = {v["id"] for v in self.voci if v["id"].startswith("vmfile:")
                 and set(v.get("dischi", [])) & dischi}
        for vid in tolti:
            cb = self.check.pop(vid, None)
            if cb:
                rr = cb.get_parent()
                while rr is not None and not isinstance(rr, Adw.ActionRow):
                    rr = rr.get_parent()
                if rr is not None and rr in self._righe_vm:
                    g.remove(rr)
                    self._righe_vm.remove(rr)
        self.voci = [v for v in self.voci if v["id"] != "vmsys" and v["id"] not in tolti] + nuove
        if not nuove:
            self.avviso(T("Nessuna macchina virtuale di sistema su quel PC."))
        for v in nuove:
            sotto = engine.testo(v["sotto"]) + (f" · {engine.umano(v['byte'])}" if v["byte"] else "")
            row = Adw.ActionRow(title=GLib.markup_escape_text(engine.testo(v["titolo"])),
                                subtitle=GLib.markup_escape_text(sotto))
            cb = Gtk.CheckButton(active=False, sensitive=not v.get("bloccato"), valign=Gtk.Align.CENTER)
            cb.connect("toggled", lambda *_: self.aggiorna_totale())
            row.add_prefix(cb)
            row.set_activatable_widget(cb)
            g.add(row)
            self._righe_vm.append(row)
            self.check[v["id"]] = cb
        self.aggiorna_totale()

    def _selezionabili(self):
        return [cb for cb in self.check.values() if cb.get_sensitive() and cb.get_visible()]

    def seleziona_tutto(self, accendi=True):
        """«Seleziona tutto» e «Deseleziona tutto»: due pulsanti, sempre li'."""
        cbs = self._selezionabili()
        self._in_blocco = True
        try:
            for cb in cbs:
                cb.set_active(accendi)
        finally:
            self._in_blocco = False
        self.aggiorna_totale()

    def aggiorna_totale(self):
        if getattr(self, "_in_blocco", False):
            return  # «Seleziona tutto»: conto una volta sola alla fine
        cbs = self._selezionabili()
        self.riga_tutto.set_visible(len(cbs) > 1)
        self.btn_tutto.set_sensitive(not all(cb.get_active() for cb in cbs))
        self.btn_niente.set_sensitive(any(cb.get_active() for cb in cbs))
        attive = {v["id"] for v in self.voci if v["id"] in self.check and self.check[v["id"]].get_active()}
        tot = sum(v["byte"] for v in self.voci if v["id"] in attive)
        tot = max(0, tot - sum(b for vid, b in getattr(self, "esclusi", {}).values() if vid in attive))
        import shutil
        libero = shutil.disk_usage(os.path.expanduser("~")).free
        margine = 2 * 1024 ** 3  # teniamo sempre almeno 2 GB liberi
        testo = T("Da trasferire: {a} · spazio libero qui: {b}",
                  a=engine.umano(tot), b=engine.umano(libero))
        vel, rete = self.velocita
        if vel and tot > 0:
            testo += "\n" + T("Tempo previsto: circa {t} ({rete}). Il PC non va in sospensione durante la copia.",
                               t=engine.durata(tot / vel), rete=rete)
        basta = tot <= libero - margine
        if not basta:
            testo += "\n" + T("Spazio insufficiente: togli qualcosa (servono almeno {c} in meno).",
                               c=engine.umano(tot - libero + margine))
        self.lbl_totale.set_label(testo)
        self.lbl_totale.set_css_classes(["dim-label"] if basta else ["error"])
        # mentre il PC vecchio chiede la password delle VM la connessione e' occupata
        self.btn_via.set_sensitive(basta and tot >= 0 and not getattr(self, "_vm_in_corso", False))

    # ------------------------------------------------------------ singoli file
    def pagina_singoli(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.lbl_sing_tit = Gtk.Label(css_classes=["title-2"], wrap=True)
        box.append(self.lbl_sing_tit)
        self.lbl_sing_dove = Gtk.Label(css_classes=["dim-label"], wrap=True, selectable=True)
        box.append(self.lbl_sing_dove)
        riga = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        self.btn_su = Gtk.Button(label=T("Cartella sopra"), css_classes=["pill"])
        self.btn_su.connect("clicked", lambda *_: self.singoli_su())
        riga.append(self.btn_su)
        b = Gtk.Button(label=T("Seleziona tutto"), css_classes=["pill"])
        b.connect("clicked", lambda *_: self.singoli_tutti(True))
        riga.append(b)
        b = Gtk.Button(label=T("Deseleziona tutto"), css_classes=["pill"])
        b.connect("clicked", lambda *_: self.singoli_tutti(False))
        riga.append(b)
        box.append(riga)
        self.lista_sing = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        box.append(self.lista_sing)
        self.lbl_sing_tot = Gtk.Label(css_classes=["dim-label"], wrap=True)
        box.append(self.lbl_sing_tot)
        b = Gtk.Button(label=T("Fatto"), css_classes=["suggested-action", "pill"], halign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: self.chiudi_singoli())
        box.append(b)
        return self.pagina(box)

    def _escluso(self, rel):
        return any(rel == a or rel.startswith(a + "/") for a in self.esclusi)

    def apri_singoli(self, vid):
        voce = next((v for v in self.voci if v["id"] == vid), None)
        if not voce or getattr(self, "_vm_in_corso", False):
            return
        self._sing = {"voce": vid, "titolo": engine.testo(voce["titolo"]), "percorso": [None], "righe": []}
        self.lbl_sing_tit.set_label(engine.testo(voce["titolo"]))
        self.mostra("singoli")
        self.carica_singoli()

    def carica_singoli(self):
        sg = self._sing
        rel = sg["percorso"][-1]
        while (r := self.lista_sing.get_first_child()):
            self.lista_sing.remove(r)
        self.lista_sing.append(Adw.ActionRow(title=T("Leggo la cartella sul PC vecchio…")))
        self.lbl_sing_dove.set_label(rel or "")
        self.btn_su.set_visible(len(sg["percorso"]) > 1)
        self._vm_in_corso = True  # una richiesta alla volta sulla connessione
        r = self.ricezione

        def lavora():
            try:
                voci = r.elenco(sg["voce"], rel)
                errore = None
            except (engine.Errore, OSError, ValueError, KeyError) as e:
                voci, errore = [], str(e)

            def mostra():
                self._vm_in_corso = False
                if self._sing is not sg or sg["percorso"][-1] != rel:
                    return
                if errore:
                    self.avviso(errore)
                self.mostra_singoli(voci)
            ui(mostra)
        threading.Thread(target=lavora, daemon=True).start()

    def mostra_singoli(self, voci):
        sg = self._sing
        while (r := self.lista_sing.get_first_child()):
            self.lista_sing.remove(r)
        sg["righe"] = []
        if not voci:
            self.lista_sing.append(Adw.ActionRow(title=T("Cartella vuota")))
        self._in_blocco_sing = True
        for x in voci:
            sotto = engine.umano(x["byte"]) + (" · " + T("{n} file", n=x["n"]) if x["dir"] else "")
            row = Adw.ActionRow(title=GLib.markup_escape_text(x["nome"]), subtitle=GLib.markup_escape_text(sotto))
            row.add_prefix(Gtk.Image(icon_name="folder-symbolic" if x["dir"] else "text-x-generic-symbolic"))
            cb = Gtk.CheckButton(active=not self._escluso(x["rel"]), valign=Gtk.Align.CENTER)
            cb.connect("toggled", lambda c, xx=x: self.singolo_cambiato(xx, c.get_active()))
            row.add_prefix(cb)
            row.set_activatable_widget(cb)
            if x["dir"]:
                b = Gtk.Button(icon_name="go-next-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                               tooltip_text=T("Apri la cartella"))
                b.update_property([Gtk.AccessibleProperty.LABEL], [T("Apri la cartella")])
                b.connect("clicked", lambda _b, xx=x: self.singoli_entra(xx["rel"]))
                cb.bind_property("active", b, "sensitive", 2)  # SYNC_CREATE
                row.add_suffix(b)
            self.lista_sing.append(row)
            sg["righe"].append((x, cb))
        self._in_blocco_sing = False
        self.aggiorna_singoli()

    def singolo_cambiato(self, x, attivo):
        if getattr(self, "_in_blocco_sing", False):
            return
        rel = x["rel"]
        if attivo:
            self.esclusi.pop(rel, None)
        else:
            for a in [a for a in self.esclusi if a.startswith(rel + "/")]:
                del self.esclusi[a]  # dentro una cartella tolta: conta solo la cartella
            self.esclusi[rel] = (self._sing["voce"], x["byte"])
        self.aggiorna_singoli()

    def singoli_tutti(self, accendi):
        self._in_blocco_sing = True
        try:
            for x, cb in self._sing.get("righe", []):
                cb.set_active(accendi)
        finally:
            self._in_blocco_sing = False
        for x, _cb in self._sing.get("righe", []):
            self.singolo_cambiato(x, accendi)

    def singoli_entra(self, rel):
        if getattr(self, "_vm_in_corso", False) or self._escluso(rel):
            return
        self._sing["percorso"].append(rel)
        self.carica_singoli()

    def singoli_su(self):
        if len(self._sing["percorso"]) > 1 and not getattr(self, "_vm_in_corso", False):
            self._sing["percorso"].pop()
            self.carica_singoli()

    def aggiorna_singoli(self):
        righe = self._sing.get("righe", [])
        scelti = sum(1 for _x, cb in righe if cb.get_active())
        byte = sum(x["byte"] for x, cb in righe if cb.get_active())
        self.lbl_sing_tot.set_label(T("{a} di {b} scelti · {c}", a=scelti, b=len(righe), c=engine.umano(byte)))

    def chiudi_singoli(self):
        if getattr(self, "_vm_in_corso", False):
            return  # aspetto la risposta del PC vecchio
        self.mostra("scelta")
        self.aggiorna_totale()

    def pagina_progresso(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER)
        self.portale_ricevi = Portale()
        box.append(self.portale_ricevi)
        self.lbl_prog = Gtk.Label(label=T("Teleport in corso…"), css_classes=["title-2"], wrap=True,
                                  justify=Gtk.Justification.CENTER)
        box.append(self.lbl_prog)
        self.bar = BarraQuadretti()
        box.append(self.bar)
        self.lbl_file = Gtk.Label(css_classes=["dim-label", "caption"],
                                  ellipsize=3, max_width_chars=50)
        box.append(self.lbl_file)
        box.append(self.etichette())
        box.append(Gtk.Label(label=T("Non spegnere i PC."), css_classes=["dim-label"]))
        b = Gtk.Button(label=T("Annulla"), css_classes=["pill"], halign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: self.vai_inizio())
        box.append(b)
        return self.pagina(box)

    @staticmethod
    def etichette():
        """Le garanzie durante la copia, sempre in vista."""
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, halign=Gtk.Align.CENTER,
                           max_children_per_line=3, column_spacing=8, row_spacing=8)
        for icona, testo in (("weather-clear-night-symbolic", T("Sospensione disattivata finché non finisce")),
                             ("channel-secure-symbolic", T("Cifrata e protetta da intercettazioni")),
                             ("view-refresh-symbolic", T("Se si blocca, riprende da solo"))):
            e = Gtk.Box(spacing=6, css_classes=["etichetta"])
            e.append(Gtk.Image(icon_name=icona))
            e.append(Gtk.Label(label=testo))
            flow.append(e)
        return flow

    def scarica(self, *_):
        scelte = [k for k, cb in self.check.items() if cb.get_active() and k != "vmsys"]
        if not scelte:
            self.avviso(T("Scegli almeno una cosa da portare."))
            return
        self.ricezione.esclusi = sorted(rel for rel, (vid, _b) in self.esclusi.items() if vid in scelte)
        self.mostra("progresso")
        self.lbl_prog.set_label(T("Teleport in corso…"))
        self.bar.set_fraction(0)
        self.vel_ricevi = Velocita()
        r = self.ricezione

        def prog(p):
            ui(self.aggiorna_bar, *p)

        def stato(testo):
            ui(self.lbl_prog.set_label, testo)

        self.sveglio(True)
        suona("inizio.ogg")

        def lavora():
            try:
                arrivo, saltati = r.scarica(scelte, prog, stato)
                ui(self.lbl_prog.set_label, T("Metto tutto al suo posto…"))
                fatto, app, backup, vms = engine.applica(arrivo, lambda s: ui(self.lbl_file.set_label, s))
                r.concludi(", ".join(fatto))
                engine.segna_copiati(r.nome_vecchio, scelte)
            except Exception as e:  # noqa: BLE001 - qualunque errore: pagina chiara, mai finestra bloccata
                if r.stop.is_set():
                    return  # chiuso o tornato all'inizio: niente pagina di errore
                engine.registro(f"ricevo: errore {type(e).__name__}: {e}")
                ui(self.errore, str(e))
                return
            ui(self.concluso, fatto, app, backup, saltati, vms)
        threading.Thread(target=lavora, daemon=True).start()

    def aggiorna_bar(self, fatti, tot, nome):
        self.bar.set_fraction(min(1.0, fatti / max(tot, 1)))
        self.bar.set_text(self.vel_ricevi.testo(fatti, tot))
        metti_pct(self.bar, fatti, tot)
        self.lbl_prog.set_label(testo_fase(fatti, tot, nome))
        self.lbl_file.set_label(nome.rsplit("/", 1)[-1] if nome.startswith("vm/") else nome.split("/", 1)[-1])
        if hasattr(self.portale_ricevi, "set_file"):
            self.portale_ricevi.set_file(nome)

    # ------------------------------------------------------------ fine
    def pagina_finito(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.append(Gtk.Image(icon_name=LOGO, pixel_size=128))
        self.lbl_finito = Gtk.Label(css_classes=["title-3"], wrap=True,
                                    justify=Gtk.Justification.CENTER)
        box.append(self.lbl_finito)
        self.grp_app = Adw.PreferencesGroup(title=T("App del vecchio PC"), visible=False)
        self.row_app = Adw.ActionRow()
        self.btn_app = Gtk.Button(label=T("Installa"), valign=Gtk.Align.CENTER,
                                  css_classes=["suggested-action"])
        self.btn_app.connect("clicked", self.installa)
        self.row_app.add_suffix(self.btn_app)
        self.grp_app.add(self.row_app)
        self.row_mancanti = Adw.ExpanderRow(title=T("Da installare a mano"))
        self.grp_app.add(self.row_mancanti)
        self.row_server = Adw.ExpanderRow(title=T("Servizi di rete non reinstallati"),
                                          subtitle=T("Per sicurezza: installali a mano solo se ti servono"))
        self.grp_app.add(self.row_server)
        box.append(self.grp_app)
        self.grp_vm = Adw.PreferencesGroup(title=T("Dove trovi le macchine virtuali"), visible=False)
        box.append(self.grp_vm)
        self.lbl_dopo = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER,
                                  css_classes=["dim-label"])
        box.append(self.lbl_dopo)
        b = Gtk.Button(label=T("Chiudi"), css_classes=["suggested-action", "pill"], halign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: self.close())
        box.append(b)
        box.append(self.riquadro_crediti())
        return self.pagina(box)

    def riquadro_crediti(self):
        """Logo, versione e link (YouTube, PayPal) in fondo alla pagina finale."""
        r = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["crediti"], margin_top=12)
        su = Gtk.Box(spacing=14)
        su.append(Gtk.Image(icon_name=LOGO, pixel_size=56))
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        t.append(Gtk.Label(label=f"Teleport Linux {engine.VERSIONE_APP} · Arturo Project Studio", xalign=0,
                           css_classes=["heading"], wrap=True))
        t.append(Gtk.Label(label=T("Ti è stato utile? Offrimi un caffè.") if PAYPAL_URL
                           else T("Software libero, licenza GPL 3.0"), xalign=0, css_classes=["dim-label"], wrap=True))
        su.append(t)
        logo = risorsa("arturo-project.png")
        if logo:
            img = Gtk.Image.new_from_file(logo)
            img.set_pixel_size(64)
            img.set_tooltip_text("Arturo Project Studio")
            su.append(img)
        r.append(su)
        giu = Gtk.Box(spacing=10, halign=Gtk.Align.END)
        if SITO_URL:
            b = Gtk.Button(label=T("Sito web"), css_classes=["pill"], tooltip_text=SITO_URL)
            b.connect("clicked", lambda *_: self.apri_uri(SITO_URL))
            giu.append(b)
        if YOUTUBE_URL:
            b = Gtk.Button(label=T("Canale YouTube"), css_classes=["pill"])
            b.connect("clicked", lambda *_: self.apri_uri(YOUTUBE_URL))
            giu.append(b)
        if PAYPAL_URL:
            b = Gtk.Button(label=T("Dona con PayPal"), css_classes=["pill", "paypal"])
            b.connect("clicked", lambda *_: self.apri_uri(PAYPAL_URL))
            giu.append(b)
        if giu.get_first_child():
            r.append(giu)
        return r

    def concluso(self, fatto, app, backup, saltati, vms=()):
        self.sveglio(False)
        self.cavo_chiudi()
        suona("fine.ogg")
        self.mostra_vm(vms)
        testo = T("Teleport completato!\nArrivati: {x}.", x=", ".join(T(f) for f in fatto) or T("niente"))
        if saltati:
            testo += "\n" + T("{n} elementi non sicuri sono stati saltati.", n=saltati)
        self.lbl_finito.set_label(testo)
        self.app_da_installare = app
        n = len(app["apt"]) + len(app["flatpak"])
        for p in app.get("server", [])[:100]:
            self.row_server.add_row(Adw.ActionRow(title=GLib.markup_escape_text(p)))
        self.row_server.set_visible(bool(app.get("server")))
        if n or app["mancanti"] or app.get("server"):
            self.grp_app.set_visible(True)
            self.row_app.set_title(T("{n} app da reinstallare", n=n))
            self.row_app.set_subtitle(GLib.markup_escape_text(
                ", ".join((app["apt"] + app["flatpak"])[:12]) + ("…" if n > 12 else "")))
            self.btn_app.set_sensitive(n > 0)
            for p in app["mancanti"][:200]:
                self.row_mancanti.add_row(Adw.ActionRow(title=GLib.markup_escape_text(p)))
            self.row_mancanti.set_visible(bool(app["mancanti"]))
            self.row_mancanti.set_subtitle(T("{n} non sono nei repository di questo sistema",
                                             n=len(app["mancanti"])))
        dopo = T("Esci e rientra (o riavvia) per vedere tutte le impostazioni.")
        dopo += "\n" + T("Puoi copiare altro anche più tardi (per esempio le macchine virtuali): riapri Teleport sui due PC. Quello già copiato è segnato e non si ricopia.")
        if backup:
            dopo += "\n" + T("I file che c'erano già sono salvati in {p}.",
                             p=backup.replace(os.path.expanduser("~"), "~"))
        self.lbl_dopo.set_label(dopo)
        self.mostra("finito")

    RIPROVABILI = ("manca", "uefi")  # VM mai toccate (mancava libvirt o ovmf): si registrano dopo averli installati

    def mostra_vm(self, vms):
        """Pagina finale: dove sono le VM. Quelle registrate si aprono in Virtual Machine Manager;
        per le altre si dice il motivo e, se si puo', si offre di installare quello che manca."""
        import shutil
        self.vms = [dict(v) for v in vms]
        for r in getattr(self, "_righe_vm", []):
            self.grp_vm.remove(r)
        self._righe_vm = []
        if not self.vms:
            self.grp_vm.set_visible(False)
            return
        virt = shutil.which("virt-manager")
        for v in self.vms:
            nome = GLib.markup_escape_text(str(v.get("nome", "")))
            cartella = str(v.get("cartella", ""))
            corta = cartella.replace(os.path.expanduser("~"), "~")
            if v.get("esito") == "definita":
                row = Adw.ActionRow(title=nome, subtitle=GLib.markup_escape_text(
                    T("È in Virtual Machine Manager, pronta da avviare. Disco in {p}", p=corta)))
                if virt:
                    b = Gtk.Button(label=T("Apri"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"],
                                   tooltip_text=T("Apri in Virtual Machine Manager"))
                    b.connect("clicked", lambda *_, u=v.get("uri", ""), n=str(v.get("nome", "")):
                              self.apri_virt(u, n))
                    row.add_suffix(b)
            else:
                perche = str(v.get("motivo") or "")
                row = Adw.ActionRow(title=nome, subtitle=GLib.markup_escape_text(
                    (perche + "\n" if perche else "") + T("È nella cartella {p} (leggi LEGGIMI.txt)", p=corta)))
                b = Gtk.Button(label=T("Apri la cartella"), valign=Gtk.Align.CENTER)
                b.connect("clicked", lambda *_, c=cartella: self.apri_uri(Gio.File.new_for_path(c).get_uri()))
                row.add_suffix(b)
            self.grp_vm.add(row)
            self._righe_vm.append(row)
        if any(v.get("esito") == "salvata" and v.get("codice") in self.RIPROVABILI for v in self.vms):
            self.row_vm_aggiungi = Adw.ActionRow(
                title=T("Aggiungi queste VM a Virtual Machine Manager"),
                subtitle=T("Installo quello che manca (serve la password) e le registro."))
            self.btn_vm_aggiungi = Gtk.Button(label=T("Aggiungi"), valign=Gtk.Align.CENTER,
                                              css_classes=["suggested-action"])
            self.btn_vm_aggiungi.connect("clicked", lambda *_: self.aggiungi_vm())
            self.row_vm_aggiungi.add_suffix(self.btn_vm_aggiungi)
            self.grp_vm.add(self.row_vm_aggiungi)
            self._righe_vm.append(self.row_vm_aggiungi)
        self.grp_vm.set_visible(True)

    def aggiungi_vm(self, installa=True):
        """Installa i pacchetti delle VM (se mancano) e riprova a registrare quelle in cartella."""
        if getattr(self, "_vm_lavoro", False):
            return
        self._vm_lavoro = True
        riga = getattr(self, "row_vm_aggiungi", None)
        if riga is not None:
            self.btn_vm_aggiungi.set_sensitive(False)

        def dici(t):
            if riga is not None:
                ui(riga.set_subtitle, t)

        def lavora():
            nuove = []
            try:
                if installa:
                    manca = engine.pacchetti_vm()
                    if manca:
                        dici(T("Installazione in corso… può volerci un po'."))
                        engine.installa_app(manca, [], dici)
                for v in self.vms:
                    if v.get("esito") == "salvata" and v.get("codice") in self.RIPROVABILI:
                        prima = len(nuove)
                        try:
                            esito = engine.riprova_vm(str(v.get("cartella", "")), dici, nuove)
                        except OSError as e:
                            engine.registro(f"nuovo tentativo VM non riuscito: {type(e).__name__}")
                            esito = "errore"
                        if esito == "errore":
                            del nuove[prima:]
                            nuove.append(v)
                    else:
                        nuove.append(v)
            finally:
                def fine():
                    self._vm_lavoro = False
                    self.mostra_vm(nuove if len(nuove) >= len(self.vms) else self.vms)
                ui(fine)
        threading.Thread(target=lavora, daemon=True).start()

    def apri_virt(self, uri="", nome=""):
        import subprocess
        cmd = ["virt-manager"]
        if uri in ("qemu:///system", "qemu:///session"):
            cmd += ["--connect", uri]
            if nome:
                cmd += ["--show-domain-console", nome]
        try:
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            self.avviso(str(e))

    def installa(self, *_):
        app = self.app_da_installare
        self.btn_app.set_sensitive(False)
        self.row_app.set_subtitle(T("Installazione in corso… può volerci un po'."))
        self._installo_app = True
        self.mostra_banner()

        def lavora():
            ok = engine.installa_app(app["apt"], app["flatpak"],
                                     lambda s: ui(self.row_app.set_subtitle, s))
            ui(self.row_app.set_subtitle, T("App installate.") if ok else
               T("Alcune app non si sono installate: riprova da Software."))

            def fine():
                self._installo_app = False
                self.mostra_banner()
                # se tra le app c'era Virtual Machine Manager, le VM rimaste in cartella si possono registrare
                if any(v.get("esito") == "salvata" and v.get("codice") in self.RIPROVABILI
                       for v in getattr(self, "vms", [])):
                    self.aggiungi_vm(installa=False)
            ui(fine)
        threading.Thread(target=lavora, daemon=True).start()


class App(Adw.Application):
    def __init__(self, invia=False, icone=None, ricevi=None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE if (invia or ricevi)
                         else Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.invia_subito = invia
        self.ricevi = ricevi  # {"ip", "porta", "codice"}: ripartito aggiornato come PC nuovo
        self.icone = icone

    def do_startup(self):
        Adw.Application.do_startup(self)
        # stile Teleport: chiaro, con i colori del logo (blu navy e azzurro)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        from gi.repository import Gdk
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if self.icone:  # Teleport portatile: icona presa dal file, non dal sistema
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(self.icone)
            Gtk.Window.set_default_icon_name("teleport-linux")

    def do_shutdown(self):
        w = self.props.active_window
        if w:
            w.chiudendo()
        Adw.Application.do_shutdown(self)

    def do_activate(self):
        nuova = not self.props.active_window
        w = self.props.active_window or Finestra(self)
        w.present()
        if nuova and self.invia_subito:
            w.inizia_invio()
        elif nuova and self.ricevi:
            w.riprendi_ricezione(self.ricevi)


if __name__ == "__main__":
    import signal
    invia = "--invia" in sys.argv
    applicazione = App(invia=invia)
    # «kill» o spegnimento: chiusura ordinata (firewall richiuso, rete del cavo rimessa com'era)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (applicazione.quit(), False)[1])
    sys.exit(applicazione.run([a for a in sys.argv if a != "--invia"]))
