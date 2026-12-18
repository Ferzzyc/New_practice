#python -m aiosmtpd -n -l localhost:1025

import os
import smtplib
from email.message import EmailMessage

class EmailSender:
    def __init__(self):
        self.smtp_host = os.getenv("SMTP_HOST", "localhost")
        self.smtp_port = int(os.getenv("SMTP_PORT", "1025"))
        self.smtp_user = os.getenv("SMTP_USER", "noreply@example.com")

    def send_vacancy_application_email(
        self,
        recipient_email: str,
        vacancy_title: str,
        applicant_id: int,
        applicant_login: str,   
        resume_url: str,
        cover_letter: str | None = None
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = f"Новый отклик на вакансию: {vacancy_title}"
        msg["From"] = self.smtp_user
        msg["To"] = recipient_email

        body = (
            f"ID Пользователя: {applicant_id}\n"
            f"Логин: {applicant_login}\n"
            f"Резюме кандидата: {resume_url}"
        )
        if cover_letter:
            body += f"\nСопроводительное письмо: {cover_letter}"

        msg.set_content(body)

        with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
            server.send_message(msg)