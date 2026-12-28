from datetime import timedelta, date

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal, ROUND_HALF_UP

from account.models import Agent, Customer, User, Shipper, Consignee


# ============================================================
# SEA SHIPMENT
# ============================================================

class SeaShipment(models.Model):
    # --------------------------------------------------------
    # BASIC DETAILS
    # --------------------------------------------------------

    ref = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
        null=True,
        verbose_name="Ref",
        help_text="Internal shipment reference",
    )

    client = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="sea_shipments",
        verbose_name="Client",
    )

    sp = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="sea_shipments",
        null=True,
        blank=True,
        verbose_name="S/P",
    )

    pol = models.ForeignKey(
        "sea_freight.SeaPolList",
        on_delete=models.PROTECT,
        related_name="sea_shipments_pol",
        null=True,
        blank=True,
        verbose_name="P.O.L",
    )

    pod = models.ForeignKey(
        "sea_freight.SeaPodList",
        on_delete=models.PROTECT,
        related_name="sea_shipments_pod",
        null=True,
        blank=True,
        verbose_name="P.O.D",
    )

    term = models.ForeignKey(
        "shipment_module.TermList",
        on_delete=models.PROTECT,
        related_name="sea_shipments",
        verbose_name="Term",
    )

    agent = models.ForeignKey(
        Agent,
        on_delete=models.PROTECT,
        related_name="sea_shipments",
        verbose_name="Agent",
        blank=True,
        null=True,
    )

    SHIPMENT_MODE = [
        ("fcl", "FCL"),
        ("lcl", "LCL"),
        ("bb", "Break Bulk"),
        ("b", "Bulk"),
    ]

    mode = models.CharField(
        max_length=3,
        choices=SHIPMENT_MODE,
        default="fcl",
        verbose_name="Mode",
    )

    place_of_receipt = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Place of Receipt",
    )

    final_destination = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Final Destination",
    )

    qty_20 = models.PositiveIntegerField(
        default=0,
        verbose_name="20' Containers",
    )

    qty_40 = models.PositiveIntegerField(
        default=0,
        verbose_name="40' Containers",
    )

    qty_others = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Other Quantity",
        help_text="Example: 2x40HQ RF",
    )

    # Legacy / pending client confirmation

    priority = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        verbose_name="Priority",
    )

    inq_replied = models.BooleanField(
        default=False,
        verbose_name="Inquiry Replied (RPL)",
    )

    confirmed = models.BooleanField(
        default=False,
        verbose_name="CFM (Confirmed)",
    )

    cfm_date = models.DateField(
        blank=True,
        null=True,
        verbose_name="CFM Date",
    )

    # --------------------------------------------------------
    # CARGO DETAILS
    # --------------------------------------------------------

    mbl_no = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="MBL No",
    )

    hbl_no = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="HBL No",
    )

    booking_no = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Booking No",
    )

    hbl_shipper = models.ForeignKey(
        Shipper,
        on_delete=models.PROTECT,
        related_name="sea_freight_hbl_shipper",
        verbose_name="HBL Shipper",
        blank=True,
        null=True,
    )

    hbl_cnee = models.ForeignKey(
        Consignee,
        on_delete=models.PROTECT,
        related_name="sea_freight_hbl_cnee",
        verbose_name="HBL Consignee",
        blank=True,
        null=True,
    )

    notify_party = models.ForeignKey(
        Consignee,
        on_delete=models.PROTECT,
        related_name="sea_freight_notify_party",
        verbose_name="Notify Party",
        blank=True,
        null=True,
    )

    agent_ref = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Agent Reference",
    )

    # Legacy fields retained pending confirmation

    container_no = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Container No",
    )

    seal_no = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Seal No",
    )

    pcs = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Legacy PCS",
    )

    bl_description = models.TextField(
        blank=True,
        verbose_name="BL Description",
    )

    gw = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        blank=True,
        null=True,
        verbose_name="G.W (Kg)",
    )

    vol = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        blank=True,
        null=True,
        verbose_name="Volume (CBM)",
    )

    atd = models.DateField(
        blank=True,
        null=True,
        verbose_name="ATD",
    )

    eta = models.DateField(
        blank=True,
        null=True,
        verbose_name="ETA",
    )

    original_bl_alarm_weeks = models.PositiveSmallIntegerField(
        choices=[(week, str(week)) for week in range(1, 11)],
        default=2,
        verbose_name="Original BL Alarm",
        help_text="Weeks after ATD; applies only when MBL Type is Original.",
    )

    # --------------------------------------------------------
    # BL STATUS
    # --------------------------------------------------------

    TYPES = [
        ("original", "Original"),
        ("telex", "Telex"),
    ]

    mbl_type = models.CharField(
        max_length=16,
        choices=TYPES,
        default="original",
        verbose_name="MBL Type",
    )

    mbl_released = models.BooleanField(
        default=False,
        verbose_name="MBL Released",
    )

    mbl_delivered = models.BooleanField(
        default=False,
        verbose_name="MBL Delivered",
    )

    hbl_type = models.CharField(
        max_length=16,
        choices=TYPES,
        default="original",
        verbose_name="HBL Type",
    )

    hbl_released = models.BooleanField(
        default=False,
        verbose_name="HBL Released",
    )

    hbl_delivered = models.BooleanField(
        default=False,
        verbose_name="HBL Delivered",
    )

    # --------------------------------------------------------
    # INVOICE & CHARGES - LEGACY FIELDS
    # --------------------------------------------------------

    FREIGHT_TERM = [
        ("prepaid", "Prepaid"),
        ("collect", "Collect"),
    ]

    freight_term = models.CharField(
        max_length=10,
        choices=FREIGHT_TERM,
        default="prepaid",
        verbose_name="Freight",
    )

    currency = models.CharField(
        max_length=3,
        default="USD",
        verbose_name="Currency",
    )

    thc_pol = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="THC (POL)",
    )

    thc_pod = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="THC (POD)",
    )

    pickup_inland = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="Pickup / Inland",
    )

    customs_clearance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="Customs Clearance",
    )

    do_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="D/O Fee",
    )

    transit_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="Transit Fee",
    )

    other_charges = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name="Other Charges",
    )

    carrier = models.ForeignKey(
        "sea_freight.SeaCarrier",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        verbose_name="Carrier",
    )

    invoice_deadline = models.DateField(
        blank=True,
        null=True,
        verbose_name="Invoice Deadline",
    )

    invoice_issued = models.BooleanField(
        default=False,
        verbose_name="Invoice Issued",
    )

    payment_done = models.BooleanField(
        default=False,
        verbose_name="Payment Done",
    )

    operators = models.ManyToManyField(
        User,
        blank=True,
        related_name="operators",
        verbose_name="Operators",
    )

    # --------------------------------------------------------
    # TIMESTAMPS
    # --------------------------------------------------------

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Created At",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Updated At",
    )

    # --------------------------------------------------------
    # PROPERTIES
    # --------------------------------------------------------

    @property
    def original_bl_alarm_date(self):
        if not self.atd:
            return None

        return self.atd + timedelta(
            weeks=self.original_bl_alarm_weeks
        )

    @property
    def is_original_bl_alarm_due(self):
        alarm_date = self.original_bl_alarm_date

        return bool(
            self.mbl_type == "original"
            and alarm_date
            and alarm_date <= timezone.localdate()
            and not self.mbl_delivered
        )

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    def clean(self):
        super().clean()

        if self.mode == "lcl":
            self.mbl_type = "telex"
            self.hbl_type = "telex"

    # --------------------------------------------------------
    # REFERENCE GENERATION
    # --------------------------------------------------------

    def generate_ref(self):
        today = timezone.localdate()
        date_prefix = today.strftime("%y%m%d")

        last = (
            SeaShipment.objects
            .select_for_update()
            .filter(ref__startswith=date_prefix)
            .order_by("-ref")
            .first()
        )

        counter = 1

        if last and last.ref:
            try:
                counter = int(last.ref[6:]) + 1
            except ValueError:
                counter = 1

        return f"{date_prefix}{counter:03d}"

    # --------------------------------------------------------
    # SAVE
    # --------------------------------------------------------

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")

        if not self.ref:
            with transaction.atomic():
                self.ref = self.generate_ref()

        # LCL must use Telex BL.
        if self.mode == "lcl":
            self.mbl_type = "telex"
            self.hbl_type = "telex"

        # --------------------------------------------------------
        # DEFAULT VALUES FROM POL / POD
        # --------------------------------------------------------

        auto_filled_fields = set()

        # POL -> Place of Receipt
        # Only populate when the field is empty.
        if not self.place_of_receipt and self.pol_id:
            self.place_of_receipt = self.pol.data or ""

            if self.place_of_receipt:
                auto_filled_fields.add("place_of_receipt")

        # POD -> Final Destination
        # Only populate when the field is empty.
        if not self.final_destination and self.pod_id:
            self.final_destination = self.pod.data or ""

            if self.final_destination:
                auto_filled_fields.add("final_destination")

        # Include automatically populated fields in update_fields.
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                    set(kwargs["update_fields"]) | auto_filled_fields
            )

        if self.confirmed and not self.cfm_date:
            self.cfm_date = timezone.localdate()

        if update_fields is not None:
            update_fields = set(update_fields)

            update_fields.update({
                "place_of_receipt",
                "final_destination",
                "mbl_type",
                "hbl_type",
                "cfm_date",
            })

            kwargs["update_fields"] = update_fields

        super().save(*args, **kwargs)

    def __str__(self):
        reference = self.ref or "New shipment"
        bill_number = self.mbl_no or self.hbl_no or "No BL number"

        return f"{reference} | {bill_number}"

    class Meta:
        verbose_name = "Sea Shipment"
        verbose_name_plural = "1. Sea Shipments"
        ordering = ["-created_at"]


