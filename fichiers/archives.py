"""Archives de l'explorateur : lire le contenu, extraire, compresser.

Les .zip et les .tar (.gz, .xz, .bz2, .zst) sont lus par Python lui-même ; les .7z et les .rar par
bsdtar (libarchive), s'il est installé. Trois règles, partout :
  - rien n'est écrit hors du dossier d'arrivée (noms à « .. », chemins absolus, liens qui sortent : écartés) ;
  - rien n'est écrasé : on extrait dans un dossier neuf, que l'appelant pose ensuite sous un nom libre ;
  - une archive protégée par un mot de passe est dite telle quelle, on ne devine rien.
"""
import os
import re
import shutil
import stat
import subprocess
import tarfile
import time
import zipfile
import zlib

SUFFIXES_TAR = (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst", ".tar", ".tgz", ".txz", ".tbz2", ".tbz", ".tzst")
SUFFIXES_OUTIL = (".7z", ".rar")
SUFFIXES = (".zip",) + SUFFIXES_TAR + SUFFIXES_OUTIL
BLOC = 4 * 1024 * 1024
MOIS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
MOT_DE_PASSE = "Cette archive est protégée par un mot de passe : elle ne peut pas encore être ouverte ici."
ABIMEE = "Cette archive est abîmée ou d'un format que l'explorateur ne connaît pas."
SANS_OUTIL = "Ce format d'archive ne peut pas être lu sur cet ordinateur (il manque l'outil bsdtar)."
PLEIN = "Il n'y a pas assez de place sur ce disque pour extraire cette archive."


class Illisible(Exception):
    """L'archive ne peut pas être lue ou extraite ; le message se montre tel quel."""


def suffixe(nom):
    bas = nom.casefold()
    return next((s for s in SUFFIXES if bas.endswith(s) and len(bas) > len(s)), "")


def connue(nom):
    """Vrai si ce nom de fichier est celui d'une archive qu'on sait ouvrir."""
    return bool(suffixe(nom))


def sans_suffixe(nom):
    s = suffixe(nom)
    return nom[:-len(s)] if s else os.path.splitext(nom)[0]


def outil():
    return shutil.which("bsdtar") or ""


def propre(nom):
    """Le chemin d'un membre, remis d'aplomb : « a/b/c », ou '' s'il faut l'écarter (vide, ou qui remonte par « .. »)."""
    nom = str(nom)
    if "\\" in nom and "/" not in nom:          # archive faite sous Windows par un vieil outil
        nom = nom.replace("\\", "/")
    parts = [p for p in nom.split("/") if p not in ("", ".")]
    if not parts or ".." in parts or any("\0" in p for p in parts):
        return ""
    return "/".join(parts)


def _famille(fichier):
    s = suffixe(os.path.basename(fichier))
    if s == ".zip" or (not s and zipfile.is_zipfile(fichier)):
        return "zip"
    return "tar" if s in SUFFIXES_TAR else "outil"


def _avec_dossiers(membres):
    """Ajoute les dossiers que l'archive ne nomme pas (beaucoup ne listent que les fichiers), sans doublon."""
    vus, rendus = {}, []
    for m in membres:
        if m["chemin"] in vus:
            continue
        vus[m["chemin"]] = m
        rendus.append(m)
    for m in list(rendus):
        parts = m["chemin"].split("/")[:-1]
        for i in range(1, len(parts) + 1):
            parent = "/".join(parts[:i])
            if parent not in vus:
                vus[parent] = {"chemin": parent, "dossier": True, "octets": 0, "date": 0, "source": ""}
                rendus.append(vus[parent])
    return rendus


def _lire_zip(fichier):
    membres = []
    try:
        with zipfile.ZipFile(fichier) as z:
            for i in z.infolist():
                chemin = propre(i.filename)
                if not chemin or stat.S_ISLNK(i.external_attr >> 16):
                    continue
                try:
                    date = time.mktime(tuple(i.date_time) + (0, 0, -1))
                except (ValueError, OverflowError):
                    date = 0
                membres.append({"chemin": chemin, "dossier": i.is_dir(), "octets": 0 if i.is_dir() else i.file_size,
                                "date": date, "source": i.filename, "chiffre": bool(i.flag_bits & 1)})
    except (zipfile.BadZipFile, OSError, ValueError, EOFError) as e:
        raise Illisible(ABIMEE) from e
    return membres


def _lire_tar(fichier):
    membres = []
    with tarfile.open(fichier, "r:*") as t:
        for m in t:
            chemin = propre(m.name)
            if not chemin or not (m.isfile() or m.isdir()):
                continue                    # liens, tubes, périphériques : ni montrés ni extraits
            membres.append({"chemin": chemin, "dossier": m.isdir(), "octets": 0 if m.isdir() else m.size,
                            "date": m.mtime, "source": m.name})
    return membres


LIGNE = re.compile(r"^(\S)\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+(\w{3})\s+(\d+)\s+([\d:]+)\s(.*)$")


def _date_outil(mois, jour, reste):
    try:
        maintenant = time.localtime()
        if ":" in reste:                    # « Jan  2 15:04 » : l'année est sous-entendue (la dernière écoulée)
            h, mn = (int(x) for x in reste.split(":")[:2])
            annee = maintenant.tm_year if (MOIS[mois], int(jour)) <= (maintenant.tm_mon, maintenant.tm_mday + 1) else maintenant.tm_year - 1
        else:
            h, mn, annee = 0, 0, int(reste)
        return time.mktime((annee, MOIS[mois], int(jour), h, mn, 0, 0, 0, -1))
    except (KeyError, ValueError, OverflowError):
        return 0


def _dit_outil(erreur):
    bas = erreur.lower()
    if "passphrase" in bas or "encrypt" in bas or "password" in bas:
        return MOT_DE_PASSE
    if "no space left" in bas:
        return PLEIN
    return ABIMEE


def _lire_outil(fichier):
    programme = outil()
    if not programme:
        raise Illisible(SANS_OUTIL)
    try:
        fait = subprocess.run([programme, "-tvf", fichier], capture_output=True, timeout=300, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, LC_ALL="C.UTF-8"))
    except (OSError, subprocess.SubprocessError) as e:
        raise Illisible(ABIMEE) from e
    sortie, erreur = fait.stdout.decode("utf-8", "replace"), fait.stderr.decode("utf-8", "replace")
    membres = []
    for ligne in sortie.splitlines():
        m = LIGNE.match(ligne)
        if not m or m.group(1) not in "-d":
            continue                        # liens et fichiers spéciaux : laissés de côté
        chemin = propre(m.group(6))
        if chemin:
            membres.append({"chemin": chemin, "dossier": m.group(1) == "d", "octets": 0 if m.group(1) == "d" else int(m.group(2)),
                            "date": _date_outil(m.group(3), m.group(4), m.group(5)), "source": m.group(6)})
    if fait.returncode != 0 and not membres:
        raise Illisible(_dit_outil(erreur))
    return membres


