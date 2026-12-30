extends SceneTree

# 从最终 PNG 检查关键区域，避免节点存在但被遮住或画到屏幕外。
func _initialize() -> void:
	var targets: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://builds/reports/targets.json"))
	if targets.is_empty():
		push_error("缺少目标道路截图")
		quit(1)
		return
	for path: String in targets:
		var image := Image.load_from_file(path)
		if not image or image.is_empty():
			push_error("无法读取目标截图：" + path)
			quit(1)
			return
		var lanes := target_lanes(image)
		var expected := int(targets[path])
		if lanes != [expected]:
			push_error("目标道路不一致：逻辑 %d，画面 %s，截图 %s" % [expected, lanes, path])
			quit(1)
			return
	for size: Vector2i in [Vector2i(1280, 720), Vector2i(960, 600), Vector2i(960, 720), Vector2i(1600, 720)]:
		var path := "res://builds/reports/arena_%dx%d.png" % [size.x, size.y]
		var image := Image.load_from_file(ProjectSettings.globalize_path(path))
		if not image or image.get_size() != size or not _visible(image):
			push_error("视觉检查失败：" + path)
			quit(1)
			return
	var base := Image.load_from_file(ProjectSettings.globalize_path("res://builds/reports/arena_1280x720.png"))
	var hit := Image.load_from_file(ProjectSettings.globalize_path("res://builds/reports/arena_damaged.png"))
	var score_area := Rect2i(1028, 48, 165, 48)
	if not hit or hit.get_size() != base.get_size() or not _hull(hit, 2) or \
			hit.get_region(score_area).get_data() == base.get_region(score_area).get_data():
		push_error("扣血后生命条或得分画面未更新")
		quit(1)
		return
	quit()


# 独立扫描三条道路，避免只检查预期道路而漏掉重复绘制。按逻辑坐标采样以兼容 expand。
static func target_lanes(image: Image) -> Array[int]:
	var scale := minf(image.get_width() / 1280.0, image.get_height() / 720.0)
	var origin := (Vector2(image.get_size()) - Vector2(1280, 720) * scale) / 2
	var lanes: Array[int] = []
	for lane: int in 3:
		var left := 120 + 360 * lane
		var coral := 0
		for y: int in range(166, 556, 4):
			for x: int in range(left, left + 320, 4):
				var pixel := image.get_pixelv(Vector2i(origin + Vector2(x, y) * scale))
				if pixel.r > 0.9 and absf(pixel.g - 0.47) < 0.1 and absf(pixel.b - 0.36) < 0.1:
					coral += 1
		# 目标圆环约覆盖 115 个采样点，阈值容忍抗锯齿边缘但排除零星噪声。
		if coral >= 50:
			lanes.append(lane)
	return lanes


func _hull(image: Image, hp: int) -> bool:
	var scale := minf(image.get_width() / 1280.0, image.get_height() / 720.0)
	var origin := (Vector2(image.get_size()) - Vector2(1280, 720) * scale) / 2
	for i: int in 3:
		var color := image.get_pixelv(Vector2i(origin + Vector2(834 + 36 * i, 70) * scale))
		if (color.g > 0.8 and color.r < 0.55 and color.b > 0.5) != (i < hp):
			return false
	return true


func _visible(image: Image) -> bool:
	var scale := minf(image.get_width() / 1280.0, image.get_height() / 720.0)
	var origin := (Vector2(image.get_size()) - Vector2(1280, 720) * scale) / 2
	var color := image.get_pixelv(Vector2i(origin + Vector2(640, 490) * scale))
	if not _hull(image, 3) or color.g < 0.8 or color.r > 0.55 or color.b < 0.5:
		push_error("生命条或玩家不可见")
		return false
	var areas := [Rect2i(80, 42, 300, 48), Rect2i(1028, 48, 165, 48), Rect2i(370, 610, 730, 42)]
	for area: Rect2i in areas:
		var bright := 0
		for y: int in range(area.position.y, area.end.y, 2):
			for x: int in range(area.position.x, area.end.x, 2):
				if image.get_pixelv(Vector2i(origin + Vector2(x, y) * scale)).get_luminance() > 0.65:
					bright += 1
		if bright < 60:
			push_error("标题、计分或操作提示不可见：%s" % area)
			return false
	return true
