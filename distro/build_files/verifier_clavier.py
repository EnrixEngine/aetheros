#!/usr/bin/python3
"""Vérifie, avec le clavier de CETTE image, que l'option « aetheros:verrmaj » se compile et fait ce
qu'elle dit. KWin retombe sur le clavier anglais quand une disposition ne se compile pas : une
erreur ici doit arrêter la construction, pas arriver sur un PC.

Sans dépendance : libxkbcommon (celle dont KWin se sert) par ctypes.
"""
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile

X = ctypes.CDLL("libxkbcommon.so.0")


class Noms(ctypes.Structure):
    _fields_ = [(n, ctypes.c_char_p) for n in ("rules", "model", "layout", "variant", "options")]


X.xkb_context_new.restype = ctypes.c_void_p
X.xkb_context_set_log_level.argtypes = [ctypes.c_void_p, ctypes.c_int]
X.xkb_keymap_new_from_names.restype = ctypes.c_void_p
X.xkb_keymap_new_from_names.argtypes = [ctypes.c_void_p, ctypes.POINTER(Noms), ctypes.c_int]
X.xkb_keymap_get_as_string.restype = ctypes.c_void_p
X.xkb_keymap_get_as_string.argtypes = [ctypes.c_void_p, ctypes.c_int]
X.xkb_keymap_new_from_string.restype = ctypes.c_void_p
X.xkb_keymap_new_from_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
X.xkb_state_new.restype = ctypes.c_void_p
X.xkb_state_new.argtypes = [ctypes.c_void_p]
X.xkb_state_update_key.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int]
X.xkb_state_key_get_utf8.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t]
X.xkb_keymap_mod_get_index.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
X.xkb_state_mod_index_is_consumed.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]

ctx = X.xkb_context_new(0)
X.xkb_context_set_log_level(ctx, 20)        # les erreurs de compilation vont sur la sortie d'erreur
TOUCHES = {"CAPS": 66, "MAJ": 50, "ALTGR": 108, "CTRL": 37, "ALT": 64, "ù": 48, "é": 11, "&": 10, "à": 19,
           "e": 26, "a": 24, "t": 28, ",": 58}
rates = 0


def clavier(regles, modele, disposition, variante, options):
    noms = Noms(regles, modele, disposition.encode(), variante.encode(), options.encode() if options else None)
    carte = X.xkb_keymap_new_from_names(ctx, ctypes.byref(noms), 0)
    return (X.xkb_state_new(carte), carte) if carte else (None, None)


def taper(etat, suite):
    """« CAPS ù +MAJ a -MAJ » : nom = appui puis relâche ; +nom = appui ; -nom = relâche. Rend le texte tapé."""
    texte = ""
    for mot in suite.split():
        if mot[0] in "+-" and len(mot) > 1:
            X.xkb_state_update_key(etat, TOUCHES[mot[1:]], 1 if mot[0] == "+" else 0)
            continue
        tampon = ctypes.create_string_buffer(16)
        X.xkb_state_key_get_utf8(etat, TOUCHES[mot], tampon, 16)
        texte += tampon.value.decode()
        X.xkb_state_update_key(etat, TOUCHES[mot], 1)
        X.xkb_state_update_key(etat, TOUCHES[mot], 0)
    return texte


def chez_x11(texte):
    """La disposition telle que KWin l'envoie aux applications X11 (Steam, les jeux, bien des navigateurs) :
    Xwayland la recompile avec xkbcomp, et garde le clavier anglais s'il n'y arrive pas.
    Rend (compilée ?, erreurs), ou (None, "") sans xkbcomp."""
    outil = shutil.which("xkbcomp")
    if not outil:
        return None, ""
    with tempfile.TemporaryDirectory() as dossier:
        p = subprocess.run([outil, "-w", "1", "-R/usr/share/X11/xkb", "-xkm", "-", os.path.join(dossier, "carte.xkm")],
                           input=texte.encode(), capture_output=True, timeout=60)
        sortie = (p.stdout + p.stderr).decode("utf-8", "replace")
        erreurs = "\n".join(l for l in sortie.splitlines() if not l.lstrip().startswith(("Warning:", "X11 cannot", "Could not resolve keysym"))
                            and "Unsupported maximum keycode" not in l and "Could not resolve keysym" not in l)
        return p.returncode == 0 and os.path.exists(os.path.join(dossier, "carte.xkm")), erreurs[-3000:]


def avale(etat, carte, suite, touche, modificateur):
    """Après la suite d'appuis, la touche « avale »-t-elle ce modificateur (il ne compte plus comme raccourci) ?"""
    taper(etat, suite)
    return X.xkb_state_mod_index_is_consumed(etat, TOUCHES[touche], X.xkb_keymap_mod_get_index(carte, modificateur)) == 1


def verifier(nom, vrai, detail=""):
    global rates
    rates += not vrai
    print(("OK   " if vrai else "RATE ") + nom + (f"  {detail!r}" if not vrai else ""), flush=True)


