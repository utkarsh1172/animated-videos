extends Node2D

# Neutral internal test geometry, not Monu artwork or a production scene.
var frame_number: int = 0

func _process(_delta: float) -> void:
	frame_number += 1
	queue_redraw()

func _draw() -> void:
	draw_rect(Rect2(0, 0, 320, 180), Color("f4edda"))
	draw_rect(Rect2(0, 145, 320, 35), Color("aab681"))
	draw_circle(Vector2(36 + frame_number * 2, 100), 12, Color("ba8048"))
