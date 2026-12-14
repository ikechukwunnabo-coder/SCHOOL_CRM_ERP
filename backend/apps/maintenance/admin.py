from django.contrib import admin

from .models import (
    MaintenanceRequest,
    WorkOrder,
    WorkOrderDispatch,
    WorkOrderDispatchEvent,
    WorkOrderPartIssue,
    WorkOrderUpdate,
)

admin.site.register(MaintenanceRequest)
admin.site.register(WorkOrder)
admin.site.register(WorkOrderDispatch)
admin.site.register(WorkOrderDispatchEvent)
admin.site.register(WorkOrderPartIssue)
admin.site.register(WorkOrderUpdate)
