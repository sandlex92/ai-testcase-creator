# src/generate_testcases.py
import argparse
import json
import os
import sys
import getpass

# ensure src is importable when run from repo root
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from prompt_templates import BASE_SYSTEM_PROMPT, make_user_prompt
from utils import parse_json_from_text
from llm_client import generate_with_fallback

def main():
    parser = argparse.ArgumentParser(description="Generate test cases from a user story using multiple providers with fallback.")
    parser.add_argument("--input", required=True, help="Path to input text file containing a user story.")
    parser.add_argument("--out", default="examples/sample_output.json", help="Output JSON file for test cases.")
    parser.add_argument("--num", type=int, default=8, help="Number of test cases to generate.")
    parser.add_argument("--model", default="gpt-4o-mini", help="Primary model to try for OpenAI (optional).")
    parser.add_argument("--groq-model", default="mixtral-8x7b-32768", help="Groq model to try (optional).")
    parser.add_argument("--hf-model-url", default="", help="Full HuggingFace inference URL (optional). Example: https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2")
    parser.add_argument("--providers", default="openai,groq,huggingface", help="Comma-separated provider order to try (openai,groq,huggingface).")
    parser.add_argument("--max-tokens", type=int, default=800, help="max tokens for LLM response.")
    parser.add_argument("--temperature", type=float, default=0.2, help="sampling temperature.")
    args = parser.parse_args()

    with open(args.input, 'r', encoding='utf-8') as f:
        user_story = f.read().strip()

    # Prompt for keys securely. Leave blank to skip a provider.
    print("Enter provider keys (leave blank to skip that provider). These will not be saved.")
    openai_key = getpass.getpass("OpenAI API key (hidden): ").strip()
    groq_key = getpass.getpass("Groq API key (hidden): ").strip()
    hf_token = getpass.getpass("HuggingFace token (hidden, optional): ").strip()

    keys = {
        "openai": openai_key or None,
        "groq": groq_key or None,
        "huggingface": hf_token or None,
    }

    providers_list = [p.strip() for p in args.providers.split(",") if p.strip()]
    model_prefs = []
    for p in providers_list:
        if p == "openai":
            model_prefs.append(("openai", args.model))
        elif p == "groq":
            model_prefs.append(("groq", args.groq_model))
        elif p == "huggingface":
            model_prefs.append(("huggingface", args.hf_model_url))
        else:
            print(f"Unknown provider in list: {p} (skipping)")

    system_msg = {"role": "system", "content": BASE_SYSTEM_PROMPT}
    user_msg = {"role": "user", "content": make_user_prompt(user_story, num_cases=args.num)}
    messages = [system_msg, user_msg]

    print("Requesting LLM (will try providers in order):", providers_list)
    try:
        raw = generate_with_fallback(messages,
                                     model_preferences=model_prefs,
                                     keys=keys,
                                     hf_model_url=args.hf_model_url if args.hf_model_url else None,
                                     max_tokens=args.max_tokens,
                                     temperature=args.temperature)
    except Exception as exc:
        print("All providers failed:", exc)
        return

    print("Raw response snippet:")
    print(raw[:400])

    try:
        tests = parse_json_from_text(raw)
    except Exception as exc:
        print("Failed to parse JSON from model response:", exc)
        print("Raw response (full):")
        print(raw)
        return

    out_dir = os.path.dirname(args.out)
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(tests, f, indent=2)

    print(f"Wrote {len(tests)} test cases to {args.out}")

if __name__ == "__main__":
    main()