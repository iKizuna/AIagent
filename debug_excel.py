# Create a file called debug_excel.py in your project root
import pandas as pd
import os

def debug_excel():
    file_path = "./calculator/read_excel_files/B 202.01.01.20 CENNIK SYMPA EUR 2025-04-09 WERSJA 46(WYDRUK).xlsm"
    
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return
    
    try:
        # Read without any processing
        df = pd.read_excel(file_path)
        
        print("=== EXCEL FILE DEBUG INFO ===")
        print(f"File shape: {df.shape}")
        print(f"Column names: {list(df.columns)}")
        print(f"First 3 rows:")
        print(df.head(3))
        print("\n=== DATA TYPES ===")
        print(df.dtypes)
        
        # Check if there are multiple sheets
        xl_file = pd.ExcelFile(file_path)
        print(f"\n=== SHEET NAMES ===")
        print(xl_file.sheet_names)
        
    except Exception as e:
        print(f"Error reading Excel file: {e}")
        import traceback
        print(traceback.format_exc())

if __name__ == "__main__":
    debug_excel()