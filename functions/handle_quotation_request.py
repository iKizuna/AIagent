from google.genai import types
import functions.read_emails as read_emails
import functions.read_excel as read_excel
import functions.create_email_draft as create_email_draft
import re
import json
import os

schema_handle_quotation_request = types.FunctionDeclaration(
    name="handle_quotation_request",
    description="Handles quotation requests by reading emails, finding relevant products in Excel files, and creating draft responses. The price of the furniture is located at the intersection of the row with the name of the body and the column with the name of the fabric.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "days_back": types.Schema(
                type=types.Type.INTEGER,
                description="How many days back to search for quotation emails (default: 7)"
            ),
            "email_limit": types.Schema(
                type=types.Type.INTEGER,
                description="Maximum number of emails to check per keyword (default: 20)"
            )
        },
        required=[],
    ),
)

def load_processed_emails(working_directory):
    """Load list of already processed email IDs"""
    processed_file = os.path.join(working_directory, 'processed_emails.json')
    if os.path.exists(processed_file):
        with open(processed_file, 'r') as f:
            return set(json.load(f))
    return set()

def save_processed_emails(processed_emails, working_directory):
    """Save list of processed email IDs"""
    processed_file = os.path.join(working_directory, 'processed_emails.json')
    with open(processed_file, 'w') as f:
        json.dump(list(processed_emails), f)

def handle_quotation_request(days_back: int = 7, email_limit: int = 50, working_directory: str = "./calculator") -> types.Content:
    """
    Find quotation requests and create draft responses - with duplicate prevention
    """
    try:
        # Load already processed emails
        processed_emails = load_processed_emails(working_directory)
        print(f"DEBUG: Already processed {len(processed_emails)} emails")
        
        quotation_keywords = ["quotation", "price", "wycena", "cena", "quote", "pricing", "estimate", "estimation"]
        
        results = []
        new_processed_emails = processed_emails.copy()
        
        for keyword in quotation_keywords:
            email_response = read_emails.read_emails(
                limit=email_limit,
                subject_contains=keyword,
                days_back=days_back,
                working_directory=working_directory
            )
            
            if hasattr(email_response, 'parts') and email_response.parts:
                email_data = email_response.parts[0].function_response.response
                
                if 'emails' in email_data:
                    print(f"DEBUG: Found {len(email_data['emails'])} emails for keyword '{keyword}'")
                    
                    for email in email_data['emails']:
                        # Create unique identifier for this email
                        email_id = f"{email['sender']}_{email['subject']}_{email['date']}"
                        
                        # Skip if already processed
                        if email_id in processed_emails:
                            print(f"DEBUG: Skipping already processed email: {email['subject']}")
                            continue
                        
                        print(f"DEBUG: Processing NEW email: {email['subject']} from {email['sender']}")
                        
                        # Mark as processed immediately
                        new_processed_emails.add(email_id)
                        
                        # ... rest of your processing logic ...
                        product_info = extract_product_request(email['body_preview'])
                        
                        if product_info:
                            # Look up product in Excel files
                            excel_response = read_excel.read_excel(
                                file_path="B 202.01.01.20 CENNIK SYMPA EUR 2025-04-09 WERSJA 46(WYDRUK).xlsm",
                                working_directory=working_directory
                            )
                            
                            if hasattr(excel_response, 'parts') and excel_response.parts:
                                excel_data = excel_response.parts[0].function_response.response
                                
                                if 'furniture_data' in excel_data:
                                    # Find matching products
                                    matching_products = find_matching_products(
                                        product_info, 
                                        excel_data
                                    )
                                    
                                    if matching_products:
                                        # Generate draft response
                                        draft_body = generate_quotation_response(
                                            email, 
                                            matching_products
                                        )
                                        
                                        # Extract sender email
                                        sender_email = extract_email_address(email['sender'])
                                        
                                        # Create Gmail draft
                                        draft_response = create_email_draft.create_email_draft(
                                            to_email=sender_email,
                                            subject=f"Re: {email['subject']}",
                                            body=draft_body,
                                            working_directory=working_directory
                                        )
                                        
                                        results.append({
                                            "original_email": {
                                                "sender": email['sender'],
                                                "subject": email['subject'],
                                                "date": email['date']
                                            },
                                            "products_found": matching_products,
                                            "draft_created": draft_response.parts[0].function_response.response if hasattr(draft_response, 'parts') else str(draft_response)
                                        })
        
        # Save updated processed emails list
        save_processed_emails(new_processed_emails, working_directory)
        
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="handle_quotation_request",
                response={
                    "processed_emails": len(results),
                    "drafts_created": results,
                    "summary": f"Found {len(results)} NEW quotation requests and created draft responses"
                }
            )]
        )
        
    except Exception as e:
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="handle_quotation_request",
                response={"error": f"Failed to handle quotation requests: {str(e)}"}
            )]
        )

