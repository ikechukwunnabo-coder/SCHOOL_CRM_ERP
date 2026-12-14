from django.contrib import admin

from .models import (
    Asset,
    AssetAccountingPolicy,
    AssetAssignment,
    AssetCategory,
    AssetDepreciation,
    AssetDisposalRequest,
    AssetMaintenanceSchedule,
)

admin.site.register(AssetCategory)
admin.site.register(Asset)
admin.site.register(AssetAssignment)
admin.site.register(AssetDepreciation)
admin.site.register(AssetMaintenanceSchedule)
admin.site.register(AssetDisposalRequest)
admin.site.register(AssetAccountingPolicy)
