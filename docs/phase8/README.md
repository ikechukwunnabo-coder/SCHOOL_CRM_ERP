# Phase 8 — Operations Modules

**Status:** Inventory foundation, controlled stock-movement reversal, stock-count reconciliation, procurement foundation with requisition/quotation transitions, purchase-order generation, and supplier returns with serialized asset return links, asset-management handoff/lifecycle/GL/approval/accounting-policy workflow with approval/retirement governance, Library foundation/JSON+CSV/MARCXML import/OPAC/digital resources/notifications/outbound notification delivery, Transport foundation/vehicle fuel logs, Hostel foundation, and Maintenance foundation with spare-part stock issue/parts-cost capture/finance posting/provider dispatch/SLA reminders/scheduled SLA reminder task/vehicle maintenance links delivered; **NOT accepted or production-ready**.  
**Last updated:** 2026-12-04  
**Scope source:** `CRM_ERP_SCHOOL_PROMPT.md:1322-1328`.

## 1. Module sequence

Phase 8 covers Inventory, Procurement, Asset Management, Library, Transport, Hostel, and Maintenance. Work started with the Inventory foundation because procurement receipts and asset routing depend on stock-item, store, balance, and movement primitives; requisition/quotation transitions, purchase-order generation, and supplier returns now connect procurement intake through receipt and reverse logistics, and the Library and Asset Management modules use the same scoped permission and institution boundaries.

## 2. Inventory foundation delivered

- New `backend/apps/inventory/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `InventoryCategory`, `Store`, `InventoryItem`, `StockBalance`, `StockMovement`.
- Scoped APIs under `/api/v1/inventory/` for categories, stores, items, stock balances, and stock movements.
- Inventory module grants added to `MODULE_GRANTS` with view/create/update/delete/approve/reverse/export verbs.
- Transactional movement service with row locking, positive-quantity enforcement, no negative stock by default, and paired transfer movements.
- Read-only stock balances; stock movements support create/list/retrieve only, preserving posted ledger history.
- Controlled reversal action at `POST /api/v1/inventory/stock-movements/{id}/reverse/` requiring a reason and approver; transfer reversals reverse both linked legs in one transaction.
- Stock-count records at `/api/v1/inventory/stock-counts/` and `/api/v1/inventory/stock-count-lines/` with draft lines, expected-balance snapshots, variance totals, and approved completion at `POST /api/v1/inventory/stock-counts/{id}/complete/`.
- Completion posts only nonzero variances as approved adjustment movements referencing the count and makes completed counts/lines immutable.
- Low-stock endpoint at `/api/v1/inventory/items/low_stock/`.
- Tests for scoped CRUD, authorization boundaries, receipt/issue balance updates, insufficient-stock denial, transfer pairing, low-stock reporting, adjustment approval requirements, cross-campus store denial, reversals, duplicate-reversal denial, reversal authorization, count snapshots, positive/negative reconciliation, duplicate-completion denial, and completed-count immutability.

## 3. Procurement foundation delivered

- New `backend/apps/procurement/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `Supplier`, `PurchaseRequisition`, `PurchaseRequisitionLine`, `SupplierQuotation`, `SupplierQuotationLine`, `PurchaseOrder`, `PurchaseOrderLine`, `GoodsReceivedNote`, and `GoodsReceivedNoteLine`.
- Scoped APIs under `/api/v1/procurement/` for supplier, requisition, quotation, purchase-order, and GRN records.
- Procurement module grants added to `MODULE_GRANTS` and seeded by `0013_seed_phase8_permissions.py` for both `inventory` and `procurement`.
- Purchase orders can be approved through `POST /api/v1/procurement/purchase-orders/{id}/approve/`; approval seals the order total and sets the approver.
- Goods receipt through `POST /api/v1/procurement/purchase-orders/{id}/receive/` creates a GRN, enforces outstanding quantities, updates received quantities, and posts consumable/stock-managed receipts into inventory.
- Asset-controlled receipts do not create stock movements; they set `asset_routing_required` and hand off to asset creation.
- Goods received notes and lines are read-only after creation to preserve receiving history.
- Requisition workflow supports submit, approve, and reject transitions with recorded submit/approve/reject users and timestamps, at least one required line, self-approval denial, and a mandatory rejection reason.
- Quotation workflow supports receive, accept, and reject transitions with recorded receive/accept/reject users and timestamps, approval checks against the linked requisition, active-supplier checks, and one accepted quotation per requisition.
- Procurement accept/reject verbs were added to `MODULE_GRANTS` and seeded by `0016_seed_procurement_transition_permissions.py`.
- Accepted quotations can create a draft purchase order through `POST /api/v1/procurement/quotations/{id}/create-purchase-order/`; creation is idempotent per quotation and copies quotation lines and costs into order lines with a refreshed total.
- Supplier returns are recorded through `POST /api/v1/procurement/grns/{id}/return/`, enforce per-GRN-line outstanding quantities, and post outbound stock movements for stock-managed items with a `procurement-supplier-return` reference.
- Asset-controlled supplier-return lines require explicit `asset_ids` matching the returned quantity, assets linked to the GRN line, and assets still `in_store`; each selected asset is linked through `SupplierReturnAsset`, marked `returned_to_supplier`, and excluded from assignment, disposal, and depreciation.
- Supplier-return records and lines are read-only, reject duplicate references, reject asset IDs on stock-managed lines, deny non-stock lines, and expose nested returned-asset links plus read-only `/api/v1/procurement/supplier-return-assets/`; the `return_to_supplier` verb is seeded by `0017_seed_procurement_return_permissions.py`.
- Tests for supplier authorization, order approval, inventory receipt posting, order completion, asset routing flags, over-receipt denial, requisition transitions, self-approval denial, rejection reasons, quotation acceptance ordering, idempotent purchase-order creation, supplier-return stock reversal, over-return denial, serialized asset return/partial selection, duplicate-return denial, quantity/asset mismatch, non-store asset denial, post-return assignment denial, and return authorization.

