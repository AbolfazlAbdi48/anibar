from datetime import timedelta

from django.db.models import Sum
from django.contrib import admin
from django.db.models import Q
from django.utils import timezone
from django.utils.html import format_html
from django.urls import reverse
from django import forms
from django.forms.models import BaseInlineFormSet

from .models import (
    SeaShipment,
    SeaPolList,
    SeaPodList,
    SeaCarrier,
    Container,
    SeaCharge,
    SeaArrivalNotice,
    SeaArrivalNoticeCharge,
    SeaArrivalNoticeDeposit,
    SeaChequeDeposit,
    SeaPaymentStatus,
    SeaDemurrage,
    SeaDemurrageContainer,
    SeaDemurragePayment,
    SeaDemurrageTariff,
    SeaDemurrageTariffRate,
    SeaInvoicePayment,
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

class SeaDemurrageContainerForm(forms.ModelForm):
    class Meta:
        model = SeaDemurrageContainer
        fields = "__all__"

    def save(self, commit=True):
        instance = super().save(commit=False)

        if "net_amount" in self.changed_data:
            instance.net_amount_manual = True

        if "vat_amount" in self.changed_data:
            instance.vat_amount_manual = True

        if "total_amount" in self.changed_data:
            instance.total_amount_manual = True

        if commit:
            instance.save()
            self.save_m2m()

        return instance


class SeaDemurrageTariffRateInlineFormSet(BaseInlineFormSet):

    def clean(self):
        super().clean()

        if any(self.errors):
            return

        rates_by_category = {}

        for form in self.forms:
            if not form.cleaned_data:
                continue

            if form.cleaned_data.get("DELETE"):
                continue

            category = form.cleaned_data.get("category")
            day_from = form.cleaned_data.get("day_from")
            day_to = form.cleaned_data.get("day_to")

            if category is None or day_from is None:
                continue

            rates_by_category.setdefault(category, []).append({
                "day_from": day_from,
                "day_to": day_to,
            })

        # Validate only categories that have been defined.
        for category, rates in rates_by_category.items():

            rates.sort(key=lambda rate: rate["day_from"])

            if rates[0]["day_from"] != 0:
                raise forms.ValidationError(
                    f"{category.upper()} rates must start from day 0."
                )

            for index, rate in enumerate(rates):

                day_to = rate["day_to"]

                # THEREAFTER must be the last range.
                if day_to is None:
                    if index != len(rates) - 1:
                        raise forms.ValidationError(
                            f"{category.upper()}: THEREAFTER "
                            "must be the last range."
                        )
                    continue

                # Ranges must be continuous.
                if index < len(rates) - 1:
                    next_rate = rates[index + 1]

                    if next_rate["day_from"] != day_to + 1:
                        raise forms.ValidationError(
                            f"{category.upper()}: Day ranges must be "
                            "continuous without gaps or overlaps."
                        )

                # The last range must be THEREAFTER.
                elif day_to is not None:
                    raise forms.ValidationError(
                        f"{category.upper()} must end with "
                        "a THEREAFTER range."
                    )


class SeaDemurrageContainerInlineFormSet(BaseInlineFormSet):

    def add_fields(self, form, index):
        super().add_fields(form, index)

        if "container" in form.fields and self.instance.pk:
            form.fields["container"].queryset = (
                Container.objects.filter(
                    shipment_id=self.instance.shipment_id
                )
            )


class SeaPaymentStatusForm(forms.ModelForm):
    class Meta:
        model = SeaPaymentStatus
        fields = "__all__"

    def set_demurrage_defaults(self, shipment):
        try:
            demurrage = shipment.demurrage
        except SeaDemurrage.DoesNotExist:
            return

        if self.instance.sell_demurrage_amount is None:
            self.initial["sell_demurrage_amount"] = (
                demurrage.total_amount_irr
            )

    def __init__(self, *args, parent_shipment=None, **kwargs):
        super().__init__(*args, **kwargs)

        shipment = parent_shipment

        if not shipment or not shipment.pk:
            return

        self.set_charge_defaults(shipment)
        self.set_demurrage_defaults(shipment)

    def set_charge_defaults(self, shipment):
        charge_types = {
            "freight": (
                "client_freight_amount",
                "client_freight_currency",
            ),
            "local": (
                "client_local_amount",
                "client_local_currency",
            ),
        }

        for charge_type, fields in charge_types.items():
            amount_field, currency_field = fields

            if getattr(self.instance, amount_field) is not None:
                continue

            charges = shipment.charges.filter(
                charge_type=charge_type,
            )

            currencies = set(
                charges.values_list(
                    "currency",
                    flat=True,
                )
            )

            if len(currencies) != 1:
                continue

            total = charges.aggregate(
                total=Sum("amount"),
            )["total"]

            if total is None:
                continue

            self.initial[amount_field] = total
            self.initial[currency_field] = currencies.pop()


class SeaPaymentStatusFormSet(BaseInlineFormSet):

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)

        kwargs["parent_shipment"] = self.instance

        return kwargs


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
        "charge_type",
        "per",
        "qty",
        "unit_price",
        "currency",
        "amount",
    )

    readonly_fields = ("amount",)


