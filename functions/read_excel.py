import os
import pandas as pd
import numpy as np
from google.genai import types

schema_read_excel = types.FunctionDeclaration(
    name="read_excel",
    description="Reads furniture pricing data from Excel files with matrix structure. Can search by model name, body type, and material (fabric A-P or leather types).",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="Path to the Excel file, relative to the read_excel_files folder inside the working directory."
            ),
            "model_name": types.Schema(
                type=types.Type.STRING,
                description="Optional: Filter by furniture model name (e.g., 'AMALFI', 'AVANT')"
            ),
            "material_type": types.Schema(
                type=types.Type.STRING,
                description="Optional: Specific material to get pricing for (e.g., 'FABRIC A', 'FABRIC B', 'LEATHER TORINO', 'LEATHER PADOVA', 'LEATHER ROMA')"
            ),
            "body_type": types.Schema(
                type=types.Type.STRING,
                description="Optional: Filter by body configuration (e.g., '[2,5]', '[3]', '[3,5]')"
            ),
            "sheet_name": types.Schema(
                type=types.Type.STRING,
                description="Optional sheet name to read from the Excel file. Default is 'CENNIK'"
            ),
        },
        required=["file_path"],
    ),
)

def clean_for_json(obj):
    """
    Clean data to be JSON serializable
    """
    if isinstance(obj, dict):
        return {k: clean_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_for_json(item) for item in obj]
    elif pd.isna(obj) or obj is None:
        return None
    elif isinstance(obj, (np.integer, np.int64)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64)):
        if pd.isna(obj):
            return None
        return float(obj)
    elif isinstance(obj, str):
        # Remove any problematic characters and clean string
        cleaned = str(obj).strip()
        # Replace any non-printable characters
        cleaned = ''.join(char for char in cleaned if ord(char) >= 32 or char in '\n\r\t')
        return cleaned
    else:
        try:
            return str(obj)
        except:
            return None

def read_excel(file_path: str, model_name: str = None, material_type: str = None, 
               body_type: str = None, sheet_name: str = "CENNIK", working_directory: str = "./calculator") -> types.Content:

    print(f"DEBUG: Function called with working_directory='{working_directory}'")
    print(f"DEBUG: All parameters: file_path='{file_path}', model_name='{model_name}', material_type='{material_type}', body_type='{body_type}', sheet_name='{sheet_name}'")

    try:
        working_directory = "./calculator"  # Force correct directory
        print(f"DEBUG: Forced working_directory to: '{working_directory}'")
        full_path = os.path.join(working_directory, "read_excel_files", file_path)
        print(f"DEBUG: Constructed full_path: '{full_path}'")
        print(f"DEBUG: File exists: {os.path.exists(full_path)}")
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"{full_path} not found")
        
        print(f"DEBUG: Reading Excel file: {full_path}, sheet: {sheet_name}")
        
        # Read the raw data to understand the structure
        df_raw = pd.read_excel(full_path, sheet_name=sheet_name, header=None)
        
        # The structure is:
        # Row 0: MODEL, LP, BODY, FABRIC, ..., LEATHER, ...
        # Row 1: Empty
        # Row 2: A, B, C, D, ..., TORINO, PADOVA, ROMA
        # Row 3+: Data
        
        # Get the main headers from row 0
        main_headers = df_raw.iloc[0].fillna('').astype(str)
        
        # Get the sub headers from row 2 
        sub_headers = df_raw.iloc[2].fillna('').astype(str)
        
        # Create combined column names
        combined_headers = []
        for i in range(len(main_headers)):
            main_header = str(main_headers.iloc[i]).strip()
            sub_header = str(sub_headers.iloc[i]).strip()
            
            if main_header in ['MODEL', 'LP', 'BODY']:
                combined_headers.append(main_header)
            elif sub_header and sub_header != 'nan' and sub_header != '':
                combined_headers.append(sub_header)
            else:
                combined_headers.append(f'Col_{i}')
        
        print(f"DEBUG: Combined headers: {combined_headers}")
        
        # Create the dataframe with data starting from row 3
        data_rows = df_raw.iloc[3:].reset_index(drop=True)
        data_rows.columns = combined_headers
        
        # Clean the data - remove rows where MODEL is NaN or empty
        data_rows = data_rows.dropna(subset=['MODEL'])
        data_rows = data_rows[data_rows['MODEL'].astype(str).str.strip() != '']
        
        print(f"DEBUG: Data shape after cleaning: {data_rows.shape}")
        print(f"DEBUG: Final columns: {list(data_rows.columns)}")
        
        # Apply filters
        filtered_df = data_rows.copy()
        
        if model_name:
            filtered_df = filtered_df[filtered_df['MODEL'].str.contains(model_name, case=False, na=False)]
        
        if body_type:
            filtered_df = filtered_df[filtered_df['BODY'].str.contains(body_type, case=False, na=False)]
        
        # Process the data for AI understanding
        processed_data = []
        
        fabric_letters = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P']
        leather_types = ['TORINO', 'PADOVA', 'ROMA']
        
        for _, row in filtered_df.iterrows():
            model = str(row['MODEL']).strip()
            lp = row['LP']
            body = str(row['BODY']).strip()
            
            # Convert lp to int if possible, handle NaN
            try:
                lp_int = int(float(lp)) if pd.notna(lp) else None
            except:
                lp_int = None
            
            base_info = {
                'model': model,
                'lp': lp_int,
                'body': body,
                'description': f"{model} - LP{lp_int if lp_int else 'N/A'} - Body: {body}"
            }
            
            # Get fabric pricing
            fabric_prices = {}
            for fabric_letter in fabric_letters:
                if fabric_letter in row:
                    try:
                        price = float(row[fabric_letter])
                        if pd.notna(price) and price > 0:
                            fabric_prices[f"FABRIC_{fabric_letter}"] = price
                    except:
                        continue
            
            # Get leather pricing
            leather_prices = {}
            for leather_type in leather_types:
                if leather_type in row:
                    try:
                        price = float(row[leather_type])
                        if pd.notna(price) and price > 0:
                            leather_prices[f"LEATHER_{leather_type}"] = price
                    except:
                        continue
            
            # If specific material requested, filter to that
            if material_type:
                material_upper = material_type.upper().replace(' ', '_')
                all_materials = {**fabric_prices, **leather_prices}
                
                for mat_key, price in all_materials.items():
                    if material_upper in mat_key:
                        processed_data.append({
                            **base_info,
                            'material_type': material_type.upper(),
                            'price': price,
                            'available_materials': list(all_materials.keys())
                        })
                        break
            else:
                # Return all material options
                all_materials = {**fabric_prices, **leather_prices}
                if all_materials:  # Only add if there are actual prices
                                        processed_data.append({
                        **base_info,
                        'all_material_prices': all_materials,
                        'available_materials': list(all_materials.keys()),
                        'fabric_options': fabric_prices,
                        'leather_options': leather_prices
                    })
        
        result = {
            "furniture_data": processed_data,
            "total_configurations": len(processed_data),
            "available_models": list(filtered_df['MODEL'].unique()) if not filtered_df.empty else [],
            "available_body_types": list(filtered_df['BODY'].unique()) if not filtered_df.empty else [],
            "fabric_columns": [col for col in data_rows.columns if col in fabric_letters],
            "leather_columns": [col for col in data_rows.columns if col in leather_types],
            "search_criteria": {
                "model_name": model_name,
                "material_type": material_type,
                "body_type": body_type,
                "sheet_name": sheet_name
            }
        }

         # Clean the result for JSON serialization
        result = clean_for_json(result)

        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="read_excel",
                response=result
            )]
        )
        
    except Exception as e:
        print(f"DEBUG: Error occurred: {str(e)}")
        import traceback
        print(f"DEBUG: Full traceback: {traceback.format_exc()}")
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="read_excel",
                response={"error": str(e)}
            )]
        )