def extract_product_request(email_body):
    """
    Extract product information from email body - enhanced for matrix pricing
    """
    print(f"DEBUG: Analyzing email body: '{email_body}'")
    # Furniture model keywords (add your actual model names)
    furniture_keywords = [
        "amalfi", "avant", "sofa", "chair", "table", "armchair", 
        "sectional", "loveseat", "ottoman", "chaise", "couch", "furniture",
        "bed", "frame", "grey", "elegance", "luxury", "cozy"
    ]
    
    # Body/configuration keywords
    body_keywords = [
        "2.5", "3.5", "2,5", "3,5", "[2,5", "[3,5]", "[3", "3]", "[3]", 
        "seater", "seat", "corner", "left", "right", "lp1", "lp2", "lp3", "lp4", "lp5", "lm", "nt", 
        "pd", "565", "p64x64", "p84x64", "p102x102", "p102x80", "[lm", "lm]", "+", "and"
    ]
    
    # Material keywords
    material_keywords = [
        "fabric", "leather", "torino", "padova", "roma",
        "grade a", "grade b", "grade c", "grade d", "grade e",
        "grade f", "grade g", "grade h", "grade i", "grade j",
        "grade k", "grade l", "grade m", "grade n", "grade o", "grade p",
        "group a", "group b", "group c", "group d", "group e",
        "group f", "group g", "group h", "group i", "group j",
        "group k", "group l", "group m", "group n", "group o", "group p"
    ]
    
    email_lower = email_body.lower()
    found_products = []
    
    # Find all relevant keywords
    all_keywords = furniture_keywords + body_keywords + material_keywords
    
    for keyword in all_keywords:
        if keyword in email_lower:
            found_products.append(keyword)
            print(f"DEBUG: Found keyword '{keyword}' in email")
    
    print(f"DEBUG: Total keywords found: {found_products}")
    return found_products if found_products else None

def find_matching_products(product_keywords, excel_data):
    """
    Find products in Excel data that match the keywords - updated for matrix pricing
    """
    matching_products = []
    
    print(f"DEBUG: Looking for keywords: {product_keywords}")
    
    # Check if we have the new matrix structure
    if 'furniture_data' in excel_data:
        furniture_data = excel_data['furniture_data']
        print(f"DEBUG: Found {len(furniture_data)} furniture items")
        
        for item in furniture_data:
            model_name = str(item.get('model', '')).lower()
            body_type = str(item.get('body', '')).lower()
            description = str(item.get('description', '')).lower()
            
            # Check if any keyword matches model name, body type, or description
            for keyword in product_keywords:
                keyword_lower = str(keyword).lower()
                if (keyword_lower in model_name or 
                    keyword_lower in body_type or 
                    keyword_lower in description):
                    print(f"DEBUG: Found match for keyword '{keyword}' in {model_name}")
                    matching_products.append(item)
                    break  # Avoid duplicates
    else:
        print("DEBUG: No furniture_data found in excel_data")
    
    print(f"DEBUG: Found {len(matching_products)} matching products")
    return matching_products