# ============================================================
# SEA POL
# ============================================================

class SeaPolList(models.Model):
    data = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="Sea POL",
    )

    country_name = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Country Name",
    )

    country_abbr = models.CharField(
        max_length=5,
        blank=True,
        null=True,
        verbose_name="Country Abbr",
    )

    port_code = models.CharField(
        max_length=5,
        blank=True,
        null=True,
        verbose_name="Port Code",
    )

    class Meta:
        verbose_name = "POL"
        verbose_name_plural = "7. Sea POLs"

    def __str__(self):
        return str(self.data or "")


# ============================================================
# SEA POD
# ============================================================

class SeaPodList(models.Model):
    data = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="Sea POD",
    )

    country_name = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Country Name",
    )

    country_abbr = models.CharField(
        max_length=5,
        blank=True,
        null=True,
        verbose_name="Country Abbr",
    )

    port_code = models.CharField(
        max_length=5,
        blank=True,
        null=True,
        verbose_name="Port Code",
    )

    class Meta:
        verbose_name = "POD"
        verbose_name_plural = "8. Sea PODs"

    def __str__(self):
        return str(self.data or "")


# ============================================================
# SEA CARRIER
# ============================================================

class SeaCarrier(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="Sea Carrier Name",
    )

    iran_office_address = models.TextField(
        blank=True,
        null=True,
        verbose_name="Iran Office Address",
    )

    iran_office_tel = models.TextField(
        blank=True,
        null=True,
        verbose_name="Iran Office Tel",
    )

    description = models.TextField(
        blank=True,
        null=True,
        verbose_name="Description",
    )

    class Meta:
        verbose_name = "Carrier"
        verbose_name_plural = "5. Carriers"

    def __str__(self):
        return self.name


