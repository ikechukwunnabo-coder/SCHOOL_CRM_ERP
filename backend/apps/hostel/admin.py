from django.contrib import admin

from .models import (
    Hostel,
    HostelAttendance,
    HostelBed,
    HostelIncident,
    HostelOccupancy,
    HostelRoom,
    HostelRoommatePreference,
    HostelWarden,
)

admin.site.register(Hostel)
admin.site.register(HostelRoom)
admin.site.register(HostelBed)
admin.site.register(HostelWarden)
admin.site.register(HostelOccupancy)
admin.site.register(HostelIncident)
admin.site.register(HostelAttendance)
admin.site.register(HostelRoommatePreference)
