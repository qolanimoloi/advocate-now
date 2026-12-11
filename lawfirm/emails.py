from django.core.mail import send_mail
from django.conf import settings

def send_welcome_email(to_email, name):
    subject = "Welcome to Advocate Now"
    message = f"Hello {name},\n\nWelcome to Advocate Now! Your account has been created successfully."
    from_email = settings.DEFAULT_FROM_EMAIL
    send_mail(subject, message, from_email, [to_email])