def generate_quotation_response(original_email, products):
    """
    Generate response with sectional calculation support
    """
    sender_name = extract_name_from_email(original_email['sender'])
    email_body = original_email.get('body_preview', '').lower()
    
    response = f"Dear {sender_name},\n\n"
    response += "Thank you for your inquiry.\n\n"
    
    if not products:
        response += "Unfortunately, we don't have the requested product in our current catalog.\n\n"
        response += "Please contact us for alternative options.\n\n"
        response += "Best regards,\nSales Team"
        return response
    
    # Check if this is a sectional request
    sectional_info = parse_sectional_request(email_body)
    
    if sectional_info['is_sectional']:
        # Handle sectional pricing
        response += calculate_sectional_price(email_body, products, sectional_info)
    else:
        # Handle single block pricing (existing logic)
        response += calculate_single_block_price(email_body, products)
    
    response += "Please let me know if you need any additional information.\n\n"
    response += "Best regards,\nSales Team"
    
    return response
    
    # Extract specific request details from email
    requested_model = None
    requested_body = None
    requested_material = None
    
    # Find model name
    if 'amalfi' in email_body:
        requested_model = 'AMALFI'
    elif 'avant' in email_body:
        requested_model = 'AVANT'
    
    # Find body type
    body_patterns = ['[3]', '[2,5]', '[3,5]', '[4]', '[1,5]', '[2,5', '[3', '3]', '2.5', '3.5']
    for pattern in body_patterns:
        if pattern in email_body:
            requested_body = pattern
            break
    
    # Find fabric grade
    for grade in ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p']:
        if f'fabric {grade}' in email_body:
            requested_material = f'FABRIC_{grade.upper()}'
            break
    
    # Find leather type
    if 'torino' in email_body:
        requested_material = 'LEATHER_TORINO'
    elif 'padova' in email_body:
        requested_material = 'LEATHER_PADOVA'
    elif 'roma' in email_body:
        requested_material = 'LEATHER_ROMA'
    
    # Find the best match
    best_match = None
    best_price = None
    
    for product in products:
        if 'all_material_prices' in product:
            model = product['model'].upper()
            body = str(product['body'])
            
            # Check if this product matches the request
            model_matches = not requested_model or model == requested_model
            body_matches = not requested_body or requested_body in body
            
            if model_matches and body_matches:
                # Check if requested material is available
                if requested_material and requested_material in product['all_material_prices']:
                    best_match = product
                    best_price = product['all_material_prices'][requested_material]
                    break
                elif not requested_material and product['all_material_prices']:
                    # If no specific material requested, use first available fabric
                    fabric_options = {k: v for k, v in product['all_material_prices'].items() if 'FABRIC' in k}
                    if fabric_options:
                        first_fabric = sorted(fabric_options.keys())[0]
                        best_match = product
                        best_price = fabric_options[first_fabric]
                        requested_material = first_fabric
                        break
    
    if best_match and best_price:
        # Generate clean response
        model_name = best_match['model']
        body_type = best_match['body']
        
        # Clean up material name for display
        material_display = ""
        if requested_material:
            if 'FABRIC_' in requested_material:
                grade = requested_material.replace('FABRIC_', '')
                material_display = f" in fabric grade {grade}"
            elif 'LEATHER_' in requested_material:
                leather_type = requested_material.replace('LEATHER_', '')
                material_display = f" in leather {leather_type}"
        
        response += f"The price for {model_name} {body_type}{material_display} is €{best_price}.\n\n"
    else:
        response += "Based on your request, here are the available options:\n\n"
        # Fallback to showing first few products
        for product in products[:2]:
            if 'all_material_prices' in product:
                response += f"• {product['model']} {product['body']}: "
                fabric_options = {k: v for k, v in product['all_material_prices'].items() if 'FABRIC' in k}
                if fabric_options:
                    first_price = list(fabric_options.values())[0]
                    response += f"starting from €{first_price}\n"
        response += "\n"
    
    response += "Please let me know if you need any additional information.\n\n"
    response += "Best regards,\nSales Team"
    
    return response

def extract_email_address(sender_string):
    """
    Extract email address from sender string like 'Name <email@domain.com>'
    """
    import re
    email_match = re.search(r'<([^>]+)>', sender_string)
    if email_match:
        return email_match.group(1)
    
    # If no brackets, assume the whole string is an email
    email_match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', sender_string)
    if email_match:
        return email_match.group(0)
    
    return sender_string  # Fall

def extract_name_from_email(sender_string):
    """
    Extract name from sender string like 'John Doe <john@example.com>' or just 'john@example.com'
    """
    import re
    
    # Try to extract name from 'Name <email>' format
    name_match = re.search(r'^([^<]+)<', sender_string)
    if name_match:
        name = name_match.group(1).strip()
        # Remove quotes if present
        name = name.strip('"').strip("'")
        return name if name else "Valued Customer"
    
    # If no name found, try to extract from email address
    email_match = re.search(r'\b([A-Za-z0-9._%+-]+)@', sender_string)
    if email_match:
        username = email_match.group(1)
        # Convert username to a more readable format
        name = username.replace('.', ' ').replace('_', ' ').title()
        return name
    
    # Fallback
    return "Valued Customer"

