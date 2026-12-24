extends Node2D

# Plays validated, data-only local shot plans with supplied transparent art.
# This first cutout renderer is intentionally limited; it is not an IK solver.
const PARENTS := {
    "torso": "", "head": "torso",
    "left_upper_arm": "torso", "left_forearm": "left_upper_arm", "left_hand": "left_forearm",
    "right_upper_arm": "torso", "right_forearm": "right_upper_arm", "right_hand": "right_forearm",
    "left_upper_leg": "torso", "left_lower_leg": "left_upper_leg", "left_foot": "left_lower_leg",
    "right_upper_leg": "torso", "right_lower_leg": "right_upper_leg", "right_foot": "right_lower_leg",
    "left_eye": "head", "right_eye": "head", "left_eyelid": "head", "right_eyelid": "head",
    "mouth_neutral": "head", "mouth_happy": "head", "mouth_concerned": "head",
    "mouth_curious": "head", "mouth_surprised": "head",
    "mouth_laughing": "head", "mouth_sad": "head", "mouth_worried": "head", "mouth_crying": "head",
    "mouth_angry": "head", "mouth_scared": "head", "mouth_excited": "head",
    "mouth_confused": "head", "mouth_determined": "head", "mouth_speaking": "head",
    "prop_cup": "right_hand", "prop_windmill": "right_hand",
    "prop_windmill_wheel": "prop_windmill", "prop_water": "prop_cup"
}
const ORDER := [
    "left_upper_leg", "left_lower_leg", "left_foot", "right_upper_leg", "right_lower_leg", "right_foot",
    "left_upper_arm", "left_forearm", "left_hand", "torso", "right_upper_arm", "right_forearm", "right_hand",
    "head", "left_eye", "right_eye", "left_eyelid", "right_eyelid",
    "mouth_neutral", "mouth_happy", "mouth_concerned", "mouth_curious", "mouth_surprised",
    "mouth_laughing", "mouth_sad", "mouth_worried", "mouth_crying", "mouth_angry", "mouth_scared",
    "mouth_excited", "mouth_confused", "mouth_determined", "mouth_speaking",
    "prop_cup", "prop_windmill", "prop_windmill_wheel", "prop_water"
]
const BONE_NAMES := [
    "torso", "head", "left_upper_arm", "left_forearm", "left_hand", "right_upper_arm", "right_forearm",
    "right_hand", "left_upper_leg", "left_lower_leg", "left_foot", "right_upper_leg", "right_lower_leg", "right_foot"
]
var config: Dictionary
var manifest: Dictionary
var shot: Dictionary
var track: Dictionary
var skeleton: Skeleton2D
var camera: Camera2D
var bones := {}
var sprites := {}
var prop_nodes := {}
var scenery := {}
var actors := {}
var tick := 0
var fps := 24.0
var dimensions := Vector2(640, 360)
var character_scale := 1.0
var diagnostic_file: FileAccess

func _ready() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 1:
        push_error("A validated shot configuration is required.")
        get_tree().quit(2)
        return
    var file := FileAccess.open(args[0], FileAccess.READ)
    if file == null:
        push_error("Cannot read shot configuration.")
        get_tree().quit(2)
        return
    var parsed = JSON.parse_string(file.get_as_text())
    if not parsed is Dictionary:
        push_error("Invalid shot configuration.")
        get_tree().quit(2)
        return
    config = parsed
    if config.has("diagnostic_path"):
        diagnostic_file = FileAccess.open(config["diagnostic_path"], FileAccess.WRITE)
    manifest = config["rig"]
    shot = config["plan"]
    track = shot["characters"][0]
    fps = float(config["fps"])
    dimensions = Vector2(config["width"], config["height"])
    get_window().size = Vector2i(int(dimensions.x), int(dimensions.y))
    _build_scene()

func _load_texture(path: String) -> ImageTexture:
    var picture := Image.new()
    if picture.load(path) != OK:
        push_error("Could not load an approved artwork layer: " + path)
        get_tree().quit(2)
        return null
    return ImageTexture.create_from_image(picture)

