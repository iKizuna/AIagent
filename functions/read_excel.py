import os
import pandas as pd
from google.genai import types

# Define the schema for the function
schema_read_excel = types.FunctionDeclaration(
    name="read_excel",
    description="Reads data from an Excel (.xlsx) file and returns its contents as a list of rows. Use this to find product information, prices, inventory data, or any tabular data stored in Excel files in the read_excel_files folder.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="Path to the Excel file, relative to the read_excel_files folder inside the working directory."
            ),
            "sheet_name": types.Schema(
                type=types.Type.STRING,
                description="Optional sheet name to read from the Excel file. Defaults to the first sheet.",
            ),
            "columns": types.Schema(
                type=types.Type.ARRAY,
                description="Optional list of column names to return. If omitted, all columns are returned.",
                items=types.Schema(type=types.Type.STRING),
            ),
        },
        required=["file_path"],
    ),
)

# Function is like a translator that takes an Excel file and converts it into a format that AI agent can understand and work with.
def read_excel(file_path: str, sheet_name: str = None, columns: list = None, working_directory: str = "./calculator") -> types.Content:
    try:
        # Find the file
        full_path = os.path.join(working_directory, "read_excel_files", file_path)
        
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"{full_path} not found")
        
        # Read the Excel file
        df = pd.read_excel(full_path, sheet_name=sheet_name)
        
        # Handle multiple sheets case
        if isinstance(df, dict):
            if sheet_name is None:
                # If no sheet specified, use the first sheet
                first_sheet_name = list(df.keys())[0]
                df = df[first_sheet_name]
            else:
                if sheet_name not in df:
                    available_sheets = list(df.keys())
                    raise ValueError(f"Sheet '{sheet_name}' not found. Available sheets: {available_sheets}")
                df = df[sheet_name]
        
        # Filter columns if requested
        if columns:
            missing_cols = [col for col in columns if col not in df.columns]
            if missing_cols:
                raise ValueError(f"Columns not found in Excel: {missing_cols}")
            df = df[columns]

        # Return all data, list of columns and number of rows
        all_data = df.to_dict(orient="records")
        result = {"data": all_data, "columns": list(df.columns), "total_rows": len(df)}
        
        # Wrapping everything in the special format that AI agent expects
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="read_excel",
                response=result
            )]
        )
    except Exception as e:
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="read_excel",
                response={"error": str(e)}
            )]
        )