class SeaInvoicePaymentInline(admin.TabularInline):
    model = SeaInvoicePayment
    extra = 1

    fields = (
        "payment_date",
        "amount",
        "payment_method",
        "description",
    )

    ordering = ("payment_date", "id")


class SeaArrivalNoticeInline(admin.StackedInline):
    model = SeaArrivalNotice
    extra = 1
    max_num = 1
    can_delete = False

    fieldsets = (
        ("Arrival Notice Details", {
            "fields": (
                "notice_date",
                "customs_arrival_date",
                "vessel_name",
            ),
        }),
    )


class SeaArrivalNoticeChargeInline(admin.TabularInline):
    model = SeaArrivalNoticeCharge
    fk_name = "shipment"
    extra = 0
    max_num = 7
    fields = (
        "service",
        "full_container_out_net",
        "full_container_out_vat",
        "full_container_out_payable",
        "depot_unloading_net",
        "depot_unloading_vat",
        "depot_unloading_payable",
    )
    ordering = ("pk",)


class SeaArrivalNoticeDepositInline(admin.TabularInline):
    model = SeaArrivalNoticeDeposit
    fk_name = "shipment"
    extra = 0
    max_num = 2
    fields = (
        "deposit_type",
        "full_container_out_amount",
        "depot_unloading_amount",
    )
    ordering = ("pk",)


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
                "customer_deposit_received_date",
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
                "customer_cheque_bank",
                "customer_cheque_date",
                "customer_cheque_amount",
                "customer_cheque_received_date",
                "collected_from_customer",
                "customer_cheque_receipt_button",
                "customer_deposit_receipt_button",
            ),
        }),
    )

    readonly_fields = (
        "customer_cheque_receipt_button",
        "customer_deposit_receipt_button",
    )

    @admin.display(description="Cheque Receipt")
    def customer_cheque_receipt_button(self, obj):
        if not obj or not obj.pk:
            return "Save the cheque information first."

        url = reverse(
            "sea_freight:customer_cheque_receipt",
            args=[obj.shipment_id],
        )

        return format_html(
            '<a class="button" href="{}" target="_blank">'
            'Print Customer Cheque Receipt'
            '</a>',
            url,
        )

    @admin.display(description="Customer Deposit Receipt")
    def customer_deposit_receipt_button(self, obj):
        if not obj or not obj.pk:
            return "Please save the information first."

        if not obj.deposit_paid_by_client:
            return "Please confirm that the customer deposit has been received."

        url = reverse(
            "sea_freight:customer_deposit_receipt",
            args=[obj.shipment_id],
        )

        return format_html(
            '<a class="button" href="{}" target="_blank">'
            'Print Customer Deposit Receipt'
            '</a>',
            url,
        )

        return format_html(
            '<a class="button" href="{}" target="_blank">'
            'Print Deposit Receipt'
            '</a>',
            url,
        )


class SeaPaymentStatusInline(admin.StackedInline):
    model = SeaPaymentStatus
    form = SeaPaymentStatusForm
    formset = SeaPaymentStatusFormSet

    extra = 1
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
                ("client_freight_paid", "client_freight_amount", "client_freight_currency"),
                ("client_local_paid", "client_local_amount", "client_local_currency"),
                ("customer_cheque_returned", "customer_cheque_amount"),
                ("sell_demurrage_settled", "sell_demurrage_amount"),
            ),
        }),
    )

    @admin.display(description="Customer Cheque Amount")
    def customer_cheque_amount_display(self, obj):
        if not obj or not obj.shipment_id:
            return "—"

        try:
            cheque_deposit = obj.shipment.cheque_deposit
        except SeaChequeDeposit.DoesNotExist:
            return "—"

        return cheque_deposit.customer_cheque_amount or "—"


class SeaDemurrageInline(admin.StackedInline):
    model = SeaDemurrage
    extra = 0
    max_num = 1
    can_delete = False

    fields = (
        "tariff",
        ("invoice_date", "detention_base_date"),
        ("direction", "exchange_rate"),
        "manage_demurrage_link",
    )

    readonly_fields = ("manage_demurrage_link",)

    @admin.display(description="Demurrage Management")
    def manage_demurrage_link(self, obj):
        if not obj or not obj.pk:
            return "Save Demurrage first."

        url = reverse(
            "admin:sea_freight_seademurrage_change",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}">Open Demurrage Management</a>',
            url,
        )


