from datetime import timedelta

from django.db import models, transaction
from django.utils import timezone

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
        verbose_name="S/P",
    )

    pol = models.ForeignKey(
        "sea_freight.SeaPolList",
        on_delete=models.PROTECT,
        related_name="sea_shipments_pol",
        verbose_name="P.O.L",
    )

    pod = models.ForeignKey(
        "sea_freight.SeaPodList",
        on_delete=models.PROTECT,
        related_name="sea_shipments_pod",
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
        verbose_name_plural = "2. Containers"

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
        default=0,
        verbose_name="Line Deposit (IRR)",
    )

    deposit_paid_by_us = models.BooleanField(
        default=False,
        verbose_name="Deposit Paid By Us",
    )

    customer_deposit = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0,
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
        default=0,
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
        default=0,
        verbose_name="Customer Cheque Amount (IRR)",
    )

    collected_from_customer = models.BooleanField(
        default=False,
        verbose_name="Collected From Customer",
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
