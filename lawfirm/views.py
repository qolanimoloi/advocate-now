# lawfirm/views.py
from ast import Del
import datetime
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from functools import wraps

from .models import Feedback, Profile, Appointment, Case, Message, Lawyer
from .utils import send_welcome_email


def landing(request):
    return render(request, 'law/landing.html')

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User
from .models import Lawyer
from .emails import send_welcome_email  # if you have this
from django.core.files.storage import FileSystemStorage

def signup(request):
    if request.method == "POST":
        role = request.POST.get('role', 'client').lower()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        phone = request.POST.get('phone')

        # ✅ Password match
        if password != confirm_password:
            messages.error(request, "Passwords do not match")
            return redirect('signup')

        # ✅ Unique email check
        if User.objects.filter(username=email).exists():
            messages.error(request, "An account with that email already exists.")
            return redirect('signup')

        # ✅ Prevent invalid roles
        if role not in ['client', 'lawyer']:
            messages.error(request, "Invalid role selected.")
            return redirect('signup')

        # ✅ Create user
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )

        # ✅ Update profile safely
        profile = user.profile  # assuming signal creates profile
        profile.role = role
        profile.save()

        # ✅ Send welcome email
        send_welcome_email(user.email, f"{user.first_name} {user.last_name}")

        # ✅ Handle lawyer signup
        if role == 'lawyer':
            specialization = request.POST.get('specialization', '').strip()
            certification_file = request.FILES.get('certification')  # 👈 new

            if not specialization:
                messages.error(request, "Please select a specialization.")
                user.delete()
                return redirect('signup')

            # Create Lawyer record with certification file
            Lawyer.objects.create(
                user=user,
                name=f"{first_name} {last_name}",
                email=email,
                specialization=specialization,
                phone=phone,
                certification=certification_file,  # 👈 save file here
                is_approved=False,  # 👈 admin must approve
            )

            messages.success(
                request,
                "Your lawyer account has been created and is pending admin approval. You will be notified once approved."
            )

        else:
            messages.success(request, "Account created successfully. Please log in.")

        return redirect('login')

    return render(request, 'law/signup.html')

from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from .models import Lawyer

def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password")

        user_obj = User.objects.filter(email=email).first()
        if not user_obj:
            messages.error(request, "Invalid email or password.")
            return redirect("login")

        user = authenticate(request, username=user_obj.username, password=password)
        if user is not None:
            # Check if lawyer is approved
            try:
                lawyer = Lawyer.objects.get(user=user)
                if not lawyer.is_approved:
                    messages.error(request, "Your lawyer account has not been approved by the admin yet.")
                    return redirect("login")
            except Lawyer.DoesNotExist:
                pass  # user is not a lawyer, continue normally

            login(request, user)

            # Superuser → Admin Dashboard
            if user.is_superuser:
                return redirect("admin_dashboard")

            # Redirect based on profile role
            profile = getattr(user, "profile", None)
            if profile:
                if profile.role == "lawyer":
                    return redirect("lawyer_dashboard")
                elif profile.role == "client":
                    return redirect("client_dashboard")
                else:
                    messages.error(request, "Your account role is not recognized.")
            else:
                messages.error(request, "Profile not found. Contact admin.")

            return redirect("login")  # fallback
        else:
            messages.error(request, "Invalid email or password.")
            return redirect("login")

    return render(request, "law/login.html")



# Admin dashboard
def is_admin(user):
    return user.is_superuser

@login_required
@user_passes_test(is_admin, login_url="/login/")
def admin_dashboard(request):
    total_users = User.objects.count()
    total_clients = Profile.objects.filter(role='client').count()
    total_lawyers = Lawyer.objects.count()
    total_appointments = Appointment.objects.count()
    total_cases = Case.objects.count()

    recent_appointments = Appointment.objects.order_by('-date')[:5]
    recent_cases = Case.objects.order_by('-updated_at')[:5]

    context = {
        'total_users': total_users,
        'total_clients': total_clients,
        'total_lawyers': total_lawyers,
        'total_appointments': total_appointments,
        'total_cases': total_cases,
        'recent_appointments': recent_appointments,
        'recent_cases': recent_cases,
    }
    return render(request, 'law/admin_dashboard.html', context)


def logout_view(request):
    logout(request)
    messages.info(request, "Logged out.")
    return redirect('landing')