## 4. Asset-management handoff delivered

- New `backend/apps/asset_management/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `AssetCategory`, `Asset`, `AssetAssignment`, `AssetDepreciation`, `AssetMaintenanceSchedule`, `AssetDisposalRequest`, and `AssetAccountingPolicy`.
- Scoped APIs under `/api/v1/assets/` for asset categories, asset records, assignment history, depreciation entries, maintenance schedules, disposal requests, and accounting policies.
- Asset-management grants added to `MODULE_GRANTS`, seeded by `0014_seed_asset_permissions.py` with assign/return/dispose verbs, `0018_seed_asset_lifecycle_permissions.py` with depreciation/maintenance/print verbs, `0020_seed_asset_disposal_approval_permission.py` with dispose-approval permission, and `0021_seed_asset_policy_permission.py` with policy-configure permission.
- GRN lines for asset-controlled items create one serialized asset record per received unit, with generated institution-scoped asset tags, purchase references, and `asset_routing_completed` set on the GRN line.
- Asset lifecycle actions support assignment, return to store, and disposal with immutable assignment history.
- Straight-line monthly depreciation posts immutable-dated entries, enforces duplicate-period and residual-value limits, and exposes current book value on the asset API.
- Maintenance schedules support completion notes and optional follow-up generation through `POST /api/v1/assets/asset-maintenance/{id}/complete/`.
- Printable barcode labels are available through `GET /api/v1/assets/assets/{id}/barcode/` using the asset tag as the encoded label value.
- Disposal approval workflow supports `request-disposal`, `approve-disposal`, and `reject-disposal` actions on assets and a read-only disposal-request API.
- Depreciation and approved-disposal journal postings use the accounting module's idempotent `post_journal_entry` service; posting is disabled by default via `ASSET_GL_POSTING_ENABLED` and account codes are configurable by settings/env.
- Effective-dated, institution/campus-scoped `AssetAccountingPolicy` records supply default depreciation method, useful life, residual value, and ledger accounts; `GET .../asset-accounting-policies/resolve/` reports the active policy, and `POST .../bootstrap/` creates a settings-backed default policy.
- Ledger accounts referenced by any asset accounting policy or posted journal line cannot be deactivated, recoded, retyped, or deleted through the accounting API.
- Tests for generated manual tags, GRN handoff, assignment/return lifecycle, disposal reason enforcement, depreciation posting/duplicate denial/residual cap, maintenance completion/follow-up, barcode labels, GL posting idempotency, disposal approval/rejection, policy defaults, policy-driven GL posting, policy resolution/bootstrap, campus precedence, ledger-account governance, and authorization denial.

## 5. Library foundation delivered

- New `backend/apps/library/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `LibraryCategory`, `Book`, `BookCopy`, `LibraryMember`, `BookLoan`, `BookReservation`, `LibraryFine`, and `CatalogueImportBatch`.
- Scoped APIs under `/api/v1/library/` for catalogue categories, books, copies, members, loans, reservations, fines, and catalogue import batches.
- Library grants added to `MODULE_GRANTS`, seeded by `0015_seed_library_permissions.py` with issue/return/renew and fine-approval verbs and by `0019_seed_library_ops_permissions.py` with import and print verbs.
- Transactional issue service enforces copy availability, member activity, borrowing limits, institution/campus scope, and copy status updates.
- Return service restores copy availability and assesses overdue fines using a configurable per-day rate.
- Renewal, reservation, cancellation, fine payment, and fine waiver actions use explicit module verbs.
- Catalogue import accepts JSON rows, UTF-8 CSV uploads at `POST /api/v1/library/catalogue-imports/upload/`, and MARCXML uploads at `POST /api/v1/library/catalogue-imports/marc/`; imports resolve optional category codes, create books/copies idempotently by ISBN/title, and record per-row failures on the import batch.
- OPAC search at `GET /api/v1/library/books/opac/` returns active catalogue matches with campus-scoped available-copy counts. Public unauthenticated search is available at `GET /api/v1/library/public/opac/?institution=<id>` with an allowlisted response and optional campus filter.
- Digital resources support scoped CRUD at `/api/v1/library/digital-resources/`, private file storage or validated public HTTPS links, authenticated file download, and public metadata for `access_level=public`.
- Provider-delivered notification status is ingested at `POST /api/v1/library/notification-webhook/receive/` using an `X-Library-Signature` HMAC-SHA256 signature, provider/event idempotency, and notification status updates.
- When `LIBRARY_NOTIFICATION_DELIVERY_ENABLED` is enabled, library notification creation also posts compact delivery metadata to the configured HTTPS `LIBRARY_NOTIFICATION_DELIVERY_URL` with optional bearer auth, timeout, and notification-ID idempotency key. Unsafe URLs are rejected before network access, success records the configured provider/reference/sent time, and failures mark the notification failed without rolling back the library action; no recipient or message body is sent.
- Printable copy labels are available through `GET /api/v1/library/book-copies/{id}/barcode/`; the generated SVG is a deterministic printable label, not a claimed barcode symbology.
- Issue, return, and reservation services create in-app notifications through the existing notifications app.
- Tests for catalogue creation, issue flow, on-time return, overdue fines, fine payment, renewal, reservation cancellation, borrowing limits, JSON/CSV/MARCXML import, row errors, invalid headers, OPAC availability counts, public OPAC allowlisting, digital-resource scope/URL validation, signed webhook idempotency, copy barcode labels, notification creation, disabled-by-default outbound delivery, mocked provider headers/payload/idempotency, delivery failure without rollback, unsafe-URL rejection, and authorization denial.

