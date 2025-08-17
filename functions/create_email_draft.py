import os
import base64
from email.mime.text import MIMEText
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.genai import types

# Gmail API scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.compose']

schema_create_email_draft = types.FunctionDeclaration(
    name="create_email_draft",
    description="Creates a draft email in Gmail. Use this to prepare quotation responses based on Excel data.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "to_email": types.Schema(
                type=types.Type.STRING,
                description="Recipient email address"
            ),
            "subject": types.Schema(
                type=types.Type.STRING,
                description="Email subject line"
            ),
            "body": types.Schema(
                type=types.Type.STRING,
                description="Email body content"
            ),
            "reply_to_message_id": types.Schema(
                type=types.Type.STRING,
                description="Optional: Message ID to reply to"
            )
        },
        required=["to_email", "subject", "body"],
    ),
)

def create_email_draft(to_email: str, subject: str, body: str, reply_to_message_id: str = None, working_directory: str = "./calculator") -> types.Content:
    """
    Create a draft email in Gmail
    """
    try:
        # Gmail API authentication
        creds = None
        token_path = os.path.join(working_directory, 'gmail_token.json')
        credentials_path = os.path.join(working_directory, 'gmail_credentials.json')
        
        # Load existing token
        if os.path.exists(token_path):
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        
        # If no valid credentials, authenticate
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(credentials_path):
                    raise FileNotFoundError("Gmail credentials file not found. Please set up Gmail API credentials.")
                
                flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
                creds = flow.run_local_server(port=0)
            
            # Save credentials for next run
            with open(token_path, 'w') as token:
                token.write(creds.to_json())
        
        # Build Gmail service
        service = build('gmail', 'v1', credentials=creds)
        
        # Create email message
        message = MIMEText(body)
        message['to'] = to_email
        message['subject'] = subject
        
        # Convert to Gmail format
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        
        # Create draft
        draft_body = {
            'message': {
                'raw': raw_message
            }
        }
        
        # If replying to a message, add thread ID
        if reply_to_message_id:
            # Get the original message to find thread ID
            original_msg = service.users().messages().get(userId='me', id=reply_to_message_id).execute()
            draft_body['message']['threadId'] = original_msg['threadId']
        
        # Create the draft
        draft = service.users().drafts().create(userId='me', body=draft_body).execute()
        
        result = {
            "draft_id": draft['id'],
            "message": f"Draft created successfully for {to_email}",
            "subject": subject,
            "gmail_draft_url": f"https://mail.google.com/mail/u/0/#drafts/{draft['id']}"
        }
        
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="create_email_draft",
                response=result
            )]
        )
        
    except Exception as e:
        return types.Content(
            role="tool",
            parts=[types.Part.from_function_response(
                name="create_email_draft",
                response={"error": f"Failed to create email draft: {str(e)}"}
            )]
        )