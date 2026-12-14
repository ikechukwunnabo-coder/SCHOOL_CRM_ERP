from django.contrib import admin

from .models import (
    Route,
    RouteStop,
    StudentRouteAssignment,
    TransportStaff,
    Vehicle,
    VehicleFuelLog,
)

admin.site.register(Vehicle)
admin.site.register(VehicleFuelLog)
admin.site.register(TransportStaff)
admin.site.register(Route)
admin.site.register(RouteStop)
admin.site.register(StudentRouteAssignment)
