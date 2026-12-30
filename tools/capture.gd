extends RefCounted

const Tape := preload("res://tools/tape.gd")


static func take(tree: SceneTree, frames: int, interval: int, state: Callable, tape: Tape = null) -> Variant:
	var id := "%d-%d" % [OS.get_process_id(), Time.get_ticks_usec()]
	var folder := ProjectSettings.globalize_path("res://builds/captures/" + id)
	if DirAccess.make_dir_recursive_absolute(folder) != OK:
		return "ERROR: 无法创建采集目录"
	var count := ceili(float(frames) / interval)
	var columns := mini(4, count)
	var width := 360
	var height := roundi(width * float(tree.root.size.y) / tree.root.size.x)
	var sheet := Image.create_empty(width * columns, height * ceili(float(count) / columns), false, Image.FORMAT_RGB8)
	var samples := []
	for i: int in frames:
		if i % interval == 0:
			var sample_frame := tape.request_sample() if tape else -1
			await RenderingServer.frame_post_draw
			var snapshot: Dictionary = state.call().duplicate(true)
			if tape:
				snapshot.frame = sample_frame
			var image := tree.root.get_texture().get_image()
			var name := "frame_%03d.png" % i
			if image.save_png(folder + "/" + name) != OK:
				return "ERROR: 截图保存失败"
			var index := samples.size()
			samples.append({"offset": i, "file": name, "state": snapshot})
			image.convert(Image.FORMAT_RGB8)
			image.resize(width, height, Image.INTERPOLATE_BILINEAR)
			var pos := Vector2i(index % columns, floori(float(index) / columns))
			sheet.blit_rect(image, Rect2i(Vector2i.ZERO, image.get_size()), pos * image.get_size())
		await tree.process_frame
	var manifest := folder + "/manifest.json"
	var file := FileAccess.open(manifest, FileAccess.WRITE)
	if not file or sheet.save_png(folder + "/sheet.png") != OK:
		return "ERROR: 采集清单或拼图保存失败"
	file.store_string(JSON.stringify({"frames": frames, "interval": interval, "samples": samples}, "  "))
	file.close()
	return {"manifest": manifest, "sheet": folder + "/sheet.png", "count": samples.size()}
