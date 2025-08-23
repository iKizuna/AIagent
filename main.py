import os
import sys
from dotenv import load_dotenv
from google import genai
from google.genai import types
from functions.available_functions import available_functions
from functions.call_function import call_function
# Import all function schemas
from functions.get_files_info import schema_get_files_info
from functions.get_file_content import schema_get_file_content
from functions.write_file import schema_write_file
from functions.run_python import schema_run_python_file
from functions.read_excel import schema_read_excel
from functions.read_emails import schema_read_emails
from functions.create_email_draft import schema_create_email_draft
from functions.handle_quotation_request import schema_handle_quotation_request


def main():
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")
    GENERATE_CONTENT_MAX_ITERATIONS = 20

    # Define a hardcoded system prompt
    system_prompt = """
    You are a helpful AI coding agent.

    When a user asks a question or makes a request, make a function call plan. You can perform the following operations:

    - List files and directories
    - Read file contents
    - Execute Python files with optional arguments
    - Write or overwrite files
    - Read Excel files with matrix pricing structure
    - Read emails via IMAP
    - Create Gmail drafts
    - Handle quotation requests automatically

    All paths you provide should be relative to the working directory. You do not need to specify the working directory in your function calls as it is automatically injected for security reasons.
    """
    # APi key
    client = genai.Client(api_key=api_key)

    # Check if arguments are provided
    if len(sys.argv) < 2:
        print("Error: You must provide a prompt as a command line argument.")
        sys.exit(1)
    
    # Detect verbose mode
    verbose = False
    if "--verbose" in sys.argv:
        verbose = True
        sys.argv.remove("--verbose")  # remove the flag so it doesn't appear in the prompt

    # Join remaining args into one string prompt
    user_prompt = " ".join(sys.argv[1:])

    # Build the message
    messages = [
        types.Content(role="user", parts=[types.Part(text=user_prompt)]),
    ]

    # 
    for i in range(GENERATE_CONTENT_MAX_ITERATIONS):
        try:
            response = client.models.generate_content(
                model='models/gemini-2.5-flash', 
                contents=messages,
                config=types.GenerateContentConfig(
                    tools=[available_functions], # Now uses the properly defined available_functions
                    system_instruction=system_prompt
                ),
            )

            # Iterate over all candidates (usually just one)
            for candidate in response.candidates:
                if candidate.content:
                    # Add the model's content (its "turn") to the messages list
                    messages.append(candidate.content)
            if response.function_calls:
                # Process all function calls
                function_responses = []
                for function_call_part in response.function_calls:
                    # Actually call the function
                    function_call_result = call_function(function_call_part, verbose=verbose)
                    # Validation check
                    if (not function_call_result.parts or 
                        not function_call_result.parts[0].function_response):
                        raise Exception("empty function call result")
                    # Add to function_responses list
                    function_responses.append(function_call_result.parts[0])
                # Error handling for empty function responses
                if not function_responses:
                    raise Exception("no function responses generated, exiting.")
                # Add all function responses as a single message
                messages.append(types.Content(role="user", parts=function_responses))
            # If no function calls and there *is* text, that means Gemini is done
            elif response.text:
                print("\n Final response:")
                print(response.text)
                break   
        except Exception as e:
            print(f"Error at iteration {i+1}: {e}")
            break     
    else:
        print("Reached maximum iterations without a final response.")

    # Only print verbose details if --verbose was given
    if verbose and hasattr(response, "usage_metadata"):
        print(f"User prompt: {user_prompt}")
        print(f"Prompt tokens: {response.usage_metadata.prompt_token_count}")
        print(f"Response tokens: {response.usage_metadata.candidates_token_count}")


if __name__ == "__main__":
    main()