# ============================================================
# CONTAINER
# ============================================================

class Container(models.Model):
    CONTAINER_TYPES = [
        ("20GP", "20' General Purpose"),
        ("40GP", "40' General Purpose"),
        ("40HQ", "40' High Cube"),
        ("20RF", "20' Reefer"),
        ("40RF", "40' Reefer"),
        ("20OT", "20' Open Top"),
        ("40OT", "40' Open Top"),
        ("40FR", "40' Flat Rack"),
    ]

    shipment = models.ForeignKey(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="containers",
        verbose_name="Sea Shipment",
    )

    container_no = models.CharField(
        max_length=20,
        verbose_name="Container No",
    )

    seal_no = models.CharField(
        max_length=30,
        blank=True,
        verbose_name="Seal No",
    )

    container_type = models.CharField(
        max_length=10,
        choices=CONTAINER_TYPES,
        default="40HQ",
        verbose_name="Type",
    )

    gw = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Gross Weight (KG)",
    )

    vol = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Volume (CBM)",
    )

    class Meta:
        verbose_name = "Container"
        verbose_name_plural = "Containers"

    def __str__(self):
        return f"{self.container_no} ({self.container_type})"


# ============================================================
# SEA CHARGE
# ============================================================

class SeaCharge(models.Model):
    class Currency(models.TextChoices):
        USD = "USD", "USD"
        IRR = "IRR", "IRR"
        EUR = "EUR", "EUR"

    class ChargeType(models.TextChoices):
        FREIGHT = "freight", "Freight"
        LOCAL = "local", "Local"

    shipment = models.ForeignKey(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="charges",
        verbose_name="Shipment",
    )

    service = models.CharField(
        max_length=150,
        verbose_name="Service",
    )

    charge_type = models.CharField(
        max_length=10,
        choices=ChargeType.choices,
        default=ChargeType.LOCAL,
        verbose_name="Charge Type",
    )

    # Values are intentionally not restricted until PER options
    # are confirmed by the client.
    per = models.CharField(
        max_length=50,
        verbose_name="Per",
    )

    qty = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=1,
        verbose_name="Quantity",
    )

    unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        verbose_name="Unit Price",
    )

    currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.USD,
        verbose_name="Currency",
    )

    amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0,
        editable=False,
        verbose_name="Amount",
    )

    class Meta:
        ordering = ["pk"]
        verbose_name = "Sea Charge"
        verbose_name_plural = "Sea Charges"

    def save(self, *args, **kwargs):
        self.amount = self.qty * self.unit_price

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                    set(kwargs["update_fields"]) | {"amount"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.service} — {self.amount} {self.currency}"


