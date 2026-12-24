"""Print the storybook motion-test prompt without contacting a provider."""

from .catalog import load_monu_character, load_storybook_test_shot
from .prompt_compiler import compile_prompt


def main():
    print("DRAFT — no character approval, reference image, or generation request\n")
    print(compile_prompt(load_storybook_test_shot(), load_monu_character()))


if __name__ == "__main__":
    main()
