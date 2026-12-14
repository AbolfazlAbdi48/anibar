import jdatetime

from collections import defaultdict
from decimal import Decimal

from django.contrib.auth.decorators import permission_required
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, render
from django.db.models import Count, Sum
from django.utils import timezone

from .models import SeaShipment, SeaArrivalNotice, SeaDemurrage, SeaChequeDeposit


@permission_required(
    "sea_freight.view_seashipment",
    raise_exception=True,
)
def sea_invoice_detail(request, pk):
    shipment = get_object_or_404(
        SeaShipment.objects
        .select_related(
            "client",
            "sp",
            "pol",
            "pod",
            "carrier",
            "hbl_shipper",
            "hbl_cnee",
        )
        .prefetch_related("charges"),
        pk=pk,
    )

    charges_by_currency = defaultdict(
        lambda: {
            "charges": [],
            "total": Decimal("0.00"),
        }
    )

    for charge in shipment.charges.all():
        currency_data = charges_by_currency[charge.currency]

        currency_data["charges"].append(charge)
        currency_data["total"] += charge.amount

    currency_sections = [
        {
            "currency": currency,
            "charges": data["charges"],
            "total": data["total"],
        }
        for currency, data in sorted(charges_by_currency.items())
    ]

    context = {
        "shipment": shipment,
        "currency_sections": currency_sections,
    }

    return render(
        request,
        "sea_freight/invoice_detail.html",
        context,
    )


def _join_non_empty(*values):
    """Join non-empty values without extra separators."""
    return "، ".join(str(value).strip() for value in values if value)


def _get_container_summary(shipment):
    container_types = {
        "20GP": "20ft, GP",
        "40GP": "40ft, GP",
        "40HQ": "40ft, HC",
        "20RF": "20ft, RF",
        "40RF": "40ft, RF",
        "20OT": "20ft, OT",
        "40OT": "40ft, OT",
        "40FR": "40ft, FR",
    }

    grouped_containers = (
        shipment.containers
        .values("container_type")
        .annotate(count=Count("id"))
        .order_by("container_type")
    )

    return [
        {
            "count": item["count"],
            "description": container_types.get(
                item["container_type"],
                item["container_type"],
            ),
        }
        for item in grouped_containers
    ]


def arrival_notice_preview(request, shipment_id):
    shipment = get_object_or_404(
        SeaShipment.objects.select_related(
            "pol",
            "pod",
            "hbl_shipper",
            "hbl_cnee",
        ).prefetch_related(
            "containers",
            "arrival_notice_charges",
            "arrival_notice_deposits",
        ),
        pk=shipment_id,
    )

    notice = get_object_or_404(
        SeaArrivalNotice,
        shipment=shipment,
    )

    shipper = shipment.hbl_shipper
    consignee = shipment.hbl_cnee

    charges = shipment.arrival_notice_charges.all().order_by("pk")
    deposits = shipment.arrival_notice_deposits.all().order_by("pk")

    SERVICE_LABELS_FA = {
        "release_order": "صدور ترخیصیه و قبض انبار",
        "information_registration": "بارگذاری اطلاعات",
        "temporary_transit": "پروانه عبور موقت کانتینر",
        "empty_container_return": "برگشت کانتینر خالی",
        "thc": "هزینه های THC",
        "thc_agency": "خدمات کارگزاری THC",
        "forwarding_epl": "خدمات فورواردی و EPL",
    }

    for charge in charges:
        charge.service_fa = SERVICE_LABELS_FA.get(
            charge.service,
            charge.get_service_display(),
        )

    charge_totals = charges.aggregate(
        full_container_out_net=Sum("full_container_out_net"),
        full_container_out_vat=Sum("full_container_out_vat"),
        full_container_out_payable=Sum("full_container_out_payable"),
        depot_unloading_net=Sum("depot_unloading_net"),
        depot_unloading_vat=Sum("depot_unloading_vat"),
        depot_unloading_payable=Sum("depot_unloading_payable"),
    )

    context = {
        "shipment": shipment,
        "notice": notice,

        "origin_display": _join_non_empty(
            shipment.pol.data if shipment.pol else None,
            shipment.pol.country_name if shipment.pol else None,
        ),

        "destination_display": _join_non_empty(
            shipment.pod.data if shipment.pod else None,
            shipment.pod.country_name if shipment.pod else None,
        ),

        "shipper_address_display": _join_non_empty(
            shipper.address if shipper else None,
            shipper.country if shipper else None,
        ),

        "consignee_address_display": _join_non_empty(
            consignee.address if consignee else None,
            consignee.country if consignee else None,
        ),

        "container_summary": _get_container_summary(shipment),

        "charges": charges,
        "deposits": deposits,
        "charge_totals": charge_totals,

        "customs_arrival_date_display": (
            jdatetime.date.fromgregorian(
                date=notice.customs_arrival_date
            ).strftime("%Y/%m/%d")
            if notice.customs_arrival_date
            else "—"
        ),
    }

    return render(
        request,
        "sea_freight/arrival_notice_fcl.html",
        context,
    )


