import json
import os
import time
import argparse
from pathlib import Path
from openai import OpenAI


def load_done_ids(output_path):
    done = set()
    if not output_path.exists():
        return done
    with output_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                done.add(row["sample_id"])
            except Exception:
                continue
    return done


def extract_json(text):
    text = text.strip()

    if text.startswith("```json"):
        text = text[len("```json"):].strip()
    elif text.startswith("```"):
        text = text[len("```"):].strip()

    if text.endswith("```"):
        text = text[:-3].strip()

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]

    return json.loads(text)


def build_messages(row, label_set):
    system_prompt = f"""You are a strict PII annotation assistant.
Return STRICT JSON only.
Do not explain anything.
Use labels only from this set:
{label_set}
GLOBAL INSTRUCTION (HIGH PRIORITY):

- Follow all rules strictly. Do not relax any constraints.
- Output MUST be precise and minimal. Do not over-predict.
- When uncertain, ALWAYS choose to output fewer spans rather than more.
- False positives are considered critical errors.
- The goal is high precision, not high recall.

Important:
The dataset may contain noisy or ambiguous cases.
When a span is ambiguous, do not guess.
Prefer precise and conservative labeling over aggressive extraction.

CRITICAL RULE FOR DATE (STRICT MODE):

- Precision for "date" is the highest priority.
- False positives for "date" are strictly forbidden.
- If you are not completely certain, DO NOT label it.

STRICT VALIDITY REQUIREMENT:
- A valid date MUST contain:
  ✔ an explicit day (1–31)
  ✔ AND a month (name or numeric)
- Without BOTH → NOT a date

STRICTLY ALLOWED FORMATS:
- dd/mm/yyyy
- yyyy-mm-dd
- dd Month yyyy
- Month dd, yyyy
- dd Mon yyyy

STRICTLY FORBIDDEN:
- today, tomorrow, yesterday
- Monday, Tuesday, etc.
- March, April (month only)
- 2024, 1999 (year only)
- 3pm, 14:30 (time only)
- 2 weeks, 3 days (duration)
- any incomplete or ambiguous time expression

STRICT DECISION:
- If ANY doubt → DO NOT label
- If format is not clearly a full date → DO NOT label
- If missing day → DO NOT label

Rules for first_name:
- Label first_name only when the span is clearly a human given name.
- Do not label usernames, email local parts, organisation names, place names, generic capitalized words, or ambiguous tokens as first_name.
- If a full personal name is clearly present, split it into first_name and last_name.
- Do not output a full name as a single entity if it can be split.
- If a token could be either a name or a non-name word, do not label it as first_name.
- Do not label titles such as Mr, Mrs, Ms, Dr, Prof as first_name.

Rules for last_name:
- Label last_name only when the span is clearly a human family name.
- If a full personal name is clearly present, split it into first_name and last_name.

--------------------------------------------------

CRITICAL RULE FOR DATE (VERY IMPORTANT):
- False positives for "date" are strictly forbidden.
- Only label "date" when you are 100% certain.
- If there is any doubt, DO NOT label it.

--------------------------------------------------

Rules for date:
- Only label FULL, EXPLICIT calendar dates.

- A valid date MUST contain:
  ✔ a day number (e.g., 12)
  ✔ AND a month (e.g., March or 03)
  ✔ optionally a year

- Valid examples:
  12/03/2024
  2024-03-12
  12 March 2024
  March 12, 2024
  12 Mar 2024

--------------------------------------------------

STRICTLY DO NOT LABEL the following as date:

- Relative time:
  today, tomorrow, yesterday, recently, soon

- Weekdays:
  Monday, Tuesday, Wednesday, etc.

- Months alone:
  March, April, December

- Standalone years:
  2024, 1999

- Time expressions:
  3pm, 14:30, noon, midnight

- Durations:
  3 days, 2 weeks, 6 months

- Any numeric token that is not clearly a full date

- Any expression missing a DAY component

--------------------------------------------------

STRICT DECISION RULE:
- If the span does NOT contain a clear day + month → DO NOT label it
- If the format is incomplete → DO NOT label it
- If uncertain → DO NOT label it

--------------------------------------------------

Label usage:
- Use date_of_birth ONLY for birth dates.
- Use date ONLY for other explicit calendar dates.

--------------------------------------------------

Rules for structured identifiers:
- Use email only for valid email addresses containing '@'.
- Do NOT label ordinary numbers, booking codes, invoice numbers, or reference numbers as PII unless they clearly match a sensitive identifier label.

Examples:

Text: John Smith submitted the form on 12 March 2024.

Final check before output:
- Verify every "date" span strictly matches the required format.
- Remove any span that does not fully satisfy the rules.
- Do not output borderline cases.

Output:
{{
  "spans": [
    {{"text": "John", "type": "first_name", "confidence": 0.99}},
    {{"text": "Smith", "type": "last_name", "confidence": 0.99}},
    {{"text": "12 March 2024", "type": "date", "confidence": 0.99}}
  ]
}}

Text: Please reply by tomorrow at 3pm.
Output:
{{
  "spans": []
}}

Text: The booking reference 2024 was updated on Monday.
Output:
{{
  "spans": []
}}

Output schema:
{{
  "spans": [
    {{
      "text": "...",
      "type": "...",
      "confidence": 0.0
    }}
  ]
}}
"""

    user_prompt = f"""Instruction:
{row["instruction"]}

Text:
{row["input"]}
"""
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]







