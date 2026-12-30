extends SceneTree


func _initialize() -> void:
	var scene: PackedScene = load(ProjectSettings.get_setting("application/run/main_scene"))
	if not scene or not scene.can_instantiate():
		push_error("主场景无法实例化")
		quit(1)
		return
	var instance := scene.instantiate()
	var valid := instance is Node2D and instance.get_script() != null
	instance.free()
	if not valid:
		push_error("主场景须为绑定脚本的 Node2D")
		quit(1)
		return
	var icon: Texture2D = load(ProjectSettings.get_setting("application/config/icon"))
	if not icon or icon.get_width() != icon.get_height() or icon.get_width() < 192:
		push_error("项目图标须为至少 192px 的正方形纹理")
		quit(1)
		return
	quit(0 if _check_art("res://assets") else 1)


func _check_art(folder: String) -> bool:
	var names := RegEx.create_from_string("^[a-z][a-z0-9_]*\\.(png|webp|svg|jpg|jpeg)$")
	for file: String in DirAccess.get_files_at(folder):
		if file.get_extension().to_lower() not in ["png", "webp", "svg", "jpg", "jpeg"]:
			continue
		var path := folder.path_join(file)
		if not names.search(file) or not FileAccess.file_exists(path + ".import"):
			push_error("请使用小写下划线命名并完成 Godot 导入：" + path)
			return false
		var texture := load(path) as Texture2D
		if not texture or texture.get_width() <= 0 or texture.get_height() <= 0:
			push_error("纹理无法读取：" + path)
			return false
	for subdir: String in DirAccess.get_directories_at(folder):
		if not _check_art(folder.path_join(subdir)):
			return false
	return true
