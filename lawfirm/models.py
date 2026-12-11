# lawfirm/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

# ---------------------------
# User Profile
# ---------------------------
class Profile(models.Model):
    ROLE_CHOICES = (
        ('client', 'Client'),
        ('lawyer', 'Lawyer'),
        ('admin', 'Admin'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')

    def __str__(self):
        return f"{self.user.username} - {self.role}"


# ---------------------------
# Lawyer
# ---------------------------
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator

class Lawyer(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    
    SPECIALIZATION_CHOICES = [
        ('divorce', 'Divorce Lawyer'),
        ('criminal', 'Criminal Lawyer'),
        ('corporate', 'Corporate Lawyer'),
        ('family', 'Family Lawyer'),
        ('property', 'Property Lawyer'),
    ]
    
    name = models.CharField(max_length=100)
    specialization = models.CharField(max_length=50, choices=SPECIALIZATION_CHOICES)
    email = models.EmailField()
    phone = models.CharField(
        max_length=20,
        validators=[RegexValidator(
            regex=r'^\+?1?\d{9,15}$',
            message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed."
        )]
    )

    certification = models.FileField(
        upload_to='certifications/',
        null=True,
        blank=True,
        help_text="Upload a valid certification document (PDF or image)."
    )
    is_approved = models.BooleanField(default=False, help_text="Admin approval required before access.")

    def __str__(self):
        return f"{self.name} ({self.get_specialization_display()})"





# ---------------------------
# Case
# ---------------------------
# models.py
from django.db import models
from django.contrib.auth.models import User

class Case(models.Model):
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('closed', 'Closed'),
    ]
    title = models.CharField(max_length=200)
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cases_as_client')
    lawyer = models.ForeignKey('Lawyer', on_delete=models.CASCADE, related_name='cases_as_lawyer')
    notes = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title


# ---------------------------
# Case Tracking
# ---------------------------
CASE_STATUS_CHOICES = [
    ('scheduled', 'Scheduled'),
    ('ongoing', 'Ongoing'),
    ('completed', 'Completed'),
    ('cancelled', 'Cancelled'),
]

class CaseTrack(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, null=True, blank=True)
    status = models.CharField(max_length=20, choices=CASE_STATUS_CHOICES, default='scheduled')
    notes = models.TextField(blank=True)
    next_court_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Case {self.id} - {self.appointment.client.username} with {self.appointment.lawyer.name}"



class CaseUpdate(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='updates')
    updated_by = models.ForeignKey(User, on_delete=models.CASCADE)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Case.STATUS_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']  # newest first

    def __str__(self):
        return f"{self.case.title} update by {self.updated_by.username}"



# ---------------------------
# Appointment
# ---------------------------
class Appointment(models.Model):
    STATUS_CHOICES = [
        ('upcoming', 'Upcoming'),
        ('cancelled', 'Cancelled'),
        ('postponed', 'Postponed'),
        ('completed', 'Completed'),
    ]
    client = models.ForeignKey(User, on_delete=models.CASCADE)
    lawyer = models.ForeignKey(Lawyer, on_delete=models.CASCADE)
    date = models.DateField()
    time = models.TimeField()
    details = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')

    def __str__(self):
        return f"Appointment with {self.lawyer.name} on {self.date} at {self.time}"




# ---------------------------
# Availability
# ---------------------------
class Availability(models.Model):
    lawyer = models.ForeignKey(Lawyer, on_delete=models.CASCADE, related_name="availabilities")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()

    def __str__(self):
        return f"{self.lawyer} - {self.date} {self.start_time}-{self.end_time}"


# ---------------------------
# Messages
# ---------------------------
class Message(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    subject = models.CharField(max_length=255, blank=True)
    body = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    def __str__(self):
        return self.subject or "No Subject"


# ---------------------------
# Feedback
# ---------------------------
from django.db import models
from django.contrib.auth.models import User
from .models import Lawyer  # make sure you import Lawyer

class Feedback(models.Model):
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedbacks")
    lawyer = models.ForeignKey(Lawyer, on_delete=models.CASCADE, related_name="feedbacks", null=True, blank=True)
    rating = models.IntegerField()
    review = models.TextField()
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback by {self.client.username} for {self.lawyer.name} - {self.rating}/5"


# ---------------------------
# Notification
# ---------------------------
class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    appointment = models.ForeignKey(Appointment, on_delete=models.SET_NULL, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.user.username} - {self.title}"


from django.db import models
from django.contrib.auth.models import User

class EditRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('denied', 'Denied'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    reason = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"{self.user.username} - {self.status}"

class CaseHistory(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE)
    updated_by = models.ForeignKey(User, on_delete=models.CASCADE)
    notes = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
