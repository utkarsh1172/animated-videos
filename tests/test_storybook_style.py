import unittest

from backend.catalog import DEMO_SHOTS, load_monu_character, load_storybook_test_shot
from backend.prompt_compiler import compile_prompt
from backend.storybook_style import STYLE_ID


class StorybookPromptTests(unittest.TestCase):
    def test_storybook_direction_applies_to_every_demo_shot(self):
        for shot in DEMO_SHOTS:
            with self.subTest(shot=shot["title"]):
                prompt = compile_prompt(shot, load_monu_character())
                self.assertIn(STYLE_ID, prompt)
                self.assertIn("hand-painted watercolor and gouache", prompt)
                self.assertIn("organic paper grain", prompt)
                self.assertIn("Avoid glossy plastic 3D rendering", prompt)

    def test_windmill_test_describes_motion_for_ten_seconds(self):
        shot = load_storybook_test_shot()
        prompt = compile_prompt(shot, load_monu_character())
        self.assertEqual(shot["duration"], 10)
        self.assertIn("windmill rotates", prompt)
        self.assertIn("camera tracks smoothly beside Monu", prompt)
        self.assertIn("continuously over 10 seconds", prompt)
        self.assertIn("afternoon sunlight", prompt)
        self.assertNotIn("morning sunlight", prompt)

    def test_custom_style_field_cannot_remove_permanent_direction(self):
        shot = {**load_storybook_test_shot(), "style": "Photorealistic glossy plastic"}
        prompt = compile_prompt(shot, load_monu_character())
        self.assertIn(STYLE_ID, prompt)
        self.assertNotIn(shot["style"], prompt)

    def test_reference_labels_and_original_hindi_dialogue_are_preserved(self):
        refs = [{"role": "reference_image", "kind": "image", "purpose": "Monu character reference"}]
        prompt = compile_prompt(DEMO_SHOTS[2], load_monu_character(), refs)
        self.assertIn("<Picture 1>: Monu character reference", prompt)
        self.assertIn("<d>[Hindi] अरे! इसके अंदर क्या है?</d>", prompt)

    def test_invalid_shot_duration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "between 4 and 15"):
            compile_prompt({**load_storybook_test_shot(), "duration": 16}, load_monu_character())


if __name__ == "__main__":
    unittest.main()