def parse_sectional_request(email_body):
    """
    Parse sectional configurations including LM patterns
    """
    import re
    
    # Look for numeric sectional patterns like [3 - 3 - 3]
    numeric_pattern = r'\[([0-9\s\-]+)\]'
    numeric_match = re.search(numeric_pattern, email_body)
    
    if numeric_match:
        # Handle numeric patterns (existing logic)
        config = numeric_match.group(1)
        blocks = [block.strip() for block in config.split('-')]
        # ... existing logic
    
    # Look for letter sectional patterns like [LM - LM]
    letter_pattern = r'\[([A-Z\s\-\+]+)\]'
    letter_match = re.search(letter_pattern, email_body)
    
    if letter_match:
        config = letter_match.group(1)  # e.g., "LM - LM" or "LM + N"
        
        # Split by dash or plus
        if '-' in config:
            blocks = [block.strip() for block in config.split('-')]
        elif '+' in config:
            blocks = [block.strip() for block in config.split('+')]
        else:
            blocks = [config.strip()]
        
        # Convert to armrest notation
        armrest_blocks = []
        for i, block in enumerate(blocks):
            if i == 0:  # First block
                armrest_blocks.append(f"[{block}")
            elif i == len(blocks) - 1:  # Last block
                armrest_blocks.append(f"{block}]")
            else:  # Middle blocks
                armrest_blocks.append(block)
        
        return {
            'is_sectional': True,
            'original_config': f"[{config}]",
            'blocks': armrest_blocks,
            'block_count': len(armrest_blocks)
        }
    
    return {'is_sectional': False}

def calculate_sectional_price(email_body, products, sectional_info):
    """
    Calculate sectional price with proper armrest configurations
    """
    print(f"DEBUG: Sectional calculation started")
    print(f"DEBUG: sectional_info = {sectional_info}")
    
    requested_model = 'AMALFI' if 'amalfi' in email_body else 'AVANT' if 'avant' in email_body else None
    
    # Find fabric grade
    requested_material = None
    for grade in ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p']:
        if f'fabric {grade}' in email_body:
            requested_material = f'FABRIC_{grade.upper()}'
            break
    
    print(f"DEBUG: requested_model = {requested_model}, requested_material = {requested_material}")
    
    if not requested_model or not requested_material:
        return "Please specify the model and fabric grade for accurate sectional pricing.\n\n"
    
    # Calculate price for each block with correct armrest configuration
    block_prices = []
    total_price = 0
    block_details = []
    
    for i, block_config in enumerate(sectional_info['blocks']):
        print(f"DEBUG: Processing block {i+1}: '{block_config}'")
        
        # Map armrest configurations to Excel lookup
        excel_lookup_config = map_armrest_config(block_config)
        print(f"DEBUG: Mapped '{block_config}' → '{excel_lookup_config}'")
        
        block_price = None
        
        # Show what we're looking for in products
        print(f"DEBUG: Looking for model='{requested_model}' body='{excel_lookup_config}'")
        
        # Find matching product for this configuration
        for product in products:
            if 'all_material_prices' in product:
                model = product['model'].upper()
                body = str(product['body'])
                
                print(f"DEBUG: Checking product: model='{model}' body='{body}'")
                
                # Match the mapped configuration
                if model == requested_model and body == excel_lookup_config:
                    print(f"DEBUG: Found matching product!")
                    if requested_material in product['all_material_prices']:
                        block_price = float(product['all_material_prices'][requested_material])
                        print(f"DEBUG: Found price: €{block_price}")
                        block_details.append({
                            'config': block_config,
                            'price': block_price,
                            'description': get_block_description(block_config)
                        })
                        break
                    else:
                        print(f"DEBUG: Material '{requested_material}' not found in product")
        
        if block_price:
            block_prices.append(block_price)
            total_price += block_price
        else:
            print(f"DEBUG: No price found for '{block_config}' (looked for '{excel_lookup_config}')")
            return f"Could not find pricing for {requested_model} {block_config} configuration.\n\n"
    
    # ... rest of function
    
    # Generate detailed response
    material_display = requested_material.replace('FABRIC_', 'fabric grade ')
    
    response = f"The price for {requested_model} {sectional_info['original_config']} sectional in {material_display} is €{total_price}.\n\n"
    
    # Add detailed breakdown
    response += "Configuration breakdown:\n"
    for i, detail in enumerate(block_details):
        response += f"• Block {i+1}: {detail['config']} ({detail['description']}) - €{detail['price']}\n"
    
    response += f"\nTotal sectional price: €{total_price}\n\n"
    
    return response

