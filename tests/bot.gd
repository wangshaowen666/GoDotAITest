extends SceneTree

const Inputs := preload("res://tools/inputs.gd")
const Arena := preload("res://tests/arena.tscn")
const MAX_FRAMES := 660
const ACTIONS := [KEY_LEFT, KEY_RIGHT, KEY_SPACE]
const STRATEGY_PARAMS := {
	"perfect": {"action_interval_frames": 3},
	"random": {"min_interval": 2, "max_interval": 36},
	"stress": {"restart_frames": 6, "burst": 16},
	"human": {"reaction_frames": 15, "mistake_probability": 0.15, "action_interval_frames": 8}
}
var params: Dictionary
var strategy := "perfect"
var rng := RandomNumberGenerator.new()
var arena: Control
var violation := ""
var next_frame := 0
var previous_target := -1


func _initialize() -> void:
	_run.call_deferred()


func _choose(state: Dictionary) -> Key:
	var diff: int = state.target - state.player.lane
	if diff < 0:
		return KEY_LEFT
	if diff > 0:
		return KEY_RIGHT
	return KEY_SPACE


func _validate() -> void:
	var s: Dictionary = arena.lab_state()
	if s.player.lane < 0 or s.player.lane > 2 or s.player.hp < 0 or s.player.hp > 3:
		violation = "道路或生命值越界"
	elif s.score < 0 or s.score > 5 or (s.phase == "won") != (s.score == 5):
		violation = "分数与胜利状态不一致"
	elif (s.phase == "lost") != (s.player.hp == 0):
		violation = "生命与失败状态不一致"


func _tap(code: Key) -> void:
	var before: Dictionary = arena.lab_state()
	Inputs.key(root, code, true)
	Inputs.key(root, code, false)
	_validate()
	var after: Dictionary = arena.lab_state()
	if code == KEY_R:
		if after.phase != "playing" or after.score != 0 or after.player.hp != 3 or after.player.lane != 1:
			violation = "重开未重置"
	elif before.phase == "paused" and code != KEY_P and after != before:
		violation = "暂停期间接受操作"
	elif code == KEY_SPACE and before.phase == "playing":
		if after.score != before.score + int(before.target == before.player.lane):
			violation = "射击结果错误"


func _play_frame(frame: int) -> void:
	var state: Dictionary = arena.lab_state()
	match strategy:
		"perfect":
			if frame % int(params.action_interval_frames) == 0:
				_tap(_choose(state))
		"random":
			if frame >= next_frame:
				_tap(ACTIONS[rng.randi_range(0, 2)])
				next_frame = frame + rng.randi_range(params.min_interval, params.max_interval)
		"human":
			if state.target != previous_target:
				previous_target = state.target
				next_frame = frame + params.reaction_frames
			if frame >= next_frame:
				var code := _choose(state)
				if rng.randf() < params.mistake_probability:
					code = ACTIONS[rng.randi_range(0, 2)]
				_tap(code)
				next_frame = frame + params.action_interval_frames
		"stress":
			if frame < params.restart_frames:
				for key: Key in [KEY_P, KEY_LEFT, KEY_SPACE, KEY_P, KEY_RIGHT, KEY_R]:
					_tap(key)
			else:
				for i: int in int(params.burst):
					_tap(ACTIONS[rng.randi_range(0, 2)])
					if arena.lab_state().phase != "playing" or not violation.is_empty():
						break


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 2:
		push_error("需要起始种子和局数")
		quit(1)
		return
	if args.size() == 3:
		strategy = args[2]
	if not STRATEGY_PARAMS.has(strategy):
		push_error("未知策略")
		quit(1)
		return
	params = STRATEGY_PARAMS[strategy]
	var first := args[0].to_int()
	var runs := args[1].to_int()
	var failures := 0
	var base := get_node_count()
	var orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	for i: int in runs:
		# 生成操作不能消耗关卡刷怪使用的全局随机流。
		seed(first + i)
		rng.seed = (first + i) ^ 0x5EED
		next_frame = 0
		previous_target = -1
		violation = ""
		arena = Arena.instantiate()
		root.add_child(arena)
		await process_frame
		var start := Time.get_ticks_usec()
		_tap(KEY_ENTER)
		var frames := 0
		while arena.lab_state().phase == "playing" and frames < MAX_FRAMES and violation.is_empty():
			_play_frame(frames)
			await process_frame
			_validate()
			frames += 1
		var row: Dictionary = arena.lab_state()
		row.merge({"seed": first + i, "strategy_seed": rng.seed, "frames": frames,
			"violation": violation, "wall_us": Time.get_ticks_usec() - start})
		arena.queue_free()
		await process_frame
		row.node_delta = get_node_count() - base
		row.orphan_delta = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - orphans
		row.failed = row.phase not in ["won", "lost"] or (strategy == "perfect" and row.phase != "won") \
			or not violation.is_empty() or row.node_delta != 0 or row.orphan_delta != 0
		print("ROUND ", JSON.stringify(row))
		if row.failed:
			failures += 1
	print("PARAMS ", JSON.stringify(params.merged({"max_frames": MAX_FRAMES})))
	print("BOT END: ", runs, " rounds, ", failures, " failures")
	quit(1 if failures else 0)