## 6. Transport foundation delivered

- New `backend/apps/transport/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `Vehicle`, `VehicleFuelLog`, `TransportStaff`, `Route`, `RouteStop`, and `StudentRouteAssignment`.
- Scoped APIs under `/api/v1/transport/` for vehicles, fuel logs, transport staff, routes, route stops, and student route assignments.
- Transport grants added to `MODULE_GRANTS` and seeded by `0022_seed_transport_permissions.py`; includes a literal `Transport Officer` role grant without adding a new role model.
- Assignment service enforces institution/campus scope, active/enrolled student status, active route status, stop membership on the selected route, one active assignment per student, and unassignment before reassignment.
- Vehicle status changes go through `POST /api/v1/transport/vehicles/{id}/set_status/`; unassignment goes through `POST /api/v1/transport/student-assignments/{id}/unassign/`.
- Vehicle fuel logs are created and listed through `/api/v1/transport/fuel-logs/`; each log derives institution/campus from the vehicle, computes `total_cost` from litres × unit cost, rejects future or out-of-order dates, decreasing odometer readings, non-positive amounts, and cross-scope vehicles, and is API-immutable after creation.
- Tests for scoped CRUD, vehicle status changes, fuel-log cost calculation/immutability, fuel-log chronology/odometer/cross-scope validation, assignment lifecycle, duplicate-active denial, reassignment after cancellation, wrong-route stops, cross-institution students, and authorization denial.

## 7. Hostel foundation delivered

- New `backend/apps/hostel/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `Hostel`, `HostelRoom`, `HostelBed`, `HostelWarden`, `HostelOccupancy`, `HostelIncident`, `HostelAttendance`, and `HostelRoommatePreference`.
- Scoped APIs under `/api/v1/hostel/` for hostels, rooms, beds, wardens, occupancies, incidents, boarding attendance, and roommate preferences.
- Hostel grants added to `MODULE_GRANTS` and seeded by `0023_seed_hostel_permissions.py` using existing view/create/update/delete/assign/approve/export verbs.
- Allocation service enforces institution/campus scope, active/enrolled student status, active hostel/room status, available bed status, gender policy, room capacity, one active occupancy per student, and one active occupancy per bed.
- Check-out restores bed availability and records check-out time; bed maintenance status changes go through `POST /api/v1/hostel/beds/{id}/set_status/`.
- Incident reporting is create/list/retrieve only at `/api/v1/hostel/incidents/`; records optionally link room, bed, and student, derive institution/campus from the hostel, reject mismatched or cross-scope links, and expose no update/delete routes after creation.
- Incident type/severity/description are captured at creation, while `investigating`/`resolved`/`closed` transitions go through `POST /api/v1/hostel/incidents/{id}/set_status/` with actor/timestamp capture and no reopening from `closed`; no new hostel permission verb, notification adapter, or external integration is introduced.
- Boarding attendance is create/list/retrieve only at `/api/v1/hostel/attendance/`; records link an active occupancy, derive hostel/institution/campus, capture date/period/status/notes, reject future dates and duplicate occupancy/date/period combinations, and expose no update/delete routes.
- Attendance status corrections go through `POST /api/v1/hostel/attendance/{id}/set_status/` with marking user/timestamp refresh; no new hostel permission verb, notification adapter, analytics, or access-control integration is introduced.
- Roommate preferences are explicit student-to-student `prefer`/`avoid` pairs at `/api/v1/hostel/roommate-preferences/`; posting the same pair is idempotent, self/cross-scope references are denied, and `GET .../suggest/?student=<id>` returns scoped candidates, limited to the student's active hostel when occupied, with bidirectional avoidance excluded and mutual preferences ranked first.
- Roommate suggestions reuse existing hostel permissions and do not claim automated matching, fairness optimization, room-assignment execution, notifications, or access-control integration; candidates are limited to the source student's active hostel when that student is occupied.
- Tests for scoped CRUD, bed status changes, allocation lifecycle, duplicate-active denial, check-out, reallocation, gender-policy denial, capacity denial, cross-institution students, incident lifecycle/immutability, mismatched links, cross-scope incident denial, attendance marking/duplicate/future-date/inactive-occupancy denial, status correction, roommate preference/suggestion ordering, bidirectional avoidance, and authorization denial.

