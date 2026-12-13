from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys

from sqlalchemy import select

from app.db.models import Question
from app.db.session import AsyncSessionLocal, engine

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "questions.json"


def _validate_item(item: dict, idx: int) -> tuple[str, list[str], int]:
    prompt = str(item.get("prompt", "")).strip()
    options = item.get("options")
    correct_idx = item.get("correct_option_index")

    if not prompt:
        raise ValueError(f"Item #{idx}: 'prompt' must be a non-empty string.")
    if not isinstance(options, list) or len(options) != 4 or not all(isinstance(o, str) and o.strip() for o in options):
        raise ValueError(f"Item #{idx}: 'options' must be a list of exactly 4 non-empty strings.")
    if not isinstance(correct_idx, int) or isinstance(correct_idx, bool) or not (0 <= correct_idx <= 3):
        raise ValueError(f"Item #{idx}: 'correct_option_index' must be an integer between 0 and 3.")

    return prompt, [o.strip() for o in options], correct_idx


async def seed_from_file(file_path: Path) -> None:
    if not file_path.exists():
        raise FileNotFoundError(f"Questions file not found: {file_path}")

    raw_items = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("JSON file must contain a non-empty list of question objects.")

    validated = [_validate_item(item, i) for i, item in enumerate(raw_items, start=1)]

    inserted = 0
    skipped = 0

    async with AsyncSessionLocal() as db:
        existing_result = await db.execute(select(Question.prompt))
        existing_prompts = {row[0].strip().lower() for row in existing_result.all()}

        for prompt, options, correct_idx in validated:
            key = prompt.lower()
            if key in existing_prompts:
                skipped += 1
                continue

            db.add(
                Question(
                    prompt=prompt,
                    options=options,
                    correct_option_index=correct_idx,
                    embedding=None,
                )
            )
            existing_prompts.add(key)
            inserted += 1

        await db.commit()

    print(f"Seeding complete from {file_path.name}: {inserted} inserted, {skipped} skipped (already existed).")


async def main() -> None:
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_DATA_PATH
    try:
        await seed_from_file(target)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())