class SeaDemurrageContainerInline(admin.TabularInline):
    model = SeaDemurrageContainer
    form = SeaDemurrageContainerForm
    formset = SeaDemurrageContainerInlineFormSet

    extra = 0

    fields = (
        "container",
        "container_type_display",
        "category",
        "depot",
        "discharge_date",
        "mt_return_date",
        "mt_return_status",
        "total_days",
        "free_days",
        "pay_days",
        "net_amount",
        "vat_amount",
        "total_amount",
    )

    readonly_fields = (
        "container_type_display",
    )

    @admin.display(description="Container Type")
    def container_type_display(self, obj):
        if obj and obj.container_id:
            return obj.container.get_container_type_display()

        return "—"


class SeaDemurragePaymentInline(admin.TabularInline):
    model = SeaDemurragePayment

    extra = 1

    fields = (
        "payment_date",
        "amount",
        "description",
    )


class SeaDemurrageTariffRateInline(admin.TabularInline):
    model = SeaDemurrageTariffRate
    formset = SeaDemurrageTariffRateInlineFormSet

    extra = 0

    fields = (
        "category",
        "day_from",
        "day_to",
        "rate_20ft",
        "rate_40ft",
    )

    ordering = (
        "category",
        "day_from",
    )

    def has_delete_permission(self, request, obj=None):
        if obj and obj.demurrages.exists():
            return False

        return super().has_delete_permission(request, obj)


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
        "payment_status_badge",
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
        SeaInvoicePaymentInline,

        SeaArrivalNoticeInline,
        SeaArrivalNoticeChargeInline,
        SeaArrivalNoticeDepositInline,

        SeaDemurrageInline,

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
                "invoice_payment_receipt_link",
            ),
        }),

        # 5. Arrival Notice
        ("Arrival Notice", {
            "classes": ("sea-admin-tab", "sea-admin-tab-arrival"),
            "fields": (
                "arrival_notice_preview_link",
            ),
        }),

        # 6. Demurrage
        ("Demurrage", {
            "classes": ("sea-admin-tab", "sea-admin-tab-demurrage"),
            "fields": (
                "demurrage_attachment_link",
            ),
        }),

        # 7. Cheque & Deposit
        ("Cheque & Deposit", {
            "classes": ("sea-admin-tab", "sea-admin-tab-cheque"),
            "fields": (
            ),
        }),

        # 8. Payment Status
        ("Payment Status", {
            "classes": ("sea-admin-tab", "sea-admin-tab-payment"),
            "fields": (
            ),
        }),
    )

    readonly_fields = (
        "export_invoice_link",
        "demurrage_attachment_link",
        "invoice_payment_receipt_link",
        "arrival_notice_preview_link",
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

    @admin.display(description="Demurrage Invoice")
    def demurrage_attachment_link(self, obj):
        if not obj or not obj.pk:
            return "Save shipment first."

        try:
            demurrage = obj.demurrage
        except SeaDemurrage.DoesNotExist:
            return "ابتدا Demurrage را ایجاد و ذخیره کنید."

        url = reverse(
            "sea_freight:demurrage_attachment",
            args=[demurrage.pk],
        )

        return format_html(
            '<a href="{}" target="_blank" '
            'class="button" style="padding:6px 12px;">'
            'View Demurrage Invoice'
            '</a>',
            url,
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

    @admin.display(description="Arrival Notice Preview")
    def arrival_notice_preview_link(self, obj):
        if not obj or not obj.pk:
            return "Save shipment first."

        try:
            obj.arrival_notice
        except SeaArrivalNotice.DoesNotExist:
            return "Save Arrival Notice details first."

        url = reverse(
            "sea_freight:arrival_notice_preview",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}" target="_blank" '
            'class="button" style="padding:6px 12px;">'
            'Preview Arrival Notice'
            '</a>',
            url,
        )

    @admin.display(description="Payment Receipt")
    def invoice_payment_receipt_link(self, obj):
        if not obj or not obj.pk:
            return "Save shipment first."

        url = reverse(
            "sea_freight:invoice_payment_receipt",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}" target="_blank" '
            'class="button" style="padding:6px 12px;">'
            'Print Payment Receipt'
            '</a>',
            url,
        )

    @admin.display(description="Payment")
    def payment_status_badge(self, obj):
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

    @admin.display(description="Demurrage")
    def demurrage_placeholder(self, obj):
        return (
            "Demurrage model and fields will be added "
            "after receiving the company's sample invoice."
        )

    # --------------------------------------------------------
    # Permissions
    # --------------------------------------------------------

    def has_delete_permission(self, request, obj=None):
        if obj is None:
            return super().has_delete_permission(request, obj)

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

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)

        shipment = form.instance

        # Arrival Notice must exist before initializing defaults.
        try:
            arrival_notice = shipment.arrival_notice
        except SeaArrivalNotice.DoesNotExist:
            return

        # Ensure all predefined charge rows exist.
        for service, _ in SeaArrivalNoticeCharge.Service.choices:
            SeaArrivalNoticeCharge.objects.get_or_create(
                shipment=shipment,
                service=service,
            )

        # Ensure both deposit rows exist.
        for deposit_type, _ in SeaArrivalNoticeDeposit.DepositType.choices:
            SeaArrivalNoticeDeposit.objects.get_or_create(
                shipment=shipment,
                deposit_type=deposit_type,
            )

        # Get the cash and cheque deposit records.
        deposits = {
            deposit.deposit_type: deposit
            for deposit in SeaArrivalNoticeDeposit.objects.filter(
                shipment=shipment
            )
        }

        cash_deposit = deposits.get(
            SeaArrivalNoticeDeposit.DepositType.CASH
        )
        cheque_deposit = deposits.get(
            SeaArrivalNoticeDeposit.DepositType.CHEQUE
        )

        # Determine the selected default operation amounts.
        cash_amount = None
        cheque_amount = None

        if cash_deposit:
            if (
                    arrival_notice.cash_deposit_default_operation
                    == SeaArrivalNotice.Operation.FULL_CONTAINER_OUT
            ):
                cash_amount = cash_deposit.full_container_out_amount
            else:
                cash_amount = cash_deposit.depot_unloading_amount

        if cheque_deposit:
            if (
                    arrival_notice.cheque_default_operation
                    == SeaArrivalNotice.Operation.FULL_CONTAINER_OUT
            ):
                cheque_amount = cheque_deposit.full_container_out_amount
            else:
                cheque_amount = cheque_deposit.depot_unloading_amount

        # Create the cheque/deposit record if it does not exist.
        cheque_deposit_record, _ = (
            SeaChequeDeposit.objects.get_or_create(
                shipment=shipment
            )
        )

        # Apply defaults only to empty fields.
        fields_to_update = []

        if (
                cheque_deposit_record.line_deposit is None
                and cash_amount is not None
        ):
            cheque_deposit_record.line_deposit = cash_amount
            fields_to_update.append("line_deposit")

        if (
                cheque_deposit_record.customer_deposit is None
                and cash_amount is not None
        ):
            cheque_deposit_record.customer_deposit = cash_amount
            fields_to_update.append("customer_deposit")

        if (
                cheque_deposit_record.line_cheque_amount is None
                and cheque_amount is not None
        ):
            cheque_deposit_record.line_cheque_amount = cheque_amount
            fields_to_update.append("line_cheque_amount")

        if (
                cheque_deposit_record.customer_cheque_amount is None
                and cheque_amount is not None
        ):
            cheque_deposit_record.customer_cheque_amount = cheque_amount
            fields_to_update.append("customer_cheque_amount")

        if fields_to_update:
            cheque_deposit_record.save(
                update_fields=fields_to_update
            )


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