## 8. Maintenance foundation delivered

- New `backend/apps/maintenance/` app registered in `INSTALLED_APPS` and `config.urls`.
- Models: `MaintenanceRequest`, `WorkOrder`, append-only `WorkOrderUpdate`, `WorkOrderPartIssue`, and `WorkOrderDispatch`.
- Scoped APIs under `/api/v1/maintenance/` for requests, work orders, work-order updates, read-only work-order part issues, and read-only work-order dispatches.
- Maintenance grants added to `MODULE_GRANTS` and seeded by `0024_seed_maintenance_permissions.py` using existing view/create/update/delete/assign/maintain/approve/export verbs.
- Requests can reference assets or transport vehicles with a derived `manual`/`asset`/`vehicle` source, but do not create a second preventive-maintenance schedule; the existing `AssetMaintenanceSchedule` remains the scheduling source.
- Vehicle maintenance links validate institution/campus scope, reject requests that reference both an asset and a vehicle, and carry the vehicle from the request into the generated work order.
- Request-to-work-order conversion is idempotent through the one-to-one request link and records status history in append-only work-order updates.
- Work-order actions enforce assign/start/complete/cancel ordering, scope employee/assets, record timestamps and costs as plain data, and synchronize the linked request status.
- Spare parts are issued to assigned/in-progress work orders through `POST /api/v1/maintenance/work-orders/{id}/issue-part/` using the existing `maintain` verb; each issue records a stock movement, decrements the source store balance atomically, and appears at `/api/v1/maintenance/work-order-parts/`.
- Work-order responses expose computed `parts_cost` from issued quantity × unit cost.
- Completed work orders post a balanced, idempotent finance journal when `MAINTENANCE_GL_POSTING_ENABLED` is enabled: maintenance expense is debited and maintenance payable is credited using configurable `MAINTENANCE_GL_EXPENSE_ACCOUNT`/`MAINTENANCE_GL_PAYABLE_ACCOUNT` codes. The journal is linked through `WorkOrder.journal_entry`; posting is skipped safely when disabled, the amount is zero, or configured accounts are unavailable. When `actual_cost` is omitted, computed parts cost becomes the completion cost and posting amount.
- Work orders receive priority-based `sla_due_at` values from `MAINTENANCE_SLA_ENABLED` and `MAINTENANCE_SLA_HOURS_*` settings and expose computed `sla_breached` in API responses.
- Provider dispatch is recorded through `POST /api/v1/maintenance/work-orders/{id}/dispatch/`; same provider/reference re-dispatch is idempotent, conflicting re-dispatch is denied, and `POST /api/v1/maintenance/work-orders/{id}/acknowledge-dispatch/` records acknowledgement state, provider reference, notes, and timestamps.
- When `MAINTENANCE_PROVIDER_DISPATCH_ENABLED` is enabled, dispatch also posts a compact JSON payload to the configured HTTPS `MAINTENANCE_PROVIDER_DISPATCH_URL` with optional bearer auth, timeout, and dispatch-ID idempotency key. Unsafe URLs are rejected before network access, delivery failures set the dispatch to `failed` and record `delivery_attempted_at`/`delivery_error`, and re-dispatching the same provider/reference retries failed delivery. The delivery fields are added by `maintenance/0005_workorderdispatch_delivery_attempted_at_and_more.py`.
- Signed provider callbacks are accepted at `POST /api/v1/maintenance/provider-webhook/receive/` using `X-Maintenance-Signature` HMAC-SHA256 with `MAINTENANCE_PROVIDER_CALLBACK_SECRET` and webhook throttling. Callbacks acknowledge or fail a dispatch, create idempotent `WorkOrderDispatchEvent` records, append work-order history, and are listed read-only at `/api/v1/maintenance/work-order-dispatch-events/`; invalid signatures, provider mismatches, and unknown dispatches are rejected.
- SLA reminders are generated through `POST /api/v1/maintenance/work-orders/send-sla-reminders/` for assigned/in-progress work orders due within the requested window; the first run creates an in-app notification for the assigned employee user and marks `sla_reminder_at` to prevent duplicates. Closed work orders are skipped.
- Celery beat schedules `maintenance.send_sla_reminders` every `MAINTENANCE_SLA_REMINDER_INTERVAL_MINUTES` minutes (default 15) when SLA reminders and the beat task are enabled; the task calls the same one-shot reminder service without an API actor.
- Real outbound provider network delivery/callback traffic, deployed Celery worker/beat execution evidence, WhatsApp/SMS/email delivery, and external parts procurement remain pending; adapter tests use a mocked transport and callback tests use locally signed requests.
- Tests for request creation, source/asset/vehicle linkage, vehicle-to-work-order inheritance, conflicting asset/vehicle denial, idempotent conversion, append-only history, transition ordering, cost recording, cancellation, cross-scope denial, authorization denial, spare-part stock issue, computed parts cost, insufficient stock, closed work orders, cross-scope parts denial, disabled-by-default GL posting, idempotent work-order journals, parts-cost fallback, missing-account skip behavior, provider dispatch/acknowledgement, idempotent re-dispatch, mocked outbound adapter headers/payload/success, delivery failure recording and retry, unsafe-URL rejection, signed callback acknowledgement, callback idempotency, invalid-signature/provider-mismatch rejection, callback failure recording, read-only event history, priority-based SLA due dates, one-shot in-app reminders, closed-work-order reminder skips, scheduled-task one-shot behavior, and beat-schedule registration.

