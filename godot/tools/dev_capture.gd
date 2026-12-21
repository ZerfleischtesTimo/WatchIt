extends Node
## Dev-Werkzeug (nur Editor/CI): Rendert eine Szene und speichert einen Screenshot.
## Aufruf: godot --path godot -- --capture=res://scenes/world/KettleRidge.tscn --out=/tmp/shot.png [--cam=CameraName] [--frames=60] [--size=1600x900]
## Ohne --capture tut das Autoload nichts. Bewusst GDScript, weil es auch mit der Standard-Edition laufen muss.

func _ready() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and "=" in a:
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	if not args.has("capture"):
		return
	var sz: Array = str(args.get("size", "1600x900")).split("x")
	get_window().size = Vector2i(int(sz[0]), int(sz[1]))
	var cur := get_tree().current_scene
	if cur == null or cur.scene_file_path != args["capture"]:
		get_tree().change_scene_to_file.call_deferred(args["capture"])
		await get_tree().process_frame
	await get_tree().process_frame
	if args.has("cam"):
		var cam := get_tree().current_scene.find_child(args["cam"], true, false)
		if cam is Camera3D:
			(cam as Camera3D).make_current()
	for i in int(args.get("frames", "90")):
		await get_tree().process_frame
	var img := get_viewport().get_texture().get_image()
	img.save_png(args.get("out", "/tmp/capture.png"))
	print("CAPTURED ", args.get("out", "/tmp/capture.png"))
	get_tree().quit()
