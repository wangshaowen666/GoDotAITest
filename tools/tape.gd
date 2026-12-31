extends Node

const Inputs := preload("res://tools/inputs.gd")
var frame := 0
var capture := false
var finish := false
var _path: String
var _file: FileAccess
var _next: Dictionary
var _playing := false
var _realtime := true
var _started := 0
var _checks := 0
var _sample_frame := -1


func setup(path: String, playback: bool, config: Dictionary) -> void:
	_path = path
	_playing = playback
	_realtime = OS.get_environment("LAB_FAST_RECORD") != "1"
	_started = Time.get_ticks_msec()
	process_mode = Node.PROCESS_MODE_ALWAYS
	_file = FileAccess.open(path + "/events.jsonl", FileAccess.READ if playback else FileAccess.WRITE)
	if not _file:
		_fail("无法打开录制")
		return
	if playback:
		_read()
		if _next.get("config") != config:
			_fail("场景或录制参数不一致")
			return
		_read()
		get_tree().process_frame.connect(_play)
	else:
		_write({"config": config})
	RenderingServer.frame_post_draw.connect(_after_draw)


func _fail(reason: String) -> void:
	push_error("回放帧 %d: %s" % [frame, reason])
	get_tree().quit(1)


func _write(row: Dictionary) -> void:
	row.frame = frame
	row.at_ms = Time.get_ticks_msec() - _started
	_file.store_line(JSON.stringify(row))
	_file.flush()


func _read() -> void:
	var item: Variant = JSON.parse_string(_file.get_line())
	if item is not Dictionary or typeof(item.get("frame")) not in [TYPE_INT, TYPE_FLOAT]:
		_next = {"frame": -1}
		_fail("记录损坏或不完整")
		return
	_next = item


func _input(event: InputEvent) -> void:
	if _playing or event.device == InputEvent.DEVICE_ID_EMULATION or event.is_echo():
		return
	if event is InputEventKey:
		_write({"key": event.keycode, "physical": event.physical_keycode, "down": event.pressed})
		return
	var row := {}
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		row = {"touch": false, "down": event.pressed}
	elif event is InputEventScreenTouch and event.index == 0:
		row = {"touch": true, "down": event.pressed}
	elif event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		row = {"touch": false, "dx": event.relative.x, "dy": event.relative.y}
	elif event is InputEventScreenDrag and event.index == 0:
		row = {"touch": true, "dx": event.relative.x, "dy": event.relative.y}
	else:
		return
	row.x = event.position.x
	row.y = event.position.y
	_write(row)


func setting(name: String, value: Variant) -> void:
	_write({name: value})


func _play() -> void:
	while _next.frame == frame and not _next.has("state"):
		var row := _next
		var root := get_tree().root
		if row.has("key"):
			var event := InputEventKey.new()
			event.keycode = int(row.key)
			event.physical_keycode = int(row.physical)
			event.pressed = row.down
			Inputs.emit(root, event)
		elif row.has("touch"):
			var pos := Vector2(row.x, row.y)
			if row.has("down"):
				Inputs.pointer(root, row.touch, pos, row.down)
			else:
				Inputs.motion(root, row.touch, pos, Vector2(row.dx, row.dy))
		elif row.has("scale"):
			Engine.time_scale = row.scale
		elif row.has("seed"):
			seed(int(row.seed))
		else:
			_fail("未知事件")
			return
		_read()


func request_sample() -> int:
	# 在绘制前锁定本帧编号。绘制完成时，其他监听器可能已经推进了 frame。
	_sample_frame = frame
	return frame


func _after_draw() -> void:
	# 固定步长回放可全速运行，但真人录制不能随 GPU 帧率加速。
	if not _playing:
		var ahead := int(frame * 1000.0 / 60.0) - (Time.get_ticks_msec() - _started)
		if _realtime and ahead > 0:
			OS.delay_msec(ahead)
		if frame != _sample_frame and frame % 60 != 0 and not capture and not finish:
			frame += 1
			return
	if _playing:
		if _next.frame < frame or (_next.frame == frame and not _next.has("state")):
			_fail("事件帧不匹配")
			return
		if _next.frame > frame:
			frame += 1
			return
	var scene := get_tree().current_scene
	var game: Dictionary = scene.lab_state() if scene and scene.has_method("lab_state") else {}
	var state := {"game": game, "scene": scene.scene_file_path if scene else ""}
	if _playing:
		if JSON.parse_string(JSON.stringify(state)) != _next.state:
			_fail("状态分歧：预期 %s，实际 %s" % [_next.state, state])
			return
		_checks += 1
		if _next.end:
			RenderingServer.frame_post_draw.disconnect(_after_draw)
			print("REPLAY OK: %d frames, %d checkpoints" % [frame + 1, _checks])
			get_tree().quit()
			return
		_read()
	else:
		var row := {"state": state, "end": finish}
		if frame == 0 or capture or finish:
			row.image = "%06d.png" % frame
			if get_viewport().get_texture().get_image().save_png(_path + "/" + row.image) != OK:
				_fail("关键帧保存失败")
				return
		_write(row)
		capture = false
		if finish:
			RenderingServer.frame_post_draw.disconnect(_after_draw)
	frame += 1
