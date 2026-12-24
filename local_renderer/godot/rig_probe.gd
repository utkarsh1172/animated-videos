extends Node2D

# Diagnostic geometry only: this is not Monu, approved artwork, or a
# production renderer. It exercises a Bone2D hierarchy and an attached prop.
const FPS := 24.0
var frame_number := 0
var mode := "walk"
var skeleton: Skeleton2D
var bones := {}
var eyelids := []
var cup: Node2D

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0 and args[0] == "interaction":
		mode = "interaction"
	polygon(self, [Vector2(0, 0), Vector2(320, 0), Vector2(320, 180), Vector2(0, 180)], Color("eee9d8"), -10)
	polygon(self, [Vector2(0, 145), Vector2(320, 145), Vector2(320, 180), Vector2(0, 180)], Color("9eaa8c"), -9)
	skeleton = Skeleton2D.new()
	skeleton.name = "NeutralTestSkeleton"
	add_child(skeleton)
	skeleton.position = Vector2(75, 83)
	var torso := bone(skeleton, "torso", Vector2.ZERO)
	polygon(torso, [Vector2(-13, 0), Vector2(13, 0), Vector2(10, 33), Vector2(-10, 33)], Color("8a756c"), 0)
	var head := bone(torso, "head", Vector2(0, -10))
	ellipse(head, Vector2(0, -7), Vector2(12, 14), Color("bca895"), 1)
	for x in [-4.5, 4.5]:
		var lid := Node2D.new()
		head.add_child(lid)
		lid.position = Vector2(x, -9)
		ellipse(lid, Vector2.ZERO, Vector2(2, 2.5), Color("3d3c3b"), 2)
		eyelids.append(lid)
	for side in ["left", "right"]:
		var sign_value := -1 if side == "left" else 1
		var upper_arm := bone(torso, side + "_upper_arm", Vector2(sign_value * 11, 4))
		polygon(upper_arm, [Vector2(-3, 0), Vector2(3, 0), Vector2(3, 18), Vector2(-3, 18)], Color("81716b"), 1)
		var forearm := bone(upper_arm, side + "_forearm", Vector2(0, 18))
		polygon(forearm, [Vector2(-2.5, 0), Vector2(2.5, 0), Vector2(2.5, 16), Vector2(-2.5, 16)], Color("bca895"), 1)
		ellipse(forearm, Vector2(0, 17), Vector2(3, 3), Color("bca895"), 2)
		if side == "right":
			cup = Node2D.new()
			cup.position = Vector2(4, 18)
			forearm.add_child(cup)
			polygon(cup, [Vector2(-3, 0), Vector2(3, 0), Vector2(2, 7), Vector2(-2, 7)], Color("725f57"), 3)
			cup.visible = mode == "interaction"
		var upper_leg := bone(torso, side + "_upper_leg", Vector2(sign_value * 6, 30))
		polygon(upper_leg, [Vector2(-4, 0), Vector2(4, 0), Vector2(3, 20), Vector2(-3, 20)], Color("706d69"), -1)
		var lower_leg := bone(upper_leg, side + "_lower_leg", Vector2(0, 20))
		polygon(lower_leg, [Vector2(-3, 0), Vector2(3, 0), Vector2(3, 17), Vector2(-3, 17)], Color("706d69"), -1)
		polygon(lower_leg, [Vector2(-3, 16), Vector2(8, 16), Vector2(8, 20), Vector2(-3, 20)], Color("55524e"), 0)

func bone(parent: Node, identity: String, at: Vector2) -> Bone2D:
	var result := Bone2D.new()
	result.name = identity
	result.set_autocalculate_length_and_angle(false)
	result.set_length(18.0)
	parent.add_child(result)
	result.position = at
	result.rest = result.transform
	bones[identity] = result
	return result

func polygon(parent: Node, points: Array, color: Color, depth: int) -> void:
	var shape := Polygon2D.new()
	shape.polygon = PackedVector2Array(points)
	shape.color = color
	shape.z_index = depth
	parent.add_child(shape)

func ellipse(parent: Node, center: Vector2, radius: Vector2, color: Color, depth: int) -> void:
	var points := []
	for i in range(20):
		var angle := TAU * i / 20.0
		points.append(center + Vector2(cos(angle) * radius.x, sin(angle) * radius.y))
	polygon(parent, points, color, depth)

func _process(_delta: float) -> void:
	frame_number += 1
	var seconds := frame_number / FPS
	var blink := maxf(0.0, 1.0 - absf(fmod(seconds + 0.7, 4.0) - 2.0) / 0.1)
	for lid in eyelids:
		lid.scale.y = maxf(0.08, 1.0 - blink)
	if mode == "walk":
		var phase := sin(TAU * 1.35 * seconds)
		var envelope := smoothstep(0.0, 0.2, minf(seconds, 5.0 - seconds))
		skeleton.position = Vector2(75 + 120 * minf(seconds / 5.0, 1.0), 83 - 2.0 * absf(phase))
		bones["left_upper_leg"].rotation = 0.38 * phase * envelope
		bones["right_upper_leg"].rotation = -0.38 * phase * envelope
		bones["left_lower_leg"].rotation = 0.32 * maxf(0.0, -phase) * envelope
		bones["right_lower_leg"].rotation = 0.32 * maxf(0.0, phase) * envelope
		bones["left_upper_arm"].rotation = -0.25 * phase * envelope
		bones["right_upper_arm"].rotation = 0.25 * phase * envelope
		bones["head"].rotation = -0.02 * phase * envelope
	else:
		var crouch := smoothstep(0.0, 1.0, seconds) * (1.0 - smoothstep(4.0, 5.0, seconds))
		var pour := smoothstep(1.3, 2.2, seconds) * (1.0 - smoothstep(3.5, 4.2, seconds))
		skeleton.position = Vector2(160, 83 + 15 * crouch)
		bones["left_upper_leg"].rotation = -0.55 * crouch
		bones["right_upper_leg"].rotation = -0.50 * crouch
		bones["left_lower_leg"].rotation = 0.8 * crouch
		bones["right_lower_leg"].rotation = 0.75 * crouch
		bones["torso"].rotation = 0.12 * crouch
		bones["right_upper_arm"].rotation = -0.85 * pour
		bones["right_forearm"].rotation = -0.55 * pour