func _pivot(name: String) -> Vector2:
    var values = manifest["layers"][name]["pivot"]
    return Vector2(float(values[0]), float(values[1]))

func _build_scene() -> void:
    var bg := Sprite2D.new()
    bg.texture = _load_texture(config["environment_path"])
    if bg.texture == null:
        return
    bg.centered = true
    bg.position = dimensions / 2
    var bg_size := bg.texture.get_size()
    var fill := maxf(dimensions.x / bg_size.x, dimensions.y / bg_size.y) * 1.20
    bg.scale = Vector2(fill, fill)
    bg.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
    bg.z_index = -20
    var tints := {
        "MORNING": Color(1.0, 0.99, 0.96), "AFTERNOON": Color(1.0, 0.97, 0.92),
        "HAPPY": Color(1.0, 1.0, 0.96), "EMOTIONAL": Color(1.0, 0.96, 0.94),
        "MYSTERY": Color(0.88, 0.94, 0.94), "NIGHT": Color(0.80, 0.84, 0.96),
        "ADVENTURE": Color(0.97, 1.0, 0.96)
    }
    bg.modulate = tints.get(shot["lighting"], Color.WHITE)
    add_child(bg)
    for layer_name in ["clouds", "leaves", "grass"]:
        if not config["environment_layers"].has(layer_name):
            continue
        var overlay := Sprite2D.new()
        overlay.texture = _load_texture(config["environment_layers"][layer_name])
        if overlay.texture == null:
            return
        overlay.centered = true
        overlay.position = dimensions / 2
        overlay.scale = Vector2(fill, fill)
        overlay.modulate = bg.modulate
        overlay.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
        overlay.z_index = -19
        add_child(overlay)
        scenery[layer_name] = overlay

    skeleton = Skeleton2D.new()
    skeleton.name = "CharacterSkeleton"
    add_child(skeleton)
    character_scale = dimensions.y * 0.62 / float(manifest["canvas_height"])
    skeleton.scale = Vector2.ONE * character_scale
    for name in BONE_NAMES:
        var bone := Bone2D.new()
        bone.name = name
        bone.set_autocalculate_length_and_angle(false)
        bone.set_length(10.0)
        var parent_name: String = PARENTS[name]
        if parent_name.is_empty():
            skeleton.add_child(bone)
            bone.position = Vector2.ZERO
        else:
            bones[parent_name].add_child(bone)
            bone.position = _pivot(name) - _pivot(parent_name)
        bone.rest = bone.transform
        bones[name] = bone

    for name in ORDER:
        if not manifest["layers"].has(name):
            continue
        var parent: Node2D
        if bones.has(name):
            parent = bones[name]
        elif name.begins_with("prop_"):
            var parent_name: String = PARENTS[name]
            parent = bones[parent_name] if bones.has(parent_name) else prop_nodes[parent_name]
            var pivot_node := Node2D.new()
            pivot_node.position = _pivot(name) - _pivot(parent_name)
            parent.add_child(pivot_node)
            prop_nodes[name] = pivot_node
            parent = pivot_node
        else:
            parent = bones["head"]
        var sprite := Sprite2D.new()
        sprite.texture = _load_texture(config["layer_paths"][name])
        if sprite.texture == null:
            return
        sprite.centered = false
        if bones.has(name):
            sprite.position = -_pivot(name)
        elif name.begins_with("prop_"):
            sprite.position = -_pivot(name)
        else:
            sprite.position = -_pivot("head")
        sprite.z_as_relative = false
        sprite.z_index = ORDER.find(name)
        sprite.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
        parent.add_child(sprite)
        sprites[name] = sprite

    for actor in shot["actors"]:
        var holder := Node2D.new()
        holder.name = "Supporting_" + actor["actor_id"]
        add_child(holder)
        var body := Sprite2D.new()
        body.texture = _load_texture(config["actor_paths"][actor["body_asset_id"]])
        if body.texture == null:
            return
        var size := body.texture.get_size()
        var factor := dimensions.y * float(actor["size"]) / size.y
        holder.scale = Vector2(-factor if actor["facing"] == "left" else factor, factor)
        body.centered = false
        body.position = -size / 2
        body.z_as_relative = false
        body.z_index = 40
        holder.add_child(body)
        var wing_nodes := {}
        for side in ["left", "right"]:
            var points = actor[side + "_wing_pivot"]
            var pivot := Vector2(float(points["x"]) * size.x, float(points["y"]) * size.y)
            var wing := Node2D.new()
            wing.position = pivot - size / 2
            holder.add_child(wing)
            var image := Sprite2D.new()
            image.texture = _load_texture(config["actor_paths"][actor[side + "_wing_asset_id"]])
            if image.texture == null:
                return
            image.centered = false
            image.position = -pivot
            image.z_as_relative = false
            image.z_index = 39 if side == "left" else 41
            wing.add_child(image)
            wing_nodes[side] = wing
        actors[actor["actor_id"]] = {"holder": holder, "body": body, "wings": wing_nodes}

    camera = Camera2D.new()
    camera.position = dimensions / 2
    add_child(camera)
    camera.make_current()

