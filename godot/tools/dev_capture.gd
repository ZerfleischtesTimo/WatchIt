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
	if args.has("solo") or args.has("host") or args.has("join"):
		# NetSession wechselt selbst in die Spielszene: warten, bis sie steht.
		while get_tree().current_scene == null or get_tree().current_scene.scene_file_path != args["capture"]:
			await get_tree().process_frame
	elif cur == null or cur.scene_file_path != args["capture"]:
		get_tree().change_scene_to_file.call_deferred(args["capture"])
		await get_tree().process_frame
	await get_tree().process_frame
	var cams: Array = str(args.get("cams", args.get("cam", ""))).split(",", false)
	if cams.is_empty():
		cams = [""]
	for cn in cams:
		if cn != "":
			var cam := get_tree().current_scene.find_child(cn, true, false)
			if cam is Camera3D:
				(cam as Camera3D).make_current()
		for i in int(args.get("frames", "4")):
			await get_tree().process_frame
		var out := str(args.get("out", "/tmp/capture.png")).replace("{cam}", cn)
		get_viewport().get_texture().get_image().save_png(out)
		print("CAPTURED ", out)
	get_tree().quit()
