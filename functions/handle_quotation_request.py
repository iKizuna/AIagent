from google.genai import types
import functions.read_emails as read_emails
import functions.read_excel as read_excel
import functions.create_email_draft as create_email_draft
import re

schema_handle_quotation_request = types.FunctionDeclaration(
    name="handle_quotation_request",
    description="Handles quotation requests by reading emails, finding relevant products in Excel files, and creating draft responses.",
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

def handle_quotation_request(days_back: int = 7, email_limit: int = 50, working_directory: str = "./calculator") -> types.Content:
    """
    Find quotation requests and create draft responses
    """
    try:
        # Keywords to look for in email subjects
        quotation_keywords = ["quotation", "price", "wycena", "cena", "quote", "pricing"]
        
        results = []
        processed_emails = set()  # Avoid duplicates
        
        # Search for emails with quotation keywords
        for keyword in quotation_keywords:
            # Read emails with this keyword
            email_response = read_emails.read_emails(
                limit=email_limit,
                subject_contains=keyword,
                days_back=days_back,
                working_directory=working_directory
            )
            
            # Extract emails from response
            if hasattr(email_response, 'parts') and email_response.parts:
                email_data = email_response.parts[0].function_response.response
                
                if 'emails' in email_data:
                    for email in email_data['emails']:
                        # Create unique identifier to avoid processing same email twice
                        email_id = f"{email['sender']}_{email['subject']}_{email['date']}"
                        
                        if email_id in processed_emails:
                            continue
                        processed_emails.add(email_id)
                        
                        # Analyze email content for product requests
                        product_info = extract_product_request(email['body_preview'])
                        
                        if product_info:
                            # Look up product in Excel files
                            excel_response = read_excel.read_excel(
                                file_path="sofa_price_list.xlsx",
                                working_directory=working_directory
                            )
                            
                            if hasattr(excel_response, 'parts') and excel_response.parts:
                                excel_data = excel_response.parts[0].function_response.response
                                
                                if 'data' in excel_data:
                                    # Find matching products
                                    matching_products = find_matching_products(
                                        product_info, 
                                        excel_data['data']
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
        
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="handle_quotation_request",
                response={
                    "processed_emails": len(results),
                    "drafts_created": results,
                    "summary": f"Found {len(results)} quotation requests and created draft responses"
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
    Extract product information from email body
    """
    # Common furniture keywords
    furniture_keywords = [
        "sofa", "chair", "table", "bed", "armchair", "dining", "comfort",
        "classic", "modern", "luxury", "oak", "elegance", "cozy"
    ]
    
    email_lower = email_body.lower()
    found_products = []
    
    for keyword in furniture_keywords:
        if keyword in email_lower:
            found_products.append(keyword)
    
    return found_products if found_products else None

def find_matching_products(product_keywords, excel_data):
    """
    Find products in Excel data that match the keywords
    """
    matching_products = []
    
    for row in excel_data:
        product_name = row.get('Product Name', '').lower()
        category = row.get('Category', '').lower()
        
        # Check if any keyword matches product name or category
        for keyword in product_keywords:
            if keyword.lower() in product_name or keyword.lower() in category:
                matching_products.append(row)
                break  # Avoid duplicates
    
    return matching_products

def generate_quotation_response(original_email, products):
    """
    Generate a professional quotation response
    """
    sender_name = extract_name_from_email(original_email['sender'])
    
    # Start with greeting
    response = f"Dear {sender_name},\n\n"
    response += "Thank you for your inquiry about our furniture products.\n\n"
    response += "Based on your request, here are the available products and pricing:\n\n"
    
    # Add product details
    for product in products:
        response += f"• {product['Product Name']}\n"
        response += f"  SKU: {product['SKU']}\n"
        response += f"  Price: ${product['Price']}\n"
        response += f"  Stock: {product['Stock']} units available\n"
        response += f"  Category: {product['Category']}\n\n"
    
    # Add closing
    response += "Please let me know if you need any additional information or would like to proceed with an order.\n\n"
    response += "Best regards,\n"
    response += "Sales Team"
    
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