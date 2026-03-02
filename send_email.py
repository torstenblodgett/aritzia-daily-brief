"""
send_email.py
Send the daily briefing via Gmail SMTP using an App Password.

Required environment variables
-------------------------------
  GMAIL_SENDER        your Gmail address   e.g. you@gmail.com
  GMAIL_APP_PASSWORD  16-char App Password (NOT your normal Gmail password)

How to create a Gmail App Password
-----------------------------------
  1. Enable 2-Step Verification on your Google Account.
  2. Go to https://myaccount.google.com/apppasswords
  3. Select app: Mail  |  device: Other (name it "Daily Brief")
  4. Copy the 16-character password — paste it into your GitHub Secret.
"""

import os
import smtplib
from datetime import datetime
from email.mime.text import MIMEText


def send_email(briefing_text: str, config: dict) -> None:
    """
    Send briefing_text as a plain-text email via Gmail SMTP (STARTTLS, port 587).

    Raises
    ------
    KeyError   if GMAIL_SENDER or GMAIL_APP_PASSWORD env vars are not set
    smtplib.*  on connection / authentication failure
    """
    sender    = os.environ['GMAIL_SENDER']
    password  = os.environ['GMAIL_APP_PASSWORD']
    recipient = config['email']['recipient']

    today   = datetime.now().strftime('%B %d, %Y')
    subject = f'Aritzia Daily Brief | {today}'

    msg = MIMEText(briefing_text, 'plain', 'utf-8')
    msg['From']    = sender
    msg['To']      = recipient
    msg['Subject'] = subject

    with smtplib.SMTP('smtp.gmail.com', 587) as server:
        server.ehlo()
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, recipient, msg.as_string())

    print(f'Email sent  →  {recipient}')
    print(f'Subject     :  {subject}')


# ---------------------------------------------------------------------------
# CLI smoke-test  (requires env vars to be set)
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    import json

    with open('config.json') as f:
        cfg = json.load(f)

    test_body = (
        'ARITZIA DAILY BRIEF | TEST\n'
        '============================================================\n\n'
        '30-SECOND EXECUTIVE SUMMARY\n'
        '- This is a test email from the Aritzia Daily Brief pipeline.\n'
        '- If you received this, SMTP credentials are working correctly.\n'
        '- No real stories are included in this test.\n\n'
        '============================================================\n'
        'END OF BRIEF\n'
    )

    send_email(test_body, cfg)