def lire(fichier):
    """Tout ce que contient l'archive : [{"chemin", "dossier", "octets", "date", "source"}], dossiers compris.
    Lève Illisible, avec un message à montrer."""
    famille = _famille(fichier)
    try:
        if famille == "zip":
            membres = _lire_zip(fichier)
        elif famille == "tar":
            try:
                membres = _lire_tar(fichier)
            except (tarfile.TarError, EOFError, zlib.error, ValueError, LookupError):
                membres = _lire_outil(fichier)      # .tar.zst sur un Python qui ne le lit pas, ou archive mal nommée
        else:
            membres = _lire_outil(fichier)
    except OSError as e:
        raise Illisible("Cette archive ne peut pas être lue : vérifiez qu'elle existe encore et que vous avez le droit de la lire.") from e
    return _avec_dossiers(membres)


def contenu(membres, dedans=""):
    """Ce qui se trouve directement dans le dossier `dedans` de l'archive ('' : sa racine)."""
    prefixe = dedans.strip("/") + "/" if dedans.strip("/") else ""
    return [dict(m, nom=m["chemin"][len(prefixe):]) for m in membres
            if m["chemin"].startswith(prefixe) and "/" not in m["chemin"][len(prefixe):] and m["chemin"] != prefixe.rstrip("/")]


def resume(membres):
    """(nombre de fichiers, octets une fois extraite)."""
    fichiers = [m for m in membres if not m["dossier"]]
    return len(fichiers), sum(m["octets"] for m in fichiers)


def _pris(chemin, voulus):
    return voulus is None or any(chemin == v or chemin.startswith(v + "/") for v in voulus)


def _place(arrivee, octets):
    try:
        if shutil.disk_usage(arrivee).free < octets + 16 * 1024 * 1024:
            raise Illisible(PLEIN)
    except OSError:
        pass