# ============================================================
# SEA Invoice Payment
# ============================================================

class SeaInvoicePayment(models.Model):
    shipment = models.ForeignKey(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="invoice_payments",
        verbose_name="Shipment",
    )

    payment_date = models.DateField(
        verbose_name="Payment Date",
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        verbose_name="Payment Amount (IRR)",
    )

    payment_method = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Payment Method",
    )

    description = models.TextField(
        blank=True,
        verbose_name="Description",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["payment_date", "id"]
        verbose_name = "Sea Invoice Payment"
        verbose_name_plural = "Sea Invoice Payments"

    def __str__(self):
        return f"{self.shipment.ref} - {self.amount} IRR"


# ============================================================
# SEA CHEQUE & DEPOSIT
# ============================================================

class SeaChequeDeposit(models.Model):
    shipment = models.OneToOneField(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="cheque_deposit",
        verbose_name="Shipment",
    )

    # Deposits

    line_deposit = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Line Deposit (IRR)",
    )

    deposit_paid_by_us = models.BooleanField(
        default=False,
        verbose_name="Deposit Paid By Us",
    )

    customer_deposit = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Customer Deposit (IRR)",
    )

    deposit_paid_by_client = models.BooleanField(
        default=False,
        verbose_name="Deposit Paid By Client",
    )

    # Line cheque

    line_cheque_no = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Line Cheque No",
    )

    line_cheque_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Line Cheque Amount (IRR)",
    )

    delivered_to_line_office = models.BooleanField(
        default=False,
        verbose_name="Delivered To Line Office",
    )

    # Customer cheque

    customer_cheque_no = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Customer Cheque No",
    )

    customer_cheque_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Customer Cheque Amount",
    )

    collected_from_customer = models.BooleanField(
        default=False,
        verbose_name="Collected From Customer",
    )

    customer_cheque_bank = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Customer Cheque Bank",
    )

    customer_cheque_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="Customer Cheque Date",
    )

    customer_cheque_received_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="Customer Cheque Received Date",
    )

    customer_deposit_received_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="Customer Deposit Received Date",
    )

    class Meta:
        verbose_name = "Sea Cheque & Deposit"
        verbose_name_plural = "Sea Cheques & Deposits"

    def __str__(self):
        return f"Cheque & Deposit — {self.shipment}"


# ============================================================
# SEA PAYMENT STATUS
# ============================================================

