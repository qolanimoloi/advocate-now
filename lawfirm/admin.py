from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import Lawyer, Case, Availability, Appointment

admin.site.register(Lawyer)
admin.site.register(Case)
admin.site.register(Availability)
admin.site.register(Appointment)
