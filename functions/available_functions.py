from google.genai import types
from .get_files_info import schema_get_files_info
from .get_file_content import schema_get_file_content
from .run_python import schema_run_python_file
from .write_file import schema_write_file
from .read_excel import schema_read_excel
from .read_emails import schema_read_emails
from .create_email_draft import schema_create_email_draft
from .handle_quotation_request import schema_handle_quotation_request

# Register the function schemas
available_functions = types.Tool(
    function_declarations=[
        schema_get_files_info,
        schema_get_file_content,
        schema_run_python_file,
        schema_write_file,
        schema_read_excel,
        schema_read_emails,
        schema_create_email_draft,
        schema_handle_quotation_request,
    ]
)