def calculate_single_block_price(email_body, products):
    """
    Handle single block pricing (your existing logic)
    """
    # Extract specific request details from email
    requested_model = None
    requested_body = None
    requested_material = None
    
    # Find model name
    if 'amalfi' in email_body:
        requested_model = 'AMALFI'
    elif 'avant' in email_body:
        requested_model = 'AVANT'
    
    # Find body type
    body_patterns = ['[3]', '[2,5]', '[3,5]', '[4]', '[1,5]', '[2,5', '[3', '3]', '2.5', '3.5']
    for pattern in body_patterns:
        if pattern in email_body:
            requested_body = pattern
            break
    
    # Find fabric grade
    for grade in ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p']:
        if f'fabric {grade}' in email_body:
            requested_material = f'FABRIC_{grade.upper()}'
            break
    
    # Find leather type
    if 'torino' in email_body:
        requested_material = 'LEATHER_TORINO'
    elif 'padova' in email_body:
        requested_material = 'LEATHER_PADOVA'
    elif 'roma' in email_body:
        requested_material = 'LEATHER_ROMA'
    
    # Find the best match
    best_match = None
    best_price = None
    
    for product in products:
        if 'all_material_prices' in product:
            model = product['model'].upper()
            body = str(product['body'])
            
            # Check if this product matches the request
            model_matches = not requested_model or model == requested_model
            body_matches = not requested_body or requested_body in body
            
            if model_matches and body_matches:
                # Check if requested material is available
                if requested_material and requested_material in product['all_material_prices']:
                    best_match = product
                    best_price = product['all_material_prices'][requested_material]
                    break
                elif not requested_material and product['all_material_prices']:
                    # If no specific material requested, use first available fabric
                    fabric_options = {k: v for k, v in product['all_material_prices'].items() if 'FABRIC' in k}
                    if fabric_options:
                        first_fabric = sorted(fabric_options.keys())[0]
                        best_match = product
                        best_price = fabric_options[first_fabric]
                        requested_material = first_fabric
                        break
    
    if best_match and best_price:
        # Generate clean response
        model_name = best_match['model']
        body_type = best_match['body']
        
        # Clean up material name for display
        material_display = ""
        if requested_material:
            if 'FABRIC_' in requested_material:
                grade = requested_material.replace('FABRIC_', '')
                material_display = f" in fabric grade {grade}"
            elif 'LEATHER_' in requested_material:
                leather_type = requested_material.replace('LEATHER_', '')
                material_display = f" in leather {leather_type}"
        
        return f"The price for {model_name} {body_type}{material_display} is €{best_price}.\n\n"
    else:
        response = "Based on your request, here are the available options:\n\n"
        
def get_block_description(block_config):
    """
    Convert armrest notation to human-readable description
    """
    if block_config.startswith('[') and block_config.endswith(']'):
        return "both armrests"
    elif block_config.startswith('['):
        return "left armrest only"
    elif block_config.endswith(']'):
        return "right armrest only"  
    else:
        return "no armrests"

def map_armrest_config(block_config):
    """
    Map sectional armrest configurations to Excel lookup values
    """
    # Extract the number from the configuration
    import re
    number_match = re.search(r'(\d+)', block_config)
    if not number_match:
        return block_config
    
    number = number_match.group(1)
    
    # Map configurations to what exists in Excel
    if block_config == f"[{number}]":  # Both armrests
        return f"[{number}]"  # Exists in Excel
    elif block_config == f"[{number}":  # Left armrest only
        return f"[{number}"   # Exists in Excel
    elif block_config == f"{number}]":  # Right armrest only
        return f"[{number}"   # Use LEFT armrest price (same as right)
    elif block_config == number:        # No armrests
        return number         # Exists in Excel as "3"
    
    return block_config  # Fallback