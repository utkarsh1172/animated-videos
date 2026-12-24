# Layered character rig format, version 1

This is a **cutout animation prototype**. It does not create artwork. Draw the
rig from the character sheet you have approved, then review the assembled
preview and every separate layer in Character Studio before approving the rig.
One ZIP represents one facing direction. The character sheet, rig, and
environment must all be approved before the app will render.

The ZIP must contain a UTF-8 `manifest.json` and only the PNG files it names.
Each PNG must be RGBA with transparency and exactly the same canvas dimensions,
between 64 and 2048 pixels per side. Position every part in its neutral
full-body pose on that shared canvas. Avoid empty layers. The total ZIP limit is
30 MiB; the unpacked limit is 64 MiB. No scripts or external paths are allowed.

Each pivot is an `[x, y]` pixel position on the shared canvas. Use the actual
joint location: torso at the neck/upper torso, head at the neck, upper arms at
the shoulders, forearms at the elbows, hands at the wrists, upper legs at the
hips, lower legs at the knees, and feet at the ankles. Face layers should align
with the head. Layers rotate with their parent joint. Props attach to the right
hand; their pivots and artwork must line up with the grip in the neutral pose.

Required layer names:

```text
torso, head,
left_upper_arm, left_forearm, left_hand,
right_upper_arm, right_forearm, right_hand,
left_upper_leg, left_lower_leg, left_foot,
right_upper_leg, right_lower_leg, right_foot,
left_eye, right_eye, left_eyelid, right_eyelid,
mouth_neutral, mouth_happy, mouth_concerned, mouth_curious, mouth_surprised
```

Optional face layers are `mouth_laughing`, `mouth_sad`, `mouth_worried`,
`mouth_crying`, `mouth_angry`, `mouth_scared`, `mouth_excited`,
`mouth_confused`, and `mouth_determined`. Any expression used in a plan
requires its corresponding layer. Put hair in the head layer for this version.
Eyelid layers show the closed eyes during a blink. A speaking shot also needs
an optional `mouth_speaking` layer; the app can switch it using dialogue
loudness or manually edited mouth intervals. This is approximate, not
phoneme-aligned lip sync.

Optional prop layers are `prop_cup`, `prop_water`, `prop_windmill`, and
`prop_windmill_wheel`. A timed pour requires both cup and water layers. A
windmill requires a handle layer and a separate rotating wheel layer. These
layers are still aligned to the shared character canvas.

Example (the `layers` object is abbreviated; all required names must appear):

```json
{
  "version": 1,
  "canvas_width": 512,
  "canvas_height": 768,
  "facing": "right",
  "layers": {
    "torso": {"file": "torso.png", "pivot": [256, 300]},
    "head": {"file": "head.png", "pivot": [256, 285]}
  }
}
```

The plan's facing must match the rig. For scenery motion, upload and approve
separate transparent RGBA PNG leaves, grass or clouds layers in Character
Studio. Each must have exactly the same dimensions as the background image.
Choose them in Generate when the plan requests that movement. The prototype
gently moves each whole layer; it does not animate individual leaves or blades.
The sparrow uses separate approved transparent body and wing layers; its drinking
and wing flap are simple cutout motions. Full-body inverse kinematics and mesh
deformation are not yet implemented. The rendered shot is silent. Watch it for
identity, fit, joint movement, foot sliding, prop placement and composition
before approval.
