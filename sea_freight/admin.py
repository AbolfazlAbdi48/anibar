from datetime import timedelta

from django.contrib import admin
from django.db.models import Q
from django.utils import timezone
from django.utils.html import format_html
from django.urls import reverse

from .models import (
    SeaShipment,
    SeaPolList,
    SeaPodList,
    SeaCarrier,
    Container,
    SeaCharge,
    SeaChequeDeposit,
    SeaPaymentStatus,
)


# ============================================================
# Helpers
# ============================================================

def _badge(text, color):
    return format_html(
        '<span style="padding:2px 8px; border-radius:10px; '
        'font-size:11px; color:#fff; background:{};">{}</span>',
        color,
        text,
    )


# ============================================================
# Filters
# ============================================================


class OriginalBLAlarmFilter(admin.SimpleListFilter):
    title = "Original BL Alarm"
    parameter_name = "original_bl_alarm"

    def lookups(self, request, model_admin):
        return (
            ("due", "Alarm Due"),
            ("not_due", "Not Due"),
        )

    def queryset(self, request, queryset):
        value = self.value()

        if value not in ("due", "not_due"):
            return queryset

        today = timezone.localdate()

        eligible = queryset.filter(
            mbl_type="original",
            mbl_delivered=False,
            atd__isnull=False,
            original_bl_alarm_weeks__isnull=False,
        )

        due_condition = Q(pk__in=[])

        # Build the due condition from the actual configured week values.
        alarm_weeks_values = (
            eligible
            .values_list("original_bl_alarm_weeks", flat=True)
            .distinct()
        )

        for weeks in alarm_weeks_values:
            deadline = today - timedelta(weeks=weeks)

            due_condition |= Q(
                original_bl_alarm_weeks=weeks,
                atd__lte=deadline,
            )

        if value == "due":
            return eligible.filter(due_condition)

        return eligible.exclude(due_condition)


# ============================================================
# Inlines
# ============================================================

class ContainerInline(admin.TabularInline):
    model = Container
    extra = 0
    fields = (
        "container_no",
        "seal_no",
        "container_type",
        "gw",
        "vol",
    )


class SeaChargeInline(admin.TabularInline):
    model = SeaCharge
    extra = 1
    fields = (
        "service",
        "per",
        "qty",
        "unit_price",
        "currency",
        "amount",
    )
    readonly_fields = ("amount",)


class SeaChequeDepositInline(admin.StackedInline):
    model = SeaChequeDeposit
    extra = 0
    max_num = 1
    can_delete = False

    fieldsets = (
        ("Line Deposit", {
            "fields": (
                "line_deposit",
                "deposit_paid_by_us",
            ),
        }),
        ("Customer Deposit", {
            "fields": (
                "customer_deposit",
                "deposit_paid_by_client",
            ),
        }),
        ("Line Cheque", {
            "fields": (
                "line_cheque_no",
                "line_cheque_amount",
                "delivered_to_line_office",
            ),
        }),
        ("Customer Cheque", {
            "fields": (
                "customer_cheque_no",
                "customer_cheque_amount",
                "collected_from_customer",
            ),
        }),
    )


class SeaPaymentStatusInline(admin.StackedInline):
    model = SeaPaymentStatus
    extra = 0
    max_num = 1
    can_delete = False

    fieldsets = (
        ("Costs", {
            "fields": (
                ("carrier_freight_paid", "carrier_freight_amount"),
                ("agent_invoice_paid", "agent_invoice_amount"),
                ("carrier_local_paid", "carrier_local_amount"),
                "forwarder_cheque_returned",
                ("cost_demurrage_settled", "cost_demurrage_amount"),
            ),
        }),
        ("Sell", {
            "fields": (
                ("client_freight_paid", "client_freight_amount",
                 "client_freight_currency"),
                ("client_local_paid", "client_local_amount",
                 "client_local_currency"),
                "customer_cheque_returned",
                ("sell_demurrage_settled", "sell_demurrage_amount"),
            ),
        }),
    )


# ============================================================
# Sea Shipment Admin
# ============================================================