@admin.register(SeaDemurrage)
class SeaDemurrageAdmin(admin.ModelAdmin):
    inlines = (
        SeaDemurrageContainerInline,
        SeaDemurragePaymentInline,
    )

    fieldsets = (
        ("Reference", {
            "fields": (
                ("shipment", "tariff"),
            ),
        }),
        ("Demurrage Details", {
            "fields": (
                ("invoice_no", "invoice_date"),
                ("detention_base_date", "direction"),
                ("voyage", "exchange_rate"),
                "vat_rate",
            ),
        }),
        ("Financial Summary", {
            "fields": (
                ("total_net_amount", "total_vat_amount"),
                ("total_amount_usd", "total_amount_irr"),
                ("total_paid_amount_irr", "total_payable_amount_irr"),
            ),
        }),
    )

    readonly_fields = (
        "shipment",
        "tariff",
        "total_net_amount",
        "total_vat_amount",
        "total_amount_usd",
        "total_amount_irr",
        "total_paid_amount_irr",
        "total_payable_amount_irr",
    )

    list_display = (
        "shipment",
        "invoice_no",
        "invoice_date",
        "direction",
    )

    search_fields = (
        "invoice_no",
        "shipment__ref",
    )

    list_select_related = (
        "shipment",
        "tariff",
    )


@admin.register(SeaDemurrageTariff)
class SeaDemurrageTariffAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "effective_from",
        "effective_until",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "title",
    )

    inlines = (
        SeaDemurrageTariffRateInline,
    )

    fields = (
        "title",
        "effective_from",
        "effective_until",
        "is_active",
    )
