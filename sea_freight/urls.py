
from django.urls import path

from . import views

app_name = "sea_freight"

urlpatterns = [
    path(
        "sea/invoice/<int:pk>/",
        views.sea_invoice_detail,
        name="invoice_detail",
    ),
]
