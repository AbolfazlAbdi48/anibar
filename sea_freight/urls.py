from django.urls import path

from . import views

app_name = "sea_freight"

urlpatterns = [
    path(
        "sea/invoice/<int:pk>/",
        views.sea_invoice_detail,
        name="invoice_detail",
    ),
    path(
        "shipments/<int:shipment_id>/arrival-notice/",
        views.arrival_notice_preview,
        name="arrival_notice_preview",
    ),
    path(
        "demurrage/<int:pk>/attachment/",
        views.demurrage_attachment,
        name="demurrage_attachment",
    ),
    path(
        "cheque-deposit/<int:pk>/receipt/",
        views.customer_cheque_receipt,
        name="customer_cheque_receipt",
    ),
    path(
        "shipments/<int:shipment_id>/customer-deposit-receipt/",
        views.customer_deposit_receipt,
        name="customer_deposit_receipt",
    ),
    path(
        "shipment/<int:pk>/invoice-payment-receipt/",
        views.invoice_payment_receipt,
        name="invoice_payment_receipt",
    ),
]
