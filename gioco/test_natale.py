import json
import math
import os
import random
import re
import sys
import pygame

# Inizializzazione
pygame.init()
try:
    pygame.mixer.init()
except pygame.error:
    pass

BASE_W, BASE_H = 800, 600
width, height = BASE_W, BASE_H
virtual_surf = pygame.Surface((width, height))

schermo_intero = True
ultimo_cambio_schermo_ms = 0

CARTELLA_BASE = os.path.dirname(os.path.abspath(__file__))
CARTELLA_UTENTI = os.path.join(CARTELLA_BASE, "utenti")
FILE_CLASSIFICA_ESPORTATA = os.path.join(CARTELLA_BASE, "classifica_record.json")
FILE_UTENTI_LOCALE = os.path.join(CARTELLA_BASE, "utenti_registrati.json")


def _normalizza_nome_utente(nome):
    if not isinstance(nome, str):
        return ""
    return " ".join(nome.strip().split())[:18]


def _chiave_nome_utente(nome):
    return _normalizza_nome_utente(nome).lower()


def _nome_file_utente(nome_utente):
    pulito = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", _normalizza_nome_utente(nome_utente))
    pulito = pulito.strip(" .") or "utente"
    return os.path.join(CARTELLA_UTENTI, f"{pulito}.json")


def _valida_intero(val, minimo, default):
    try:
        num = int(float(val))
        return max(minimo, num)
    except (ValueError, TypeError):
        return default


utenti_db = {}
utente_attivo = None
is_guest = False

in_schermata_login = True
modalita_auth = "login"
campo_login_attivo = "username"
login_username_input = ""
login_password_input = ""
messaggio_login = ""
messaggio_login_errore = False

edit_utente_basso_attivo = False
input_utente_basso = ""
messaggio_utente_basso = ""
messaggio_utente_basso_errore = False

mostra_schermata_record = False


def ottieni_classifica_ordinata():
    return sorted(
        utenti_db.values(),
        key=lambda item: (-item["record_score"], -item["record_wave"], item["nome"].lower()),
    )