@staff_member_required
def demurrage_attachment(request, pk):
    demurrage = get_object_or_404(
        SeaDemurrage.objects.select_related(
            "shipment",
            "shipment__client",
            "tariff",
        ).prefetch_related(
            "containers__container",
        ),
        pk=pk,
    )

    shipment = demurrage.shipment

    # --------------------------------------------------
    # CONTAINER ROWS
    # --------------------------------------------------

    containers = []

    for item in demurrage.containers.all():
        container = item.container

        containers.append({
            "container_no": container.container_no,
            "size_type": container.get_container_type_display(),
            "depot": item.depot,
            "discharge_date": item.discharge_date,
            "mt_return_date": item.mt_return_date,
            "mt_return_status": item.get_mt_return_status_display(),
            "exchange_rate": demurrage.exchange_rate,
            "total_days": item.total_days,
            "free_days": item.free_days,
            "pay_days": item.pay_days,
            "net_amount": item.net_amount,
            "vat_amount": item.vat_amount,
            "total_amount": item.total_amount,
        })

    # --------------------------------------------------
    # TARIFF SNAPSHOT
    # --------------------------------------------------

    category_titles = {
        "standard": "Standard",
        "oog": "OOG",
        "rf": "RF",
    }

    snapshot_rates = demurrage.tariff_snapshot.get("rates", [])

    tariff_groups = []

    for category, title in category_titles.items():
        category_rates = [
            rate
            for rate in snapshot_rates
            if rate["category"] == category
        ]

        if not category_rates:
            continue

        rates = []

        for rate in category_rates:
            day_to = rate["day_to"]

            day_range = (
                f"DAY {rate['day_from']}-{day_to}"
                if day_to is not None
                else "THEREAFTER"
            )

            rate_20ft = Decimal(rate["rate_20ft"])
            rate_40ft = Decimal(rate["rate_40ft"])

            rates.append({
                "day_range": day_range,
                "rate_20ft": rate_20ft,
                "rate_40ft": rate_40ft,
                "is_free_20ft": rate_20ft == 0,
                "is_free_40ft": rate_40ft == 0,
            })

        tariff_groups.append({
            "title": title,
            "rates": rates,
        })

    # --------------------------------------------------
    # DOCUMENT INFORMATION
    # --------------------------------------------------

    document = {
        "date": demurrage.invoice_date,
        "detention_base_date": demurrage.detention_base_date,
        "direction": demurrage.get_direction_display(),
        "voyage": demurrage.voyage,
        "shipment_ref": shipment.ref,
        "bl": shipment.mbl_no or shipment.hbl_no or "-",
        "invoice_no": demurrage.invoice_no,
        "client_name": str(shipment.client),
    }

    # --------------------------------------------------
    # FINANCIAL SUMMARY
    # --------------------------------------------------

    totals = {
        "net_usd": demurrage.total_net_amount,
        "vat_usd": demurrage.total_vat_amount,
        "amount_usd": demurrage.total_amount_usd,
        "amount_irr": demurrage.total_amount_irr,
        "paid_irr": demurrage.total_paid_amount_irr,
        "payable_irr": demurrage.total_payable_amount_irr,
    }

    context = {
        "demurrage": demurrage,
        "document": document,
        "containers": containers,
        "totals": totals,
        "tariff_groups": tariff_groups,
        "bank_info": {
            "Account": "7638296988",
            "IBAN": "IR82 0120 0000 0000 7638 2969 88",
        },
    }

    return render(
        request,
        "sea_freight/demurrage/attachment.html",
        context,
    )


@permission_required("sea_freight.view_seachequedeposit", raise_exception=True)
def customer_cheque_receipt(request, pk):
    deposit = get_object_or_404(
        SeaChequeDeposit.objects.select_related("shipment"),
        shipment_id=pk,
    )

    received_date = deposit.customer_cheque_received_date

    jalali_received_date = (
        jdatetime.date.fromgregorian(date=received_date)
        if received_date
        else None
    )

    return render(
        request,
        "sea_freight/customer_cheque_receipt.html",
        {
            "deposit": deposit,
            "shipment": deposit.shipment,
            "jalali_received_date": jalali_received_date.strftime("%Y/%m/%d") if jalali_received_date else "",
        },
    )


def customer_deposit_receipt(request, shipment_id):
    deposit = get_object_or_404(
        SeaChequeDeposit.objects.select_related("shipment"),
        shipment_id=shipment_id,
    )

    if not deposit.deposit_paid_by_client:
        return render(
            request,
            "sea_freight/receipt_not_paid.html",
            {"message": "سپرده نقدی مشتری هنوز دریافت نشده است."},
        )

    amount = deposit.customer_deposit or 0

    amount_formatted = f"{int(amount):,}"

    received_date = deposit.customer_deposit_received_date

    jalali_received_date = (
        jdatetime.date.fromgregorian(date=received_date)
        if received_date
        else None
    )

    return render(
        request,
        "sea_freight/customer_deposit_receipt.html",
        {
            "deposit": deposit,
            "amount_formatted": amount_formatted,
            "jalali_received_date": jalali_received_date.strftime("%Y/%m/%d") if jalali_received_date else "",
        },
    )


def invoice_payment_receipt(request, pk):
    shipment = get_object_or_404(
        SeaShipment.objects.select_related("client"),
        pk=pk,
    )

    payments = list(shipment.invoice_payments.all())

    for payment in payments:
        payment.jalali_payment_date = (
            jdatetime.date.fromgregorian(
                date=payment.payment_date
            ).strftime("%d/%m/%Y")
        )

    total_paid = sum(
        (payment.amount for payment in payments),
        Decimal("0"),
    )

    today = jdatetime.date.fromgregorian(
        date=timezone.localdate()
    ).strftime("%d/%m/%Y")

    return render(
        request,
        "sea_freight/invoice_payment_receipt.html",
        {
            "shipment": shipment,
            "payments": payments,
            "total_paid": total_paid,
            "today": today,
        },
    )
