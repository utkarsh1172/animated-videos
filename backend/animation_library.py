"""Small, deterministic cutout-rig motion library; angles are in radians.

These are initial joint curves for integration testing, not polished animation.
They do not generate media and require separately approved layered artwork.
"""

from __future__ import annotations

import math

SUPPORTED_ACTIONS = ("idle", "walk", "crouch", "stand", "pour_water", "wave")
SUPPORTED_EXPRESSIONS = ("neutral", "happy", "concerned", "curious", "surprised", "laughing", "sad", "worried",
                         "crying", "angry", "scared", "excited", "confused", "determined")


def smoothstep(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return value * value * (3 - 2 * value)


def sample_pose(action: str, elapsed: float, duration: float) -> dict:
    if action not in SUPPORTED_ACTIONS or duration <= 0 or not math.isfinite(elapsed) or not math.isfinite(duration):
        raise ValueError("Unsupported action or invalid animation time.")
    t = min(max(elapsed, 0.0), duration)
    phase = 2 * math.pi * 1.35 * t
    envelope = smoothstep(min(t / 0.2, (duration - t) / 0.2, 1.0)) if action in {"walk", "wave"} else 1.0
    pose = {"head": 0.0, "torso": 0.0, "left_upper_arm": 0.0, "left_forearm": 0.0,
            "right_upper_arm": 0.0, "right_forearm": 0.0, "left_upper_leg": 0.0,
            "left_lower_leg": 0.0, "right_upper_leg": 0.0, "right_lower_leg": 0.0, "body_y": 0.0}
    if action == "walk":
        cycle = math.sin(phase) * envelope
        pose.update(left_upper_leg=0.38 * cycle, right_upper_leg=-0.38 * cycle,
                    left_lower_leg=0.32 * max(0, -cycle), right_lower_leg=0.32 * max(0, cycle),
                    left_upper_arm=-0.25 * cycle, right_upper_arm=0.25 * cycle,
                    torso=0.025 * cycle, head=-0.02 * cycle,
                    body_y=-0.018 * abs(math.sin(phase)) * envelope)
    elif action in {"crouch", "stand"}:
        amount = smoothstep(t / duration)
        if action == "stand":
            amount = 1 - amount
        pose.update(body_y=0.13 * amount, torso=0.12 * amount,
                    left_upper_leg=-0.55 * amount, left_lower_leg=0.80 * amount,
                    right_upper_leg=-0.50 * amount, right_lower_leg=0.75 * amount)
    elif action == "pour_water":
        amount = smoothstep(min(t / 0.6, (duration - t) / 0.6, 1.0))
        pose.update(right_upper_arm=-0.85 * amount, right_forearm=-0.55 * amount,
                    torso=0.08 * amount, head=0.08 * amount)
    elif action == "wave":
        pose.update(right_upper_arm=-1.6 * envelope,
                    right_forearm=(-0.35 + 0.3 * math.sin(phase * 1.5)) * envelope,
                    head=0.04 * math.sin(phase * 0.4) * envelope)
    else:
        pose["body_y"] = -0.004 * (1 + math.sin(2 * math.pi * 0.25 * t))
    return pose


def blink_amount(seconds: float) -> float:
    """One short deterministic blink approximately every four seconds."""
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid facial animation time.")
    phase = (seconds + 0.7) % 4.0
    return max(0.0, 1.0 - abs(phase - 2.0) / 0.10)