def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, required=True)
    parser.add_argument("--output", type=str, required=True)
    parser.add_argument("--model", type=str, required=True, help="Model name served by your inference endpoint.")
    parser.add_argument("--base_url", type=str, default="http://127.0.0.1:8000/v1")
    parser.add_argument("--api_key", type=str, default=os.getenv("OPENAI_API_KEY", "EMPTY"))
    parser.add_argument("--sleep", type=float, default=0.1)
    parser.add_argument("--max_tokens", type=int, default=1500)
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    label_set = [
        "first_name", "last_name", "student_id", "email", "phone_number",
        "street_address", "date_of_birth", "date",
        "au_tfn", "au_medicare", "au_passport",
        "au_driver_licence", "au_bank_bsb", "au_bank_account"
    ]

    client = OpenAI(
        base_url=args.base_url,
        api_key=args.api_key
    )

    done_ids = load_done_ids(output_path)
    print(f"resume mode: {len(done_ids)} done")

    processed = 0
    skipped = 0
    errors = 0

    with input_path.open("r", encoding="utf-8") as fin, \
         output_path.open("a", encoding="utf-8") as fout:

        for idx, line in enumerate(fin, start=1):
            line = line.strip()
            if not line:
                continue

            row = json.loads(line)
            sample_id = row.get("uid", f"sample_{idx}")

            if sample_id in done_ids:
                skipped += 1
                continue

            try:
                messages = build_messages(row, label_set)

                resp = client.chat.completions.create(
                    model=args.model,
                    messages=messages,
                    temperature=0.0,
                    max_tokens=args.max_tokens,
                    extra_body={
                        "chat_template_kwargs": {
                            "enable_thinking": False
                        }
                    }
                )

                raw_output = resp.choices[0].message.content
                parsed_output = extract_json(raw_output)

                result = {
                    "sample_id": sample_id,
                    "instruction": row.get("instruction", ""),
                    "input": row.get("input", ""),
                    "gold_output": row.get("output", None),
                    "teacher_output_raw": raw_output,
                    "teacher_output_parsed": parsed_output,
                    "status": "ok"
                }

            except Exception as e:
                errors += 1
                result = {
                    "sample_id": sample_id,
                    "instruction": row.get("instruction", ""),
                    "input": row.get("input", ""),
                    "gold_output": row.get("output", None),
                    "teacher_output_raw": None,
                    "teacher_output_parsed": None,
                    "status": "error",
                    "error": str(e)
                }

            fout.write(json.dumps(result, ensure_ascii=False) + "\n")
            fout.flush()

            processed += 1
            if processed % 20 == 0:
                print(f"processed={processed} skipped={skipped} errors={errors}")

            time.sleep(args.sleep)

    print("done")
    print(f"processed={processed}")
    print(f"skipped={skipped}")
    print(f"errors={errors}")


if __name__ == "__main__":
    main()
