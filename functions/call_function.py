import functions.get_files_info as get_files_info
import functions.get_file_content as get_file_content
import functions.write_file as write_file
import functions.run_python as run_python_file
import functions.read_excel as read_excel
import functions.read_emails as read_emails
import functions.create_email_draft as create_email_draft
import functions.handle_quotation_request as handle_quotation_request
from google.genai import types
import pandas as pd
import os

def call_function(function_call_part, verbose=False):
    """
    Calls the specified function with the provided arguments.
    
    Args:
        function_call_part: The function call part containing the function name and arguments.
        verbose (bool): If True, prints additional information about the function call.
    
    Returns:
        The result of the function call.
    """
    # Step 1: Optionally print function call info
    if verbose:
        print(f"Calling function: {function_call_part.name}({function_call_part.args})")
    else:
        print(f" - Calling function: {function_call_part.name}")
    
    # Step 2: Map function names to actual implementations
    function_map = {
        "get_files_info": get_files_info.get_files_info,
        "get_file_content": get_file_content.get_file_content,
        "write_file": write_file.write_file,
        "run_python_file": run_python_file.run_python_file,
        "read_excel": read_excel.read_excel,
        "read_emails": read_emails.read_emails,
        "create_email_draft": create_email_draft.create_email_draft,
        "handle_quotation_request": handle_quotation_request.handle_quotation_request,
    }

    # Extract function name from the function call part
    function_name = function_call_part.name

    # Step 3: Look up the function
    if function_name not in function_map:
        return types.Content(
            role="tool",
            parts=[
                types.Part.from_function_response(
                    name=function_name,
                    response={"error": f"Unknown function: {function_name}"},
                )
            ],
        )

    # Step 4: Prepare arguments (inject working_directory)
    kwargs = dict(function_call_part.args)
    kwargs["working_directory"] = "./calculator"

    # Step 5: Call function with **kwargs
    
    try:
        func = function_map[function_name]
        function_result = func(**kwargs)
        
        # If the function already returns types.Content, return it directly
        if isinstance(function_result, types.Content):
            return function_result
        
        # Otherwise, wrap it in types.Content
        return types.Content(
            role="tool",
            parts=[
                types.Part.from_function_response(
                    name=function_name,
                    response={"result": function_result},
                )
            ],
        )
    except Exception as e:
        return types.Content(
            role="tool",
            parts=[
                types.Part.from_function_response(
                    name=function_name,
                    response={"error": f"Error while executing {function_name}: {e}"},
                )
            ],
        )