## 9. Disposal proceeds/gain/loss handling delivered

- `AssetDisposalRequest` now stores one-time `proceeds_amount`, `proceeds_recorded_at`, `proceeds_recorded_by`, and `proceeds_journal_entry` values; proceeds must be positive and a second different amount is denied.
- `AssetAccountingPolicy` and settings/env fallbacks add `disposal_proceeds_account` and `disposal_gain_account`; ledger-account governance protects all policy-referenced accounts.
- Disposal approval still posts the original cost/accumulated-depreciation/loss entry once; recording proceeds posts a separate idempotent journal that debits the proceeds account and credits the existing loss account up to the posted loss, then credits the gain account for any excess.
- Proceeds recording is available through `POST /api/v1/assets/assets/{id}/record-proceeds/` using the existing `approve` asset verb; no new role or verb was added.
- Tests cover loss offsets, gains above book value, idempotent repeated recording, conflicting amounts, and authorization denial.

## 10. Accounting-policy and journal governance delivered

- `AssetAccountingPolicy` now has `draft`/`approved`/`retired` status, approver, and approval timestamp fields; API-created policies start as inactive drafts and only approved policies participate in effective-dated resolution.
- Approval is available through `POST /api/v1/assets/asset-accounting-policies/{id}/approve/`, uses the existing `approve` asset verb, denies self-approval for non-superusers, and validates institution/campus scope plus all six active ledger-account references.
- Retirement is available through `POST /api/v1/assets/asset-accounting-policies/{id}/retire/`, uses the existing `configure` asset verb, and removes the policy from resolver precedence.
- Approved and retired policies cannot be edited or deleted through the API; overlapping approved effective windows in the same institution/campus scope are denied at approval time.
- Existing active policy rows are backfilled to approved status by `asset_management/0006_assetaccountingpolicy_approved_at_and_more.py`.
- Journal idempotency keys are bound to a payload fingerprint, and reuse with a different payload is denied with `idempotency_key_conflict`; concurrent-key races return the existing matching entry and reject mismatches.
- Posted journal entries cannot be updated or deleted, and accounts referenced by posted journal lines or by any asset accounting policy are protected from deactivation, recoding, retyping, and deletion.
- Tests cover draft-to-approval resolution, self-approval denial, approved-policy immutability, overlapping-window denial, retirement, six-account scope validation, idempotency-key conflict, posted-entry immutability, and posted-line account governance.

