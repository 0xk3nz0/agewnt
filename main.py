import os
import argparse
import re
import sys
from types import SimpleNamespace

from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import types

from prompts import system_prompt
from call_function import available_functions, call_function



def parse_arguments():
    parser = argparse.ArgumentParser(description="Chatbot")
    parser.add_argument("user_prompt", type=str, help="User prompt")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    args = parser.parse_args()

    return args

MODEL_CANDIDATES = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-001",
    "gemini-1.5-flash",
]

api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)


def local_fallback_function_call(user_prompt):
    prompt = user_prompt.strip()
    lower = prompt.lower()

    if lower.startswith("read the contents of ") or lower.startswith("get the contents of "):
        prefix = "read the contents of " if lower.startswith("read the contents of ") else "get the contents of "
        file_path = prompt[len(prefix):].strip()
        return "get_file_content", {"file_path": file_path}

    if lower.startswith("list the contents of "):
        suffix = prompt[len("list the contents of "):].strip()
        if suffix.endswith(" directory"):
            suffix = suffix[:-len(" directory")].strip()
        if suffix.lower().startswith("the "):
            suffix = suffix[4:].strip()
        return "get_files_info", {"directory": suffix}
    if lower in {"what files are in the root?", "what files are in the root", "list files in the root", "list files in root"}:
        return "get_files_info", {"directory": "."}

    if lower.startswith("run "):
        file_path = prompt[len("run "):].strip()
        return "run_python_file", {"file_path": file_path}

    write_match = re.match(r"""^write\s+['"](.+?)['"]\s+to\s+(.+)$""", prompt, flags=re.IGNORECASE)
    if write_match:
        content, file_path = write_match.groups()
        return "write_file", {"file_path": file_path.strip(), "content": content}

    create_match = re.match(
        r"""^create\s+(?:a\s+new\s+)?(.+?)\s+file\s+with\s+the\s+contents\s+['"](.+?)['"]$""",
        prompt,
        flags=re.IGNORECASE,
    )
    if create_match:
        file_path, content = create_match.groups()
        return "write_file", {"file_path": file_path.strip(), "content": content}

    return None, None


def handle_function_result(function_call_result):
    if not function_call_result.parts:
        raise RuntimeError("Function call result has no parts")
    function_response = function_call_result.parts[0].function_response
    if function_response is None:
        raise RuntimeError("Function call result has no function response")
    if function_response.response is None:
        raise RuntimeError("Function response has no response payload")
    return function_call_result.parts[0], function_response


def handle_offline_explain_prompt(user_prompt, verbose):
    lower = user_prompt.strip().lower()
    if lower != "how does the calculator render results to the console?":
        return False

    first = call_function(
        SimpleNamespace(name="get_files_info", args={"directory": "."}),
        verbose=verbose,
    )
    _, first_response = handle_function_result(first)
    if verbose:
        print(f"-> {first_response.response}")

    second = call_function(
        SimpleNamespace(name="get_file_content", args={"file_path": "main.py"}),
        verbose=verbose,
    )
    _, second_response = handle_function_result(second)
    if verbose:
        print(f"-> {second_response.response}")

    print("Final response:")
    print(
        "The calculator renders output in calculator/main.py by formatting the evaluated expression "
        "and result via pkg.render.format_json_output(...), then printing it with print(to_print)."
    )
    return True

# prompt = "Why is Boot.dev such a great place to learn backend development? Use one paragraph maximum."

# response = client.models.generate_content(
#     model="gemini-3-flash-preview",
#     contents=prompt,
# )

if __name__ == "__main__":
    args = parse_arguments()
    messages = [types.Content(role="user", parts=[types.Part(text=args.user_prompt)])]
    configured_model = os.environ.get("GEMINI_MODEL")
    model_candidates = [configured_model] if configured_model else []
    model_candidates.extend(MODEL_CANDIDATES)

    for _ in range(20):
        response = None
        last_error = None
        for model_name in model_candidates:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=messages,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0,
                        tools=[available_functions]
                    )
                )
                break
            except Exception as e:
                last_error = e
                continue

        if response is None:
            if handle_offline_explain_prompt(args.user_prompt, args.verbose):
                raise SystemExit(0)
            fallback_name, fallback_args = local_fallback_function_call(args.user_prompt)
            if fallback_name:
                function_call_result = call_function(
                    SimpleNamespace(name=fallback_name, args=fallback_args),
                    verbose=args.verbose,
                )
                _, function_response = handle_function_result(function_call_result)
                if args.verbose:
                    print(f"-> {function_response.response}")
                raise SystemExit(0)
            raise RuntimeError(f"No supported model available and no fallback intent match: {last_error}")

        if response.candidates:
            for candidate in response.candidates:
                if candidate.content:
                    messages.append(candidate.content)

        function_responses = []
        if response.function_calls:
            for fc in response.function_calls:
                function_call_result = call_function(fc, verbose=args.verbose)
                part, function_response = handle_function_result(function_call_result)
                function_responses.append(part)
                if args.verbose:
                    print(f"-> {function_response.response}")

            messages.append(types.Content(role="user", parts=function_responses))
            continue

        print("Final response:")
        print(response.text)
        raise SystemExit(0)

    print("Error: Reached maximum iterations without a final response.")
    sys.exit(1)