def _dans(arrivee, chemin):
    """Le chemin d'arrivée d'un membre, vérifié : il reste sous le dossier d'arrivée, même à travers un lien."""
    cible = os.path.join(arrivee, *chemin.split("/"))
    racine = os.path.realpath(arrivee)
    parent = os.path.realpath(os.path.dirname(cible))
    if parent != racine and not parent.startswith(racine + os.sep):
        raise Illisible(ABIMEE)
    return cible


def _extraire_zip(fichier, arrivee, voulus, avance, arret):
    faits = n = 0
    with zipfile.ZipFile(fichier) as z:
        choisis = []
        for i in z.infolist():
            chemin = propre(i.filename)
            if chemin and not stat.S_ISLNK(i.external_attr >> 16) and _pris(chemin, voulus):
                choisis.append((chemin, i))
        if any(i.flag_bits & 1 for _, i in choisis):
            raise Illisible(MOT_DE_PASSE)
        total = sum(i.file_size for _, i in choisis if not i.is_dir()) or 1
        _place(arrivee, total)
        for chemin, i in choisis:
            if arret is not None and arret.is_set():
                break
            cible = _dans(arrivee, chemin)
            if i.is_dir():
                os.makedirs(cible, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            if os.path.lexists(cible):
                continue                    # même nom deux fois dans l'archive : le premier est gardé
            with z.open(i) as lu, open(cible, "xb") as ecrit:
                while True:
                    if arret is not None and arret.is_set():
                        break
                    bloc = lu.read(BLOC)
                    if not bloc:
                        break
                    ecrit.write(bloc)
                    faits += len(bloc)
                    if avance:
                        avance(os.path.basename(chemin), min(1.0, faits / total))
            droits = (i.external_attr >> 16) & 0o777
            if i.create_system == 3 and droits:
                os.chmod(cible, (droits | 0o600) & 0o755 | (droits & 0o020))
            try:
                date = time.mktime(tuple(i.date_time) + (0, 0, -1))
                os.utime(cible, (date, date))
            except (ValueError, OverflowError, OSError):
                pass
            n += 1
    return n


def _extraire_tar(fichier, arrivee, voulus, avance, arret, total):
    faits = n = 0
    with tarfile.open(fichier, "r:*") as t:
        for m in t:
            if arret is not None and arret.is_set():
                break
            chemin = propre(m.name)
            if not chemin or not (m.isfile() or m.isdir()) or not _pris(chemin, voulus):
                continue
            try:
                t.extract(m, arrivee, filter="data")
            except tarfile.FilterError:
                continue                    # membre qui voulait sortir du dossier d'arrivée : écarté
            if m.isfile():
                n += 1
                faits += m.size
                if avance:
                    avance(os.path.basename(chemin), min(1.0, faits / total) if total else -1)
    return n


def _motif(source):
    """Le nom d'un membre, pour bsdtar qui lit ses arguments comme des motifs : les jokers sont neutralisés."""
    return re.sub(r"([\\*?\[\]])", r"\\\1", source.rstrip("/"))


def _extraire_outil(fichier, arrivee, sources, avance, arret):
    programme = outil()
    if not programme:
        raise Illisible(SANS_OUTIL)
    cmd = [programme, "-x", "-f", fichier, "-C", arrivee, "--no-same-owner", "--no-same-permissions", "--no-acls",
           "--no-xattrs", "--no-fflags"]
    if sources is not None:
        cmd += ["--"] + [_motif(s) for s in sources]
    if avance:
        avance("", -1)
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                             env=dict(os.environ, LC_ALL="C.UTF-8"))
    except OSError as e:
        raise Illisible(ABIMEE) from e
    while True:
        try:
            _, erreur = p.communicate(timeout=0.3)
            break
        except subprocess.TimeoutExpired:
            if arret is not None and arret.is_set():
                p.terminate()
    if arret is not None and arret.is_set():
        return 0
    if p.returncode != 0:
        raise Illisible(_dit_outil(erreur.decode("utf-8", "replace")))
    return sum(len(f) for _, _, f in os.walk(arrivee))