## 11. Local validation

- `ruff check apps config`: passed.
- `python manage.py check`: passed.
- `python manage.py makemigrations --check --dry-run`: `No changes detected` with the known local DB-absence warning.
- Library suite: `22 passed`; transport suite: `7 passed`; hostel suite: `10 passed`; procurement plus asset-management suite: `42 passed`; maintenance suite: `22 passed`.
- Targeted inventory/procurement/asset-management/library/transport/hostel/maintenance/accounting/permissions/config/provider/throttling/health suite: `149 passed, 1 deselected`.
- The deselected test is `apps/accounting/tests/test_accounting.py::test_accounting_export_allows_admin`; its export throttle requires Redis at `localhost:6379`, which is unavailable locally.
- Full `pytest -q`, `verify_runtime`, remote CI, deployed migrations, UAT, and production acceptance were not claimed for this slice.

## 12. Explicit boundaries

- Item types distinguish consumable/stock-managed from non-stock and asset-controlled items; asset-controlled items cannot create ordinary stock movements.
- Stock balances are never directly writable through the API; all balance changes flow through `record_stock_movement`.
- Adjustments and reversals require a reason and an approving user.
- Reversals create compensating ledger movements and never delete or overwrite posted history.
- Stock-count completion refreshes expected balances under lock and posts nonzero differences as approved adjustments; completed counts and lines cannot be edited.
- Requisition submit/approve/reject, quotation receive/accept/reject, draft purchase-order creation from accepted quotations, stock-managed supplier returns, and serialized asset supplier returns are implemented; supplier credit notes, invoicing, payment matching, batch/lot and expiry tracking, valuation methods, and reports remain pending.
- Asset handoff creates serialized asset records and now supports straight-line depreciation, maintenance scheduling/completion, printable barcode labels, idempotent GL posting, an approval workflow for disposals, one-time disposal proceeds/gain/loss posting, effective-dated policy defaults, policy-driven ledger accounts, and draft/approve/retire policy governance with journal immutability and idempotency protection; the legacy direct `dispose` action remains permission-gated but does not post a GL entry, and full chart-of-accounts ownership remains pending.
- Library issue/return/renew/reservation flows, JSON/UTF-8 CSV/MARCXML catalogue import, authenticated and public OPAC search, digital-resource metadata/file/link handling, signed provider delivery-status ingestion, a disabled-by-default outbound notification adapter, copy barcode labels, and in-app notifications are implemented; ISO 2709 MARC, malware-scanned digital files, public digital-file downloads, real outbound provider delivery/callback traffic, and operational delivery evidence remain pending.
- Transport vehicles, fuel logs, staff, routes, stops, and student assignments are implemented with scoped CRUD, one active assignment per student, controlled status/unassignment actions, and API-immutable fuel records with computed cost and chronology/odometer checks; GPS/device tracking, transport fees/billing, full vehicle-maintenance workflow automation, parent-facing live tracking, and operational evidence remain pending.
- Hostel rooms, beds, wardens, occupancies, incidents, boarding attendance, and explicit roommate preferences are implemented with scoped CRUD, gender/capacity rules, one active occupancy per student and bed, controlled check-out/bed-status actions, API-immutable incident records with controlled investigate/resolve/close transitions, API-immutable attendance records with controlled status corrections, and prefer/avoid roommate suggestions; automated matching/fairness optimization, hostel fees, bulk roll-call/analytics, SMS/email notifications, access-control integrations, and operational evidence remain pending.
- Maintenance requests, work orders, append-only history, spare-part stock issue with computed parts cost, optional settings-backed completion finance posting, provider dispatch/acknowledgement, signed provider callback ingestion, in-app SLA reminders, and a scheduled reminder task are implemented with idempotent conversion and scoped transition actions; real outbound provider delivery/callback traffic, deployed worker/beat execution evidence, WhatsApp/SMS/email delivery, preventive-schedule duplication, external parts procurement, chart-of-accounts ownership, and operational evidence remain pending.
- Cross-institution and cross-campus access are enforced through the existing permission stack and queryset scoping.
- No production acceptance, UAT, migration deployment, or operational evidence is claimed by this document.

## 13. Next Phase 8 work

1. Real outbound library/maintenance provider delivery/callback traffic and deployed Celery worker/beat plus external notification-delivery evidence after operational policy approval; disabled-by-default provider adapters, signed callback ingestion, maintenance dispatch/acknowledgement, in-app SLA reminders, and the scheduled reminder task are now available, and maintenance completion finance posting remains behind `MAINTENANCE_GL_POSTING_ENABLED`.
