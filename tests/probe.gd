extends Control

const NAMES := ["Mouse", "Keyboard", "Touch"]
var results := ["", "", ""]
var mouse_moves := 0
var touch_moves := 0
var key_start := 0
var key_frames := 0


func lab_state() -> Dictionary:
	return {"mouse": results[0], "key": results[1], "touch": results[2],
		"mouse_moves": mouse_moves, "touch_moves": touch_moves, "key_frames": key_frames}


func _input(event: InputEvent) -> void:
	# 触摸默认还会派生鼠标事件，不能把同一次输入算作两项验证。
	if event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		mouse_moves += 1
		results[0] = str(Vector2i(event.position))
		queue_redraw()
	elif event is InputEventScreenDrag:
		touch_moves += 1
		results[2] = str(Vector2i(event.position))
		queue_redraw()
	elif event is InputEventKey and not event.pressed:
		key_frames = Engine.get_process_frames() - key_start
	if not event.is_pressed() or event.is_echo():
		return
	if event is InputEventMouseButton:
		_record(0, str(Vector2i(event.position)))
	elif event is InputEventKey:
		key_start = Engine.get_process_frames()
		_record(1, OS.get_keycode_string(event.keycode))
	elif event is InputEventScreenTouch:
		_record(2, str(Vector2i(event.position)))


func _record(index: int, value: String) -> void:
	results[index] = value
	print("PROBE ", NAMES[index], " ", value)
	queue_redraw()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var ink := Color("e9f2ff")
	var mint := Color("65efc2")
	draw_rect(Rect2(Vector2.ZERO, size), Color("101822"))
	draw_string(font, Vector2(96, 120), "GAMEPLAY LAB   /   INPUT TEST", 0, -1, 24, mint)
	for i: int in NAMES.size():
		var y := 250 + i * 130
		var received: bool = not results[i].is_empty()
		draw_line(Vector2(96, y - 70), Vector2(1184, y - 70), Color("314151"), 2)
		draw_circle(Vector2(112, y), 11, mint if received else Color("425466"))
		draw_string(font, Vector2(152, y + 13), NAMES[i], 0, -1, 40, ink)
		draw_string(font, Vector2(700, y + 13), results[i] if received else "Waiting", 0, -1, 36, mint if received else ink)
