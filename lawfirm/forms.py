# lawfirm/forms.py
from django import forms
from .models import Appointment

class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['lawyer', 'date', 'time', 'details']
        widgets = {
            'details': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'lawyer': forms.Select(attrs={'class': 'form-control'}),
        }

# lawfirm/forms.py
# lawfirm/forms.py
from django import forms
from .models import Availability

class AvailabilityForm(forms.ModelForm):
    class Meta:
        model = Availability
        fields = ['date', 'start_time', 'end_time']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }

# forms.py
from django import forms
from .models import CaseUpdate, Case

class CaseUpdateForm(forms.ModelForm):
    class Meta:
        model = CaseUpdate
        fields = ['status', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Add notes...'}),
            'status': forms.Select(),
        }
