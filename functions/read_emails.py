import imaplib
import email
from email.header import decode_header
import os
from datetime import datetime, timedelta
from google.genai import types

# Define the schema for the function
schema_read_emails = types.FunctionDeclaration(
    name="read_emails",
    description="Reads emails from an email account using IMAP. Can search by sender, subject, date range, or read recent emails.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "limit": types.Schema(
                type=types.Type.INTEGER,
                description="Number of recent emails to fetch (default: 10, max: 50)"
            ),
            "sender": types.Schema(
                type=types.Type.STRING,
                description="Filter emails by sender email address"
            ),
            "subject_contains": types.Schema(
                type=types.Type.STRING,
                description="Filter emails containing specific text in subject"
            ),
            "days_back": types.Schema(
                type=types.Type.INTEGER,
                description="How many days back to search (default: 7)"
            ),
            "folder": types.Schema(
                type=types.Type.STRING,
                description="Email folder to search (default: 'INBOX')"
            )
        },
        required=[],
    ),
)

def read_emails(limit: int = 10, sender: str = None, subject_contains: str = None, 
               days_back: int = 7, folder: str = "INBOX", working_directory: str = "./calculator") -> types.Content:
    """
    Read emails using IMAP
    """
    try:
        # Get email credentials from environment variables
        email_address = os.getenv('EMAIL_ADDRESS')
        email_password = os.getenv('EMAIL_PASSWORD')  # Use app password for Gmail/Outlook
        imap_server = os.getenv('IMAP_SERVER', 'outlook.office365.com')  # Default to Outlook
        imap_port = int(os.getenv('IMAP_PORT', '993'))
        
        if not email_address or not email_password:
            raise ValueError("Email credentials not found. Set EMAIL_ADDRESS and EMAIL_PASSWORD environment variables.")
        
        # Connect to IMAP server
        print(f"DEBUG: Connecting to {imap_server}:{imap_port}")
        mail = imaplib.IMAP4_SSL(imap_server, imap_port)
        mail.login(email_address, email_password)
        
        # Select folder
        mail.select(folder)
        
        # Build search criteria
        search_criteria = []
        
        # Date filter
        since_date = (datetime.now() - timedelta(days=days_back)).strftime("%d-%b-%Y")
        search_criteria.append(f'SINCE "{since_date}"')
        
        # Sender filter
        if sender:
            search_criteria.append(f'FROM "{sender}"')
            
        # Subject filter
        if subject_contains:
            search_criteria.append(f'SUBJECT "{subject_contains}"')
        
        # Search emails
        search_string = " ".join(search_criteria) if search_criteria else "ALL"
        print(f"DEBUG: Searching with criteria: {search_string}")
        
        status, messages = mail.search(None, search_string)
        email_ids = messages[0].split()
        
        # Limit results
        email_ids = email_ids[-limit:] if len(email_ids) > limit else email_ids
        email_ids.reverse()  # Most recent first
        
        emails = []
        
        for email_id in email_ids:
            # Fetch email
            status, msg_data = mail.fetch(email_id, "(RFC822)")
            
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    
                    # Decode subject
                    subject = decode_header(msg["Subject"])[0][0]
                    if isinstance(subject, bytes):
                        subject = subject.decode()
                    
                    # Get sender
                    sender_email = msg.get("From")
                    
                    # Get date
                    date = msg.get("Date")
                    
                    # Get email body
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain":
                                body = part.get_payload(decode=True).decode()
                                break
                    else:
                        body = msg.get_payload(decode=True).decode()
                    
                    # Limit body length for preview
                    body_preview = body[:500] + "..." if len(body) > 500 else body
                    
                    emails.append({
                        "subject": subject,
                        "sender": sender_email,
                        "date": date,
                        "body_preview": body_preview,
                        "full_body_length": len(body)
                    })
        
        # Close connection
        mail.close()
        mail.logout()
        
        result = {
            "emails": emails,
            "total_found": len(emails),
            "search_criteria": {
                "folder": folder,
                "days_back": days_back,
                "sender": sender,
                "subject_contains": subject_contains,
                "limit": limit
            }
        }
        
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="read_emails",
                response=result
            )]
        )
        
    except Exception as e:
        print(f"DEBUG: Email error: {str(e)}")
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="read_emails",
                response={"error": f"Failed to read emails: {str(e)}"}
            )]
        )