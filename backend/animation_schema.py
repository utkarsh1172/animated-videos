"""Strict data-only animation plans. No model-generated code is executed."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .animation_library import SUPPORTED_ACTIONS


class StrictData(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Position(StrictData):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class Action(StrictData):
    animation: Literal["idle", "walk", "crouch", "stand", "pour_water", "wave"]
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    travel_x: float = Field(default=0, ge=-1, le=1)

    @model_validator(mode="after")
    def valid_action(self):
        if self.animation not in SUPPORTED_ACTIONS or self.end <= self.start:
            raise ValueError("The action is unsupported or its time range is invalid.")
        if self.animation != "walk" and self.travel_x != 0:
            raise ValueError("Only walking can change position.")
        return self


class Expression(StrictData):
    time: float = Field(ge=0)
    expression: Literal["neutral", "happy", "concerned", "curious", "surprised", "laughing", "sad", "worried",
                        "crying", "angry", "scared", "excited", "confused", "determined"]


class CharacterTrack(StrictData):
    character_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_-]+$")
    position: Position
    facing: Literal["front", "left", "right"]
    actions: list[Action] = Field(min_length=1, max_length=30)
    emotions: list[Expression] = Field(default_factory=list, max_length=30)


class Camera(StrictData):
    movement: Literal["locked", "side_tracking", "dolly_in", "dolly_out"] = "locked"
    easing: Literal["smooth"] = "smooth"


class ObjectInteraction(StrictData):
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    prop: Literal["cup", "windmill"]
    action: Literal["hold", "pour"]
    character_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_-]+$")


class ActorAction(StrictData):
    animation: Literal["idle", "drink", "fly"]
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    destination: Position | None = None

    @model_validator(mode="after")
    def validate_action(self):
        if self.end <= self.start or (self.animation == "fly") != (self.destination is not None):
            raise ValueError("A flying action needs a destination and every action needs a valid time range.")
        return self


class ActorTrack(StrictData):
    actor_id: Literal["sparrow"]
    body_asset_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    left_wing_asset_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    right_wing_asset_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    position: Position
    left_wing_pivot: Position
    right_wing_pivot: Position
    size: float = Field(default=0.14, ge=0.03, le=0.4)
    facing: Literal["left", "right"] = "right"
    actions: list[ActorAction] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def distinct_layers(self):
        if len({self.body_asset_id, self.left_wing_asset_id, self.right_wing_asset_id}) != 3:
            raise ValueError("The sparrow needs three separate artwork layers.")
        return self


class MouthCue(StrictData):
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @model_validator(mode="after")
    def valid_interval(self):
        if self.end <= self.start:
            raise ValueError("A mouth cue must end after it starts.")
        return self


class AnimationPlan(StrictData):
    shot_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9_-]+$")
    duration_seconds: float = Field(ge=4, le=15)
    environment_id: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9_-]+$")
    characters: list[CharacterTrack] = Field(min_length=1, max_length=8)
    camera: Camera
    lighting: Literal["MORNING", "AFTERNOON", "HAPPY", "EMOTIONAL", "MYSTERY", "NIGHT", "ADVENTURE"]
    narration: str = Field(default="", max_length=2000)
    dialogue: str = Field(default="", max_length=1000)
    object_interactions: list[ObjectInteraction] = Field(default_factory=list, max_length=20)
    actors: list[ActorTrack] = Field(default_factory=list, max_length=1)
    mouth_cues: list[MouthCue] = Field(default_factory=list, max_length=200)
    environmental_motion: list[Literal["leaves", "grass", "clouds"]] = Field(default_factory=list, max_length=3)
    transition: Literal["cut"] = "cut"

    @model_validator(mode="after")
    def validate_timing(self):
        ids = [character.character_id for character in self.characters]
        if len(ids) != len(set(ids)) or "monu_v1" not in ids:
            raise ValueError("Include Monu once and use distinct character IDs.")
        for character in self.characters:
            previous = 0.0
            for action in character.actions:
                if action.start < previous or action.end > self.duration_seconds:
                    raise ValueError("Actions must be ordered, non-overlapping and inside the shot.")
                previous = action.end
            if any(emotion.time > self.duration_seconds for emotion in character.emotions):
                raise ValueError("Expression keyframes must be inside the shot.")
            if [e.time for e in character.emotions] != sorted(e.time for e in character.emotions):
                raise ValueError("Expression keyframes must be ordered.")
        for interaction in self.object_interactions:
            if interaction.character_id not in ids or interaction.end <= interaction.start or interaction.end > self.duration_seconds:
                raise ValueError("Object interactions must target a shot character and fit within the shot.")
            if interaction.action == "pour" and interaction.prop != "cup":
                raise ValueError("Only the cup can be used for pouring.")
        for actor in self.actors:
            previous = 0.0
            for action in actor.actions:
                if action.start < previous or action.end > self.duration_seconds:
                    raise ValueError("Sparrow actions must be ordered, non-overlapping and inside the shot.")
                previous = action.end
        previous = 0.0
        for cue in self.mouth_cues:
            if cue.start < previous or cue.end > self.duration_seconds:
                raise ValueError("Mouth cues must be ordered, non-overlapping and inside the shot.")
            previous = cue.end
        if len(set(self.environmental_motion)) != len(self.environmental_motion):
            raise ValueError("Environmental motions must be distinct.")
        return self