class SeaPaymentStatus(models.Model):
    shipment = models.OneToOneField(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="payment_status",
        verbose_name="Shipment",
    )

    # --------------------------------------------------------
    # COSTS
    # --------------------------------------------------------

    carrier_freight_paid = models.BooleanField(
        default=False,
        verbose_name="Carrier Freight Invoice Paid",
    )

    carrier_freight_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Carrier Freight Amount (USD)",
    )

    agent_invoice_paid = models.BooleanField(
        default=False,
        verbose_name="Agent Invoice Paid",
    )

    agent_invoice_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Agent Invoice Amount (USD)",
    )

    carrier_local_paid = models.BooleanField(
        default=False,
        verbose_name="Carrier Local Charges Paid",
    )

    carrier_local_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Carrier Local Amount (IRR)",
    )

    forwarder_cheque_returned = models.BooleanField(
        default=False,
        verbose_name="Forwarder Cheque Returned",
    )

    cost_demurrage_settled = models.BooleanField(
        default=False,
        verbose_name="Cost Demurrage Invoice Settled",
    )

    cost_demurrage_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Cost Demurrage Amount (IRR)",
    )

    # --------------------------------------------------------
    # SELL
    # --------------------------------------------------------

    client_freight_paid = models.BooleanField(
        default=False,
        verbose_name="Freight Charges Paid By Client",
    )

    client_freight_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Client Freight Amount",
    )

    client_freight_currency = models.CharField(
        max_length=3,
        default="USD",
        verbose_name="Client Freight Currency",
    )

    client_local_paid = models.BooleanField(
        default=False,
        verbose_name="Local Charges Paid By Client",
    )

    client_local_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Client Local Amount",
    )

    client_local_currency = models.CharField(
        max_length=3,
        default="IRR",
        verbose_name="Client Local Currency",
    )

    customer_cheque_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Customer Cheque Amount",
    )

    customer_cheque_returned = models.BooleanField(
        default=False,
        verbose_name="Customer Cheque Returned",
    )

    sell_demurrage_settled = models.BooleanField(
        default=False,
        verbose_name="Sell Demurrage Invoice Settled",
    )

    sell_demurrage_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Sell Demurrage Amount (IRR)",
    )

    class Meta:
        verbose_name = "Sea Payment Status"
        verbose_name_plural = "Sea Payment Statuses"

    def __str__(self):
        return f"Payment Status — {self.shipment}"


# ============================================================
# SEA ARRIVAL NOTICE
# ============================================================

class SeaArrivalNotice(models.Model):
    class Operation(models.TextChoices):
        FULL_CONTAINER_OUT = (
            "full_container_out",
            "Full Container Out",
        )
        DEPOT_UNLOADING = (
            "depot_unloading",
            "Depot Unloading",
        )

    shipment = models.OneToOneField(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="arrival_notice",
        verbose_name="Shipment",
    )

    notice_date = models.DateField(
        default=timezone.localdate,
        verbose_name="Notice Date",
    )

    customs_arrival_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="Customs Arrival Date",
    )

    vessel_name = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Vessel",
    )

    # Which operation supplies the default values for Tab 7?

    cash_deposit_default_operation = models.CharField(
        max_length=30,
        choices=Operation.choices,
        default=Operation.FULL_CONTAINER_OUT,
        verbose_name="Cash Deposit Default Operation",
    )

    cheque_default_operation = models.CharField(
        max_length=30,
        choices=Operation.choices,
        default=Operation.FULL_CONTAINER_OUT,
        verbose_name="Cheque Default Operation",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = "Sea Arrival Notice"
        verbose_name_plural = "Sea Arrival Notices"

    def __str__(self):
        return f"Arrival Notice — {self.shipment}"


# ============================================================
# SEA ARRIVAL NOTICE CHARGES
# ============================================================

class SeaArrivalNoticeCharge(models.Model):
    class Service(models.TextChoices):
        RELEASE_ORDER = (
            "release_order",
            "Issuing Release Order & Warehouse Receipt",
        )
        INFORMATION_REGISTRATION = (
            "information_registration",
            "Information Registration",
        )
        TEMPORARY_TRANSIT = (
            "temporary_transit",
            "Temporary Container Transit Permit",
        )
        EMPTY_CONTAINER_RETURN = (
            "empty_container_return",
            "Empty Container Return",
        )
        THC = (
            "thc",
            "THC Charges",
        )
        THC_AGENCY = (
            "thc_agency",
            "THC Agency Services",
        )
        FORWARDING_EPL = (
            "forwarding_epl",
            "Forwarding & EPL Services",
        )

    shipment = models.ForeignKey(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="arrival_notice_charges",
        verbose_name="Shipment",
        null=True,
        blank=True,
    )

    service = models.CharField(
        max_length=40,
        choices=Service.choices,
        verbose_name="Service",
    )

    # Full Container Out

    full_container_out_net = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Full Container Out - Net (IRR)",
    )

    full_container_out_vat = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Full Container Out - VAT (IRR)",
    )

    full_container_out_payable = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Full Container Out - Payable (IRR)",
    )

    # Depot Unloading

    depot_unloading_net = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Depot Unloading - Net (IRR)",
    )

    depot_unloading_vat = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Depot Unloading - VAT (IRR)",
    )

    depot_unloading_payable = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Depot Unloading - Payable (IRR)",
    )

    class Meta:
        ordering = ["pk"]
        verbose_name = "Arrival Notice Charge"
        verbose_name_plural = "Arrival Notice Charges"

        constraints = [
            models.UniqueConstraint(
                fields=["shipment", "service"],
                name="unique_shipment_arrival_notice_service",
            )
        ]

    def __str__(self):
        return self.get_service_display()


