"""Schreibt fuer jede Palettenfarbe mit Oberflaeche (data/palette.json -> world.<Name>.surface) ein Godot-Material nach
godot/assets/materials/surf/PAL_<Name>.tres, dazu PAINT.tres (Anmal-Slots) und die Import-Einstellungen der Texturen und Modelle.
Die Albedofarbe ist um den Mittelwert der Textur und den Grundwert der Vertexfarben (surfacekit.BASE) angehoben, im Mittel kommt also die
Palettenfarbe heraus. Aufruf: python tools/textures/gen_materials.py, danach Godot --headless --import (zweimal bei neuen Texturen)."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; TEX = ROOT / "godot/assets/textures/surf"; OUT = ROOT / "godot/assets/materials/surf"
BASE = float(re.search(r"^BASE = ([\d.]+)", (ROOT / "tools/blender/surfacekit.py").read_text(encoding="utf-8"), re.M).group(1))
IMPORT_SCRIPT = "res://tools/surface_import.gd"
NORMAL = {"bark": 1.0, "rock": 1.0, "paint": .8, "metal": .6, "plain": .5}; BACKLIGHT = .35
lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
srgb = lambda c: c * 12.92 if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055

def tex_import(path, normal, alpha):
    """Import-Einstellungen: VRAM-Kompression und Mip-Stufen (Godot ergaenzt uid und Zielpfade selbst)."""
    f = path.with_name(path.name + ".import")
    want = {"compress/mode": "2", "compress/high_quality": "false", "compress/normal_map": "1" if normal else "0", "mipmaps/generate": "true",
            "process/fix_alpha_border": "true" if alpha else "false", "detect_3d/compress_to": "0"}
    s = f.read_text(encoding="utf-8") if f.exists() else '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[deps]\n\nsource_file="res://assets/textures/surf/%s"\n\n[params]\n\n' % path.name
    for k, v in want.items(): s = re.sub(rf"^{re.escape(k)}=.*$", f"{k}={v}", s, flags=re.M) if re.search(rf"^{re.escape(k)}=", s, re.M) else s.rstrip("\n") + f"\n{k}={v}\n"
    if not f.exists() or f.read_text(encoding="utf-8") != s: f.write_text(s, encoding="utf-8", newline="\n")

def material(name, hexcol, rough, surf, mean, foliage):
    c = [lin(int(hexcol[i:i + 2], 16) / 255) for i in (1, 3, 5)]; gain = [1 / max(m * BASE, .05) for m in mean]; alb = [srgb(a * g) for a, g in zip(c, gain)]
    tex = lambda p: f"res://assets/textures/surf/{surf}_{p}.png"
    L = ['[gd_resource type="StandardMaterial3D" format=3]', "", f'[ext_resource type="Texture2D" path="{tex("albedo")}" id="1"]', f'[ext_resource type="Texture2D" path="{tex("normal")}" id="2"]']
    if not foliage: L.append(f'[ext_resource type="Texture2D" path="{tex("orm")}" id="3"]')
    L += ["", "[resource]", f'resource_name = "{name}"']
    if foliage: L += ["transparency = 2", "alpha_scissor_threshold = 0.4", "cull_mode = 2"]
    L += ["vertex_color_use_as_albedo = true", "albedo_color = Color(%.4f, %.4f, %.4f, 1)" % tuple(alb), 'albedo_texture = ExtResource("1")']
    if surf in ("metal",): L.append("metallic = 0.2")
    L.append(f"roughness = {min(1.0, rough * 1.1):.3f}")
    # Matte Flaechen (Holz, Stein, Stoff) spiegeln den Himmel kaum, sonst wird jeder Schatten blau. Glattes behaelt 0.5.
    L.append(f"metallic_specular = {0.5 - 0.35 * min(1.0, max(0.0, (rough - 0.5) / 0.4)):.3f}")
    if not foliage: L += ['roughness_texture = ExtResource("3")', "roughness_texture_channel = 1"]
    L += ["normal_enabled = true", f"normal_scale = {NORMAL.get(surf, 1.0)}", 'normal_texture = ExtResource("2")']
    if foliage: L += ["backlight_enabled = true", "backlight = Color(%.3f, %.3f, %.3f, 1)" % tuple(srgb(x * BACKLIGHT) for x in c)]
    else: L += ["ao_enabled = true", "ao_light_affect = 0.25", 'ao_texture = ExtResource("3")', "ao_texture_channel = 0"]
    L.append("metadata/gain = Color(%.4f, %.4f, %.4f, 1)" % tuple(gain))
    (OUT / f"{name}.tres").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")

MOSS = {"BoulderBare": 0.0, "Boulder": .42, "BoulderMossy": .95}      # Anteil Moos je Fels-Material (assets/shaders/boulder.gdshader)

def boulder(name, pal, surf):
    """Findlinge: Shader-Material mit dreiachsiger Projektion von Fels und Moos."""
    col = lambda key, tex: "Color(%.4f, %.4f, %.4f, 1)" % tuple(srgb(lin(int(pal[key]["hex"][i:i + 2], 16) / 255) / max(m * BASE, .05)) for i, m in zip((1, 3, 5), surf[tex]["mean"]))
    path = lambda f: f"res://assets/textures/surf/{f}.png"
    L = ['[gd_resource type="ShaderMaterial" format=3]', "", '[ext_resource type="Shader" path="res://assets/shaders/boulder.gdshader" id="1"]',
         f'[ext_resource type="Texture2D" path="{path("rock_albedo")}" id="2"]', f'[ext_resource type="Texture2D" path="{path("rock_normal")}" id="3"]',
         f'[ext_resource type="Texture2D" path="{path("moss_albedo")}" id="4"]', "", "[resource]", f'resource_name = "PAL_{name}"', 'shader = ExtResource("1")',
         'shader_parameter/rock_albedo = ExtResource("2")', 'shader_parameter/rock_normal = ExtResource("3")', 'shader_parameter/moss_albedo = ExtResource("4")',
         f'shader_parameter/rock_color = {col("Rock", "rock")}', f'shader_parameter/dark_color = {col("RockDark", "rock")}', f'shader_parameter/moss_color = {col("Moss", "moss")}',
         f"shader_parameter/moss = {MOSS[name]}"]
    (OUT / f"PAL_{name}.tres").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    surf = json.loads((TEX / "surfaces.json").read_text()); fol = json.loads((TEX / "foliage.json").read_text()); pal = json.loads((ROOT / "data/palette.json").read_text(encoding="utf-8"))["world"]
    for n in surf:
        for p in ("albedo", "normal", "orm"): tex_import(TEX / f"{n}_{p}.png", p == "normal", False)
    for n in fol:
        for p in ("albedo", "normal"): tex_import(TEX / f"{n}_{p}.png", p == "normal", p == "albedo")
    for n in ("meadow", "forest", "earth"):                                             # Boden (gen_ground.py), direkt im Gelaende-Shader
        for p in ("albedo", "normal"): tex_import(TEX / f"{n}_{p}.png", p == "normal", False)
    count = 0
    for name, e in pal.items():
        s = e.get("surface")
        if not s: continue
        if s == "boulder": boulder(name, pal, surf); count += 1; continue
        if s not in surf and s not in fol: sys.exit(f"FEHLER palette.json: {name} hat unbekannte Oberflaeche '{s}'")
        material("PAL_" + name, e["hex"], e["roughness"], s, (surf.get(s) or fol[s])["mean"], s in fol); count += 1
    material("PAINT", "#C9915A", .75, "paint", surf["paint"]["mean"], False)
    material("PAINT_PLASTER", "#E9DFC8", .95, "plaster", surf["plaster"]["mean"], False)          # Anstrich auf Putz (PaintKit.cs, build.paint.raw)
    material("PAINT_CLOTH", "#3E6B4A", .95, "cloth", surf["cloth"]["mean"], False)
    models = 0
    for f in sorted((ROOT / "godot/assets/models").glob("*.glb.import")):
        t = f.read_text(encoding="utf-8"); n = re.sub(r'^import_script/path=.*$', f'import_script/path="{IMPORT_SCRIPT}"', t, flags=re.M)
        if n != t: f.write_text(n, encoding="utf-8", newline="\n"); models += 1
    print(f"MATERIALIEN OK {count} Palettenfarben + PAINT, {models} Modelle neu auf {IMPORT_SCRIPT} gestellt")