def search_furniture_price(df, model_name, body_type=None, material_type=None):
    """
    Helper function to search for specific furniture pricing
    """
    # Filter by model
    model_matches = df[df['MODEL'].str.contains(model_name, case=False, na=False)]
    
    if model_matches.empty:
        return None
    
    # Filter by body type if specified
    if body_type:
        body_matches = model_matches[model_matches['BODY'].str.contains(body_type, case=False, na=False)]
        if not body_matches.empty:
            model_matches = body_matches
    
    # If material type specified, get specific price
    if material_type:
        material_upper = material_type.upper()
        
        results = []
        for _, row in model_matches.iterrows():
            if 'FABRIC' in material_upper:
                # Extract fabric letter
                fabric_letter = material_upper.replace('FABRIC', '').strip()
                if fabric_letter in row and pd.notna(row[fabric_letter]) and row[fabric_letter] > 0:
                    results.append({
                        'model': row['MODEL'],
                        'lp': row['LP'],
                        'body': row['BODY'],
                        'material': material_type,
                        'price': row[fabric_letter]
                    })
            elif 'LEATHER' in material_upper:
                # Check leather columns
                leather_types = ['TORINO', 'PADOVA', 'ROMA']
                for leather_type in leather_types:
                    if leather_type in material_upper and leather_type in row:
                        if pd.notna(row[leather_type]) and row[leather_type] > 0:
                            results.append({
                                'model': row['MODEL'],
                                'lp': row['LP'],
                                'body': row['BODY'],
                                'material': material_type,
                                'price': row[leather_type]
                            })
        return results
    
    # Return all options for the model
    return model_matches.to_dict('records')

def get_material_columns(df):
    """
    Identify fabric and leather columns in the dataframe
    """
    fabric_columns = []
    leather_columns = []
    
    fabric_letters = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P']
    leather_types = ['TORINO', 'PADOVA', 'ROMA']
    
    for col in df.columns:
        col_str = str(col).strip().upper()
        if col_str in fabric_letters:
            fabric_columns.append(col)
        elif col_str in leather_types:
            leather_columns.append(col)
    
    return fabric_columns, leather_columns

def format_pricing_response(data, model_name=None, material_type=None):
    """
    Format the pricing data for better AI understanding
    """
    if not data:
        return "No matching furniture found."
    
    response = []
    
    if material_type:
        # Specific material requested
        response.append(f"Pricing for {model_name or 'requested furniture'} in {material_type}:")
        for item in data:
            response.append(f"• {item['model']} LP{item['lp']} ({item['body']}): €{item['price']}")
    else:
        # Show all available options
        response.append(f"Available options for {model_name or 'furniture'}:")
        for item in data:
            if 'all_material_prices' in item:
                response.append(f"\n{item['model']} LP{item['lp']} ({item['body']}):")
                
                # Group by fabric and leather
                fabrics = {k: v for k, v in item['all_material_prices'].items() if 'FABRIC' in k}
                leathers = {k: v for k, v in item['all_material_prices'].items() if 'LEATHER' in k}
                
                if fabrics:
                    response.append("  Fabric options:")
                    for fabric, price in sorted(fabrics.items()):
                        fabric_grade = fabric.replace('FABRIC_', '')
                        response.append(f"    Grade {fabric_grade}: €{price}")
                
                if leathers:
                    response.append("  Leather options:")
                    for leather, price in sorted(leathers.items()):
                        leather_type = leather.replace('LEATHER_', '')
                        response.append(f"    {leather_type}: €{price}")
    
    return "\n".join(response)