@admin.register(SeaShipment)
class SeaShipmentAdmin(admin.ModelAdmin):
    # --------------------------------------------------------
    # Media
    # --------------------------------------------------------

    class Media:
        css = {
            "all": (
                "sea_freight/admin/sea_shipment_tabs.css",
            )
        }

        js = (
            "sea_freight/admin/sea_shipment_tabs.js",
            "sea_freight/admin/sea_shipment_form.js",
        )

    # --------------------------------------------------------
    # List View
    # --------------------------------------------------------

    list_display = (
        "ref",
        "client",
        "mode",
        "pol_pod",
        "gw",
        "vol",
        "bl_status",
        "original_bl_alarm",
        "cfm_status",
        "invoice_status",
        "payment_status",
        "created_at",
    )

    list_display_links = ("ref",)

    list_editable = ("mode",)

    list_select_related = (
        "client",
        "sp",
        "pol",
        "pod",
        "term",
        "agent",
        "carrier",
    )

    list_filter = (
        "mode",
        "mbl_type",
        "hbl_type",
        "mbl_released",
        "mbl_delivered",
        "hbl_released",
        "hbl_delivered",
        "confirmed",
        "invoice_issued",
        OriginalBLAlarmFilter,
        ("pol", admin.RelatedOnlyFieldListFilter),
        ("pod", admin.RelatedOnlyFieldListFilter),
        ("term", admin.RelatedOnlyFieldListFilter),
    )

    search_fields = (
        "ref",
        "mbl_no",
        "hbl_no",
        "booking_no",
        "container_no",
        "client__name",
        "carrier__name",
    )

    autocomplete_fields = (
        "client",
        "sp",
        "pol",
        "pod",
        "term",
        "agent",
        "hbl_shipper",
        "hbl_cnee",
        "notify_party",
        "carrier",
    )

    filter_horizontal = ("operators",)

    save_on_top = True
    list_per_page = 25

    # --------------------------------------------------------
    # Inlines
    # --------------------------------------------------------

    inlines = (
        ContainerInline,
        SeaChargeInline,
        SeaChequeDepositInline,
        SeaPaymentStatusInline,
    )

    # --------------------------------------------------------
    # Form Layout
    # --------------------------------------------------------

    fieldsets = (

        # 1. Basic Details
        ("Basic Details", {
            "classes": ("sea-admin-tab", "sea-admin-tab-basic"),
            "fields": (
                "ref",
                "client",
                "sp",
                ("pol", "pod"),
                ("place_of_receipt", "final_destination"),
                "mode",
                ("qty_20", "qty_40"),
                "qty_others",
                "term",
                "agent",
                "priority",
                "inq_replied",
                "confirmed",
                "cfm_date",
            ),
        }),

        # 2. Cargo Details
        ("Cargo Details", {
            "classes": ("sea-admin-tab", "sea-admin-tab-cargo"),
            "fields": (
                ("mbl_no", "hbl_no"),
                ("booking_no",),
                "agent_ref",
                "carrier",
                "hbl_shipper",
                "hbl_cnee",
                "notify_party",
                "bl_description",
                ("pcs", "gw", "vol"),
                ("atd", "eta"),
                "original_bl_alarm_weeks",
                ("container_no", "seal_no"),
            ),
        }),

        # 3. BL Status
        ("BL Status", {
            "classes": ("sea-admin-tab", "sea-admin-tab-bl"),
            "fields": (
                ("mbl_type", "mbl_released", "mbl_delivered"),
                ("hbl_type", "hbl_released", "hbl_delivered"),
            ),
        }),

        # 4. Invoice & Charges
        ("Invoice & Charges", {
            "classes": ("sea-admin-tab", "sea-admin-tab-invoice"),
            "fields": (
                ("freight_term", "currency"),
                "invoice_deadline",
                "invoice_issued",
                "operators",
                "export_invoice_link",
            ),
        }),

        # 5. Arrival Notice
        ("Arrival Notice", {
            "classes": ("sea-admin-tab", "sea-admin-tab-arrival"),
            "fields": (
                "arrival_notice_placeholder",
            ),
        }),

        # 6. Demurrage
        ("Demurrage", {
            "classes": ("sea-admin-tab", "sea-admin-tab-demurrage"),
            "fields": (
                "demurrage_placeholder",
            ),
        }),

        # 7. Cheque & Deposit
        ("Cheque & Deposit", {
            "classes": ("sea-admin-tab", "sea-admin-tab-cheque"),
            "fields": (
                "cheque_deposit_placeholder",
            ),
        }),

        # 8. Payment Status
        ("Payment Status", {
            "classes": ("sea-admin-tab", "sea-admin-tab-payment"),
            "fields": (
                "payment_status_placeholder",
            ),
        }),
    )

    readonly_fields = (
        "arrival_notice_placeholder",
        "demurrage_placeholder",
        "cheque_deposit_placeholder",
        "payment_status_placeholder",
        "export_invoice_link",
        "created_at",
        "updated_at",
    )

    # --------------------------------------------------------
    # Actions
    # --------------------------------------------------------

    actions = (
        "mark_confirmed",
        "mark_invoice_issued",
    )

    @admin.action(description="Mark selected shipments as Confirmed")
    def mark_confirmed(self, request, queryset):
        updated = 0

        for shipment in queryset:
            shipment.confirmed = True
            shipment.save()
            updated += 1

        self.message_user(
            request,
            f"{updated} shipment(s) confirmed.",
        )

    @admin.action(description="Mark selected as Invoice Issued")
    def mark_invoice_issued(self, request, queryset):
        updated = queryset.update(invoice_issued=True)

        self.message_user(
            request,
            f"{updated} shipment(s) invoiced.",
        )

    # --------------------------------------------------------
    # List Display Helpers
    # --------------------------------------------------------

    @admin.display(description="P.O.L / P.O.D")
    def pol_pod(self, obj):
        if obj.pol and obj.pod:
            return format_html(
                '{} <span style="color:#999; margin:0 4px;">▶</span> {}',
                obj.pol,
                obj.pod,
            )

        return "—"

    @admin.display(description="BL Status")
    def bl_status(self, obj):
        mbl = "Released" if obj.mbl_released else "Not Released"
        hbl = "Released" if obj.hbl_released else "Not Released"

        return format_html(
            '<div>MBL: {}</div><div>HBL: {}</div>',
            _badge(
                mbl,
                "#27ae60" if obj.mbl_released else "#bbb",
            ),
            _badge(
                hbl,
                "#27ae60" if obj.hbl_released else "#bbb",
            ),
        )

    @admin.display(description="Original BL Alarm")
    def original_bl_alarm(self, obj):
        if obj.mbl_type != "original":
            return _badge("N/A", "#999")

        if obj.mbl_delivered:
            return _badge("Delivered", "#27ae60")

        if obj.is_original_bl_alarm_due:
            return _badge("Overdue", "#e74c3c")

        return _badge("Not Due", "#999")

    @admin.display(description="CFM")
    def cfm_status(self, obj):
        return _badge(
            "CFM" if obj.confirmed else "N/A",
            "#27ae60" if obj.confirmed else "#bbb",
        )

    @admin.display(description="Invoice")
    def invoice_status(self, obj):
        return _badge(
            "Issued" if obj.invoice_issued else "Pending",
            "#4a90d9" if obj.invoice_issued else "#bbb",
        )

    @admin.display(description="Export Invoice")
    def export_invoice_link(self, obj):
        if not obj or not obj.pk:
            return "Save shipment first."

        url = reverse(
            "sea_freight:invoice_detail",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}" target="_blank" '
            'class="button" style="padding:6px 12px;">'
            'Export Invoice'
            '</a>',
            url,
        )

    @admin.display(description="Payment")
    def payment_status(self, obj):
        try:
            status = obj.payment_status
        except SeaPaymentStatus.DoesNotExist:
            return _badge("Not Set", "#999")

        paid = all((
            status.client_freight_paid,
            status.client_local_paid,
            status.customer_cheque_returned,
            status.sell_demurrage_settled,
        ))

        return _badge(
            "Paid" if paid else "Due",
            "#27ae60" if paid else "#e74c3c",
        )

    # --------------------------------------------------------
    # Placeholder Fields
    # --------------------------------------------------------

    @admin.display(description="Arrival Notice")
    def arrival_notice_placeholder(self, obj):
        return (
            "Arrival Notice model and fields will be added "
            "after receiving the company's sample document."
        )

    @admin.display(description="Demurrage")
    def demurrage_placeholder(self, obj):
        return (
            "Demurrage model and fields will be added "
            "after receiving the company's sample invoice."
        )

    @admin.display(description="Cheque & Deposit")
    def cheque_deposit_placeholder(self, obj):
        return (
            "Cheque and deposit details are managed in the "
            "Cheque & Deposit section below."
        )

    @admin.display(description="Payment Status")
    def payment_status_placeholder(self, obj):
        return (
            "Payment details are managed in the "
            "Payment Status section below."
        )

    # --------------------------------------------------------
    # Permissions
    # --------------------------------------------------------

    def has_delete_permission(self, request, obj=None):
        if obj is None:
            return super().has_delete_permission(request, obj)

        # Keep legacy protection until payment_done is migrated.
        if getattr(obj, "payment_done", False):
            return False

        try:
            status = obj.payment_status
        except SeaPaymentStatus.DoesNotExist:
            status = None

        if status:
            sell_is_paid = all((
                status.client_freight_paid,
                status.client_local_paid,
                status.customer_cheque_returned,
                status.sell_demurrage_settled,
            ))

            if sell_is_paid:
                return False

        return super().has_delete_permission(request, obj)

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)


# ============================================================
# Sea POL Admin
# ============================================================

@admin.register(SeaPolList)
class SeaPolListAdmin(admin.ModelAdmin):
    list_display = (
        "data",
        "country_name",
        "country_abbr",
        "port_code",
    )

    search_fields = (
        "data",
        "country_name",
        "port_code",
    )

    ordering = ("data",)


# ============================================================
# Sea POD Admin
# ============================================================

@admin.register(SeaPodList)
class SeaPodListAdmin(admin.ModelAdmin):
    list_display = (
        "data",
        "country_name",
        "country_abbr",
        "port_code",
    )

    search_fields = (
        "data",
        "country_name",
        "port_code",
    )

    ordering = ("data",)


# ============================================================
# Sea Carrier Admin
# ============================================================

@admin.register(SeaCarrier)
class SeaCarrierAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "iran_office_address",
        "iran_office_tel",
        "description",
    )

    search_fields = (
        "name",
        "iran_office_address",
        "iran_office_tel",
        "description",
    )

    ordering = ("name",)
