extends SceneTree

# 只由 --script 启动；正常运行和导出包均不挂载控制器。
var folder: String
var busy := true


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty() or not args[0].is_valid_hex_number() or args[0].length() != 32:
		quit(1)
		return
	folder = ProjectSettings.globalize_path("res://builds/.run-" + args[0])
	var scene: String = ProjectSettings.get_setting("application/run/main_scene")
	if args.has("probe"):
		scene = "res://tests/probe.tscn"
	if change_scene_to_file(scene) != OK:
		quit(1)
		return
	await scene_changed
	await RenderingServer.frame_post_draw
	busy = false


func _process(_delta: float) -> bool:
	if not busy and FileAccess.file_exists(folder + "/request"):
		busy = true
		var request: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/request"))
		DirAccess.remove_absolute(folder + "/request")
		_dispatch(request)
	return false


func _dispatch(request: Dictionary) -> void:
	var action: String = request.action
	var result := "OK"
	match action:
		"status":
			var path := current_scene.scene_file_path if current_scene else "(切换场景中)"
			result = "%s | %s" % [path, root.get_visible_rect().size]
		"tree":
			result = root.get_tree_string_pretty()
		"screenshot":
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			if image.save_png(ProjectSettings.globalize_path("res://builds/screenshot.png")) != OK:
				result = "ERROR: PNG 写入失败"
		"click", "touch", "key":
			result = await _input_pair(request)
		"stop":
			quit()
		_:
			result = "ERROR: 未知操作"
	var file := FileAccess.open(folder + "/tmp", FileAccess.WRITE)
	file.store_string(result)
	file.close()
	DirAccess.rename_absolute(folder + "/tmp", folder + "/" + request.id)
	busy = false


func _input_pair(request: Dictionary) -> String:
	var pos := Vector2(request.get("x", 0), request.get("y", 0))
	if not root.get_visible_rect().has_point(pos):
		return "ERROR: 坐标在视口外"
	var code := OS.find_keycode_from_string(request.get("key", "Space"))
	if code == KEY_NONE:
		return "ERROR: 无效按键"
	for down: bool in [true, false]:
		var event: InputEvent
		match request.action:
			"click":
				var button := InputEventMouseButton.new()
				button.button_index = MOUSE_BUTTON_LEFT
				button.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
				button.position = pos
				button.global_position = pos
				button.pressed = down
				event = button
			"touch":
				var touch := InputEventScreenTouch.new()
				touch.position = pos
				touch.pressed = down
				event = touch
			"key":
				var key := InputEventKey.new()
				key.keycode = code
				key.physical_keycode = code
				key.pressed = down
				event = key
		# parse_input_event 接收窗口坐标，外部命令使用逻辑视口坐标。
		Input.parse_input_event(event.xformed_by(root.get_final_transform()))
		await process_frame
		await process_frame
	return "OK"
