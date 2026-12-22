@tool
extends EditorScenePostImport
## Setzt beim Import der Modelle die Oberflaechen-Materialien (res://assets/materials/surf, erzeugt von tools/textures/gen_materials.py):
## PAL_<Name> nach dem Materialnamen aus Blender, PAINT_A/PAINT_B (auch PAINT_A.<farbe> der Turm-Baugruppen) als gestrichenes Holz in der
## Farbe aus dem Modell, bei Figuren als Stoff. Materialien ohne Datei (Glas, Glut) bleiben, wie sie sind.

const DIR := "res://assets/materials/surf/"
var _paint := {}

func _post_import(scene: Node) -> Object:
	_walk(scene, get_source_file().get_file().begins_with("SM_Char"))
	return scene

func _walk(node: Node, figure: bool) -> void:
	if node is MeshInstance3D and node.mesh != null:
		for s in node.mesh.get_surface_count():
			var source: Material = node.mesh.surface_get_material(s)
			if source == null:
				continue
			var name := source.resource_name
			if name.begins_with("PAINT_"):
				node.mesh.surface_set_material(s, _painted(source, name, figure))
			elif ResourceLoader.exists(DIR + name + ".tres"):
				node.mesh.surface_set_material(s, load(DIR + name + ".tres"))
	for child in node.get_children():
		_walk(child, figure)

func _painted(source: Material, name: String, figure: bool) -> Material:
	if _paint.has(name):
		return _paint[name]
	var base: StandardMaterial3D = load(DIR + ("PAINT_CLOTH.tres" if figure else "PAINT.tres"))
	var copy: StandardMaterial3D = base.duplicate()
	copy.resource_name = name
	var gain: Color = base.get_meta("gain")
	var c := (source as BaseMaterial3D).albedo_color.srgb_to_linear()
	copy.albedo_color = Color(c.r * gain.r, c.g * gain.g, c.b * gain.b).linear_to_srgb()
	_paint[name] = copy
	return copy