func _plant_walking_foot(side: String, local_t: float, action_duration: float, travel_x: float, envelope: float) -> void:
    # Two-bone IK keeps the stance foot near the ground while the torso travels.
    # This is an initial approximation and still needs visual review per rig.
    var hip := _pivot(side + "_upper_leg")
    var knee := _pivot(side + "_lower_leg")
    var ankle := _pivot(side + "_foot")
    var upper_rest := knee - hip
    var lower_rest := ankle - knee
    var upper_len := upper_rest.length()
    var lower_len := lower_rest.length()
    if upper_len < 1.0 or lower_len < 1.0:
        return
    var phase := fmod(local_t * 1.35 + (0.5 if side == "right" else 0.0), 1.0)
    var speed := travel_x * dimensions.x / action_duration / character_scale
    var stride := speed * (0.5 / 1.35) * envelope
    var shift_x := 0.0
    var lift := 0.0
    if phase < 0.5:
        shift_x = stride * (0.5 - phase * 2.0)
    else:
        var swing := (phase - 0.5) * 2.0
        shift_x = stride * (-0.5 + swing)
        lift = maxf(3.0, minf(upper_len, lower_len) * 0.16) * sin(PI * swing) * envelope
    var bob := float(manifest["canvas_height"]) * 0.018 * absf(sin(TAU * 1.35 * local_t)) * envelope
    var target := ankle - hip + Vector2(shift_x, bob - lift)
    var reach := clampf(target.length(), 0.001, upper_len + lower_len - 0.001)
    var bend := PI - acos(clampf((upper_len * upper_len + lower_len * lower_len - reach * reach) /
                                 (2.0 * upper_len * lower_len), -1.0, 1.0))
    var rest_upper_angle := atan2(-upper_rest.x, upper_rest.y)
    var rest_lower_angle := atan2(-lower_rest.x, lower_rest.y)
    var bend_sign := -1.0 if wrapf(rest_lower_angle - rest_upper_angle, -PI, PI) < -0.03 else 1.0
    bend *= bend_sign
    var direction := atan2(-target.x, target.y)
    var upper_angle := direction - atan2(lower_len * sin(bend), upper_len + lower_len * cos(bend))
    var upper_rotation := wrapf(upper_angle - rest_upper_angle, -PI, PI)
    var lower_rotation := wrapf(upper_angle + bend - rest_lower_angle - upper_rotation, -PI, PI)
    bones[side + "_upper_leg"].rotation = upper_rotation * envelope
    bones[side + "_lower_leg"].rotation = lower_rotation * envelope
    bones[side + "_foot"].rotation = -(upper_rotation + lower_rotation) * envelope

