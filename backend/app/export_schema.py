"""Prints the JSON schema that the TypeScript types are generated from."""

import json

from app.models import Lesson

if __name__ == "__main__":
    print(json.dumps(Lesson.model_json_schema(mode="serialization"), indent=1))
