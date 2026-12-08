import os
import secrets
import smtplib
import random
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import secrets

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "://gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
FROM_EMAIL = os.getenv("FROM_EMAIL", SMTP_USER)


def generate_otp(length: int = 6) -> str:
    return "".join(
        str(secrets.randbelow(10))
        for _ in range(length)
    )


def create_otp_email_template(recipient_email: str, otp: str) -> MIMEMultipart:
    message = MIMEMultipart("alternative")
    message["Subject"] = "VibeLink - Your Verification OTP"
    message["From"] = FROM_EMAIL
    message["To"] = recipient_email

    text_body = f"Your VibeLink verification code is: {otp}. It expires in 5 minutes."
    html_body = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6;">
        <h2>VibeLink Verification</h2>
        <p>Use the following One-Time Password (OTP) to complete your verification:</p>
        <h1 style="letter-spacing: 4px; color: #2b6cb0;">{otp}</h1>
        <p>This code is valid for 5 minutes. Do not share it with anyone.</p>
      </body>
    </html>
    """

    message.attach(MIMEText(text_body, "plain"))
    message.attach(MIMEText(html_body, "html"))
    return message


def send_otp_email(recipient_email: str, otp: str) -> bool:
    if not SMTP_USER or not SMTP_PASSWORD:
        raise ValueError("SMTP credentials are missing in environment variables.")

    message = create_otp_email_template(recipient_email, otp)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(FROM_EMAIL, recipient_email, message.as_string())
        return True
    except smtplib.SMTPAuthenticationError as e:
        print(f"SMTP authentication failed: {e}")
        return False
    except smtplib.SMTPException as e:
        print(f"SMTP error occurred while sending email: {e}")
        return False
    except Exception as e:
        print(f"Unexpected error sending email: {e}")
        return False