# Role-check decorator
def role_required(allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            profile = getattr(request.user, 'profile', None)
            if profile and profile.role in allowed_roles:
                return view_func(request, *args, **kwargs)
            messages.error(request, "You do not have permission to view that page.")
            return redirect('landing')
        return _wrapped
    return decorator


@login_required
def client_dashboard(request):
    total_appointments = Appointment.objects.filter(client=request.user).count()
    upcoming_appointments = Appointment.objects.filter(client=request.user, status='upcoming').count()
    total_feedback = Feedback.objects.filter(client=request.user).count()

    upcoming_list = Appointment.objects.filter(client=request.user, status='upcoming').order_by('date', 'time')[:5]
    feedback_list = Feedback.objects.filter(client=request.user).order_by('-date')[:5]

    context = {
        'total_appointments': total_appointments,
        'upcoming_appointments': upcoming_appointments,
        'total_feedback': total_feedback,
        'upcoming_list': upcoming_list,
        'feedback_list': feedback_list,
    }
    return render(request, 'law/client_dashboard.html', context)


@role_required(['lawyer'])
def lawyer_dashboard(request):
    try:
        lawyer = Lawyer.objects.get(user=request.user)
    except Lawyer.DoesNotExist:
        messages.error(request, "Lawyer profile not found.")
        return redirect('landing')

    counts = {
        'appointments': Appointment.objects.filter(lawyer=lawyer).count(),
        'cases': Case.objects.filter(lawyer=lawyer).count(),
        'messages': Message.objects.filter(recipient=request.user, read=False).count(),
    }

    upcoming_appointments = Appointment.objects.filter(lawyer=lawyer, status='upcoming').order_by('date')[:12]
    active_cases = Case.objects.filter(lawyer=lawyer, status='active').order_by('-updated_at')[:12]
    unread_messages = Message.objects.filter(recipient=request.user, read=False).order_by('-sent_at')[:12]

    context = {
        'counts': counts,
        'upcoming_appointments': upcoming_appointments,
        'active_cases': active_cases,
        'unread_messages': unread_messages,
    }
    return render(request, 'law/lawyer_dashboard.html', context)

# Admin dashboard — only for users with role 'admin'

# Placeholder views used by quick-action buttons (you can implement them later)
@login_required
def find_lawyer(request):
    return render(request, 'law/find_lawyer.html')



# lawfirm/views.py

from django.db.models import Max
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.templatetags.static import static
import datetime

from .models import Lawyer, Availability, Appointment

@login_required
def Book_Lawyer(request):
    today = datetime.date.today()
    selected_specialization = request.GET.get('specialization', '')

    # Filter lawyers based on specialization
    if selected_specialization:
        lawyers = Lawyer.objects.filter(specialization=selected_specialization)
    else:
        lawyers = Lawyer.objects.all()

    # Attach future availabilities and latest feedback
    for lawyer in lawyers:
        future_slots = lawyer.availabilities.filter(date__gte=today)
        for slot in future_slots:
            slot.is_booked = Appointment.objects.filter(
                lawyer=lawyer,
                date=slot.date,
                time=slot.start_time
            ).exists()
        lawyer.future_availabilities = future_slots
        lawyer.latest_feedback = lawyer.feedbacks.order_by('-id').first()

    context = {
        'lawyers': lawyers,
        'specializations': Lawyer.SPECIALIZATION_CHOICES,
        'selected_specialization': selected_specialization,
        'today': today,
    }

    # Handle POST booking — with EMAIL sending
    if request.method == 'POST':
        slot_id = request.POST.get('slot_id')
        lawyer_id = request.POST.get('lawyer_id')
        lawyer_obj = get_object_or_404(Lawyer, id=lawyer_id)
        slot_obj = get_object_or_404(Availability, id=slot_id)

        # Prevent double booking for the same slot
        if Appointment.objects.filter(
            lawyer=lawyer_obj,
            date=slot_obj.date,
            time=slot_obj.start_time
        ).exists():
            messages.error(request, "This slot has already been booked.")
            return redirect('Book_Lawyer')

        # Create the appointment
        appointment = Appointment.objects.create(
            client=request.user,
            lawyer=lawyer_obj,
            date=slot_obj.date,
            time=slot_obj.start_time,
            details="",
            status="upcoming"
        )

        # --- EMAIL NOTIFICATION SECTION (with logo) --- #
        try:
            logo_url = request.build_absolute_uri(static('images/advocate_logo.jpg'))

            # Email to Client (HTML)
            subject_client = "Appointment Confirmation - Advocate Now"
            message_client = f"""
                <html>
                    <body style="font-family: Arial, sans-serif; color: #333;">
                        <div style="text-align:center; margin-bottom:20px;">
                            <img src="{logo_url}" alt="Advocate Now Logo" width="150" style="margin-bottom:20px;">
                        </div>
                        <p>Hello <strong>{request.user.first_name}</strong>,</p>
                        <p>Your appointment with <strong>{lawyer_obj.name}</strong> has been successfully booked.</p>
                        <p>
                            📅 <b>Date:</b> {appointment.date}<br>
                            🕒 <b>Time:</b> {appointment.time}
                        </p>
                        <p>Please log in to your Advocate Now account for more details.</p>
                        <br>
                        <p style="font-size:12px; color:#777;">Best regards,<br>Advocate Now Legal Team</p>
                    </body>
                </html>
            """

            send_mail(
                subject_client,
                "",  # plain text fallback
                'advocatenow78@gmail.com',
                [request.user.email],
                html_message=message_client
            )

            # Email to Lawyer (Plain text)
            subject_lawyer = "New Appointment Booked - Advocate Now"
            message_lawyer = f"""
Hello {lawyer_obj.name},

You have a new appointment with {request.user.get_full_name()}.

📅 Date: {appointment.date}
🕒 Time: {appointment.time}

Please log in to your dashboard to view details.
"""
            send_mail(
                subject_lawyer,
                message_lawyer,
                'advocatenow78@gmail.com',
                [lawyer_obj.email]
            )

        except Exception as e:
            print("Email sending failed:", e)

        messages.success(request, "Appointment booked successfully and confirmation emails sent.")
        return redirect('Appointments')

    return render(request, 'law/Book_Lawyer.html', context)



@login_required
def view_cases(request):
    return render(request, 'law/view_cases.html')

# law/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Appointment, Availability, Lawyer
import datetime

@login_required
def Appointments(request):
    """Client's My Appointments page"""
    my_appointments = Appointment.objects.filter(client=request.user).order_by('-date', '-time')
    return render(request, 'law/Appointments.html', {'appointments': my_appointments})


@login_required
def cancel_appointment(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk, client=request.user)
    appointment.status = 'cancelled'
    appointment.save()
    messages.success(request, 'Appointment cancelled successfully.')
    return redirect('Appointments')


@login_required
def postpone_appointment(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk, client=request.user)
    lawyer_slots = Availability.objects.filter(
        lawyer=appointment.lawyer, 
        date__gte=datetime.date.today()
    )

    if request.method == 'POST':
        new_slot_id = request.POST.get('new_slot_id')

        if new_slot_id:  # If they picked a new slot
            new_slot = get_object_or_404(Availability, id=new_slot_id)

            # Check if the slot is already booked
            if Appointment.objects.filter(
                lawyer=appointment.lawyer,
                date=new_slot.date,
                time=new_slot.start_time
            ).exists():
                messages.error(request, 'This timeslot is already booked.')
                return redirect('Appointments')

            appointment.date = new_slot.date
            appointment.time = new_slot.start_time
            appointment.save()
            messages.success(request, 'Appointment postponed successfully.')
        else:
            messages.info(request, 'No new timeslot selected. Keeping the current appointment.')

        return redirect('Appointments')

    # Pre-flag booked slots
    for slot in lawyer_slots:
        slot.is_booked = Appointment.objects.filter(
            lawyer=appointment.lawyer,
            date=slot.date,
            time=slot.start_time
        ).exists()

    return render(request, 'law/postpone_appointment.html', {
        'appointment': appointment,
        'available_slots': lawyer_slots  
    })


from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Feedback, Case, Lawyer

@login_required
def feedback_view(request):
    user = request.user

    # Get lawyers the client has had cases with
    lawyers = Lawyer.objects.filter(cases_as_lawyer__client=user).distinct()

    if request.method == "POST":
        lawyer_id = request.POST.get("lawyer_id")
        rating = request.POST.get("rating")
        review = request.POST.get("review")

        # Validate inputs
        if lawyer_id and rating and review:
            try:
                rating = int(rating)
            except ValueError:
                rating = None

            lawyer = Lawyer.objects.filter(id=lawyer_id).first()
            if lawyer and rating and 1 <= rating <= 5:
                # Save feedback
                Feedback.objects.create(
                    client=user,
                    lawyer=lawyer,
                    rating=rating,
                    review=review
                )
                return redirect("Feedback")  # Reload page to show new feedback

    # Show all feedback (for all lawyers)
    all_feedback = Feedback.objects.all().order_by("-date")

    context = {
        "lawyers": lawyers,
        "feedbacks": all_feedback
    }

    return render(request, "law/Feedback.html", context)


# lawfirm/models.py


# lawfirm/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Availability, Lawyer
from .forms import AvailabilityForm
from django.contrib.auth.decorators import login_required
from functools import wraps

# Decorator to ensure user is a lawyer
def role_required(allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            profile = getattr(request.user, 'profile', None)
            if profile and profile.role in allowed_roles:
                return view_func(request, *args, **kwargs)
            messages.error(request, "You do not have permission to view that page.")
            return redirect('landing')
        return _wrapped
    return decorator

# lawfirm/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Availability, Lawyer
from .forms import AvailabilityForm

@login_required
def set_availability(request):
    lawyer = get_object_or_404(Lawyer, user=request.user)
    slots = Availability.objects.filter(lawyer=lawyer).order_by('date', 'start_time')

    if request.method == 'POST':
        form = AvailabilityForm(request.POST)
        if form.is_valid():
            slot = form.save(commit=False)
            slot.lawyer = lawyer
            slot.save()
            messages.success(request, "Time slot added successfully!")
            return redirect('set_availability')
    else:
        form = AvailabilityForm()

    return render(request, 'law/set_availability.html', {'form': form, 'slots': slots})

@login_required
def delete_availability(request, slot_id):
    lawyer = get_object_or_404(Lawyer, user=request.user)
    slot = get_object_or_404(Availability, id=slot_id, lawyer=lawyer)
    slot.delete()
    messages.success(request, "Time slot deleted successfully.")
    return redirect('set_availability')

from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Appointment, Lawyer

@login_required
def lawyer_appointments(request):
    lawyer = Lawyer.objects.get(user=request.user)
    appointments = Appointment.objects.filter(lawyer=lawyer).order_by('date', 'time')
    return render(request, 'law/lawyer_appointments.html', {'appointments': appointments})

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Appointment, Lawyer


@login_required
def lawyer_cancel_appointment(request, appt_id):
    appointment = get_object_or_404(Appointment, id=appt_id, lawyer__user=request.user)
    appointment.status = 'cancelled'
    appointment.save()
    messages.success(request, "Appointment cancelled successfully.")
    return redirect('law/lawyer_appointments')

@login_required
def complete_appointment(request, appt_id):
    appointment = get_object_or_404(Appointment, id=appt_id, lawyer__user=request.user)
    appointment.status = 'completed'
    appointment.save()
    messages.success(request, "Appointment marked as completed.")
    return redirect('lawyer_appointments')

@login_required
def appointment_details(request, appt_id):
    # Use request.user directly since Appointment.client is a User
    appointment = get_object_or_404(Appointment, id=appt_id, client=request.user)
    return render(request, 'law/appointment_details.html', {'appointment': appointment})

@login_required
def lawyer_appointment_details(request, appt_id):
    appointment = get_object_or_404(Appointment, id=appt_id, lawyer__user=request.user)
    return render(request, 'law/view_appointment.html', {'appointment': appointment})

# views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Case, CaseUpdate, Lawyer
from .forms import CaseUpdateForm

# views.py
@login_required
def Case_track(request):
    lawyer_obj = get_object_or_404(Lawyer, user=request.user)
    cases = Case.objects.filter(lawyer=lawyer_obj)

    # Handle POST updates
    if request.method == "POST":
        case_id = request.POST.get("case_id")
        case = get_object_or_404(Case, id=case_id, lawyer=lawyer_obj)
        form = CaseUpdateForm(request.POST)
        if form.is_valid():
            update = form.save(commit=False)
            update.case = case
            update.updated_by = request.user
            update.save()
            # Update case status and notes
            case.status = update.status
            case.notes = update.notes
            case.save(update_fields=["status", "notes"])
        return redirect("Case_track")

    # Prepare data: each case has its own form and history
    case_data = []
    for case in cases:
        form = CaseUpdateForm(initial={"status": case.status, "notes": case.notes})
        history = CaseUpdate.objects.filter(case=case).order_by("-created_at")
        case_data.append((case, form, history))

    context = {"case_data": case_data}
    return render(request, "law/Case_track.html", context)


from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Case, CaseUpdate

@login_required
def client_case_track(request):
    # Get all cases for the logged-in client
    cases = Case.objects.filter(client=request.user)

    case_data = []
    for case in cases:
        # Get timeline history for each case
        history = CaseUpdate.objects.filter(case=case).order_by("-created_at")
        case_data.append((case, history))

    context = {"case_data": case_data}
    return render(request, "law/client_case_track.html", context)

from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from .models import Case, CaseUpdate
from .forms import CaseUpdateForm

@login_required
def admin_case_track(request):
    # Only allow users with is_staff/admin privileges
    if not request.user.is_staff:
        return redirect('home')  # or any page you want

    # Fetch all cases
    cases = Case.objects.all().order_by('-created_at')

    # Handle updates
    if request.method == 'POST':
        case_id = request.POST.get('case_id')
        case = get_object_or_404(Case, id=case_id)
        form = CaseUpdateForm(request.POST)
        if form.is_valid():
            update = form.save(commit=False)
            update.case = case
            update.updated_by = request.user
            update.save()
            # Sync latest status and notes in case
            case.status = update.status
            case.notes = update.notes
            case.save(update_fields=['status', 'notes', 'updated_at'])
        return redirect('admin_case_track')

    # Preload forms and timeline history for each case
    case_data = []
    for case in cases:
        form = CaseUpdateForm(initial={'status': case.status, 'notes': case.notes})
        history = case.updates.all().order_by('-created_at')  # timeline
        case_data.append((case, form, history))

    context = {
        'case_data': case_data,
    }
    return render(request, 'law/admin_case_track.html', context)



@login_required
def case_detail(request, case_id):
    lawyer = get_object_or_404(Lawyer, user=request.user)
    case = get_object_or_404(Case, id=case_id, lawyer=lawyer)
    updates = case.updates.all()  # Timeline

    if request.method == "POST":
        form = CaseUpdateForm(request.POST)
        if form.is_valid():
            update = form.save(commit=False)
            update.case = case
            update.updated_by = request.user
            update.save()
            # Sync case status and last notes
            case.status = update.status
            case.notes = update.notes
            case.save(update_fields=['status', 'notes', 'updated_at'])
            return redirect('case_detail', case_id=case.id)
    else:
        form = CaseUpdateForm(initial={'status': case.status, 'notes': case.notes})

    return render(request, 'law/case_detail.html', {
        'case': case,
        'updates': updates,
        'form': form
    })

# views.py
from django.shortcuts import render, redirect, get_object_or_404
from .models import Case, Lawyer
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test

# Only admin can access
def is_admin(user):
    return user.is_superuser

@login_required
@user_passes_test(is_admin)
def admin_cases(request):
    cases = Case.objects.all().order_by('-updated_at')
    clients = User.objects.filter(is_staff=False)  # all non-admin users as clients
    lawyers = Lawyer.objects.all()

    if request.method == 'POST':
        case_id = request.POST.get('case_id')
        title = request.POST['title']
        client_id = request.POST['client_id']
        lawyer_id = request.POST['lawyer_id']
        notes = request.POST.get('notes', '')
        status = request.POST['status']

        client = User.objects.get(id=client_id)
        lawyer = Lawyer.objects.get(id=lawyer_id)

        if case_id:  # edit existing case
            case = Case.objects.get(id=case_id)
            case.title = title
            case.client = client
            case.lawyer = lawyer
            case.notes = notes
            case.status = status
            case.save()
        else:  # add new case
            Case.objects.create(
                title=title,
                client=client,
                lawyer=lawyer,
                notes=notes,
                status=status
            )
        return redirect('admin_cases')

    context = {
        'cases': cases,
        'clients': clients,
        'lawyers': lawyers
    }
    return render(request, 'law/admin_cases.html', context)


@login_required
@user_passes_test(is_admin)
def delete_case(request, case_id):
    case = get_object_or_404(Case, id=case_id)
    case.delete()
    return redirect('admin_cases')

from django.contrib.auth.hashers import make_password

def edit_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    specializations = Lawyer.SPECIALIZATION_CHOICES

    if request.method == "POST":
        user.first_name = request.POST.get("first_name")
        user.last_name = request.POST.get("last_name")
        user.email = request.POST.get("email")

        # Reset password if provided
        new_password = request.POST.get("password")
        if new_password:
            user.password = make_password(new_password)

        user.save()

        if hasattr(user, 'lawyer'):
            lawyer = user.lawyer
            lawyer.specialization = request.POST.get("specialization")
            lawyer.phone = request.POST.get("phone")
            lawyer.save()

        return redirect('manage_users')

    context = {
        "user": user,
        "specializations": specializations,
    }
    return render(request, 'law/edit_user.html', context)

from django.contrib.auth.models import User

def manage_users (request):
    users = User.objects.all().order_by('id')  # Show all users
    context = {
        'users': users
    }
    return render(request, 'law/manage_users.html', context)

from django.shortcuts import get_object_or_404, redirect
from django.contrib.auth.models import User
from django.contrib import messages

def delete_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    # Prevent deleting superuser accidentally
    if user.is_superuser:
        messages.error(request, "Cannot delete a superuser!")
        return redirect('manage_users')
    
    user.delete()
    messages.success(request, f"User '{user.get_full_name()}' has been deleted.")
    return redirect('manage_users')

from django.shortcuts import render, get_object_or_404, redirect
from lawfirm.models import Appointment

from django.contrib import messages

def manage_appointments(request):
    appointments = Appointment.objects.all()

    if request.method == "POST":
        appt_id = request.POST.get("appointment_id")
        if "delete" in request.POST:
            Appointment.objects.filter(id=appt_id).delete()
            messages.success(request, "Appointment deleted successfully.")
        elif "status" in request.POST:
            appt = Appointment.objects.get(id=appt_id)
            appt.status = request.POST.get("status")
            appt.details = request.POST.get("details")
            appt.save()
            messages.success(request, "Appointment updated successfully.")

    context = {
        "appointments": appointments
    }
    return render(request, "law/manage_appointments.html", context)


def edit_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    if request.method == 'POST':
        appointment.status = request.POST.get('status')
        appointment.details = request.POST.get('details')
        appointment.save()
        return redirect('manage_appointments')
    return render(request, 'management/edit_appointment.html', {'appointment': appointment})

def delete_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    appointment.delete()
    return redirect('manage_appointments')


import csv
from django.http import HttpResponse

def export_reports_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="reports.csv"'

    writer = csv.writer(response)
    # Write header row
    writer.writerow(['ID', 'User', 'Type', 'Date', 'Status'])

    # Write data rows
    for report in queryset:
        writer.writerow([
            report.id,
            report.user.username,
            getattr(report, 'title', getattr(report, 'case_type', '')),
            getattr(report, 'created_at', ''),
            getattr(report, 'status', '')
        ])

    return response



# lawfirm/views.py
# lawfirm/views.py
from django.shortcuts import render
from django.http import HttpResponse
from django.utils import timezone
from .models import Appointment, Case, Message, CaseTrack, User, Lawyer
from io import BytesIO
import csv
from django.contrib.auth.models import User
from .models import Appointment, Case, CaseTrack, Message, Feedback, Availability

def reports(request):
    # Users
    users = User.objects.all()
    total_users = users.count()
    total_clients = users.filter(profile__role="client").count()
    total_lawyers = users.filter(profile__role="lawyer").count()

    # Appointments
    appointments = Appointment.objects.all()

    # Cases
    cases = Case.objects.all()

    # Case Tracking
    case_tracks = CaseTrack.objects.all()

    # Messages
    messages = Message.objects.all()

    # Feedback
    feedbacks = Feedback.objects.all()

    # Availability
    availability = Availability.objects.all()

    context = {
        "users": users,
        "total_users": total_users,
        "total_clients": total_clients,
        "total_lawyers": total_lawyers,
        "appointments": appointments,
        "cases": cases,
        "case_tracks": case_tracks,
        "messages": messages,
        "feedbacks": feedbacks,
        "availability": availability,
    }
    return render(request, "law/reports.html", context)



# CSV Export
def export_reports_csv(appointments, cases, messages, case_tracks):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="reports.csv"'
    writer = csv.writer(response)

    # Appointments
    writer.writerow(['Appointments'])
    writer.writerow(['Client', 'Lawyer', 'Date', 'Time', 'Status'])
    for appt in appointments:
        writer.writerow([appt.client.username, appt.lawyer.name, appt.date, appt.time, appt.status])
    writer.writerow([])

    # Cases
    writer.writerow(['Cases'])
    writer.writerow(['Title', 'Client', 'Lawyer', 'Status', 'Created At'])
    for case in cases:
        writer.writerow([case.title, case.client.username, case.lawyer.name, case.status, case.created_at])
    writer.writerow([])

    # Messages
    writer.writerow(['Messages'])
    writer.writerow(['Subject', 'Sender', 'Recipient', 'Sent At'])
    for msg in messages:
        writer.writerow([msg.subject or "No Subject", msg.sender.username, msg.recipient.username, msg.sent_at])
    writer.writerow([])

    # Case Tracks
    writer.writerow(['Case Tracks'])
    writer.writerow(['Appointment ID', 'Client', 'Lawyer', 'Status', 'Notes', 'Next Court Date'])
    for ct in case_tracks:
        writer.writerow([
            ct.appointment.id,
            ct.appointment.client.username,
            ct.appointment.lawyer.name,
            ct.status,
            ct.notes,
            ct.next_court_date or ''
        ])

    return response


# views.py
from django.shortcuts import render
from django.db.models import Count
from .models import Case, Lawyer

def case_report(request):
    # --- Cases by Specialization ---
    # Count the number of cases grouped by the lawyer's specialization
    cases_by_specialization = Case.objects.values('lawyer__specialization').annotate(count=Count('id'))
    
    # Convert to a dictionary with keys matching chart labels
    specializations = ['divorce', 'criminal', 'corporate', 'family', 'property']
    cases_by_specialization_dict = {spec.capitalize(): 0 for spec in specializations}
    for item in cases_by_specialization:
        key = item['lawyer__specialization'].capitalize()
        if key in cases_by_specialization_dict:
            cases_by_specialization_dict[key] = item['count']

    # --- Cases per Lawyer ---
    cases_per_lawyer = Case.objects.values('lawyer__name').annotate(count=Count('id'))
    cases_per_lawyer_dict = {item['lawyer__name']: item['count'] for item in cases_per_lawyer}

    context = {
        'cases_by_specialization': cases_by_specialization_dict,
        'cases_per_lawyer': cases_per_lawyer_dict
    }
    return render(request, 'law/case_report.html', context)

from django.db.models import F, ExpressionWrapper, DurationField, Avg
from django.shortcuts import render
from django.utils import timezone
from .models import Case

def case_duration(request):
    # Only consider closed cases with closed_at timestamp
    closed_cases = Case.objects.filter(status='closed', closed_at__isnull=False)
    
    # Debug: Check what cases are being found
    print(f"Found {closed_cases.count()} closed cases with closed_at timestamp")
    for case in closed_cases:
        print(f"Case: {case.title}, Created: {case.created_at}, Closed: {case.closed_at}")

    # Annotate each case with duration in seconds
    closed_cases = closed_cases.annotate(
        duration_seconds=ExpressionWrapper(
            F('closed_at') - F('created_at'), 
            output_field=DurationField()
        )
    )

    # Group by lawyer's specialization and calculate average duration in days
    report = closed_cases.values('lawyer__specialization').annotate(
        avg_duration_seconds=Avg('duration_seconds')
    ).order_by('lawyer__specialization')

    # Convert timedelta to days for template
    for item in report:
        if item['avg_duration_seconds']:
            # Convert seconds to days
            item['avg_duration_days'] = item['avg_duration_seconds'].total_seconds() / 86400
        else:
            item['avg_duration_days'] = 0

    context = {
        "report": report,
        "has_data": closed_cases.exists()  # Add flag to check if we have data
    }
    return render(request, "law/case_duration.html", context)


# views.py
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import get_object_or_404
from .models import Case, CaseHistory
from django.contrib.auth.decorators import login_required

# views.py
@login_required
def update_case(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            case_id = data.get('case_id')
            status = data.get('status')
            notes = data.get('notes', '')

            case = get_object_or_404(Case, id=case_id)
            case.status = status
            
            # Set closed_at timestamp when status changes to 'closed'
            if status == 'closed' and not case.closed_at:
                case.closed_at = timezone.now()
            elif status != 'closed':
                case.closed_at = None
                
            case.save()

            if notes.strip():
                CaseHistory.objects.create(
                    case=case,
                    updated_by=request.user,
                    notes=notes
                )

            return JsonResponse({'success': True})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    return JsonResponse({'success': False, 'error': 'Invalid request method'})


from django.utils import timezone
from .models import EditRequest
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect

@login_required
def settings_view(request):
    user = request.user
    existing_request = EditRequest.objects.filter(user=user, status='pending').first()
    approved_request = EditRequest.objects.filter(user=user, status='approved').first()

    if request.method == 'POST':
        if 'request_edit' in request.POST:
            # Client requests permission to edit info
            reason = request.POST.get('reason', '')
            if existing_request:
                messages.warning(request, "You already have a pending request.")
            else:
                EditRequest.objects.create(user=user, reason=reason)
                messages.success(request, "Your edit request has been submitted.")
            return redirect('settings')

        elif 'update_info' in request.POST and approved_request:
            # Client updates personal info (after approval)
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            email = request.POST.get('email')

            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.save()

            approved_request.status = 'denied'  # disable further edits until next approval
            approved_request.reviewed_at = timezone.now()
            approved_request.save()

            messages.success(request, "Your information has been updated successfully.")
            return redirect('settings')

    context = {
        'user': user,
        'existing_request': existing_request,
        'approved_request': approved_request,
    }
    return render(request, 'law/settings.html', context)

@login_required
def manage_edit_requests(request):
    if not request.user.is_superuser:
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    requests = EditRequest.objects.all().order_by('-created_at')

    if request.method == 'POST':
        request_id = request.POST.get('request_id')
        action = request.POST.get('action')
        edit_request = EditRequest.objects.get(id=request_id)
        edit_request.reviewed_at = timezone.now()

        if action == 'approve':
            edit_request.status = 'approved'
        elif action == 'deny':
            edit_request.status = 'denied'

        edit_request.save()
        messages.success(request, f"Request by {edit_request.user.username} has been {edit_request.status}.")
        return redirect('manage_edit_requests')

    return render(request, 'law/manage_edit_requests.html', {'requests': requests})

from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect
from .models import EditRequest

@login_required
def lawyer_settings_view(request):
    user = request.user
    # Check if there's a pending or approved edit request for this lawyer
    existing_request = EditRequest.objects.filter(user=user, status='pending').first()
    approved_request = EditRequest.objects.filter(user=user, status='approved').first()

    if request.method == 'POST':
        if 'request_edit' in request.POST:
            reason = request.POST.get('reason', '')
            if existing_request:
                messages.warning(request, "You already have a pending request.")
            else:
                EditRequest.objects.create(user=user, reason=reason)
                messages.success(request, "Your edit request has been submitted.")
            return redirect('lawyer_settings')

        elif 'update_info' in request.POST and approved_request:
            # Update lawyer personal info after admin approval
            user.first_name = request.POST.get('first_name')
            user.last_name = request.POST.get('last_name')
            user.email = request.POST.get('email')
            user.phone = request.POST.get('phone')
            user.specialization = request.POST.get('specialization')
            user.save()

            # Disable further edits until next approval
            approved_request.status = 'denied'
            approved_request.reviewed_at = timezone.now()
            approved_request.save()

            messages.success(request, "Your information has been updated successfully.")
            return redirect('lawyer_settings')

    context = {
        'user': user,
        'existing_request': existing_request,
        'approved_request': approved_request,
    }
    return render(request, 'law/lawyer_settings.html', context)


# lawfirm/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import Lawyer

def is_admin(user):
    return user.is_superuser
from django.shortcuts import render, redirect, get_object_or_404
from .models import Lawyer
from django.contrib import messages

def approve_lawyers(request):
    if request.method == "POST":
        lawyer_id = request.POST.get('lawyer_id')
        action = request.POST.get('action')
        lawyer = get_object_or_404(Lawyer, id=lawyer_id)
        if action == "approve":
            lawyer.is_approved = True
            lawyer.save()
            messages.success(request, f"{lawyer.name} has been approved.")
        elif action == "reject":
            lawyer.delete()
            messages.success(request, f"{lawyer.name} has been rejected and removed.")
        return redirect('approve_lawyers')

    lawyers = Lawyer.objects.filter(is_approved=False)
    return render(request, 'law/approve_lawyers.html', {'lawyers': lawyers})


# lawfirm/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Case, Lawyer, Profile, CaseTrack
from django.contrib.auth.models import User

@login_required
def my_cases_lawyer(request):
    # Get the lawyer instance from logged-in user
    lawyer = get_object_or_404(Lawyer, user=request.user)

    # Handle form POST (Add or Edit Case)
    if request.method == "POST":
        case_id = request.POST.get('case_id')
        title = request.POST.get('title')
        client_id = request.POST.get('client_id')
        notes = request.POST.get('notes')
        status = request.POST.get('status')

        client = get_object_or_404(User, id=client_id)

        if case_id:  # Edit existing case
            case = get_object_or_404(Case, id=case_id, lawyer=lawyer)
            case.title = title
            case.client = client
            case.notes = notes
            case.status = status
            case.save()
        else:  # Add new case
            case = Case.objects.create(
                title=title,
                client=client,
                lawyer=lawyer,
                notes=notes,
                status=status
            )
            # Automatically create CaseTrack for this case
            CaseTrack.objects.create(case=case)

        return redirect('my_cases_lawyer')

    # Get all cases for this lawyer
    cases = Case.objects.filter(lawyer=lawyer).order_by('-created_at')
    # Get all clients (to populate dropdown)
    clients = User.objects.filter(profile__role='client').order_by('username')

    context = {
        'cases': cases,
        'clients': clients,
        'lawyer': lawyer,
    }
    return render(request, 'law/my_cases_lawyer.html', context)


@login_required
def delete_case_lawyer(request, case_id):
    lawyer = get_object_or_404(Lawyer, user=request.user)
    case = get_object_or_404(Case, id=case_id, lawyer=lawyer)
    case.delete()
    return redirect('my_cases_lawyer')

# views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Appointment, Lawyer

@login_required
def view_appointment(request, appointment_id):
    """
    Displays detailed information for a single appointment to the lawyer.
    """
    # Ensure the logged-in user is a lawyer
    lawyer = get_object_or_404(Lawyer, user=request.user)
    
    # Fetch the appointment and make sure it belongs to this lawyer
    appointment = get_object_or_404(Appointment, id=appointment_id, lawyer=lawyer)
    
    context = {
        'appointment': appointment,
        'lawyer': lawyer
    }
    return render(request, 'law/view_appointment.html', context)
