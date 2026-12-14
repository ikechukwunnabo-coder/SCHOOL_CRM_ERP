from django.contrib import admin

from .models import (
    InventoryCategory,
    InventoryItem,
    StockBalance,
    StockCount,
    StockCountLine,
    StockMovement,
    Store,
)

admin.site.register(InventoryCategory)
admin.site.register(Store)
admin.site.register(InventoryItem)
admin.site.register(StockBalance)
admin.site.register(StockMovement)
admin.site.register(StockCount)
admin.site.register(StockCountLine)