# ============================================================
# SEA ARRIVAL NOTICE DEPOSITS
# ============================================================

class SeaArrivalNoticeDeposit(models.Model):
    class DepositType(models.TextChoices):
        CASH = "cash", "Cash"
        CHEQUE = "cheque", "Cheque"

    shipment = models.ForeignKey(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="arrival_notice_deposits",
        verbose_name="Shipment",
        null=True,
        blank=True,
    )

    deposit_type = models.CharField(
        max_length=10,
        choices=DepositType.choices,
        verbose_name="Deposit Type",
    )

    full_container_out_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Full Container Out (IRR)",
    )

    depot_unloading_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Depot Unloading (IRR)",
    )

    class Meta:
        ordering = ["pk"]
        verbose_name = "Arrival Notice Deposit"
        verbose_name_plural = "Arrival Notice Deposits"

        constraints = [
            models.UniqueConstraint(
                fields=["shipment", "deposit_type"],
                name="unique_shipment_arrival_notice_deposit_type",
            ),
        ]

    def __str__(self):
        return self.get_deposit_type_display()


# ============================================================
# SEA Demurrage Tariff
# ============================================================

class SeaDemurrageTariff(models.Model):
    title = models.CharField(max_length=100)

    effective_from = models.DateField()
    effective_until = models.DateField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-effective_from"]
        constraints = [
            models.CheckConstraint(
                condition=(
                        models.Q(effective_until__isnull=True)
                        | models.Q(
                    effective_until__gte=models.F("effective_from")
                )
                ),
                name="valid_demurrage_tariff_dates",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk and SeaDemurrage.objects.filter(tariff_id=self.pk).exists():
            old = SeaDemurrageTariff.objects.get(pk=self.pk)

            protected_fields = (
                "title",
                "effective_from",
                "effective_until",
            )

            changed_fields = [
                field
                for field in protected_fields
                if getattr(old, field) != getattr(self, field)
            ]

            if changed_fields:
                raise ValidationError(
                    "This tariff is already used by a Demurrage invoice. "
                    "Create a new tariff version instead."
                )

        super().save(*args, **kwargs)
        self.recalculate_totals()

    def clean(self):
        super().clean()

        if not self.effective_from:
            return

        if (
                self.effective_until is not None
                and self.effective_until < self.effective_from
        ):
            raise ValidationError({
                "effective_until": (
                    "End date cannot be earlier than start date."
                )
            })

        if not self.is_active:
            return

        overlapping_tariffs = (
            SeaDemurrageTariff.objects.filter(
                is_active=True,
            )
            .exclude(pk=self.pk)
        )

        for tariff in overlapping_tariffs:
            existing_end = (
                tariff.effective_until
                if tariff.effective_until is not None
                else date.max
            )

            new_end = (
                self.effective_until
                if self.effective_until is not None
                else date.max
            )

            if (
                    self.effective_from <= existing_end
                    and tariff.effective_from <= new_end
            ):
                raise ValidationError(
                    "This validity period overlaps with another active tariff."
                )

    def __str__(self):
        return self.title


# ============================================================
# SEA Demurrage Tariff Rate
# ============================================================

class SeaDemurrageTariffRate(models.Model):
    CATEGORY_CHOICES = [
        ("standard", "Standard"),
        ("oog", "OOG"),
        ("rf", "RF"),
    ]

    tariff = models.ForeignKey(
        SeaDemurrageTariff,
        on_delete=models.CASCADE,
        related_name="rates",
    )

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
    )

    day_from = models.PositiveIntegerField()
    day_to = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    rate_20ft = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    rate_40ft = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    class Meta:
        ordering = ["category", "day_from"]

        constraints = [
            models.UniqueConstraint(
                fields=["tariff", "category", "day_from"],
                name="unique_demurrage_tariff_rate",
            ),
            models.CheckConstraint(
                condition=(
                        models.Q(day_to__isnull=True)
                        | models.Q(day_to__gte=models.F("day_from"))
                ),
                name="valid_demurrage_rate_days",
            ),
        ]

    def save(self, *args, **kwargs):
        tariff_ids = {self.tariff_id}

        if self.pk:
            old_instance = (
                SeaDemurrageTariffRate.objects
                .only("tariff_id")
                .get(pk=self.pk)
            )
            tariff_ids.add(old_instance.tariff_id)

        used_tariffs = SeaDemurrage.objects.filter(
            tariff_id__in=tariff_ids
        ).values_list("tariff_id", flat=True).distinct()

        if used_tariffs:
            raise ValidationError(
                "Rates of a tariff used by an invoice cannot be "
                "added, changed, or moved. Create a new tariff version instead."
            )

        super().save(*args, **kwargs)

    def clean(self):
        super().clean()

        if self.day_from is None:
            return

        if (
                self.day_to is not None
                and self.day_to < self.day_from
        ):
            raise ValidationError({
                "day_to": "End day cannot be less than start day."
            })

        if not self.tariff_id or not self.category:
            return

        overlapping_rates = (
            SeaDemurrageTariffRate.objects.filter(
                tariff_id=self.tariff_id,
                category=self.category,
            )
            .exclude(pk=self.pk)
        )

        for rate in overlapping_rates:
            existing_end = (
                rate.day_to
                if rate.day_to is not None
                else float("inf")
            )

            new_end = (
                self.day_to
                if self.day_to is not None
                else float("inf")
            )

            if (
                    self.day_from <= existing_end
                    and rate.day_from <= new_end
            ):
                raise ValidationError(
                    "This day range overlaps with an existing tariff rate."
                )

    def __str__(self):
        end_day = (
            self.day_to
            if self.day_to is not None
            else "Thereafter"
        )

        return (
            f"{self.tariff} - {self.category} - "
            f"{self.day_from}-{end_day}"
        )


# ============================================================
# SEA Demurrage
# ============================================================

class SeaDemurrage(models.Model):
    DIRECTION_CHOICES = [
        ("inbound", "Inbound"),
        ("outbound", "Outbound"),
    ]

    shipment = models.OneToOneField(
        SeaShipment,
        on_delete=models.CASCADE,
        related_name="demurrage",
    )

    tariff = models.ForeignKey(
        SeaDemurrageTariff,
        on_delete=models.PROTECT,
        related_name="demurrages",
    )

    invoice_no = models.CharField(
        max_length=50,
        blank=True,
    )

    invoice_date = models.DateField()

    detention_base_date = models.DateField()

    direction = models.CharField(
        max_length=20,
        choices=DIRECTION_CHOICES,
    )

    voyage = models.CharField(
        max_length=100,
        blank=True,
    )

    exchange_rate = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    vat_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=10,
    )

    total_net_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_vat_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_amount_usd = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_amount_irr = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_paid_amount_irr = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_payable_amount_irr = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    tariff_snapshot = models.JSONField(
        default=dict,
        blank=True,
        editable=False,
        verbose_name="Tariff Snapshot",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-invoice_date"]

    def save(self, *args, **kwargs):
        if self.pk:
            old_instance = (
                SeaDemurrage.objects
                .only("tariff_id", "tariff_snapshot")
                .get(pk=self.pk)
            )

            # A saved invoice cannot switch to another tariff.
            if old_instance.tariff_id != self.tariff_id:
                raise ValidationError({
                    "tariff": "The tariff of an existing invoice cannot be changed."
                })

            # The historical snapshot must remain unchanged.
            if old_instance.tariff_snapshot != self.tariff_snapshot:
                raise ValidationError(
                    "The tariff snapshot of an existing invoice cannot be changed."
                )

        else:
            rates = list(
                SeaDemurrageTariffRate.objects
                .filter(tariff_id=self.tariff_id)
                .order_by("category", "day_from")
                .values(
                    "category",
                    "day_from",
                    "day_to",
                    "rate_20ft",
                    "rate_40ft",
                )
            )

            if not rates:
                raise ValidationError(
                    "Cannot create a Demurrage invoice without tariff rates."
                )

            self.tariff_snapshot = {
                "tariff_id": self.tariff_id,
                "tariff_title": self.tariff.title,
                "effective_from": self.tariff.effective_from.isoformat(),
                "effective_until": (
                    self.tariff.effective_until.isoformat()
                    if self.tariff.effective_until
                    else None
                ),
                "rates": [
                    {
                        **rate,
                        "rate_20ft": str(rate["rate_20ft"]),
                        "rate_40ft": str(rate["rate_40ft"]),
                    }
                    for rate in rates
                ],
            }

        super().save(*args, **kwargs)

    def recalculate_totals(self):
        container_totals = self.containers.aggregate(
            net=Sum("net_amount"),
            vat=Sum("vat_amount"),
            amount=Sum("total_amount"),
        )

        paid_amount = self.payments.aggregate(
            total=Sum("amount"),
        )["total"] or Decimal("0.00")

        total_net = container_totals["net"] or Decimal("0.00")
        total_vat = container_totals["vat"] or Decimal("0.00")
        total_usd = container_totals["amount"] or Decimal("0.00")

        total_irr = (
                total_usd * self.exchange_rate
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total_payable = total_irr - paid_amount

        values = {
            "total_net_amount": total_net,
            "total_vat_amount": total_vat,
            "total_amount_usd": total_usd,
            "total_amount_irr": total_irr,
            "total_paid_amount_irr": paid_amount,
            "total_payable_amount_irr": total_payable,
        }

        type(self).objects.filter(pk=self.pk).update(**values)

        for field, value in values.items():
            setattr(self, field, value)

    def __str__(self):
        return f"Demurrage - {self.shipment}"


# ============================================================
# SEA Demurrage Container
# ============================================================

class SeaDemurrageContainer(models.Model):
    CATEGORY_CHOICES = [
        ("standard", "Standard"),
        ("oog", "OOG"),
        ("rf", "RF"),
    ]

    RETURN_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("returned", "Returned"),
    ]

    demurrage = models.ForeignKey(
        SeaDemurrage,
        on_delete=models.CASCADE,
        related_name="containers",
    )

    container = models.ForeignKey(
        Container,
        on_delete=models.PROTECT,
        related_name="demurrage_records",
    )

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
    )

    depot = models.CharField(max_length=150)

    discharge_date = models.DateField()

    mt_return_date = models.DateField(
        null=True,
        blank=True,
    )

    mt_return_status = models.CharField(
        max_length=20,
        choices=RETURN_STATUS_CHOICES,
        default="pending",
    )

    total_days = models.PositiveIntegerField(default=0)

    free_days = models.PositiveIntegerField(default=0)

    pay_days = models.PositiveIntegerField(default=0)

    net_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    vat_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    net_amount_manual = models.BooleanField(
        default=False,
        editable=False,
    )

    vat_amount_manual = models.BooleanField(
        default=False,
        editable=False,
    )

    total_amount_manual = models.BooleanField(
        default=False,
        editable=False,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["demurrage", "container"],
                name="unique_container_per_demurrage",
            ),
        ]

    def __str__(self):
        return f"{self.container.container_no} - {self.demurrage}"


# ============================================================
# SEA Demurrage Payment
# ============================================================

class SeaDemurragePayment(models.Model):
    demurrage = models.ForeignKey(
        SeaDemurrage,
        on_delete=models.CASCADE,
        related_name="payments",
    )

    payment_date = models.DateField()

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    description = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["payment_date", "id"]

    def __str__(self):
        return (
            f"{self.demurrage} - "
            f"{self.amount} IRR"
        )


from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver


@receiver(
    [post_save, post_delete],
    sender=SeaDemurrageContainer,
)
def update_demurrage_after_container_change(
        sender,
        instance,
        **kwargs,
):
    instance.demurrage.recalculate_totals()


@receiver(
    [post_save, post_delete],
    sender=SeaDemurragePayment,
)
def update_demurrage_after_payment_change(
        sender,
        instance,
        **kwargs,
):
    instance.demurrage.recalculate_totals()