def extraire(fichier, arrivee, voulus=None, avance=None, arret=None, membres=None):
    """Extrait l'archive (ou seulement les chemins `voulus`, dossiers compris) dans `arrivee`, un dossier neuf
    et vide fourni par l'appelant. `avance(nom, part)` suit le travail (part -1 : inconnue), `arret` l'interrompt.
    `membres` : la liste déjà lue, pour mesurer l'avancement. Rend le nombre de fichiers écrits ; lève Illisible."""
    famille = _famille(fichier)
    membres = membres if membres is not None else []
    pris = [m for m in membres if _pris(m["chemin"], voulus)]
    total = sum(m["octets"] for m in pris if not m["dossier"])
    try:
        if famille == "zip":
            try:
                return _extraire_zip(fichier, arrivee, voulus, avance, arret)
            except NotImplementedError:     # méthode de compression que Python ne connaît pas (Deflate64…)
                famille = "outil"
        if famille == "tar":
            try:
                _place(arrivee, total)
                return _extraire_tar(fichier, arrivee, voulus, avance, arret, total)
            except (tarfile.ReadError, tarfile.CompressionError, LookupError):
                famille = "outil"
        _place(arrivee, total)
        sources = None if voulus is None else [m["source"] or m["chemin"] for m in membres if m["chemin"] in set(voulus)]
        if sources is not None and not sources:
            return 0
        return _extraire_outil(fichier, arrivee, sources, avance, arret)
    except Illisible:
        raise
    except (zipfile.BadZipFile, tarfile.TarError, zlib.error, EOFError, ValueError, RuntimeError) as e:
        raise Illisible(MOT_DE_PASSE if "password" in str(e).lower() or "encrypt" in str(e).lower() else ABIMEE) from e
    except OSError as e:
        raise Illisible(PLEIN if getattr(e, "errno", 0) == 28 else "L'extraction a échoué : vérifiez que vous avez le droit d'écrire ici.") from e


def compresser(sources, cible, avance=None, arret=None):
    """Range les fichiers et dossiers `sources` dans une archive .zip neuve, `cible` (qui ne doit pas exister).
    Les liens ne sont pas suivis ni rangés. Rend (fichiers rangés, liens laissés de côté) ; lève Illisible."""
    a_ranger, liens = [], 0
    for s in sources:
        s = s.rstrip("/")
        base = os.path.basename(s)
        if os.path.islink(s):
            liens += 1
        elif os.path.isdir(s):
            a_ranger.append((s, base + "/"))
            for racine, dossiers, fichiers in os.walk(s, onerror=lambda e: None):
                liens += sum(1 for d in dossiers if os.path.islink(os.path.join(racine, d)))
                dossiers[:] = sorted(d for d in dossiers if not os.path.islink(os.path.join(racine, d)))
                rel = os.path.relpath(racine, os.path.dirname(s))
                for d in dossiers:
                    a_ranger.append((os.path.join(racine, d), rel + "/" + d + "/"))
                for f in sorted(fichiers):
                    chemin = os.path.join(racine, f)
                    if os.path.islink(chemin):
                        liens += 1
                    elif os.path.isfile(chemin):
                        a_ranger.append((chemin, rel + "/" + f))
        elif os.path.isfile(s):
            a_ranger.append((s, base))
    total = sum(os.path.getsize(c) for c, n in a_ranger if not n.endswith("/")) or 1
    faits = n = 0
    try:
        with zipfile.ZipFile(cible, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for chemin, nom in a_ranger:
                if arret is not None and arret.is_set():
                    break
                info = zipfile.ZipInfo.from_file(chemin, nom)
                if nom.endswith("/"):
                    z.writestr(info, b"")
                    continue
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(chemin, "rb") as lu, z.open(info, "w", force_zip64=True) as ecrit:
                    while True:
                        if arret is not None and arret.is_set():
                            break
                        bloc = lu.read(BLOC)
                        if not bloc:
                            break
                        ecrit.write(bloc)
                        faits += len(bloc)
                        if avance:
                            avance(os.path.basename(chemin), min(1.0, faits / total))
                n += 1
    except FileExistsError as e:
        raise Illisible("Une archive de ce nom existe déjà.") from e
    except PermissionError as e:
        raise Illisible("Compression impossible : vous n'avez pas le droit d'écrire ici ou de lire ces fichiers.") from e
    except (OSError, ValueError, zipfile.LargeZipFile) as e:
        raise Illisible("Compression interrompue" + (" : il n'y a plus de place sur ce disque." if getattr(e, "errno", 0) == 28 else ".")) from e
    return n, liens
