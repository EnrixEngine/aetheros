"""Réseau : adresse fixe d'une connexion et VPN, par NetworkManager (nmcli).

Ce qui est écrit par la personne est vérifié ici avant d'être donné à nmcli : une adresse mal écrite
est refusée avec une phrase claire, au lieu de couper la connexion.

Sans Qt.
"""
import ipaddress
import re

GENRES_VPN = {"wireguard": "WireGuard", "vpn": "VPN"}


class Refus(Exception):
    """Ce qui ne va pas dans ce qui a été écrit, dit pour la personne."""


def adresse_fixe(adresse, passerelle, dns):
    """Vérifie les trois champs ; rend (adresse/préfixe, passerelle, [dns]) prêts pour nmcli."""
    adresse = (adresse or "").strip().replace(" ", "")
    if not adresse:
        raise Refus("Écrivez l'adresse de cet appareil, par exemple 192.168.1.50.")
    try:
        interface = ipaddress.IPv4Interface(adresse if "/" in adresse else adresse + "/24")
    except ValueError:
        raise Refus("Cette adresse n'est pas valable. Exemple : 192.168.1.50.") from None
    reseau = interface.network
    if reseau.prefixlen < 8 or reseau.prefixlen > 30:
        raise Refus("Ce masque de réseau n'est pas habituel : écrivez l'adresse comme 192.168.1.50/24.")
    if interface.ip in (reseau.network_address, reseau.broadcast_address):
        raise Refus("Cette adresse est réservée au réseau lui-même : choisissez-en une autre.")
    if interface.ip.is_loopback or interface.ip.is_multicast or interface.ip.is_unspecified:
        raise Refus("Cette adresse ne peut pas être donnée à un appareil.")
    passerelle = (passerelle or "").strip()
    if not passerelle:
        raise Refus("Écrivez l'adresse de la box (la passerelle), par exemple 192.168.1.1.")
    try:
        porte = ipaddress.IPv4Address(passerelle)
    except ValueError:
        raise Refus("L'adresse de la box n'est pas valable. Exemple : 192.168.1.1.") from None
    if porte not in reseau:
        raise Refus(f"La box doit être sur le même réseau que l'appareil ({reseau.network_address} à {reseau.broadcast_address}).")
    if porte == interface.ip:
        raise Refus("L'appareil et la box ne peuvent pas avoir la même adresse.")
    serveurs = []
    for morceau in re.split(r"[\s,;]+", (dns or "").strip()):
        if not morceau:
            continue
        try:
            serveurs.append(str(ipaddress.ip_address(morceau)))
        except ValueError:
            raise Refus(f"« {morceau} » n'est pas une adresse de serveur DNS. Exemple : 9.9.9.9.") from None
    if not serveurs:
        serveurs = [str(porte)]                 # comme à la maison : la box répond aux noms
    return str(interface), str(porte), serveurs[:3]


def lire_profil(sortie):
    """Réglage d'adresse d'une connexion, d'après « nmcli -t -f ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns connection show »."""
    champs = {}
    for ligne in sortie.splitlines():
        cle, _, valeur = ligne.partition(":")
        champs[cle.strip()] = valeur.strip()
    return {"fixe": champs.get("ipv4.method") == "manual",
            "adresse": champs.get("ipv4.addresses", "").split(",")[0].strip(),
            "passerelle": "" if champs.get("ipv4.gateway", "") in ("--", "") else champs["ipv4.gateway"],
            "dns": " ".join(d.strip() for d in champs.get("ipv4.dns", "").split(",") if d.strip() and d.strip() != "--")}


def lire_appareil(sortie):
    """Ce que l'appareil a reçu, d'après « nmcli -t -f IP4.ADDRESS,IP4.GATEWAY,IP4.DNS device show »."""
    adresse, passerelle, dns = "", "", []
    for ligne in sortie.splitlines():
        cle, _, valeur = ligne.partition(":")
        valeur = valeur.strip()
        if cle.startswith("IP4.ADDRESS") and not adresse:
            adresse = valeur
        elif cle.startswith("IP4.GATEWAY") and valeur not in ("", "--"):
            passerelle = valeur
        elif cle.startswith("IP4.DNS") and valeur:
            dns.append(valeur)
    return {"adresse": adresse, "passerelle": passerelle, "dns": " ".join(dns)}


def lire_vpn(sortie):
    """Les VPN enregistrés, d'après « nmcli -t -f NAME,TYPE,ACTIVE connection show » (nom en dernier : il peut contenir « : »)."""
    rendu = []
    for ligne in sortie.splitlines():
        genre, _, reste = ligne.partition(":")
        actif, _, nom = reste.partition(":")
        if genre in GENRES_VPN and nom:
            rendu.append({"nom": nom.replace("\\:", ":"), "genre": GENRES_VPN[genre], "actif": actif == "yes"})
    return sorted(rendu, key=lambda v: v["nom"].lower())


def genre_de_fichier(chemin, debut):
    """« wireguard » ou « openvpn » d'après le nom et le début du fichier, sinon ''."""
    nom = chemin.lower()
    if nom.endswith(".ovpn") or re.search(r"(?m)^\s*(client|remote\s+\S+)", debut):
        return "openvpn"
    if nom.endswith(".conf") and "[Interface]" in debut and "[Peer]" in debut:
        return "wireguard"
    return ""
