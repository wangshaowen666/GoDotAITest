extends SceneTree

const Inputs := preload("res://tools/inputs.gd")
const Arena := preload("res://tests/arena.tscn")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var path := "res://tests/golden/arena/%s.json" % OS.get_cmdline_user_args()[0]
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
		# 读取真正送往 Label 的文字，不从逻辑分数推算显示结果。
		var state := {"game": arena.lab_state(), "ui": {"score": arena.get_node("Score").text}}
		print("CHECKPOINT ", JSON.stringify(state))
	quit()
