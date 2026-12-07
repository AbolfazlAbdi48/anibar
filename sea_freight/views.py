from collections import defaultdict
from decimal import Decimal

from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, render

from .models import SeaShipment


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
