"""Génère la variante claire d'AETHERos à partir de la variante sombre.

- couleurs : `AETHERClair.colors` dérivé de `AETHER.colors` ;
- icônes : thème `AETHER-clair`, les mêmes icônes au trait, tracées en encre sombre ;
- thème global `org.aetheros.desktop.clair` (réglages seuls : la disposition du bureau est commune).

Les panneaux clairs sont produits par theme_plasma.py. Relancer après toute modification
des couleurs ou des icônes sombres.

    python distro/outils/theme_clair.py
"""
import json
import os
import shutil

SHARE = os.path.join(os.path.dirname(__file__), "..", "system_files", "usr", "share")

# ---------------------------------------------------------------- couleurs
INK, SOFT, TEAL = "29,29,31", "104,104,110", "10,140,146"
FOREGROUND = {"ForegroundNormal": INK, "ForegroundInactive": SOFT, "ForegroundActive": TEAL,
              "ForegroundLink": "0,118,170", "ForegroundVisited": "110,84,190",
              "ForegroundNegative": "206,52,60", "ForegroundNeutral": "176,112,0",
              "ForegroundPositive": "18,140,84", "DecorationFocus": "24,184,190", "DecorationHover": "24,184,190"}
BACKGROUND = {"Colors:View": ("255,255,255", "247,248,250"), "Colors:Window": ("243,244,246", "235,237,240"),
              "Colors:Button": ("252,252,253", "238,240,243"), "Colors:Header": ("243,244,246", "235,237,240"),
              "Colors:Header][Inactive": ("243,244,246", "235,237,240"), "Colors:Tooltip": ("255,255,255", "246,247,249"),
              "Colors:Selection": ("158,234,236", "178,240,241")}
WM = {"activeBackground": "243,244,246", "activeForeground": INK, "inactiveBackground": "243,244,246",
      "inactiveForeground": "140,140,146", "activeBlend": "0,0,0", "inactiveBlend": "160,166,178"}


def colors():
    src = os.path.join(SHARE, "color-schemes", "AETHER.colors")
    out, group = [], ""
    with open(src, encoding="utf-8") as f:
        for line in f.read().splitlines():
            if line.startswith("["):
                group = line.strip("[]")
            key, sep, _ = line.partition("=")
            if not sep:
                out.append(line)
            elif group in BACKGROUND and key == "BackgroundNormal":
                out.append(f"{key}={BACKGROUND[group][0]}")
            elif group in BACKGROUND and key == "BackgroundAlternate":
                out.append(f"{key}={BACKGROUND[group][1]}")
            elif group in BACKGROUND and key in FOREGROUND:
                out.append(f"{key}={FOREGROUND[key]}")
            elif group == "WM" and key in WM:
                out.append(f"{key}={WM[key]}")
            elif group == "General" and key in ("ColorScheme", "Name"):
                out.append(f"{key}=" + ("AETHERClair" if key == "ColorScheme" else "AETHER clair"))
            elif group == "ColorEffects:Disabled" and key == "Color":
                out.append("Color=150,150,154")
            else:
                out.append(line)       # dont le groupe Complementary, qui reste sombre
    with open(os.path.join(SHARE, "color-schemes", "AETHERClair.colors"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


# ---------------------------------------------------------------- icônes
def icons():
    src = os.path.join(SHARE, "icons", "AETHER")
    dst = os.path.join(SHARE, "icons", "AETHER-clair")
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)
    apps = os.path.join(dst, "apps", "scalable")
    for name in os.listdir(apps):
        path = os.path.join(apps, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if name == "aetheros-menu.svg":        # pastille claire, symbole sombre
            text = text.replace('fill="#050506" fill-opacity="0.78" stroke="#ffffff" stroke-opacity="0.2"',
                                'fill="#ffffff" fill-opacity="0.9" stroke="#000000" stroke-opacity="0.12"')
            text = text.replace('polygon fill="#f5f5f7"', 'polygon fill="#1d1d1f"')
            text = text.replace('fill="#3ee0e0"', 'fill="#12b5ba"')
        else:
            text = text.replace("#f5f5f7", "#2a2b30").replace("#3ee0e0", "#12a4aa")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    index = os.path.join(dst, "index.theme")
    with open(index, encoding="utf-8") as f:
        text = f.read()
    text = text.replace("Name=AETHER", "Name=AETHER clair").replace("Inherits=breeze-dark", "Inherits=breeze")
    with open(index, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# ---------------------------------------------------------------- thème global
def lookandfeel():
    src = os.path.join(SHARE, "plasma", "look-and-feel", "org.aetheros.desktop")
    dst = os.path.join(SHARE, "plasma", "look-and-feel", "org.aetheros.desktop.clair")
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(os.path.join(dst, "contents"))
    with open(os.path.join(src, "metadata.json"), encoding="utf-8") as f:
        meta = json.load(f)
    meta["KPlugin"].update({"Id": "org.aetheros.desktop.clair", "Name": "AETHERos clair",
                            "Description": "Thème clair d'AETHERos"})
    with open(os.path.join(dst, "metadata.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(meta, indent=4, ensure_ascii=False) + "\n")
    with open(os.path.join(src, "contents", "defaults"), encoding="utf-8") as f:
        text = f.read()
    text = (text.replace("ColorScheme=AETHER\n", "ColorScheme=AETHERClair\n")
                .replace("AccentColor=62,224,224\n", "AccentColor=24,184,190\n")
                .replace("[kdeglobals][Icons]\nTheme=AETHER\n", "[kdeglobals][Icons]\nTheme=AETHER-clair\n")
                .replace("[plasmarc][Theme]\nname=AETHER\n", "[plasmarc][Theme]\nname=AETHER-clair\n")
                .replace("[Wallpaper]\nImage=AETHERos\n", "[Wallpaper]\nImage=AETHERos-clair\n"))
    assert "AETHERClair" in text and "AETHER-clair" in text and "AETHERos-clair" in text
    with open(os.path.join(dst, "contents", "defaults"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


colors()
icons()
lookandfeel()
print("variante claire écrite")