func _process(_delta: float) -> void:
    if skeleton == null or camera == null:
        return
    var t := float(tick) / fps
    var mouth_open_now := false
    tick += 1
    if tick % 12 == 0 and config.has("progress_path"):
        var progress := FileAccess.open(config["progress_path"], FileAccess.WRITE)
        if progress != null:
            progress.store_string(str(tick))
            progress.close()
    var actions: Array = track["actions"]
    var travel := 0.0
    var crouch := 0.0
    var active := ""
    var local_t := 0.0
    var action_duration := 1.0
    for action in actions:
        var start := float(action["start"])
        var finish := float(action["end"])
        if t >= finish:
            if action["animation"] == "walk":
                travel += float(action["travel_x"])
            elif action["animation"] == "crouch":
                crouch = 1.0
            elif action["animation"] == "stand":
                crouch = 0.0
            continue
        if t >= start:
            active = action["animation"]
            local_t = t - start
            action_duration = finish - start
            var progress := clampf(local_t / action_duration, 0.0, 1.0)
            if active == "walk":
                travel += float(action["travel_x"]) * progress
            elif active == "crouch":
                crouch = smoothstep(0.0, 1.0, progress)
            elif active == "stand":
                crouch = 1.0 - smoothstep(0.0, 1.0, progress)
        break
    var torso_pivot := _pivot("torso")
    skeleton.position = Vector2((float(track["position"]["x"]) + travel) * dimensions.x,
        float(track["position"]["y"]) * dimensions.y - (float(manifest["canvas_height"]) - torso_pivot.y) * character_scale)
    skeleton.position.y += crouch * float(manifest["canvas_height"]) * 0.11 * character_scale
    for name in BONE_NAMES:
        bones[name].rotation = 0.0
    bones["torso"].rotation = 0.12 * crouch
    bones["left_upper_leg"].rotation = -0.55 * crouch
    bones["right_upper_leg"].rotation = -0.50 * crouch
    bones["left_lower_leg"].rotation = 0.80 * crouch
    bones["right_lower_leg"].rotation = 0.75 * crouch
    var envelope := smoothstep(0.0, 0.2, minf(local_t, action_duration - local_t))
    if active == "walk":
        var cycle := sin(TAU * 1.35 * local_t) * envelope
        var movement := 0.0
        for action in actions:
            if t >= float(action["start"]) and t < float(action["end"]) and action["animation"] == "walk":
                movement = float(action["travel_x"])
                break
        _plant_walking_foot("left", local_t, action_duration, movement, envelope)
        _plant_walking_foot("right", local_t, action_duration, movement, envelope)
        bones["left_upper_arm"].rotation = -0.25 * cycle
        bones["right_upper_arm"].rotation = 0.25 * cycle
        bones["head"].rotation = -0.02 * cycle
        skeleton.position.y -= float(manifest["canvas_height"]) * 0.018 * absf(cycle) * character_scale
    elif active == "pour_water":
        var pour := smoothstep(0.0, 0.6, minf(local_t, action_duration - local_t))
        bones["right_upper_arm"].rotation = -0.85 * pour
        bones["right_forearm"].rotation = -0.55 * pour
    elif active == "wave":
        bones["right_upper_arm"].rotation = -1.6 * envelope
        bones["right_forearm"].rotation = (-0.35 + 0.3 * sin(TAU * 2.0 * local_t)) * envelope
    else:
        bones["head"].rotation = 0.025 * sin(TAU * 0.25 * t)

    var expression := "neutral"
    for emotion in track["emotions"]:
        if float(emotion["time"]) <= t:
            expression = emotion["expression"]
    for name in ["neutral", "happy", "concerned", "curious", "surprised", "laughing", "sad", "worried",
                 "crying", "angry", "scared", "excited", "confused", "determined"]:
        if sprites.has("mouth_" + name):
            sprites["mouth_" + name].visible = name == expression
    if sprites.has("mouth_speaking"):
        var open_mouth := false
        if shot["mouth_cues"].size() > 0:
            for cue in shot["mouth_cues"]:
                if t >= float(cue["start"]) and t < float(cue["end"]):
                    open_mouth = true
                    break
        elif config.has("lip_sync"):
            var relative_frame := int(floor((t - float(config["lip_sync"]["offset"])) * fps))
            var frames: Array = config["lip_sync"]["open_frames"]
            if relative_frame >= 0 and relative_frame < frames.size():
                open_mouth = bool(frames[relative_frame])
        sprites["mouth_speaking"].visible = open_mouth
        mouth_open_now = open_mouth
        if open_mouth:
            sprites["mouth_" + expression].visible = false
    var blink := maxf(0.0, 1.0 - absf(fmod(t + 0.7, 4.0) - 2.0) / 0.1)
    for side in ["left", "right"]:
        sprites[side + "_eye"].visible = blink < 0.5
        sprites[side + "_eyelid"].visible = blink >= 0.5
    for prop in ["cup", "windmill", "windmill_wheel", "water"]:
        if sprites.has("prop_" + prop):
            sprites["prop_" + prop].visible = false
    for interaction in shot["object_interactions"]:
        if t >= float(interaction["start"]) and t < float(interaction["end"]):
            var prop: String = interaction["prop"]
            if sprites.has("prop_" + prop):
                sprites["prop_" + prop].visible = true
            if prop == "windmill" and sprites.has("prop_windmill_wheel"):
                sprites["prop_windmill_wheel"].visible = true
                prop_nodes["prop_windmill_wheel"].rotation = TAU * 0.8 * t
            if interaction["action"] == "pour" and sprites.has("prop_water"):
                sprites["prop_water"].visible = true

    var camera_mode: String = shot["camera"]["movement"]
    if scenery.has("leaves"):
        scenery["leaves"].rotation = 0.006 * sin(TAU * 0.28 * t)
    if scenery.has("grass"):
        scenery["grass"].rotation = 0.004 * sin(TAU * 0.35 * t + 0.6)
    if scenery.has("clouds"):
        scenery["clouds"].position.x = dimensions.x / 2 + dimensions.x * 0.012 * sin(TAU * 0.035 * t)
    for actor in shot["actors"]:
        var place := Vector2(float(actor["position"]["x"]), float(actor["position"]["y"]))
        var state := "idle"
        var actor_time := 0.0
        for action in actor["actions"]:
            var start := float(action["start"])
            var finish := float(action["end"])
            if t >= finish:
                if action["animation"] == "fly":
                    place = Vector2(float(action["destination"]["x"]), float(action["destination"]["y"]))
                continue
            if t >= start:
                state = action["animation"]
                actor_time = t - start
                if state == "fly":
                    var destination := Vector2(float(action["destination"]["x"]), float(action["destination"]["y"]))
                    var progress := smoothstep(0.0, 1.0, actor_time / (finish - start))
                    place = place.lerp(destination, progress)
            break
        var runtime: Dictionary = actors[actor["actor_id"]]
        runtime["holder"].position = Vector2(place.x * dimensions.x, place.y * dimensions.y)
        runtime["body"].rotation = 0.18 * maxf(0.0, sin(TAU * 1.0 * actor_time)) if state == "drink" else 0.0
        var flap := 0.55 * sin(TAU * 4.0 * actor_time) if state == "fly" else 0.0
        runtime["wings"]["left"].rotation = flap
        runtime["wings"]["right"].rotation = -flap
    if camera_mode == "side_tracking":
        camera.position.x = dimensions.x / 2 + travel * dimensions.x * 0.5
    elif camera_mode == "dolly_in":
        camera.zoom = Vector2.ONE * (1.0 + 0.08 * smoothstep(0.0, float(shot["duration_seconds"]), t))
    elif camera_mode == "dolly_out":
        camera.zoom = Vector2.ONE * (1.08 - 0.08 * smoothstep(0.0, float(shot["duration_seconds"]), t))
    if diagnostic_file != null:
        var left: Vector2 = bones["left_foot"].global_position
        var right: Vector2 = bones["right_foot"].global_position
        diagnostic_file.store_line("%f,%f,%f,%f,%f,%d" % [t, left.x, left.y, right.x, right.y, int(mouth_open_now)])
