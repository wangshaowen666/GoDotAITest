extends RefCounted

# 所有工具和 Bot 都经由引擎派发，避免直接修改玩法变量。
static func emit(root: Window, event: InputEvent) -> void:
	Input.parse_input_event(event.xformed_by(root.get_final_transform()))
	Input.flush_buffered_events()


static func key(root: Window, code: Key, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = pressed
	emit(root, event)


static func pointer(root: Window, touch: bool, pos: Vector2, pressed: bool) -> void:
	if touch:
		var event := InputEventScreenTouch.new()
		event.position = pos
		event.pressed = pressed
		emit(root, event)
	else:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
		event.position = pos
		event.global_position = pos
		event.pressed = pressed
		emit(root, event)


static func motion(root: Window, touch: bool, pos: Vector2, relative: Vector2) -> void:
	if touch:
		var event := InputEventScreenDrag.new()
		event.position = pos
		event.relative = relative
		emit(root, event)
	else:
		var event := InputEventMouseMotion.new()
		event.position = pos
		event.global_position = pos
		event.relative = relative
		event.button_mask = MOUSE_BUTTON_MASK_LEFT
		emit(root, event)
