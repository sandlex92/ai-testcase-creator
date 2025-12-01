from textwrap import dedent

BASE_SYSTEM_PROMPT = dedent("""
You are a helpful QA engineer assistant. Given a user story or requirement,
produce a list of test cases in JSON format. The JSON must follow the schema:

[
  {
    "id": "TC-1",
    "title": "short descriptive title",
    "type": "functional|negative|edge|performance|security|usability",
    "priority": "P0|P1|P2|P3",
    "preconditions": ["..."],
    "steps": ["..."],
    "test_data": {"field": "value"},
    "expected_result": "expected behaviour",
    "notes": ""
  }
]

Output ONLY the JSON array — no extra explanation text, no markdown.
""").strip()

def make_user_prompt(user_story: str, num_cases:int=8):
    return dedent(f"""
    Requirement / User Story:
    {user_story}

    Generate {num_cases} test cases covering:
    - Positive (happy path)
    - Negative cases (invalid input)
    - Edge cases (boundaries)
    - At least one performance/scale test if applicable
    - At least one security or data validation test if applicable

    Provide unique IDs starting with 'TC-1', 'TC-2', ...
    Follow the JSON schema strictly. Keep test_data concise.
    """).strip()