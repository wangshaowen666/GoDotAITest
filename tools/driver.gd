extends SceneTree

const Inputs := preload("res://tools/inputs.gd")
const Capture := preload("res://tools/capture.gd")
const Tape := preload("res://tools/tape.gd")

# 只由 --script 启动；正常运行和导出包均不挂载控制器。
var folder: String
var busy := true
var run_seed: int
var tape: Tape
var held := {}


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty() or not args[0].is_valid_hex_number() or args[0].length() != 32:
		quit(1)
		return
	folder = ProjectSettings.globalize_path("res://builds/.run-" + args[0])
	var config: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/config.json"))
	run_seed = int(config.seed)
	seed(run_seed)
	var scene: String = ProjectSettings.get_setting("application/run/main_scene")
	if config.mode != "main":
		scene = "res://tests/%s.tscn" % config.mode
	if change_scene_to_file(scene) != OK:
		quit(1)
		return
	await scene_changed
	if config.has("record"):
		var playback: bool = config.erase("playback")
		config.scene = scene
		tape = Tape.new()
		root.add_child(tape)
		tape.setup(ProjectSettings.globalize_path("res://builds/replays/" + config.record), playback, config)
		if playback:
			return
		auto_accept_quit = false
		root.close_requested.connect(_close)
	await RenderingServer.frame_post_draw
	busy = false


func _close() -> void:
	if tape:
		tape.finish = true
		await RenderingServer.frame_post_draw
	quit()


func _process(_delta: float) -> bool:
	if not busy and FileAccess.file_exists(folder + "/request"):
		busy = true
		var request: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/request"))
		DirAccess.remove_absolute(folder + "/request")
		_dispatch(request)
	return false


func _state() -> Dictionary:
	var game: Dictionary = {}
	if current_scene and current_scene.has_method("lab_state"):
		game = current_scene.lab_state()
	var ui: Dictionary = {}
	if current_scene and current_scene.has_method("lab_ui"):
		ui = current_scene.lab_ui()
	return {"game": game, "ui": ui, "scene": current_scene.scene_file_path if current_scene else "",
		"frame": tape.frame if tape else Engine.get_process_frames(), "seed": run_seed,
		"time_scale": Engine.time_scale, "viewport": [root.get_visible_rect().size.x, root.get_visible_rect().size.y],
		"pixels": [root.size.x, root.size.y],
		"nodes": get_node_count(), "fps": Engine.get_frames_per_second(), "held": held.values()}


func _dispatch(request: Dictionary) -> void:
	# 统一从帧信号派发，否则第一步的第一次 await 会落在同一帧。
	await process_frame
	var result: Variant = await _action(request)
	if request.action == "stop":
		await _close()
	var file := FileAccess.open(folder + "/tmp", FileAccess.WRITE)
	file.store_string(result if result is String else JSON.stringify(result))
	file.close()
	DirAccess.rename_absolute(folder + "/tmp", folder + "/" + request.id)
	busy = false


func _action(req: Dictionary) -> Variant:
	match req.action:
		"status":
			var path := current_scene.scene_file_path if current_scene else "(切换场景中)"
			return "%s | %s" % [path, root.get_visible_rect().size]
		"state": return _state()
		"tree": return root.get_tree_string_pretty()
		"capture":
			return await Capture.take(self, int(req.frames), int(req.interval), _state, tape)
		"screenshot":
			if tape:
				tape.capture = true
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			if image.save_png(ProjectSettings.globalize_path("res://builds/screenshot.png")) != OK:
				return "ERROR: PNG 写入失败"
			await process_frame
		"sequence":
			var results := []
			var before := held.duplicate()
			for step: Dictionary in req.steps:
				var result: Variant = await _action(step)
				if result is String and result.begins_with("ERROR:"):
					for code: int in held.keys():
						if not before.has(code):
							Inputs.key(root, code, false)
							held.erase(code)
					return "ERROR: 第 %d 步 %s" % [results.size() + 1, result]
				results.append(result)
			return results
		"time_scale":
			Engine.time_scale = req.scale
			if tape: tape.setting("scale", req.scale)
		"seed":
			run_seed = int(req.seed)
			seed(run_seed)
			if tape: tape.setting("seed", run_seed)
		"wait_frames":
			for i: int in int(req.frames):
				await process_frame
		"wait_until":
			for i: int in range(int(req.frames) + 1):
				var snapshot := _state()
				var value: Variant = snapshot
				for part: String in req.path.split("."):
					if value is not Dictionary or not value.has(part):
						return "ERROR: 未找到状态字段 " + req.path
					value = value[part]
				var numeric := [TYPE_INT, TYPE_FLOAT]
				var both_numbers := typeof(value) in numeric and typeof(req.value) in numeric
				if (both_numbers or typeof(value) == typeof(req.value)) and value == req.value:
					return snapshot
				if i == req.frames:
					return "ERROR: 等待 %s 超时，当前值 %s" % [req.path, value]
				await process_frame
		"key", "key_down", "key_up", "hold", "touch", "click", "drag", "swipe":
			return await _input_action(req)
		"stop": pass
		_: return "ERROR: 未知操作"
	return "OK"


func _input_action(req: Dictionary) -> String:
	if req.has("key"):
		var code := OS.find_keycode_from_string(req.key)
		if code == KEY_NONE:
			return "ERROR: 无效按键"
		if req.action == "key_up":
			if not held.has(code): return "ERROR: 该键未按下"
			held.erase(code)
			Inputs.key(root, code, false)
		else:
			if held.has(code): return "ERROR: 该键已按下"
			Inputs.key(root, code, true)
			if req.action == "key_down":
				held[code] = req.key
			else:
				for i: int in int(req.frames):
					await process_frame
				Inputs.key(root, code, false)
	else:
		var start := Vector2(req.x, req.y)
		var end := Vector2(req.get("x2", start.x), req.get("y2", start.y))
		var bounds := root.get_visible_rect()
		if not bounds.has_point(start) or not bounds.has_point(end):
			return "ERROR: 坐标在视口外"
		var touch: bool = req.action in ["touch", "swipe"]
		var pos := start
		Inputs.pointer(root, touch, pos, true)
		for i: int in int(req.frames):
			await process_frame
			if req.has("x2"):
				var next := start.lerp(end, float(i + 1) / req.frames)
				Inputs.motion(root, touch, next, next - pos)
				pos = next
		Inputs.pointer(root, touch, end, false)
	await process_frame
	return "OK"
