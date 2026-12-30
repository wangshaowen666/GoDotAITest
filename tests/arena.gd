extends Control

# 仅作可重复的验收样本；真实游戏提供自己的 lab_state 和 Bot 策略。
const MINT := Color("59f1c1")
const CORAL := Color("ff795d")
const INK := Color("ebf2fa")
const LIMIT := 5
const SPEED := 1.2
var phase := "ready"
var lane := 1
var target := -1
var hp := 3
var score := 0
var remaining := 0.0
var elapsed := 0.0
var flash := 0.0


func lab_state() -> Dictionary:
	return {"phase": phase, "player": {"hp": hp, "lane": lane}, "target": target,
		"score": score, "remaining": snappedf(remaining, 0.001), "elapsed": snappedf(elapsed, 0.001)}


func lab_ui() -> Dictionary:
	var label: Label = $Score
	return {"score": label.text, "visible": label.is_visible_in_tree(),
		"inside": get_viewport_rect().encloses(label.get_global_rect())}


func _spawn() -> void:
	target = randi_range(0, 2)
	remaining = SPEED


func _start() -> void:
	phase = "playing"
	lane = 1
	hp = 3
	score = 0
	elapsed = 0
	flash = 0
	_spawn()


func _process(delta: float) -> void:
	if phase != "playing":
		return
	elapsed += delta
	remaining -= delta
	flash = maxf(0, flash - delta)
	if remaining <= 0:
		hp -= 1
		if hp == 0:
			phase = "lost"
		else:
			_spawn()
	queue_redraw()


func _input(event: InputEvent) -> void:
	if event is not InputEventKey or not event.pressed or event.echo:
		return
	if event.keycode == KEY_R or (event.keycode == KEY_ENTER and phase == "ready"):
		_start()
	elif event.keycode == KEY_P and phase in ["playing", "paused"]:
		phase = "paused" if phase == "playing" else "playing"
	elif phase == "playing":
		match event.keycode:
			KEY_LEFT: lane = maxi(0, lane - 1)
			KEY_RIGHT: lane = mini(2, lane + 1)
			KEY_SPACE:
				flash = 0.12
				if lane == target:
					score += 1
					if score == LIMIT:
						phase = "won"
					else:
						_spawn()
	$Score.text = "HITS  %02d / 05" % score
	queue_redraw()


func _text(pos: Vector2, text: String, pixels: int, color: Color) -> void:
	draw_string(ThemeDB.fallback_font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, pixels, color)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color("0c1523"))
	draw_set_transform((size - Vector2(1280, 720)) / 2)
	_text(Vector2(80, 82), "LANE DEFENSE", 38, INK)
	_text(Vector2(82, 120), "GAMEPLAY LAB    /    SYSTEM TEST", 16, MINT)
	_text(Vector2(754, 78), "HULL", 18, INK)
	for i: int in 3:
		draw_rect(Rect2(824 + i * 36, 60, 28, 20), MINT if i < hp else Color("32445a"))
	for i: int in 3:
		var x := 280 + 360 * i
		draw_rect(Rect2(x - 160, 166, 320, 390), Color("172c3a") if lane == i else Color("121f31"))
		for j: int in 12:
			draw_circle(Vector2(x, 190 + j * 29), 2, Color("40516a"))
		if lane == i:
			draw_rect(Rect2(x - 160, 552, 320, 4), MINT)
			draw_colored_polygon(PackedVector2Array([Vector2(x, 456), Vector2(x+38, 518),
				Vector2(x, 504), Vector2(x-38, 518)]), MINT)
			if flash > 0:
				draw_line(Vector2(x, 450), Vector2(x, 170), MINT, 4)
		if target == i and phase != "won":
			var point := Vector2(x, 420 - 206 * maxf(0, remaining) / SPEED)
			draw_circle(point, 28, CORAL)
			draw_circle(point, 14, Color("492537"))
			draw_circle(point, 6, INK)
	_text(Vector2(82, 640), phase.to_upper(), 30, CORAL if phase == "lost" else MINT)
	_text(Vector2(370, 638), "Enter  Start      Left / Right  Move      Space  Fire      P  Pause      R  Restart", 21, INK)
