extends SceneTree

const Visual := preload("res://tests/visual.gd")
const Inputs := preload("res://tools/inputs.gd")
const Arena := preload("res://tests/arena.tscn")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var path := "res://tests/golden/arena/%s.json" % args[0]
	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	seed(int(spec.seed))
	var arena := Arena.instantiate()
	root.add_child(arena)
	await process_frame
	for step: Dictionary in spec.steps:
		for name: String in step.get("keys", []):
			var code := OS.find_keycode_from_string(name)
			if code == KEY_NONE:
				push_error("无效按键：" + name)
				quit(1)
				return
			Inputs.key(root, code, true)
			Inputs.key(root, code, false)
		for i: int in int(step.get("wait", 0)):
			await process_frame
		if args.size() == 2:
			await RenderingServer.frame_post_draw
		# 读取真正送往 Label 的文字，不从逻辑分数推算显示结果。
		var state := {"game": arena.lab_state(), "ui": {"score": arena.get_node("Score").text}}
		if args.size() == 2:
			var image := root.get_texture().get_image()
			if image.save_png(args[1]) != OK:
				push_error("故障注入截图写入失败")
				quit(1)
				return
			state["visual"] = {"target_lanes": Visual.target_lanes(image)}
		print("CHECKPOINT ", JSON.stringify(state))
	quit()