def esporta_classifica_in_file(percorso_file=FILE_CLASSIFICA_ESPORTATA):
    righe = []
    utenti_dict = {}
    for pos, voce in enumerate(ottieni_classifica_ordinata(), start=1):
        score_val = _valida_intero(voce.get("record_score", 0), 0, 0)
        wave_val = _valida_intero(voce.get("record_wave", 1), 1, 1)
        utenti_dict[voce["nome"]] = {
            "posizione": pos,
            "record_score": score_val,
            "record_wave": wave_val,
        }
        righe.append(f"{pos}. {voce['nome']} - SCORE: {score_val} - MAX WAVE: {wave_val}")

    payload = {
        "classifica": utenti_dict,
        "testo": righe,
    }
    try:
        with open(percorso_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        return True
    except OSError:
        return False


def salva_file_singolo_utente(voce, vecchio_nome=None):
    try:
        os.makedirs(CARTELLA_UTENTI, exist_ok=True)
        if vecchio_nome and _chiave_nome_utente(vecchio_nome) != _chiave_nome_utente(voce["nome"]):
            vecchio_file = _nome_file_utente(vecchio_nome)
            if os.path.isfile(vecchio_file):
                try:
                    os.remove(vecchio_file)
                except OSError:
                    pass

        percorso_utente = _nome_file_utente(voce["nome"])
        dati_singoli = {
            "nome_utente": voce["nome"],
            "password": voce.get("password", ""),
            "record_score": _valida_intero(voce.get("record_score", 0), 0, 0),
            "record_wave": _valida_intero(voce.get("record_wave", 1), 1, 1),
        }
        with open(percorso_utente, "w", encoding="utf-8") as f:
            json.dump(dati_singoli, f, indent=2, ensure_ascii=False)
        return True
    except OSError:
        return False


def salva_utenti_e_classifica(utente_modificato=None, vecchio_nome=None):
    dati_utenti = {}
    for _, voce in utenti_db.items():
        dati_utenti[voce["nome"]] = {
            "password": voce.get("password", ""),
            "record_score": _valida_intero(voce.get("record_score", 0), 0, 0),
            "record_wave": _valida_intero(voce.get("record_wave", 1), 1, 1),
        }
    try:
        with open(FILE_UTENTI_LOCALE, "w", encoding="utf-8") as f:
            json.dump({"utenti": dati_utenti}, f, indent=2, ensure_ascii=False)
    except OSError:
        pass

    if utente_modificato is not None:
        salva_file_singolo_utente(utente_modificato, vecchio_nome=vecchio_nome)

    esporta_classifica_in_file()


def carica_utenti_e_classifica():
    caricati = {}
    if os.path.isfile(FILE_UTENTI_LOCALE):
        try:
            with open(FILE_UTENTI_LOCALE, "r", encoding="utf-8-sig") as f:
                dati = json.load(f)
            if isinstance(dati, dict) and isinstance(dati.get("utenti"), dict):
                for nome_raw, info in dati["utenti"].items():
                    nome = _normalizza_nome_utente(nome_raw)
                    if not nome or not isinstance(info, dict):
                        continue
                    chiave = _chiave_nome_utente(nome)
                    caricati[chiave] = {
                        "nome": nome,
                        "password": str(info.get("password", "") or ""),
                        "record_score": _valida_intero(info.get("record_score", 0), 0, 0),
                        "record_wave": _valida_intero(info.get("record_wave", 1), 1, 1),
                    }
        except (OSError, ValueError, TypeError):
            caricati = {}

    if os.path.isdir(CARTELLA_UTENTI):
        try:
            for fname in os.listdir(CARTELLA_UTENTI):
                if not fname.lower().endswith(".json"):
                    continue
                fpath = os.path.join(CARTELLA_UTENTI, fname)
                if not os.path.isfile(fpath):
                    continue
                try:
                    with open(fpath, "r", encoding="utf-8-sig") as f:
                        u_data = json.load(f)
                    if not isinstance(u_data, dict):
                        continue
                    nome = _normalizza_nome_utente(u_data.get("nome_utente") or os.path.splitext(fname)[0])
                    if not nome:
                        continue
                    chiave = _chiave_nome_utente(nome)
                    pw_chiaro = str(u_data.get("password", "") or "")
                    esistente = caricati.get(chiave, {})
                    caricati[chiave] = {
                        "nome": nome,
                        "password": pw_chiaro if "password" in u_data else esistente.get("password", ""),
                        "record_score": max(
                            _valida_intero(u_data.get("record_score", 0), 0, 0),
                            _valida_intero(esistente.get("record_score", 0), 0, 0),
                        ),
                        "record_wave": max(
                            _valida_intero(u_data.get("record_wave", 1), 1, 1),
                            _valida_intero(esistente.get("record_wave", 1), 1, 1),
                        ),
                    }
                except (OSError, ValueError, TypeError):
                    continue
        except OSError:
            pass

    if not caricati and os.path.isfile(FILE_CLASSIFICA_ESPORTATA):
        try:
            with open(FILE_CLASSIFICA_ESPORTATA, "r", encoding="utf-8-sig") as f:
                dati_c = json.load(f)
            if isinstance(dati_c, dict) and isinstance(dati_c.get("classifica"), dict):
                for nome_raw, info in dati_c["classifica"].items():
                    nome = _normalizza_nome_utente(nome_raw)
                    if not nome or not isinstance(info, dict):
                        continue
                    chiave = _chiave_nome_utente(nome)
                    caricati[chiave] = {
                        "nome": nome,
                        "password": "",
                        "record_score": _valida_intero(info.get("record_score", 0), 0, 0),
                        "record_wave": _valida_intero(info.get("record_wave", 1), 1, 1),
                    }
        except (OSError, ValueError, TypeError):
            pass

    return caricati


def nome_utente_esiste_gia(nome_utente, escludi_chiave=None):
    chiave = _chiave_nome_utente(nome_utente)
    if not chiave:
        return False
    if chiave != escludi_chiave and chiave in utenti_db:
        return True
    file_target = _nome_file_utente(nome_utente)
    if os.path.isfile(file_target):
        try:
            with open(file_target, "r", encoding="utf-8-sig") as f:
                dati_f = json.load(f)
            nome_f = _chiave_nome_utente(dati_f.get("nome_utente", "") if isinstance(dati_f, dict) else "")
            if nome_f == chiave and chiave != escludi_chiave:
                return True
        except (OSError, ValueError, TypeError):
            if chiave != escludi_chiave:
                return True
    return False


utenti_db = carica_utenti_e_classifica()
esporta_classifica_in_file()


def imposta_messaggio_login(testo, errore=False):
    global messaggio_login, messaggio_login_errore
    messaggio_login = testo
    messaggio_login_errore = errore


def imposta_messaggio_utente_basso(testo, errore=False):
    global messaggio_utente_basso, messaggio_utente_basso_errore
    messaggio_utente_basso = testo
    messaggio_utente_basso_errore = errore


def entra_nel_menu_con_utente(nome_utente, guest=False):
    global utente_attivo, is_guest, in_schermata_login, in_menu_iniziale, mostra_schermata_record
    global edit_utente_basso_attivo, input_utente_basso, messaggio_utente_basso
    utente_attivo = nome_utente
    is_guest = guest
    edit_utente_basso_attivo = False
    input_utente_basso = "" if guest else (nome_utente or "")
    messaggio_utente_basso = ""
    mostra_schermata_record = False
    in_schermata_login = False
    in_menu_iniziale = True
    esporta_classifica_in_file()


def effettua_logout():
    global utente_attivo, is_guest, in_schermata_login, in_menu_iniziale, mostra_schermata_record
    global edit_utente_basso_attivo, login_username_input, login_password_input, campo_login_attivo
    utente_attivo = None
    is_guest = False
    edit_utente_basso_attivo = False
    mostra_schermata_record = False
    in_menu_iniziale = False
    in_schermata_login = True
    campo_login_attivo = "username"
    login_username_input = ""
    login_password_input = ""
    imposta_messaggio_login("Logout effettuato.", errore=False)
    esporta_classifica_in_file()


def effettua_login():
    global modalita_auth
    modalita_auth = "login"
    nome_pulito = _normalizza_nome_utente(login_username_input)
    password_raw = login_password_input

    if not nome_pulito:
        imposta_messaggio_login("Inserisci nome utente!", errore=True)
        return False
    if not password_raw:
        imposta_messaggio_login("Inserisci password!", errore=True)
        return False

    chiave = _chiave_nome_utente(nome_pulito)
    if chiave not in utenti_db:
        imposta_messaggio_login("Utente non trovato!", errore=True)
        return False

    voce = utenti_db[chiave]
    if password_raw != voce.get("password", ""):
        imposta_messaggio_login("Password errata!", errore=True)
        return False

    imposta_messaggio_login("", errore=False)
    entra_nel_menu_con_utente(voce["nome"], guest=False)
    return True


def effettua_registrazione():
    global modalita_auth
    modalita_auth = "register"
    nome_pulito = _normalizza_nome_utente(login_username_input)
    password_raw = login_password_input

    if not nome_pulito:
        imposta_messaggio_login("Inserisci un nome utente!", errore=True)
        return False
    if len(password_raw) < 3:
        imposta_messaggio_login("Password min. 3 caratteri!", errore=True)
        return False

    chiave = _chiave_nome_utente(nome_pulito)
    if nome_utente_esiste_gia(nome_pulito):
        imposta_messaggio_login("Nome utente già esistente!", errore=True)
        return False

    nuovo_utente = {
        "nome": nome_pulito,
        "password": password_raw,
        "record_score": 0,
        "record_wave": 1,
    }
    utenti_db[chiave] = nuovo_utente
    salva_utenti_e_classifica(utente_modificato=nuovo_utente)
    imposta_messaggio_login("", errore=False)
    entra_nel_menu_con_utente(nome_pulito, guest=False)
    return True


def entra_come_guest():
    imposta_messaggio_login("", errore=False)
    entra_nel_menu_con_utente("Mandingo", guest=True)


def conferma_cambio_nome_basso_destra():
    global utente_attivo, input_utente_basso
    if is_guest or not utente_attivo:
        imposta_messaggio_utente_basso("Solo utenti registrati", errore=True)
        return False

    nuovo_nome = _normalizza_nome_utente(input_utente_basso)
    if not nuovo_nome:
        input_utente_basso = utente_attivo
        imposta_messaggio_utente_basso("Nome vuoto non valido", errore=True)
        return False

    chiave_attuale = _chiave_nome_utente(utente_attivo)
    chiave_nuova = _chiave_nome_utente(nuovo_nome)

    if chiave_nuova == chiave_attuale:
        utenti_db[chiave_attuale]["nome"] = nuovo_nome
        utente_attivo = nuovo_nome
        input_utente_basso = nuovo_nome
        salva_utenti_e_classifica(utente_modificato=utenti_db[chiave_attuale], vecchio_nome=utente_attivo)
        imposta_messaggio_utente_basso(f"Nome confermato: {nuovo_nome}", errore=False)
        return True

    if nome_utente_esiste_gia(nuovo_nome, escludi_chiave=chiave_attuale):
        input_utente_basso = utente_attivo
        imposta_messaggio_utente_basso("Nome utente già esistente!", errore=True)
        return False

    vecchio_nome_salvato = utenti_db[chiave_attuale]["nome"]
    vecchia_info = utenti_db.pop(chiave_attuale)
    rinominato = {
        "nome": nuovo_nome,
        "password": vecchia_info.get("password", ""),
        "record_score": _valida_intero(vecchia_info.get("record_score", 0), 0, 0),
        "record_wave": _valida_intero(vecchia_info.get("record_wave", 1), 1, 1),
    }
    utenti_db[chiave_nuova] = rinominato
    utente_attivo = nuovo_nome
    input_utente_basso = nuovo_nome
    salva_utenti_e_classifica(utente_modificato=rinominato, vecchio_nome=vecchio_nome_salvato)
    imposta_messaggio_utente_basso(f"Rinominato in {nuovo_nome}", errore=False)
    return True


def ottieni_record_utente_attivo():
    if is_guest or not utente_attivo:
        return None, None
    info = utenti_db.get(_chiave_nome_utente(utente_attivo))
    if not info:
        return 0, 1
    return info["record_score"], info["record_wave"]


def aggiorna_record_se_necessario():
    if is_guest or not utente_attivo:
        esporta_classifica_in_file()
        return
    chiave = _chiave_nome_utente(utente_attivo)
    if chiave not in utenti_db:
        return
    info = utenti_db[chiave]
    aggiornato = False
    if score > info["record_score"]:
        info["record_score"] = score
        aggiornato = True
    if ondata > info["record_wave"]:
        info["record_wave"] = ondata
        aggiornato = True
    if aggiornato:
        salva_utenti_e_classifica(utente_modificato=info)
    else:
        esporta_classifica_in_file()


def centra_finestra():
    os.environ["SDL_VIDEO_CENTERED"] = "1"


def crea_schermo(intero, centra=False):
    if intero:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    if centra:
        centra_finestra()
    surf = pygame.display.set_mode((BASE_W, BASE_H), pygame.RESIZABLE)
    return surf


def carica_sprite_nitido(percorso, target_w=None, target_h=None, max_size=None):
    raw = pygame.image.load(percorso).convert_alpha()
    bbox = raw.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        raw = raw.subsurface(bbox).copy()

    src_w, src_h = raw.get_size()
    if src_w <= 0 or src_h <= 0:
        return raw

    if target_w is not None and target_h is not None:
        new_w, new_h = max(1, int(target_w)), max(1, int(target_h))
    elif target_w is not None:
        new_w = max(1, int(target_w))
        new_h = max(1, int(round(src_h * (new_w / src_w))))
    elif target_h is not None:
        new_h = max(1, int(target_h))
        new_w = max(1, int(round(src_w * (new_h / sh_safe(src_h)))))
    elif max_size is not None:
        scala = min(max_size / src_w, max_size / sh_safe(src_h))
        new_w = max(1, int(round(src_w * scala)))
        new_h = max(1, int(round(src_h * scala)))
    else:
        new_w, new_h = src_w, src_h

    if (new_w, new_h) == (src_w, src_h):
        return raw
    return pygame.transform.smoothscale(raw, (new_w, new_h))


def sh_safe(val):
    return val if val > 0 else 1


def adatta_sfondo_proporzionato(sfondo_orig, w, h):
    """Adatta lo sfondo senza deformazioni (modalità cover/crop centrato)."""
    sw, sh = sfondo_orig.get_size()
    if sw <= 0 or sh <= 0:
        return pygame.transform.smoothscale(sfondo_orig, (w, h))
    scala = max(w / sw, h / sh)
    nw = max(1, int(round(sw * scala)))
    nh = max(1, int(round(sh * scala)))
    scalata = pygame.transform.smoothscale(sfondo_orig, (nw, nh))
    out = pygame.Surface((w, h)).convert()
    out.blit(scalata, ((w - nw) // 2, (h - nh) // 2))
    return out


screen = crea_schermo(schermo_intero, centra=True)
pygame.display.set_caption("Patrizio VS Marlon - Edizione Natalizia")

# Configurazione audio
FILE_MUSICA = os.path.join(CARTELLA_BASE, "natale.mp3")
FILE_LASER = os.path.join(CARTELLA_BASE, "dragon-studio-laser-sfx-570449.mp3")
FILE_ESPLOSIONE = os.path.join(CARTELLA_BASE, "freesound_community-explosion-91872.mp3")

musica_disponibile = False
musica_attiva = True
effetti_attivi = True

suono_sparo = None
suono_esplosione = None
if pygame.mixer.get_init():
    try:
        suono_sparo = pygame.mixer.Sound(FILE_LASER)
        suono_sparo.set_volume(0.15)
    except (pygame.error, FileNotFoundError):
        suono_sparo = None

    try:
        suono_esplosione = pygame.mixer.Sound(FILE_ESPLOSIONE)
        suono_esplosione.set_volume(0.18)
    except (pygame.error, FileNotFoundError):
        suono_esplosione = None

    try:
        pygame.mixer.music.load(FILE_MUSICA)
        pygame.mixer.music.set_volume(0.25)
        pygame.mixer.music.play(loops=-1)
        musica_disponibile = True
    except (pygame.error, FileNotFoundError):
        musica_disponibile = False

# Risorse originali
sfondo_originale = pygame.image.load(os.path.join(CARTELLA_BASE, "sfondo.jpg")).convert()
LOGO_FILE = os.path.join(CARTELLA_BASE, "f4ce1f5f-6c03-4b8d-8a04-c965bb4cb048.png")
PLAYER_FILE = os.path.join(CARTELLA_BASE, "35ab4052-3079-46d9-89d8-ac9ab02e44cc.png")
ENEMY_FILE = os.path.join(CARTELLA_BASE, "f636ac21-6224-402c-a868-85e9d93a31fd.png")

logo_raw = pygame.image.load(LOGO_FILE).convert_alpha()
player_raw = pygame.image.load(PLAYER_FILE).convert_alpha()
enemy_raw = pygame.image.load(ENEMY_FILE).convert_alpha()
try:
    scudo_raw = pygame.image.load(os.path.join(CARTELLA_BASE, "scudo.png")).convert_alpha()
except (pygame.error, FileNotFoundError):
    scudo_raw = None

background_image = adatta_sfondo_proporzionato(sfondo_originale, width, height)

logo_w = 130
logo_img = carica_sprite_nitido(LOGO_FILE, target_w=logo_w)

pause_logo_w = 175
pause_logo_img = carica_sprite_nitido(LOGO_FILE, target_w=pause_logo_w)

logo_rect = logo_img.get_rect(midtop=(width // 2, 10))
margine_alto = logo_rect.bottom + 14
margine_basso = 88

player_size = 130
player_img_normale = carica_sprite_nitido(PLAYER_FILE, max_size=player_size)
player_w, player_h = player_img_normale.get_size()

try:
    player_img_scudo = carica_sprite_nitido(os.path.join(CARTELLA_BASE, "scudo.png"), target_w=player_w, target_h=player_h)
except (pygame.error, FileNotFoundError):
    player_img_scudo = player_img_normale

rect_player = player_img_normale.get_rect()
rect_player.center = (80, (margine_alto + (height - margine_basso)) // 2)
player_speed = 6

enemy_size = 74
asteroide_img = carica_sprite_nitido(ENEMY_FILE, max_size=enemy_size)

# Palette colori per i pacchi regalo natalizi
PALETTE_REGALI = [
    {"carta": (220, 35, 55), "nastro": (255, 215, 0)},
    {"carta": (30, 165, 75), "nastro": (235, 45, 65)},
    {"carta": (45, 125, 235), "nastro": (245, 248, 255)},
    {"carta": (210, 60, 175), "nastro": (255, 225, 90)},
    {"carta": (245, 130, 30), "nastro": (40, 180, 110)},
]

# Colori vivaci per le luci natalizie animate
COLORI_LUCI_NATALE = [
    (255, 35, 55),
    (45, 225, 95),
    (255, 210, 30),
    (55, 175, 255),
    (255, 85, 195),
    (255, 135, 35),
]

fiocchi_neve = [
    {
        "x": float(random.randint(0, width)),
        "y": float(random.randint(-height, height)),
        "vy": random.uniform(1.1, 3.0),
        "vx": random.uniform(-0.6, 0.6),
        "raggio": random.randint(2, 5),
        "fase": random.uniform(0, math.tau),
    }
    for _ in range(95)
]

proiettili = []
bombe_sparate = []
asteroidi = []
bonus_list = []
esplosioni = []
particelle = []
flash_colpi = []
punteggi_fluttuanti = []

in_menu_iniziale = False
demo_player_rect = player_img_normale.get_rect()
demo_player_rect.center = (110, (margine_alto + (height - margine_basso)) // 2)
demo_target_y = float(demo_player_rect.centery)
demo_proiettili = []
demo_asteroidi = []
demo_particelle = []
demo_flash = []
demo_spawn_timer_ms = 0
demo_sparo_timer_ms = 0

score = 0
ondata = 1
soglia_prossima_ondata = 100
spawn_delay = 800
INTERVALLO_BONUS_MS = 5_000
prossimo_bonus_ms = 0
game_over = False
in_pausa = False
pausa_inizio_ms = 0

tempo_luci_ms = 0
ultimo_tick_luci_ms = pygame.time.get_ticks()

PAUSA_TRA_WAVE_MS = 3_500
intertempo_wave = False
fine_intertempo_ms = 0

DURATA_SCUDO = 10_000
DURATA_TRIPLO = 15_000
DURATA_BOMBE = 7_000
DURATA_SLOW = 7_000
FATTORE_SLOW = 0.45
RAGGIO_ESPLOSIONE = 190

scudo_attivo = False
scudo_fine_ms = 0
triplo_attivo = False
triplo_fine_ms = 0
bombe_attive = False
bombe_fine_ms = 0
slow_attivo = False
slow_fine_ms = 0

font_scifi = ["Orbitron", "Eurostile", "Agency FB", "Consolas", "Courier New"]
font = pygame.font.SysFont(font_scifi, 24, bold=True)
font_ondata = pygame.font.SysFont(font_scifi, 36, bold=True)
font_grande = pygame.font.SysFont(font_scifi, 52, bold=True)
font_bonus = pygame.font.SysFont(font_scifi, 18, bold=True)
font_hud_small = pygame.font.SysFont(font_scifi, 16, bold=True)
font_pausa_anim = pygame.font.SysFont(font_scifi, 26, bold=True)
font_popup = pygame.font.SysFont(font_scifi, 18, bold=True)
font_bottone = pygame.font.SysFont(font_scifi, 22, bold=True)
font_gioca = pygame.font.SysFont(font_scifi, 28, bold=True)
font_crediti = pygame.font.SysFont(font_scifi, 18, bold=True)

btn_w, btn_h = 330, 44
btn_x = (width - btn_w) // 2

rect_login_user_box = pygame.Rect(btn_x, 232, btn_w, 36)
rect_login_pass_box = pygame.Rect(btn_x, 294, btn_w, 36)
rect_btn_login_accedi = pygame.Rect(btn_x, 344, (btn_w - 10) // 2, 38)
rect_btn_login_registrati = pygame.Rect(btn_x + (btn_w + 10) // 2, 344, (btn_w - 10) // 2, 38)
rect_btn_login_guest = pygame.Rect(btn_x, 392, (btn_w - 10) // 2, 36)
rect_btn_login_esci = pygame.Rect(btn_x + (btn_w + 10) // 2, 392, (btn_w - 10) // 2, 36)

rect_btn_gioca = pygame.Rect(btn_x, 232, btn_w, 44)
rect_btn_menu_record = pygame.Rect(btn_x, 282, btn_w, btn_h)
rect_btn_menu_musica = pygame.Rect(btn_x, 330, btn_w, btn_h)
rect_btn_menu_effetti = pygame.Rect(btn_x, 378, btn_w, btn_h)
rect_btn_menu_logout = pygame.Rect(btn_x, 426, btn_w, btn_h)
rect_btn_menu_esci = pygame.Rect(btn_x, 474, btn_w, btn_h)

rect_box_utente = pygame.Rect(width - 245, height - 64, 225, 36)
rect_btn_chiudi_record = pygame.Rect(btn_x, height - 74, btn_w, btn_h)

rect_btn_continua = pygame.Rect(btn_x, 302, btn_w, btn_h)
rect_btn_musica = pygame.Rect(btn_x, 352, btn_w, btn_h)
rect_btn_effetti = pygame.Rect(btn_x, 402, btn_w, btn_h)
rect_btn_menu = pygame.Rect(btn_x, 452, btn_w, btn_h)
rect_btn_esci = pygame.Rect(btn_x, 502, btn_w, btn_h)

rect_btn_gameover_menu = pygame.Rect(btn_x, height // 2 + 108, btn_w, btn_h)

SPAWN_ASTEROIDE = pygame.USEREVENT + 1
pygame.time.set_timer(SPAWN_ASTEROIDE, 0)

mostra_avviso_ondata = 120

clock = pygame.time.Clock()
running = True


def fattore_velocita_larghezza():
    """Compensa la larghezza dello schermo così i nemici arrivano con tempi coerenti."""
    return max(0.85, min(2.4, width / BASE_W))


def _scala_da_raw(raw_surf, target_w=None, target_h=None, max_size=None):
    bbox = raw_surf.get_bounding_rect()
    raw = raw_surf.subsurface(bbox).copy() if (bbox.width > 0 and bbox.height > 0) else raw_surf.copy()
    sw, sh = raw.get_size()
    if sw <= 0 or sh <= 0:
        return raw
    if target_w is not None and target_h is not None:
        nw, nh = max(1, int(target_w)), max(1, int(target_h))
    elif target_w is not None:
        nw = max(1, int(target_w))
        nh = max(1, int(round(sh * (nw / sw))))
    elif target_h is not None:
        nh = max(1, int(target_h))
        nw = max(1, int(round(sw * (nh / sh))))
    elif max_size is not None:
        s = min(max_size / sw, max_size / sh)
        nw = max(1, int(round(sw * s)))
        nh = max(1, int(round(sh * s)))
    else:
        nw, nh = sw, sh
    return pygame.transform.smoothscale(raw, (nw, nh)) if (nw, nh) != (sw, sh) else raw


def riallinea_layout_schermo():
    """Adatta dimensioni virtuali, sprite, font e pulsanti senza deformazioni."""
    global width, height, virtual_surf, background_image
    global logo_img, pause_logo_img, logo_rect, margine_alto, margine_basso
    global player_img_normale, player_img_scudo, player_w, player_h, asteroide_img, enemy_size
    global font, font_ondata, font_grande, font_bonus, font_hud_small, font_pausa_anim, font_popup, font_bottone, font_gioca, font_crediti
    global btn_w, btn_h, btn_x
    global rect_login_user_box, rect_login_pass_box
    global rect_btn_login_accedi, rect_btn_login_registrati, rect_btn_login_guest, rect_btn_login_esci
    global rect_btn_gioca, rect_btn_menu_record, rect_btn_menu_musica, rect_btn_menu_effetti, rect_btn_menu_logout, rect_btn_menu_esci
    global rect_box_utente, rect_btn_chiudi_record
    global rect_btn_continua, rect_btn_musica, rect_btn_effetti, rect_btn_menu, rect_btn_esci
    global rect_btn_gameover_menu

    old_w, old_h = width, height
    sw, sh = screen.get_size()
    if sw <= 0 or sh <= 0:
        return

    width, height = sw, sh
    virtual_surf = pygame.Surface((width, height))
    background_image = adatta_sfondo_proporzionato(sfondo_originale, width, height)

    scala_ui = min(width / BASE_W, height / BASE_H)
    scala_ui = max(0.75, min(1.85, scala_ui))

    logo_w_cur = max(90, int(round(130 * scala_ui)))
    pause_logo_w_cur = max(120, int(round(175 * scala_ui)))
    logo_img = _scala_da_raw(logo_raw, target_w=logo_w_cur)
    pause_logo_img = _scala_da_raw(logo_raw, target_w=pause_logo_w_cur)
    logo_rect = logo_img.get_rect(midtop=(width // 2, max(8, int(round(10 * scala_ui)))))

    margine_alto = logo_rect.bottom + max(10, int(round(14 * scala_ui)))
    margine_basso = max(64, int(round(88 * scala_ui)))

    p_size = max(72, int(round(110 * scala_ui)))
    player_img_normale = _scala_da_raw(player_raw, max_size=p_size)
    player_w, player_h = player_img_normale.get_size()
    if scudo_raw is not None:
        player_img_scudo = _scala_da_raw(scudo_raw, target_w=player_w, target_h=player_h)
    else:
        player_img_scudo = player_img_normale

    e_size = max(48, int(round(74 * scala_ui)))
    asteroide_img = _scala_da_raw(enemy_raw, max_size=e_size)
    enemy_size = max(asteroide_img.get_width(), asteroide_img.get_height())

    def fsize(base):
        return max(12, int(round(base * scala_ui)))

    font = pygame.font.SysFont(font_scifi, fsize(24), bold=True)
    font_ondata = pygame.font.SysFont(font_scifi, fsize(36), bold=True)
    font_grande = pygame.font.SysFont(font_scifi, fsize(52), bold=True)
    font_bonus = pygame.font.SysFont(font_scifi, fsize(18), bold=True)
    font_hud_small = pygame.font.SysFont(font_scifi, fsize(16), bold=True)
    font_pausa_anim = pygame.font.SysFont(font_scifi, fsize(26), bold=True)
    font_popup = pygame.font.SysFont(font_scifi, fsize(18), bold=True)
    font_bottone = pygame.font.SysFont(font_scifi, fsize(22), bold=True)
    font_gioca = pygame.font.SysFont(font_scifi, fsize(28), bold=True)
    font_crediti = pygame.font.SysFont(font_scifi, fsize(18), bold=True)

    btn_w = max(240, int(round(330 * scala_ui)))
    btn_h = max(30, int(round(36 * scala_ui)))
    btn_x = (width - btn_w) // 2
    gap_sp = max(6, int(round(8 * scala_ui)))
    mezzo_w = (btn_w - gap_sp) // 2

    box_in_h = max(32, int(round(36 * scala_ui)))
    y_user = max(int(round(height * 0.35)), int(round(height * 0.36)))
    y_pass = y_user + box_in_h + max(22, int(round(26 * scala_ui)))
    y_az = y_pass + box_in_h + max(14, int(round(16 * scala_ui)))
    y_sec = y_az + btn_h + max(8, int(round(10 * scala_ui)))

    rect_login_user_box = pygame.Rect(btn_x, y_user, btn_w, box_in_h)
    rect_login_pass_box = pygame.Rect(btn_x, y_pass, btn_w, box_in_h)
    rect_btn_login_accedi = pygame.Rect(btn_x, y_az, mezzo_w, btn_h)
    rect_btn_login_registrati = pygame.Rect(btn_x + btn_w - mezzo_w, y_az, mezzo_w, btn_h)
    rect_btn_login_guest = pygame.Rect(btn_x, y_sec, mezzo_w, btn_h)
    rect_btn_login_esci = pygame.Rect(btn_x + btn_w - mezzo_w, y_sec, mezzo_w, btn_h)

    gioca_h = max(36, int(round(42 * scala_ui)))
    gap_menu = max(5, int(round(6 * scala_ui)))
    tot_menu_h = gioca_h + 5 * (btn_h + gap_menu)
    y_gioca = max(int(round(height * 0.35)), min(height - tot_menu_h - int(round(66 * scala_ui)), int(round(height * 0.37))))
    rect_btn_gioca = pygame.Rect(btn_x, y_gioca, btn_w, gioca_h)
    rect_btn_menu_record = pygame.Rect(btn_x, rect_btn_gioca.bottom + gap_menu, btn_w, btn_h)
    rect_btn_menu_musica = pygame.Rect(btn_x, rect_btn_menu_record.bottom + gap_menu, btn_w, btn_h)
    rect_btn_menu_effetti = pygame.Rect(btn_x, rect_btn_menu_musica.bottom + gap_menu, btn_w, btn_h)
    rect_btn_menu_logout = pygame.Rect(btn_x, rect_btn_menu_effetti.bottom + gap_menu, btn_w, btn_h)
    rect_btn_menu_esci = pygame.Rect(btn_x, rect_btn_menu_logout.bottom + gap_menu, btn_w, btn_h)

    box_w = max(185, int(round(230 * scala_ui)))
    box_h = max(30, int(round(36 * scala_ui)))
    pad_bordo = max(12, int(round(18 * scala_ui)))
    rect_box_utente = pygame.Rect(
        width - box_w - pad_bordo,
        height - box_h - pad_bordo - max(18, int(round(20 * scala_ui))),
        box_w,
        box_h,
    )

    rect_btn_chiudi_record = pygame.Rect(
        btn_x,
        height - btn_h - max(18, int(round(24 * scala_ui))),
        btn_w,
        btn_h,
    )

    gap_pausa = max(5, int(round(8 * scala_ui)))
    tot_pausa_h = 5 * btn_h + 4 * gap_pausa
    y_pausa_start = max(int(round(height * 0.49)), min(height - tot_pausa_h - int(round(16 * scala_ui)), int(round(height * 0.51))))
    rect_btn_continua = pygame.Rect(btn_x, y_pausa_start, btn_w, btn_h)
    rect_btn_musica = pygame.Rect(btn_x, rect_btn_continua.bottom + gap_pausa, btn_w, btn_h)
    rect_btn_effetti = pygame.Rect(btn_x, rect_btn_musica.bottom + gap_pausa, btn_w, btn_h)
    rect_btn_menu = pygame.Rect(btn_x, rect_btn_effetti.bottom + gap_pausa, btn_w, btn_h)
    rect_btn_esci = pygame.Rect(btn_x, rect_btn_menu.bottom + gap_pausa, btn_w, btn_h)

    y_go_btn = min(height - btn_h - int(round(24 * scala_ui)), height // 2 + int(round(108 * scala_ui)))
    rect_btn_gameover_menu = pygame.Rect(btn_x, y_go_btn, btn_w, btn_h)

    if old_w > 0 and old_h > 0 and (old_w != width or old_h != height):
        rx = width / old_w
        ry = height / old_h
        rect_player.size = (player_w, player_h)
        rect_player.center = (
            max(player_w // 2, min(width - player_w // 2, int(rect_player.centerx * rx))),
            max(margine_alto + player_h // 2, min(height - margine_basso - player_h // 2, int(rect_player.centery * ry))),
        )
        demo_player_rect.size = (player_w, player_h)
        demo_player_rect.center = (
            max(player_w // 2, min(width - player_w // 2, int(demo_player_rect.centerx * rx))),
            max(margine_alto + player_h // 2, min(height - margine_basso - player_h // 2, int(demo_player_rect.centery * ry))),
        )
        for ast in asteroidi:
            ast["rect"].size = asteroide_img.get_size()
            ast["rect"].center = (int(ast["rect"].centerx * rx), int(ast["rect"].centery * ry))
        for ast in demo_asteroidi:
            ast["rect"].size = asteroide_img.get_size()
            ast["rect"].center = (int(ast["rect"].centerx * rx), int(ast["rect"].centery * ry))
        for f in fiocchi_neve:
            f["x"] = (f["x"] * rx) % max(1, width)
            f["y"] = (f["y"] * ry) % max(1, height)


def disegna_fiocco_neve(surface, cx, cy, raggio, colore=(235, 250, 255), spessore=2):
    r = max(4, int(raggio))
    for i in range(3):
        angolo = i * (math.pi / 3.0)
        dx = math.cos(angolo) * r
        dy = math.sin(angolo) * r
        p1 = (int(cx - dx), int(cy - dy))
        p2 = (int(cx + dx), int(cy + dy))
        pygame.draw.line(surface, colore, p1, p2, spessore)

        ramo_len = max(2.2, r * 0.35)
        for segno in (-1.0, 1.0):
            base_x = cx + dx * 0.55 * segno
            base_y = cy + dy * 0.55 * segno
            for ang_ramo in (angolo + 0.65, angolo - 0.65):
                rx = math.cos(ang_ramo) * ramo_len
                ry = math.sin(ang_ramo) * ramo_len
                pygame.draw.line(
                    surface,
                    colore,
                    (int(base_x), int(base_y)),
                    (int(base_x + rx), int(base_y + ry)),
                    max(1, spessore - 1),
                )


def disegna_caramella_zucchero(surface, rect_b):
    cx, cy = rect_b.center
    scala = max(1.0, rect_b.width / 32.0)
    surf_w = rect_b.width + int(round(8 * scala))
    surf_h = rect_b.height + int(round(8 * scala))
    surf_c = pygame.Surface((surf_w, surf_h), pygame.SRCALPHA)
    scx, scy = surf_w // 2, surf_h // 2

    num_strisce = 6
    x_start = scx - int(round(12 * scala))
    y_start = scy + int(round(10 * scala))
    x_end = scx + int(round(8 * scala))
    y_end = scy - int(round(10 * scala))
    spessore_riga = max(6, int(round(6.5 * scala)))

    for idx in range(num_strisce):
        t1 = idx / num_strisce
        t2 = (idx + 1) / num_strisce
        px1 = int(x_start + (x_end - x_start) * t1)
        py1 = int(y_start + (y_end - y_start) * t1)
        px2 = int(x_start + (x_end - x_start) * t2)
        py2 = int(y_start + (y_end - y_start) * t2)
        colore_riga = (235, 30, 45) if idx % 2 == 0 else (250, 250, 252)
        pygame.draw.line(surf_c, colore_riga, (px1, py1), (px2, py2), spessore_riga)

    arco_r = int(round(13.5 * scala))
    rect_arco = pygame.Rect(scx - int(round(1.5 * scala)), scy - int(round(16 * scala)), arco_r, arco_r)
    spessore_arco = max(5, int(round(5.5 * scala)))
    pygame.draw.arc(surf_c, (235, 30, 45), rect_arco, 0.0, math.pi * 1.15, spessore_arco)
    pygame.draw.arc(surf_c, (250, 250, 252), rect_arco.inflate(-1, -1), 0.3, math.pi * 0.9, 2)

    surface.blit(surf_c, surf_c.get_rect(center=(cx, cy)))


def disegna_cappello_babbo_natale(surface, rect_b):
    cx, cy = rect_b.center
    scala = max(1.0, rect_b.width / 32.0)

    punti_rosso = [
        (cx - int(round(14.5 * scala)), cy + int(round(6 * scala))),
        (cx - int(round(3.5 * scala)), cy - int(round(14 * scala))),
        (cx + int(round(13.5 * scala)), cy - int(round(4.5 * scala))),
        (cx + int(round(14.5 * scala)), cy + int(round(6 * scala))),
    ]
    pygame.draw.polygon(surface, (225, 25, 40), punti_rosso)
    pygame.draw.polygon(surface, (140, 10, 20), punti_rosso, 1)

    bordo_bianco = pygame.Rect(
        cx - int(round(17 * scala)),
        scy_offset := cy + int(round(4.5 * scala)),
        int(round(34 * scala)),
        int(round(8 * scala)),
    )
    pygame.draw.rect(surface, (248, 250, 255), bordo_bianco, border_radius=3)
    pygame.draw.rect(surface, (190, 205, 225), bordo_bianco, 1, border_radius=3)

    pom_r = max(5, int(round(6 * scala)))
    pom_pos = (cx + int(round(14.5 * scala)), cy - int(round(3.5 * scala)))
    pygame.draw.circle(surface, (250, 252, 255), pom_pos, pom_r)
    pygame.draw.circle(surface, (190, 205, 225), pom_pos, pom_r, 1)


def disegna_luci_natalizie_bordo(surface, y_bordo, tempo_anim_ms, attiva_anim=True):
    """Disegna il cavo superiore con le luci natalizie animate."""
    pygame.draw.line(surface, (55, 62, 72), (0, y_bordo), (width, y_bordo), 3)

    spaziatura = 28
    num_luci = width // spaziatura + 2
    modalita_anim = (tempo_anim_ms // 3500) % 3
    shift_colore = int(tempo_anim_ms // 220)

    for i in range(num_luci):
        x = i * spaziatura + 10
        idx_colore = (i + shift_colore) % len(COLORI_LUCI_NATALE)
        colore_base = COLORI_LUCI_NATALE[idx_colore]

        if modalita_anim == 0:
            onda = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(tempo_anim_ms * 0.008 - i * 0.55))
        elif modalita_anim == 1:
            stato_pari = ((tempo_anim_ms // 280) % 2) == 0
            e_pari = (i % 2) == 0
            onda = 1.0 if (stato_pari == e_pari) else 0.25
        else:
            onda = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(tempo_anim_ms * 0.005 + i * 0.25))

        r_col = min(255, int(colore_base[0] * onda))
        g_col = min(255, int(colore_base[1] * onda))
        b_col = min(255, int(colore_base[2] * onda))
        colore_luce = (r_col, g_col, b_col)

        pygame.draw.rect(surface, (55, 60, 68), (x - 3, y_bordo - 2, 6, 4))
        raggio_luce = 6
        if onda > 0.65:
            alone = pygame.Surface((26, 26), pygame.SRCALPHA)
            alpha_alone = int(95 * onda)
            pygame.draw.circle(alone, (*colore_luce, alpha_alone), (13, 13), 12)
            surface.blit(alone, (x - 13, y_bordo - 8))

        pygame.draw.circle(surface, colore_luce, (x, y_bordo + 4), raggio_luce)
        pygame.draw.circle(surface, (255, 250, 240), (x - 2, y_bordo + 2), 2)


def disegna_e_aggiorna_neve(surface, attiva_aggiornamento=True):
    for f in fiocchi_neve:
        if attiva_aggiornamento:
            f["y"] += f["vy"]
            f["x"] += f["vx"] + math.sin(f["y"] * 0.025 + f["fase"]) * 0.45
            if f["y"] > height + 10:
                f["y"] = random.uniform(-25, -5)
                f["x"] = float(random.randint(0, width))
            if f["x"] < -10:
                f["x"] = float(width + 8)
            elif f["x"] > width + 10:
                f["x"] = -8.0

        pygame.draw.circle(surface, (245, 250, 255), (int(f["x"]), int(f["y"])), f["raggio"])


def disegna_laser_rosso(surface, rect_laser):
    pygame.draw.rect(surface, (235, 25, 45), rect_laser, border_radius=3)
    if rect_laser.height >= 4:
        nucleo = rect_laser.inflate(-2, -max(1, rect_laser.height // 2))
        pygame.draw.rect(surface, (255, 190, 195), nucleo, border_radius=2)


def disegna_pacco_regalo(surface, rect_pacco, colore_carta, colore_nastro):
    pygame.draw.rect(surface, colore_carta, rect_pacco, border_radius=3)
    pygame.draw.rect(surface, (25, 25, 30), rect_pacco, 1, border_radius=3)

    spessore_nastro = max(3, rect_pacco.width // 5)
    nastro_v = pygame.Rect(
        rect_pacco.centerx - spessore_nastro // 2,
        rect_pacco.top,
        spessore_nastro,
        rect_pacco.height,
    )
    nastro_o = pygame.Rect(
        rect_pacco.left,
        rect_pacco.centery - spessore_nastro // 2,
        rect_pacco.width,
        spessore_nastro,
    )
    pygame.draw.rect(surface, colore_nastro, nastro_v)
    pygame.draw.rect(surface, colore_nastro, nastro_o)

    fiocco_y = rect_pacco.top - 2
    pygame.draw.circle(surface, colore_nastro, (rect_pacco.centerx - 4, fiocco_y), 3)
    pygame.draw.circle(surface, colore_nastro, (rect_pacco.centerx + 4, fiocco_y), 3)
    pygame.draw.circle(surface, (255, 250, 210), (rect_pacco.centerx, fiocco_y), 2)


def imposta_schermo_intero(intero, now_ms=0, centra=False):
    global schermo_intero, screen, ultimo_cambio_schermo_ms
    if now_ms - ultimo_cambio_schermo_ms < 250:
        return
    if schermo_intero != intero:
        schermo_intero = intero
        ultimo_cambio_schermo_ms = now_ms
        screen = crea_schermo(schermo_intero, centra=centra)
        riallinea_layout_schermo()


def mappa_mouse_a_virtuale(mouse_pos):
    return (int(mouse_pos[0]), int(mouse_pos[1]))


def presenta_su_schermo():
    if screen.get_size() != (width, height):
        riallinea_layout_schermo()
    screen.blit(virtual_surf, (0, 0))
    pygame.display.flip()


def ferma_spawn_timer():
    pygame.time.set_timer(SPAWN_ASTEROIDE, 0)


def avvia_spawn_timer():
    pygame.time.set_timer(SPAWN_ASTEROIDE, spawn_delay)


def applica_stato_musica():
    if not pygame.mixer.get_init() or not musica_disponibile:
        return
    if musica_attiva:
        pygame.mixer.music.unpause()
    else:
        pygame.mixer.music.pause()


def riproduci_sparo():
    if effetti_attivi and suono_sparo is not None:
        suono_sparo.play()


def riproduci_esplosione():
    if effetti_attivi and suono_esplosione is not None:
        suono_esplosione.play()


def aggiungi_popup_punteggio(x, y, punti, colore=(235, 35, 50)):
    punteggi_fluttuanti.append({
        "x": float(x),
        "y": float(y),
        "testo": f"+{punti}",
        "colore": colore,
        "vita": 36,
        "max_vita": 36,
    })


def genera_effetti_colpo(x, y, colore_base=(255, 70, 70), num_particelle=14, raggio_flash=36):
    flash_colpi.append({
        "x": int(x),
        "y": int(y),
        "raggio": raggio_flash,
        "vita": 6,
        "max_vita": 6,
    })
    for _ in range(num_particelle):
        angolo = random.uniform(0, math.tau)
        velocita = random.uniform(1.8, 6.2)
        vita = random.randint(14, 28)
        particelle.append({
            "x": float(x),
            "y": float(y),
            "vx": math.cos(angolo) * velocita,
            "vy": math.sin(angolo) * velocita,
            "colore": random.choice([colore_base, (255, 190, 190), (190, 20, 35)]),
            "vita": vita,
            "max_vita": vita,
            "raggio": random.randint(2, 5),
        })


def reset_gioco():
    global score, ondata, soglia_prossima_ondata, spawn_delay, game_over, in_pausa, mostra_avviso_ondata
    global intertempo_wave, fine_intertempo_ms, prossimo_bonus_ms
    global scudo_attivo, scudo_fine_ms, triplo_attivo, triplo_fine_ms
    global bombe_attive, bombe_fine_ms, slow_attivo, slow_fine_ms
    aggiorna_record_se_necessario()
    now = pygame.time.get_ticks()
    score = 0
    ondata = 1
    soglia_prossima_ondata = 100
    spawn_delay = 800
    prossimo_bonus_ms = now + 2000
    game_over = False
    in_pausa = False
    intertempo_wave = False
    fine_intertempo_ms = 0
    mostra_avviso_ondata = 120
    scudo_attivo = False
    scudo_fine_ms = 0
    triplo_attivo = False
    triplo_fine_ms = 0
    bombe_attive = False
    bombe_fine_ms = 0
    slow_attivo = False
    slow_fine_ms = 0
    proiettili.clear()
    bombe_sparate.clear()
    asteroidi.clear()
    bonus_list.clear()
    esplosioni.clear()
    particelle.clear()
    flash_colpi.clear()
    punteggi_fluttuanti.clear()
    rect_player.center = (max(player_w // 2 + 12, int(width * 0.1)), (margine_alto + (height - margine_basso)) // 2)
    avvia_spawn_timer()


def torna_al_menu_principale():
    global in_menu_iniziale, in_pausa, game_over, mostra_schermata_record, edit_utente_basso_attivo
    aggiorna_record_se_necessario()
    in_pausa = False
    game_over = False
    mostra_schermata_record = False
    edit_utente_basso_attivo = False
    ferma_spawn_timer()
    demo_proiettili.clear()
    demo_asteroidi.clear()
    demo_particelle.clear()
    demo_flash.clear()
    demo_player_rect.center = (max(player_w // 2 + 16, int(width * 0.14)), (margine_alto + (height - margine_basso)) // 2)
    in_menu_iniziale = True


def avvia_partita_da_menu():
    global in_menu_iniziale, edit_utente_basso_attivo
    if edit_utente_basso_attivo:
        conferma_cambio_nome_basso_destra()
        edit_utente_basso_attivo = False
    in_menu_iniziale = False
    demo_proiettili.clear()
    demo_asteroidi.clear()
    demo_particelle.clear()
    demo_flash.clear()
    reset_gioco()


def attiva_pausa(now_ms):
    global in_pausa, pausa_inizio_ms
    if not in_pausa and not game_over and not in_menu_iniziale and not in_schermata_login:
        aggiorna_record_se_necessario()
        in_pausa = True
        pausa_inizio_ms = now_ms
        ferma_spawn_timer()


def disattiva_pausa(now_ms):
    global in_pausa, scudo_fine_ms, triplo_fine_ms, bombe_fine_ms, slow_fine_ms, fine_intertempo_ms, prossimo_bonus_ms
    if in_pausa:
        delta_pausa = max(0, now_ms - pausa_inizio_ms)
        if scudo_attivo:
            scudo_fine_ms += delta_pausa
        if triplo_attivo:
            triplo_fine_ms += delta_pausa
        if bombe_attive:
            bombe_fine_ms += delta_pausa
        if slow_attivo:
            slow_fine_ms += delta_pausa
        if intertempo_wave:
            fine_intertempo_ms += delta_pausa
        prossimo_bonus_ms += delta_pausa
        in_pausa = False
        if not intertempo_wave:
            avvia_spawn_timer()


def spawn_bonus():
    raggio = 19
    y_min = margine_alto + raggio + 6
    y_max = height - margine_basso - raggio - 4
    if y_max < y_min:
        y_max = y_min
    y_pos = random.randint(y_min, y_max)
    rect_b = pygame.Rect(width, y_pos - raggio, raggio * 2, raggio * 2)

    tipo = random.choices(
        ["triplo", "scudo", "bomba", "slow"],
        weights=[35, 35, 20, 10],
        k=1,
    )[0]
    bonus_list.append({"rect": rect_b, "tipo": tipo, "vx": random.randint(3, 5)})


def fai_esplodere_bomba(cx, cy):
    global score
    riproduci_esplosione()
    esplosioni.append({
        "x": cx,
        "y": cy,
        "raggio_max": RAGGIO_ESPLOSIONE,
        "alpha": 220,
        "frame": 0,
    })
    genera_effetti_colpo(cx, cy, colore_base=(255, 55, 55), num_particelle=24, raggio_flash=64)

    nuovi_asteroidi = []
    for ast in asteroidi:
        rect_ast = ast["rect"]
        distanza = math.hypot(rect_ast.centerx - cx, rect_ast.centery - cy)
        if distanza <= RAGGIO_ESPLOSIONE + (rect_ast.width // 2):
            score += 10
            genera_effetti_colpo(rect_ast.centerx, rect_ast.centery, colore_base=(235, 35, 50), num_particelle=10, raggio_flash=28)
            aggiungi_popup_punteggio(rect_ast.centerx, rect_ast.top, 10, (245, 45, 55))
        else:
            nuovi_asteroidi.append(ast)
    asteroidi[:] = nuovi_asteroidi
    aggiorna_record_se_necessario()


def disegna_pallina_bonus(surface, bonus):
    rect_b = bonus["rect"]
    tipo = bonus["tipo"]
    cx, cy = rect_b.center
    r = rect_b.width // 2

    if tipo == "scudo":
        sfera = pygame.Surface((rect_b.width, rect_b.height), pygame.SRCALPHA)
        pygame.draw.circle(sfera, (45, 155, 235, 155), (r, r), r)
        pygame.draw.circle(sfera, (165, 230, 255, 215), (r, r), r, 2)
        surface.blit(sfera, rect_b.topleft)
        disegna_fiocco_neve(surface, cx, cy, r - 3, (245, 252, 255), 2)
    elif tipo == "triplo":
        disegna_caramella_zucchero(surface, rect_b)
    elif tipo == "slow":
        disegna_cappello_babbo_natale(surface, rect_b)
    elif tipo == "bomba":
        pacco_rect = pygame.Rect(rect_b.left + 2, rect_b.top + 4, rect_b.width - 4, rect_b.height - 5)
        disegna_pacco_regalo(surface, pacco_rect, (220, 35, 55), (255, 215, 0))


def disegna_bomba_sparata(surface, bomba_info):
    disegna_pacco_regalo(surface, bomba_info["rect"], bomba_info["carta"], bomba_info["nastro"])


def disegna_scudo_su_giocatore(surface, rect_p):
    raggio_scudo = max(rect_p.width, rect_p.height) // 2 + 12
    diametro = raggio_scudo * 2
    overlay = pygame.Surface((diametro, diametro), pygame.SRCALPHA)
    centro = (raggio_scudo, raggio_scudo)

    pygame.draw.circle(overlay, (55, 165, 240, 85), centro, raggio_scudo)
    pygame.draw.circle(overlay, (150, 225, 255, 200), centro, raggio_scudo, 3)
    pygame.draw.circle(overlay, (215, 245, 255, 110), centro, raggio_scudo - 5, 1)

    num_fiocchi = 6
    for idx in range(num_fiocchi):
        ang = idx * (math.tau / num_fiocchi)
        fx = centro[0] + math.cos(ang) * (raggio_scudo - 4)
        fy = centro[1] + math.sin(ang) * (raggio_scudo - 4)
        disegna_fiocco_neve(overlay, fx, fy, 7, (240, 252, 255), 2)

    surface.blit(overlay, (rect_p.centerx - raggio_scudo, rect_p.centery - raggio_scudo))


def disegna_esplosioni(surface, attiva_aggiornamento):
    nuove_esplosioni = []
    for esp in esplosioni:
        if attiva_aggiornamento:
            esp["frame"] += 1
        progresso = min(1.0, esp["frame"] / 18)
        raggio_attuale = max(12, int(esp["raggio_max"] * progresso))
        alpha = max(0, int(esp["alpha"] * (1.0 - progresso)))

        diametro = raggio_attuale * 2
        surf_esp = pygame.Surface((diametro, diametro), pygame.SRCALPHA)
        centro = (raggio_attuale, raggio_attuale)

        pygame.draw.circle(surf_esp, (235, 45, 55, alpha // 4), centro, raggio_attuale)
        pygame.draw.circle(surf_esp, (240, 25, 40, alpha), centro, raggio_attuale, 4)
        if raggio_attuale > 24:
            pygame.draw.circle(surf_esp, (255, 165, 170, min(255, alpha + 30)), centro, int(raggio_attuale * 0.65), 2)

        surface.blit(surf_esp, (esp["x"] - raggio_attuale, esp["y"] - raggio_attuale))
        if esp["frame"] < 18:
            nuove_esplosioni.append(esp)
    esplosioni[:] = nuove_esplosioni


def aggiorna_e_disegna_effetti(surface, attiva_aggiornamento):
    nuovi_flash = []
    for fl in flash_colpi:
        progresso = 1.0 - (fl["vita"] / fl["max_vita"])
        raggio = max(4, int(fl["raggio"] * (0.4 + 0.6 * progresso)))
        alpha = max(0, int(210 * (fl["vita"] / fl["max_vita"])))
        surf_fl = pygame.Surface((raggio * 2, raggio * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf_fl, (255, 140, 145, alpha), (raggio, raggio), raggio)
        surface.blit(surf_fl, (fl["x"] - raggio, fl["y"] - raggio))
        if attiva_aggiornamento:
            fl["vita"] -= 1
        if fl["vita"] > 0:
            nuovi_flash.append(fl)
    flash_colpi[:] = nuovi_flash

    nuove_particelle = []
    for pt in particelle:
        alpha = max(0, min(255, int(255 * (pt["vita"] / pt["max_vita"]))))
        r = pt["raggio"]
        surf_pt = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf_pt, (*pt["colore"], alpha), (r, r), r)
        surface.blit(surf_pt, (int(pt["x"]) - r, int(pt["y"]) - r))
        if attiva_aggiornamento:
            pt["x"] += pt["vx"]
            pt["y"] += pt["vy"]
            pt["vx"] *= 0.94
            pt["vy"] *= 0.94
            pt["vita"] -= 1
        if pt["vita"] > 0:
            nuove_particelle.append(pt)
    particelle[:] = nuove_particelle

    nuovi_popup = []
    for pop in punteggi_fluttuanti:
        alpha = max(0, min(255, int(255 * (pop["vita"] / pop["max_vita"]))))
        surf_txt = font_popup.render(pop["testo"], True, pop["colore"])
        surf_txt.set_alpha(alpha)
        surface.blit(surf_txt, surf_txt.get_rect(center=(int(pop["x"]), int(pop["y"]))))
        if attiva_aggiornamento:
            pop["y"] -= 1.15
            pop["vita"] -= 1
        if pop["vita"] > 0:
            nuovi_popup.append(pop)
    punteggi_fluttuanti[:] = nuovi_popup


def genera_effetti_demo(x, y):
    demo_flash.append({
        "x": int(x),
        "y": int(y),
        "raggio": 34,
        "vita": 6,
        "max_vita": 6,
    })
    for _ in range(12):
        angolo = random.uniform(0, math.tau)
        velocita = random.uniform(1.6, 5.5)
        vita = random.randint(12, 24)
        demo_particelle.append({
            "x": float(x),
            "y": float(y),
            "vx": math.cos(angolo) * velocita,
            "vy": math.sin(angolo) * velocita,
            "colore": random.choice([(235, 35, 50), (255, 175, 180), (180, 15, 30)]),
            "vita": vita,
            "max_vita": vita,
            "raggio": random.randint(2, 4),
        })


def aggiorna_e_disegna_sfondo_demo(surface, now_ms):
    global demo_target_y, demo_spawn_timer_ms, demo_sparo_timer_ms

    y_min = 90 + enemy_size // 2
    y_max = height - 70 - enemy_size // 2
    if y_max < y_min:
        y_max = y_min

    scala_w = fattore_velocita_larghezza()

    if now_ms >= demo_spawn_timer_ms:
        demo_spawn_timer_ms = now_ms + 750
        y_pos = random.randint(y_min, y_max)
        rect_ast = asteroide_img.get_rect(midleft=(width, y_pos))
        vel_demo = max(3, int(round(random.uniform(3.0, 5.0) * scala_w)))
        demo_asteroidi.append({"rect": rect_ast, "vel": vel_demo})

    if demo_asteroidi:
        nemico_piu_vicino = min(demo_asteroidi, key=lambda a: a["rect"].x)
        demo_target_y = float(nemico_piu_vicino["rect"].centery)
    else:
        demo_target_y = (y_min + y_max) / 2.0 + math.sin(now_ms / 500.0) * 70.0

    diff_y = demo_target_y - demo_player_rect.centery
    if abs(diff_y) > 2:
        demo_player_rect.y += int(max(-5, min(5, diff_y * 0.14)))
    demo_player_rect.centery = max(y_min, min(y_max, demo_player_rect.centery))

    if now_ms >= demo_sparo_timer_ms:
        demo_sparo_timer_ms = now_ms + 290
        demo_proiettili.append(pygame.Rect(demo_player_rect.right, demo_player_rect.centery - 3, 15, 6))

    proiettili_ok = []
    for p in demo_proiettili:
        p.x += max(11, int(round(11 * scala_w)))
        if p.left <= width:
            proiettili_ok.append(p)
    demo_proiettili[:] = proiettili_ok

    asteroidi_ok = []
    for ast in demo_asteroidi:
        rect_ast = ast["rect"]
        rect_ast.x -= ast["vel"]
        if rect_ast.right < 0:
            continue

        colpito = False
        nuovi_p = []
        for p in demo_proiettili:
            if not colpito and rect_ast.colliderect(p):
                genera_effetti_demo(p.centerx, p.centery)
                colpito = True
            else:
                nuovi_p.append(p)
        demo_proiettili[:] = nuovi_p

        if not colpito:
            asteroidi_ok.append(ast)
    demo_asteroidi[:] = asteroidi_ok

    surface.blit(background_image, (0, 0))
    disegna_e_aggiorna_neve(surface, attiva_aggiornamento=True)
    surface.blit(player_img_normale, demo_player_rect)

    for p in demo_proiettili:
        disegna_laser_rosso(surface, p)

    for ast in demo_asteroidi:
        surface.blit(asteroide_img, ast["rect"])

    nuovi_flash_demo = []
    for fl in demo_flash:
        progresso = 1.0 - (fl["vita"] / fl["max_vita"])
        raggio = max(4, int(fl["raggio"] * (0.4 + 0.6 * progresso)))
        alpha = max(0, int(210 * (fl["vita"] / fl["max_vita"])))
        surf_fl = pygame.Surface((raggio * 2, raggio * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf_fl, (255, 165, 170, alpha), (raggio, raggio), raggio)
        surface.blit(surf_fl, (fl["x"] - raggio, fl["y"] - raggio))
        fl["vita"] -= 1
        if fl["vita"] > 0:
            nuovi_flash_demo.append(fl)
    demo_flash[:] = nuovi_flash_demo

    nuove_pt_demo = []
    for pt in demo_particelle:
        alpha = max(0, min(255, int(255 * (pt["vita"] / pt["max_vita"]))))
        r = pt["raggio"]
        surf_pt = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf_pt, (*pt["colore"], alpha), (r, r), r)
        surface.blit(surf_pt, (int(pt["x"]) - r, int(pt["y"]) - r))
        pt["x"] += pt["vx"]
        pt["y"] += pt["vy"]
        pt["vx"] *= 0.94
        pt["vy"] *= 0.94
        pt["vita"] -= 1
        if pt["vita"] > 0:
            nuove_pt_demo.append(pt)
    demo_particelle[:] = nuove_pt_demo


def disegna_bottone_stile(surface, rect, testo, attivo, mouse_pos, font_uso=None, evidenziato=False, colore_accento=None):
    if font_uso is None:
        font_uso = font_bottone
    hover = rect.collidepoint(mouse_pos)
    if colore_accento is None:
        colore_accento = (0, 255, 255)

    if evidenziato:
        colore_sfondo = (45, 75, 110) if hover else (28, 52, 82)
        colore_bordo = colore_accento
        spessore_bordo = 3
    else:
        colore_sfondo = (35, 65, 95) if hover else (18, 32, 52)
        colore_bordo = colore_accento if hover else (90, 175, 210)
        spessore_bordo = 2

    colore_testo = (255, 255, 255) if attivo else (175, 185, 195)

    pygame.draw.rect(surface, colore_sfondo, rect, border_radius=8)
    pygame.draw.rect(surface, colore_bordo, rect, spessore_bordo, border_radius=8)
    txt = font_uso.render(testo, True, colore_testo)
    surface.blit(txt, txt.get_rect(center=rect.center))


def disegna_corona(surface, cx, cy, scala=1.0):
    w = max(14, int(round(20 * scala)))
    h = max(10, int(round(13 * scala)))
    x0 = cx - w // 2
    y0 = cy - h // 2
    x1 = cx + w // 2
    y1 = cy + h // 2
    xm = cx
    ym = y0 + max(3, int(round(4 * scala)))

    punti = [
        (x0, y1),
        (x0, y0),
        (x0 + (xm - x0) // 2, ym),
        (xm, y0),
        (xm + (x1 - xm) // 2, ym),
        (x1, y0),
        (x1, y1),
    ]
    pygame.draw.polygon(surface, (255, 215, 0), punti)
    pygame.draw.polygon(surface, (255, 250, 170), punti, 2)


def disegna_campo_login(surface, rect, label, valore, attivo, mouse_pos, now_ms, maschera_password=False, bordo_attivo=(0, 255, 255)):
    lbl_surf = font_hud_small.render(label, True, (255, 215, 0))
    surface.blit(lbl_surf, lbl_surf.get_rect(bottomleft=(rect.left, rect.top - 4)))

    hover = rect.collidepoint(mouse_pos)
    sfondo = (22, 42, 66) if (attivo or hover) else (14, 26, 44)
    bordo = bordo_attivo if attivo else ((120, 200, 230) if hover else (80, 145, 180))

    pygame.draw.rect(surface, sfondo, rect, border_radius=8)
    pygame.draw.rect(surface, bordo, rect, 2, border_radius=8)

    testo_mostrato = ("*" * len(valore)) if maschera_password else valore
    cursore = "_" if (attivo and ((now_ms // 450) % 2 == 0)) else ""
    surf_val = font_hud_small.render(testo_mostrato + cursore, True, (255, 255, 255))

    clip_prec = surface.get_clip()
    surface.set_clip(rect.inflate(-10, -4))
    surface.blit(surf_val, surf_val.get_rect(midleft=(rect.left + 10, rect.centery)))
    surface.set_clip(clip_prec)


def disegna_schermata_login(surface, now_ms, mouse_pos):
    aggiorna_e_disegna_sfondo_demo(surface, now_ms)

    velo = pygame.Surface((width, height), pygame.SRCALPHA)
    velo.fill((5, 12, 24, 155))
    surface.blit(velo, (0, 0))

    logo_login_rect = pause_logo_img.get_rect(midtop=(width // 2, 16))
    surface.blit(pause_logo_img, logo_login_rect)

    e_login = modalita_auth == "login"
    colore_mod = (0, 255, 255) if e_login else (255, 200, 0)
    etichetta_mod = "MODALITA: ACCEDI" if e_login else "MODALITA: REGISTRATI"
    titolo = font.render(etichetta_mod, True, colore_mod)
    surface.blit(titolo, titolo.get_rect(center=(width // 2, logo_login_rect.bottom + 14)))

    disegna_campo_login(
        surface,
        rect_login_user_box,
        "NOME UTENTE",
        login_username_input,
        campo_login_attivo == "username",
        mouse_pos,
        now_ms,
        maschera_password=False,
        bordo_attivo=colore_mod,
    )
    disegna_campo_login(
        surface,
        rect_login_pass_box,
        "PASSWORD",
        login_password_input,
        campo_login_attivo == "password",
        mouse_pos,
        now_ms,
        maschera_password=True,
        bordo_attivo=colore_mod,
    )

    disegna_bottone_stile(
        surface,
        rect_btn_login_accedi,
        "Accedi",
        True,
        mouse_pos,
        font_hud_small,
        evidenziato=e_login,
        colore_accento=(0, 255, 255),
    )
    disegna_bottone_stile(
        surface,
        rect_btn_login_registrati,
        "Registrati",
        True,
        mouse_pos,
        font_hud_small,
        evidenziato=not e_login,
        colore_accento=(255, 200, 0),
    )
    disegna_bottone_stile(surface, rect_btn_login_guest, "Guest (Mandingo)", True, mouse_pos, font_hud_small)
    disegna_bottone_stile(surface, rect_btn_login_esci, "Esci", True, mouse_pos, font_hud_small)

    if messaggio_login:
        colore_msg = (255, 75, 95) if messaggio_login_errore else (0, 255, 180)
        surf_msg = font_hud_small.render(messaggio_login, True, colore_msg)
        surface.blit(surf_msg, surf_msg.get_rect(center=(width // 2, rect_btn_login_guest.bottom + 16)))

    txt_crediti = font_crediti.render("Creato da Matteo Pulvirenti", True, (220, 240, 255))
    surface.blit(txt_crediti, txt_crediti.get_rect(center=(width // 2, height - 22)))


def disegna_schermata_record(surface, mouse_pos):
    velo = pygame.Surface((width, height), pygame.SRCALPHA)
    velo.fill((5, 12, 24, 215))
    surface.blit(velo, (0, 0))

    titolo = font_ondata.render("CLASSIFICA RECORD UTENTI", True, (255, 215, 0))
    surface.blit(titolo, titolo.get_rect(midtop=(width // 2, 26)))

    classifica = ottieni_classifica_ordinata()

    y_top = 86
    y_bottom = rect_btn_chiudi_record.top - 14
    area_h = max(80, y_bottom - y_top)
    riga_h = 34
    max_righe = max(1, area_h // riga_h)

    if not classifica:
        vuoto_txt = font.render("Nessun record presente.", True, (190, 215, 235))
        surface.blit(vuoto_txt, vuoto_txt.get_rect(center=(width // 2, y_top + area_h // 2)))
    else:
        for idx, voce in enumerate(classifica[:max_righe]):
            y_riga = y_top + idx * riga_h + riga_h // 2
            e_attivo = bool(
                not is_guest and utente_attivo and _chiave_nome_utente(utente_attivo) == _chiave_nome_utente(voce["nome"])
            )
            colore_riga = (0, 255, 200) if e_attivo else (240, 248, 255)
            testo_riga = (
                f"{idx + 1}. {voce['nome']}  —  SCORE: {voce['record_score']:04d}  |  MAX WAVE: {voce['record_wave']}"
            )
            surf_r = font_hud_small.render(testo_riga, True, colore_riga)
            rect_r = surf_r.get_rect(center=(width // 2, y_riga))
            surface.blit(surf_r, rect_r)
            if idx == 0:
                disegna_corona(surface, rect_r.right + 18, y_riga, scala=1.0)

    disegna_bottone_stile(surface, rect_btn_chiudi_record, "Indietro", True, mouse_pos)


def disegna_box_nome_utente_basso_destra(surface, now_ms, mouse_pos):
    etichetta = "UTENTE (INVIO)" if edit_utente_basso_attivo else ("UTENTE" if is_guest else "UTENTE (CLICCA)")
    label = font_hud_small.render(etichetta, True, (255, 215, 0))
    surface.blit(label, label.get_rect(bottomleft=(rect_box_utente.left, rect_box_utente.top - 4)))

    hover = rect_box_utente.collidepoint(mouse_pos)
    sfondo = (22, 42, 66) if (edit_utente_basso_attivo or (hover and not is_guest)) else (14, 26, 44)
    bordo = (0, 255, 255) if edit_utente_basso_attivo else ((120, 200, 230) if (hover and not is_guest) else (80, 145, 180))

    pygame.draw.rect(surface, sfondo, rect_box_utente, border_radius=8)
    pygame.draw.rect(surface, bordo, rect_box_utente, 2, border_radius=8)

    if edit_utente_basso_attivo and not is_guest:
        cursore = "_" if ((now_ms // 450) % 2 == 0) else ""
        testo_mostrato = input_utente_basso + cursore
    else:
        testo_mostrato = utente_attivo or "Mandingo"

    surf_val = font_hud_small.render(testo_mostrato, True, (255, 255, 255))
    clip_prec = surface.get_clip()
    surface.set_clip(rect_box_utente.inflate(-10, -4))
    surface.blit(surf_val, surf_val.get_rect(midleft=(rect_box_utente.left + 10, rect_box_utente.centery)))
    surface.set_clip(clip_prec)

    if messaggio_utente_basso:
        col_msg = (255, 75, 95) if messaggio_utente_basso_errore else (0, 255, 180)
        surf_msg = font_hud_small.render(messaggio_utente_basso, True, col_msg)
        surface.blit(surf_msg, surf_msg.get_rect(topleft=(rect_box_utente.left, rect_box_utente.bottom + 4)))


def disegna_schermata_iniziale(surface, now_ms, mouse_pos):
    aggiorna_e_disegna_sfondo_demo(surface, now_ms)

    velo = pygame.Surface((width, height), pygame.SRCALPHA)
    velo.fill((5, 12, 24, 130))
    surface.blit(velo, (0, 0))

    if mostra_schermata_record:
        disegna_schermata_record(surface, mouse_pos)
        return

    logo_menu_rect = pause_logo_img.get_rect(midtop=(width // 2, 16))
    surface.blit(pause_logo_img, logo_menu_rect)

    rec_s, rec_w = ottieni_record_utente_attivo()
    etich_utente = utente_attivo or "Mandingo"
    if rec_s is None:
        rec_txt_str = f"UTENTE: {etich_utente} (GUEST)   |   RECORD: ---"
    else:
        rec_txt_str = f"UTENTE: {etich_utente}   |   RECORD: {rec_s:04d}   |   MAX WAVE: {rec_w}"

    rec_txt = font_hud_small.render(rec_txt_str, True, (255, 215, 0))
    surface.blit(rec_txt, rec_txt.get_rect(center=(width // 2, logo_menu_rect.bottom + 14)))

    stato_musica = "ON" if musica_attiva else "OFF"
    stato_effetti = "ON" if effetti_attivi else "OFF"

    disegna_bottone_stile(surface, rect_btn_gioca, "Gioca", True, mouse_pos, font_gioca)
    disegna_bottone_stile(surface, rect_btn_menu_record, "Record", True, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_menu_musica, f"Musica: {stato_musica}", musica_attiva, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_menu_effetti, f"Effetti sonori: {stato_effetti}", effetti_attivi, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_menu_logout, "Logout", True, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_menu_esci, "Esci", True, mouse_pos)

    disegna_box_nome_utente_basso_destra(surface, now_ms, mouse_pos)

    txt_crediti = font_crediti.render("Creato da Matteo Pulvirenti", True, (220, 240, 255))
    surface.blit(txt_crediti, txt_crediti.get_rect(center=(width // 2, height - 22)))


def disegna_schermata_pausa(surface, mouse_pos, now_ms=0):
    velo = pygame.Surface((width, height), pygame.SRCALPHA)
    velo.fill((5, 12, 24, 195))
    surface.blit(velo, (0, 0))

    scala_ui = max(0.75, min(1.85, min(width / BASE_W, height / BASE_H)))
    y_top_logo = max(12, int(round(18 * scala_ui)))
    logo_pausa_rect = pause_logo_img.get_rect(midtop=(width // 2, y_top_logo))
    surface.blit(pause_logo_img, logo_pausa_rect)

    spazio_top = logo_pausa_rect.bottom + max(8, int(round(10 * scala_ui)))
    spazio_bottom = rect_btn_continua.top - max(8, int(round(10 * scala_ui)))
    if spazio_bottom < spazio_top + 40:
        spazio_bottom = spazio_top + 40

    rec_s, rec_w = ottieni_record_utente_attivo()
    info_stato = font.render(f"WAVE: {ondata}   |   SCORE: {score:04d}", True, (235, 25, 40))
    if rec_s is None:
        rec_str = f"{utente_attivo or 'Mandingo'} (GUEST) — RECORD: ---"
    else:
        rec_str = f"{utente_attivo} — RECORD: {rec_s:04d} | MAX WAVE: {rec_w}"
    rec_pausa = font_hud_small.render(rec_str, True, (235, 25, 40))

    onda_visibilita = 0.5 + 0.5 * math.sin(now_ms * 0.006)
    alpha_pausa = max(0, min(255, int(round(onda_visibilita * 255))))
    titolo_pausa = font_hud_small.render("PAUSA", True, (235, 25, 40)).copy()
    titolo_pausa.set_alpha(alpha_pausa)

    h_r1 = info_stato.get_height()
    h_r2 = rec_pausa.get_height()
    h_r3 = titolo_pausa.get_height()
    gap_12 = max(4, int(round(6 * scala_ui)))
    gap_23 = max(5, int(round(8 * scala_ui)))
    blocco_h = h_r1 + gap_12 + h_r2 + gap_23 + h_r3

    y_blocco_top = spazio_top + max(0, (spazio_bottom - spazio_top - blocco_h) // 2)
    y_r1 = y_blocco_top + h_r1 // 2
    y_r2 = y_blocco_top + h_r1 + gap_12 + h_r2 // 2
    y_r3 = y_blocco_top + h_r1 + gap_12 + h_r2 + gap_23 + h_r3 // 2

    surface.blit(info_stato, info_stato.get_rect(center=(width // 2, y_r1)))
    surface.blit(rec_pausa, rec_pausa.get_rect(center=(width // 2, y_r2)))
    surface.blit(titolo_pausa, titolo_pausa.get_rect(center=(width // 2, y_r3)))

    stato_musica = "ON" if musica_attiva else "OFF"
    stato_effetti = "ON" if effetti_attivi else "OFF"

    disegna_bottone_stile(surface, rect_btn_continua, "Continua", True, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_musica, f"Musica: {stato_musica}", musica_attiva, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_effetti, f"Effetti sonori: {stato_effetti}", effetti_attivi, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_menu, "Menù Principale", True, mouse_pos)
    disegna_bottone_stile(surface, rect_btn_esci, "Esci", True, mouse_pos)


riallinea_layout_schermo()

while running:
    now_ms = pygame.time.get_ticks()
    dt_luci = max(0, now_ms - ultimo_tick_luci_ms)
    ultimo_tick_luci_ms = now_ms
    if not in_pausa:
        tempo_luci_ms += dt_luci

    mouse_pos = mappa_mouse_a_virtuale(pygame.mouse.get_pos())

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            aggiorna_record_se_necessario()
            running = False

        if hasattr(pygame, "WINDOWMAXIMIZED") and event.type == pygame.WINDOWMAXIMIZED:
            if not schermo_intero:
                imposta_schermo_intero(True, now_ms)
            continue

        if event.type == pygame.VIDEORESIZE:
            if not schermo_intero:
                if event.w >= BASE_W + 160 or event.h >= BASE_H + 120:
                    imposta_schermo_intero(True, now_ms)
                else:
                    screen = pygame.display.set_mode((max(400, event.w), max(300, event.h)), pygame.RESIZABLE)
                    riallinea_layout_schermo()
            continue

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_0, pygame.K_KP0):
                imposta_schermo_intero(True, now_ms)
                continue
            if event.key == pygame.K_ESCAPE:
                if in_menu_iniziale and mostra_schermata_record:
                    mostra_schermata_record = False
                    continue
                if in_menu_iniziale and edit_utente_basso_attivo:
                    edit_utente_basso_attivo = False
                    input_utente_basso = utente_attivo or ""
                    continue
                if schermo_intero and not game_over and not in_schermata_login:
                    imposta_schermo_intero(False, now_ms, centra=True)
                    continue

        if in_schermata_login:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click_pos = mappa_mouse_a_virtuale(event.pos)
                if rect_login_user_box.collidepoint(click_pos):
                    campo_login_attivo = "username"
                elif rect_login_pass_box.collidepoint(click_pos):
                    campo_login_attivo = "password"
                elif rect_btn_login_accedi.collidepoint(click_pos):
                    effettua_login()
                elif rect_btn_login_registrati.collidepoint(click_pos):
                    effettua_registrazione()
                elif rect_btn_login_guest.collidepoint(click_pos):
                    entra_come_guest()
                elif rect_btn_login_esci.collidepoint(click_pos):
                    esporta_classifica_in_file()
                    running = False
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_TAB:
                    campo_login_attivo = "password" if campo_login_attivo == "username" else "username"
                elif event.key == pygame.K_RETURN:
                    if modalita_auth == "register":
                        effettua_registrazione()
                    else:
                        effettua_login()
                elif event.key == pygame.K_BACKSPACE:
                    if campo_login_attivo == "username":
                        login_username_input = login_username_input[:-1]
                    else:
                        login_password_input = login_password_input[:-1]
                elif event.unicode and event.unicode.isprintable():
                    if campo_login_attivo == "username" and len(login_username_input) < 18:
                        login_username_input += event.unicode
                    elif campo_login_attivo == "password" and len(login_password_input) < 32:
                        login_password_input += event.unicode
            continue

        if in_menu_iniziale:
            if mostra_schermata_record:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    click_pos = mappa_mouse_a_virtuale(event.pos)
                    if rect_btn_chiudi_record.collidepoint(click_pos):
                        mostra_schermata_record = False
                elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    mostra_schermata_record = False
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click_pos = mappa_mouse_a_virtuale(event.pos)
                if rect_box_utente.collidepoint(click_pos):
                    if is_guest:
                        imposta_messaggio_utente_basso("Guest non modificabile", errore=True)
                    else:
                        edit_utente_basso_attivo = True
                        input_utente_basso = utente_attivo or ""
                        imposta_messaggio_utente_basso("", errore=False)
                    continue
                elif edit_utente_basso_attivo:
                    conferma_cambio_nome_basso_destra()
                    edit_utente_basso_attivo = False

                if rect_btn_gioca.collidepoint(click_pos):
                    avvia_partita_da_menu()
                elif rect_btn_menu_record.collidepoint(click_pos):
                    esporta_classifica_in_file()
                    mostra_schermata_record = True
                elif rect_btn_menu_musica.collidepoint(click_pos):
                    musica_attiva = not musica_attiva
                    applica_stato_musica()
                elif rect_btn_menu_effetti.collidepoint(click_pos):
                    effetti_attivi = not effetti_attivi
                elif rect_btn_menu_logout.collidepoint(click_pos):
                    effettua_logout()
                elif rect_btn_menu_esci.collidepoint(click_pos):
                    aggiorna_record_se_necessario()
                    running = False
                continue

            if event.type == pygame.KEYDOWN and edit_utente_basso_attivo:
                if event.key == pygame.K_RETURN:
                    conferma_cambio_nome_basso_destra()
                    edit_utente_basso_attivo = False
                elif event.key == pygame.K_BACKSPACE:
                    input_utente_basso = input_utente_basso[:-1]
                elif event.unicode and event.unicode.isprintable():
                    if len(input_utente_basso) < 18:
                        input_utente_basso += event.unicode
                continue

            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                avvia_partita_da_menu()
            continue

        if event.type == pygame.KEYDOWN and event.key == pygame.K_p and not game_over:
            if in_pausa:
                disattiva_pausa(now_ms)
            else:
                attiva_pausa(now_ms)
            continue

        if in_pausa:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click_pos = mappa_mouse_a_virtuale(event.pos)
                if rect_btn_continua.collidepoint(click_pos):
                    disattiva_pausa(now_ms)
                elif rect_btn_musica.collidepoint(click_pos):
                    musica_attiva = not musica_attiva
                    applica_stato_musica()
                elif rect_btn_effetti.collidepoint(click_pos):
                    effetti_attivi = not effetti_attivi
                elif rect_btn_menu.collidepoint(click_pos):
                    torna_al_menu_principale()
                elif rect_btn_esci.collidepoint(click_pos):
                    aggiorna_record_se_necessario()
                    running = False
            continue

        if not game_over:
            if not intertempo_wave:
                if event.type == SPAWN_ASTEROIDE:
                    mezzo_nemico = asteroide_img.get_height() // 2
                    y_min = margine_alto + mezzo_nemico + 4
                    y_max = height - margine_basso - mezzo_nemico
                    if y_max < y_min:
                        y_max = y_min
                    y_pos = random.randint(y_min, y_max)
                    nuovo_asteroide = asteroide_img.get_rect(midleft=(width, y_pos))

                    boost_ondata = min(3.5, (ondata - 1) * 0.45)
                    vel_min_base = min(6.0, 3.0 + int(boost_ondata))
                    vel_max_base = min(9.0, 6.0 + boost_ondata)
                    if vel_max_base < vel_min_base:
                        vel_max_base = vel_min_base

                    scala_w = fattore_velocita_larghezza()
                    vel_min = max(3, int(round(vel_min_base * scala_w)))
                    vel_max = max(vel_min, int(round(vel_max_base * scala_w)))
                    velocita = random.randint(vel_min, vel_max)
                    asteroidi.append({"rect": nuovo_asteroide, "vel": velocita})

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    x_sparo = rect_player.right
                    y_sparo = rect_player.centery - 3
                    if bombe_attive:
                        palette_scelta = random.choice(PALETTE_REGALI)
                        bomba_rect = pygame.Rect(x_sparo, rect_player.centery - 9, 18, 18)
                        bombe_sparate.append({
                            "rect": bomba_rect,
                            "carta": palette_scelta["carta"],
                            "nastro": palette_scelta["nastro"],
                        })
                    elif triplo_attivo:
                        riproduci_sparo()
                        proiettili.append({"rect": pygame.Rect(x_sparo, y_sparo, 15, 6), "vy": 0})
                        proiettili.append({"rect": pygame.Rect(x_sparo, y_sparo - 10, 15, 6), "vy": -3})
                        proiettili.append({"rect": pygame.Rect(x_sparo, y_sparo + 10, 15, 6), "vy": 3})
                    else:
                        riproduci_sparo()
                        proiettili.append({"rect": pygame.Rect(x_sparo, y_sparo, 15, 6), "vy": 0})
        else:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click_pos = mappa_mouse_a_virtuale(event.pos)
                if rect_btn_gameover_menu.collidepoint(click_pos):
                    torna_al_menu_principale()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    reset_gioco()
                elif event.key in (pygame.K_m, pygame.K_ESCAPE):
                    torna_al_menu_principale()

    if in_schermata_login:
        disegna_schermata_login(virtual_surf, now_ms, mouse_pos)
        presenta_su_schermo()
        clock.tick(60)
        continue

    if in_menu_iniziale:
        disegna_schermata_iniziale(virtual_surf, now_ms, mouse_pos)
        presenta_su_schermo()
        clock.tick(60)
        continue

    if not game_over and not in_pausa:
        if scudo_attivo and now_ms >= scudo_fine_ms:
            scudo_attivo = False
        if triplo_attivo and now_ms >= triplo_fine_ms:
            triplo_attivo = False
        if bombe_attive and now_ms >= bombe_fine_ms:
            bombe_attive = False
        if slow_attivo and now_ms >= slow_fine_ms:
            slow_attivo = False

        moltiplicatore_nemici = FATTORE_SLOW if slow_attivo else 1.0

        if not intertempo_wave and score >= soglia_prossima_ondata:
            intertempo_wave = True
            fine_intertempo_ms = now_ms + PAUSA_TRA_WAVE_MS
            ferma_spawn_timer()

        if intertempo_wave and now_ms >= fine_intertempo_ms:
            intertempo_wave = False
            ondata += 1
            aggiorna_record_se_necessario()
            mostra_avviso_ondata = 120
            durata_wave = min(220, 100 + (ondata - 1) * 20)
            soglia_prossima_ondata += durata_wave
            spawn_delay = max(360, 800 - (ondata - 1) * 55)
            prossimo_bonus_ms = now_ms + 1800
            avvia_spawn_timer()

        if not intertempo_wave and score < soglia_prossima_ondata - 15 and now_ms >= prossimo_bonus_ms:
            if len(bonus_list) < 2:
                spawn_bonus()
            prossimo_bonus_ms = now_ms + INTERVALLO_BONUS_MS

        keys = pygame.key.get_pressed()
        if (keys[pygame.K_LEFT] or keys[pygame.K_a]) and rect_player.left > 0:
            rect_player.x -= player_speed
        if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) and rect_player.right < width:
            rect_player.x += player_speed
        if (keys[pygame.K_UP] or keys[pygame.K_w]) and rect_player.top > margine_alto + 4:
            rect_player.y -= player_speed
        if (keys[pygame.K_DOWN] or keys[pygame.K_s]) and rect_player.bottom < height - margine_basso:
            rect_player.y += player_speed

        proiettili_attivi = []
        for p in proiettili:
            rect_p = p["rect"]
            rect_p.x += 10
            rect_p.y += p["vy"]
            if rect_p.left <= width and rect_p.top >= margine_alto + 4 and rect_p.bottom <= height - margine_basso:
                proiettili_attivi.append(p)
        proiettili[:] = proiettili_attivi

        bombe_attive_lista = []
        for b in bombe_sparate:
            rect_b = b["rect"]
            rect_b.x += 9
            colpito_nemico = any(rect_b.colliderect(ast["rect"]) for ast in asteroidi)

            if colpito_nemico:
                fai_esplodere_bomba(rect_b.centerx, rect_b.centery)
            elif rect_b.right >= width:
                fai_esplodere_bomba(width - 4, rect_b.centery)
            elif rect_b.top < margine_alto + 4 or rect_b.bottom > height - margine_basso:
                fai_esplodere_bomba(rect_b.centerx, rect_b.centery)
            else:
                bombe_attive_lista.append(b)
        bombe_sparate[:] = bombe_attive_lista

        hitbox_player = rect_player.inflate(-16, -16)
        bonus_rimasti = []
        for bonus in bonus_list:
            bonus["rect"].x -= max(1, int(round(bonus["vx"] * moltiplicatore_nemici)))
            if bonus["rect"].right < 0:
                continue
            if bonus["rect"].colliderect(hitbox_player):
                if bonus["tipo"] == "scudo":
                    scudo_attivo = True
                    scudo_fine_ms = now_ms + DURATA_SCUDO
                elif bonus["tipo"] == "triplo":
                    triplo_attivo = True
                    triplo_fine_ms = now_ms + DURATA_TRIPLO
                elif bonus["tipo"] == "slow":
                    slow_attivo = True
                    slow_fine_ms = now_ms + DURATA_SLOW
                elif bonus["tipo"] == "bomba":
                    bombe_attive = True
                    bombe_fine_ms = now_ms + DURATA_BOMBE
            else:
                bonus_rimasti.append(bonus)
        bonus_list[:] = bonus_rimasti

        asteroidi_rimasti = []
        for ast in asteroidi:
            rect_ast = ast["rect"]
            passo_x = max(1, int(round(ast["vel"] * moltiplicatore_nemici)))
            rect_ast.x -= passo_x

            if rect_ast.top < margine_alto + 4:
                rect_ast.top = margine_alto + 4
            if rect_ast.bottom > height - margine_basso:
                rect_ast.bottom = height - margine_basso

            if rect_ast.right < 0:
                score += 1
                aggiorna_record_se_necessario()
                aggiungi_popup_punteggio(28, rect_ast.centery, 1, (220, 35, 50))
                continue

            if rect_ast.colliderect(hitbox_player):
                if scudo_attivo:
                    scudo_attivo = False
                    scudo_fine_ms = 0
                    genera_effetti_colpo(rect_ast.centerx, rect_ast.centery, colore_base=(235, 45, 60), num_particelle=16, raggio_flash=42)
                    continue
                else:
                    aggiorna_record_se_necessario()
                    game_over = True
                    asteroidi_rimasti.append(ast)
                    continue

            colpito = False
            nuovi_proiettili = []
            for p in proiettili:
                if not colpito and rect_ast.colliderect(p["rect"]):
                    score += 10
                    aggiorna_record_se_necessario()
                    genera_effetti_colpo(p["rect"].centerx, p["rect"].centery)
                    aggiungi_popup_punteggio(rect_ast.centerx, rect_ast.top, 10)
                    colpito = True
                else:
                    nuovi_proiettili.append(p)
            proiettili[:] = nuovi_proiettili

            if not colpito:
                asteroidi_rimasti.append(ast)

        asteroidi[:] = asteroidi_rimasti

    # --- DISEGNO SU SCHERMO VIRTUALE ---
    virtual_surf.blit(background_image, (0, 0))

    if slow_attivo and not game_over:
        velo_slow = pygame.Surface((width, height), pygame.SRCALPHA)
        velo_slow.fill((140, 20, 35, 22))
        virtual_surf.blit(velo_slow, (0, 0))

    disegna_e_aggiorna_neve(virtual_surf, attiva_aggiornamento=(not in_pausa))

    attivo_anim = not game_over and not in_pausa

    disegna_luci_natalizie_bordo(virtual_surf, margine_alto, tempo_luci_ms, attiva_anim=attivo_anim)
    virtual_surf.blit(logo_img, logo_rect)

    rec_s, rec_w = ottieni_record_utente_attivo()
    testo_score = font.render(f"SCORE: {score:04d}", True, (235, 25, 40))
    if rec_s is None:
        best_str = f"{utente_attivo or 'Mandingo'} | BEST: ---"
    else:
        best_str = f"{utente_attivo} | BEST: {rec_s:04d} | W{rec_w}"
    testo_best = font_hud_small.render(best_str, True, (235, 25, 40))
    testo_ondata = font.render(f"WAVE: {ondata}", True, (235, 25, 40))

    score_rect = testo_score.get_rect(midleft=(20, logo_rect.centery))
    best_rect = testo_best.get_rect(midleft=(score_rect.right + 12, logo_rect.centery))
    ondata_rect = testo_ondata.get_rect(midright=(width - 20, logo_rect.centery))

    virtual_surf.blit(testo_score, score_rect)
    virtual_surf.blit(testo_best, best_rect)
    virtual_surf.blit(testo_ondata, ondata_rect)

    if not game_over:
        disegna_esplosioni(virtual_surf, attiva_aggiornamento=attivo_anim)

        for bonus in bonus_list:
            disegna_pallina_bonus(virtual_surf, bonus)

        img_attuale = player_img_scudo if scudo_attivo else player_img_normale
        virtual_surf.blit(img_attuale, rect_player)
        if scudo_attivo:
            disegna_scudo_su_giocatore(virtual_surf, rect_player)

        for p in proiettili:
            disegna_laser_rosso(virtual_surf, p["rect"])

        for b in bombe_sparate:
            disegna_bomba_sparata(virtual_surf, b)

        for ast in asteroidi:
            virtual_surf.blit(asteroide_img, ast["rect"])

        aggiorna_e_disegna_effetti(virtual_surf, attiva_aggiornamento=attivo_anim)

        if not in_pausa:
            y_timer = margine_alto + 12
            if scudo_attivo:
                sec_scudo = max(0.0, (scudo_fine_ms - now_ms) / 1000)
                txt_s = font_hud_small.render(f"SCUDO: {sec_scudo:.1f}s", True, (235, 35, 50))
                virtual_surf.blit(txt_s, (16, y_timer))
                y_timer += 22
            if triplo_attivo:
                sec_triplo = max(0.0, (triplo_fine_ms - now_ms) / 1000)
                txt_t = font_hud_small.render(f"TRIPLO SPARO [3]: {sec_triplo:.1f}s", True, (220, 20, 35))
                virtual_surf.blit(txt_t, (16, y_timer))
                y_timer += 22
            if slow_attivo:
                sec_slow = max(0.0, (slow_fine_ms - now_ms) / 1000)
                txt_sl = font_hud_small.render(f"SLOW-MO [S]: {sec_slow:.1f}s", True, (205, 18, 32))
                virtual_surf.blit(txt_sl, (16, y_timer))
                y_timer += 22
            if bombe_attive:
                sec_bombe = max(0.0, (bombe_fine_ms - now_ms) / 1000)
                txt_b = font_hud_small.render(f"REGALI: {sec_bombe:.1f}s", True, (245, 45, 60))
                virtual_surf.blit(txt_b, (16, y_timer))

            if intertempo_wave:
                sec_attesa = max(0.0, (fine_intertempo_ms - now_ms) / 1000)
                avviso_attesa = font_ondata.render(f"// PROSSIMA WAVE IN {sec_attesa:.1f}s //", True, (235, 25, 40))
                virtual_surf.blit(avviso_attesa, avviso_attesa.get_rect(midtop=(width // 2, margine_alto + 14)))
            elif mostra_avviso_ondata > 0:
                avviso = font_ondata.render(f"// WAVE {ondata} //", True, (235, 25, 40))
                virtual_surf.blit(avviso, avviso.get_rect(midtop=(width // 2, margine_alto + 14)))
                mostra_avviso_ondata -= 1
        else:
            disegna_schermata_pausa(virtual_surf, mouse_pos, now_ms)
    else:
        aggiorna_e_disegna_effetti(virtual_surf, attiva_aggiornamento=False)
        rec_s, rec_w = ottieni_record_utente_attivo()
        testo_go = font_grande.render("MARLON TI HA PRESO - GAME OVER", True, (255, 50, 80))
        testo_finale = font.render(f"PUNTEGGIO FINALE: {score} | ONDATA: {ondata}", True, (235, 25, 40))
        if rec_s is None:
            go_rec_str = f"{utente_attivo or 'Mandingo'} (GUEST) — RECORD: ---"
        else:
            go_rec_str = f"{utente_attivo} — RECORD SCORE: {rec_s:04d} | MAX WAVE: {rec_w}"
        testo_record = font_hud_small.render(go_rec_str, True, (235, 25, 40))
        testo_riavvia = font.render("[ PREMI R PER RIAVVIARE IL SISTEMA ]", True, (215, 20, 35))
        virtual_surf.blit(testo_go, testo_go.get_rect(center=(width // 2, height // 2 - 76)))
        virtual_surf.blit(testo_finale, testo_finale.get_rect(center=(width // 2, height // 2 - 18)))
        virtual_surf.blit(testo_record, testo_record.get_rect(center=(width // 2, height // 2 + 16)))
        virtual_surf.blit(testo_riavvia, testo_riavvia.get_rect(center=(width // 2, height // 2 + 56)))
        disegna_bottone_stile(virtual_surf, rect_btn_gameover_menu, "Menù Principale", True, mouse_pos)

    presenta_su_schermo()
    clock.tick(60)

aggiorna_record_se_necessario()
pygame.quit()
sys.exit()