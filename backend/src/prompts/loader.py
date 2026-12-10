from pathlib import Path


class PromptLoader:

    def __init__(self):
        self.template_dir = Path(__file__).parent / "templates"

    def load(self, template_name: str) -> str:
        if not template_name.endswith(".md"):
            template_name = f"{template_name}.md"

        prompt_path = self.template_dir / template_name

        if not prompt_path.is_file():
            raise FileNotFoundError(f"Prompt template not found: {template_name}")

        return prompt_path.read_text(encoding="utf-8")
