from django.contrib import admin

from .models import (
    Book,
    BookCopy,
    BookLoan,
    BookReservation,
    CatalogueImportBatch,
    DigitalResource,
    LibraryCategory,
    LibraryFine,
    LibraryMember,
    LibraryNotificationEvent,
)

admin.site.register(LibraryCategory)
admin.site.register(Book)
admin.site.register(BookCopy)
admin.site.register(LibraryMember)
admin.site.register(BookLoan)
admin.site.register(BookReservation)
admin.site.register(LibraryFine)
admin.site.register(CatalogueImportBatch)
admin.site.register(DigitalResource)
admin.site.register(LibraryNotificationEvent)
