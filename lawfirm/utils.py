from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from django.templatetags.static import static
from django.contrib.sites.models import Site


def send_welcome_email(user_email, user_name):
    subject = "Welcome to Advocate Now"
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [user_email]

    # ✅ Build absolute URL for logo in static folder
    current_site = Site.objects.get_current()
    logo_url = f"http://{current_site.domain}{static('law/advocate_logo.jpg')}"

    text_content = f"Welcome to Advocate Now, {user_name}!"
    html_content = f"""
    <html>
      <body>
        <div style="text-align:center; font-family: Arial, sans-serif; color:#333;">
          <img src="{logo_url}" alt="Advocate Now Logo" width="150" style="margin-bottom:20px;">
          <h2>Welcome to Advocate Now</h2>
          <p>Dear {user_name},</p>
          <p>We are pleased to have you join our platform. You may now proceed to explore and use our system.</p>
          <p style="margin-top:20px;">Best regards,<br><b>Advocate Now Team</b></p>
        </div>
      </body>
    </html>
    """

    msg = EmailMultiAlternatives(subject, text_content, from_email, recipient_list)
    msg.attach_alternative(html_content, "text/html")
    msg.send()