# comme KWin les demande (règles et modèle de kxkbrc, ou ceux par défaut)
for regles, modele in ((None, None), (b"evdev", b"pc104"), (b"evdev", b"pc105")):
    qui = f"règles {regles.decode() if regles else 'par défaut'}, modèle {modele.decode() if modele else 'par défaut'}"
    for disposition, variante in (("fr", ""), ("fr", "oss"), ("be", ""), ("us", "")):
        etat, _ = clavier(regles, modele, disposition, variante, "")
        verifier(f"{disposition}({variante or 'base'}) sans option se compile [{qui}]", etat is not None)
    for disposition, variante in (("fr", ""), ("fr", "oss"), ("be", "")):
        etat, carte = clavier(regles, modele, disposition, variante, "aetheros:verrmaj")
        verifier(f"{disposition}({variante or 'base'}) avec aetheros:verrmaj se compile [{qui}]", etat is not None)
        if etat is None:
            continue
        texte = ctypes.string_at(X.xkb_keymap_get_as_string(carte, 1)).decode("utf-8", "replace")
        verifier("  l'option est bien dans la disposition", "AETHEROS_VERRMAJ" in texte)
        # ce que reçoivent les applications : le texte de la disposition, qu'elles recompilent elles-mêmes
        verifier("  une application Wayland relit la disposition", bool(X.xkb_keymap_new_from_string(ctx, texte.encode(), 1, 0)))
        compilee, erreurs = chez_x11(texte)
        if compilee is None:
            print("     xkbcomp absent : la relecture par les applications X11 n'est pas vérifiée", flush=True)
        else:
            verifier("  les applications X11 (Xwayland, xkbcomp) compilent la disposition", compilee, erreurs)
            if not compilee:
                print("     touche Maj telle qu'envoyée : " + " ".join(l.strip() for l in texte.splitlines() if "<LFSH>" in l and "key" in l), flush=True)
        if disposition == "fr":
            verifier("  sans verrou : a ù é &", taper(clavier(regles, modele, disposition, variante, "aetheros:verrmaj")[0], "a ù é &") == "aùé&")
            verifier("  Verr. maj : A % 2 1 ?", taper(clavier(regles, modele, disposition, variante, "aetheros:verrmaj")[0], "CAPS a ù é & ,") == "A%21?")
            verifier("  Maj relâche le verrou", taper(clavier(regles, modele, disposition, variante, "aetheros:verrmaj")[0], "CAPS a MAJ a ù") == "Aaù")
            verifier("  AltGr+e donne l'euro, verrou mis ou non", taper(clavier(regles, modele, disposition, variante, "aetheros:verrmaj")[0], "+ALTGR e -ALTGR CAPS +ALTGR e -ALTGR") == "€€")
            neuf = lambda: clavier(regles, modele, disposition, variante, "aetheros:verrmaj")  # noqa: E731
            verifier("  Ctrl+Alt+e donne l'euro, Ctrl+Alt+à l'arobase", taper(neuf()[0], "+CTRL +ALT e à -ALT -CTRL") == "€@")
            verifier("  Alt puis Ctrl aussi, verrou mis ou non", taper(neuf()[0], "CAPS +ALT +CTRL e -CTRL -ALT e") == "€E")
            verifier("  Ctrl+e reste Ctrl+e (code de contrôle)", taper(neuf()[0], "+CTRL e -CTRL") == "\x05")
            verifier("  Ctrl seul n'est pas avalé par la touche e", not avale(*neuf(), "+CTRL", "e", b"Control"))
            verifier("  Alt seul n'est pas avalé par la touche e", not avale(*neuf(), "+ALT", "e", b"Mod1"))
            verifier("  Ctrl+Alt sont avalés par la touche e (c'est AltGr)", avale(*neuf(), "+CTRL +ALT", "e", b"Control") and avale(*neuf(), "+CTRL +ALT", "e", b"Mod1"))
            verifier("  Ctrl+Alt+t reste un raccourci (rien d'avalé)", not avale(*neuf(), "+CTRL +ALT", "t", b"Control"))
    etat, _ = clavier(regles, modele, "us", "", "aetheros:verrmaj")
    verifier(f"us avec l'option se compile aussi [{qui}]", etat is not None)

# la disposition ordinaire doit passer chez X11 elle aussi : sinon l'échec ne vient pas de notre option
_, carte = clavier(None, None, "fr", "", "")
if carte:
    compilee, erreurs = chez_x11(ctypes.string_at(X.xkb_keymap_get_as_string(carte, 1)).decode("utf-8", "replace"))
    if compilee is not None:
        verifier("fr sans option : les applications X11 la compilent", compilee, erreurs)

if rates:
    print(f"\n{rates} vérification(s) ratée(s) : l'option de clavier ne doit pas partir comme ça.", file=sys.stderr)
sys.exit(1 if rates else 0)
