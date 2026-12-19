"""Anonymous digital card, asset, banner and wallet routes."""

from django.urls import path

from apps.signatures import public_views

urlpatterns = [
    path("p/<str:token>", public_views.public_card, name="public_card"),
    path("p/<str:token>/reveal", public_views.public_reveal, name="public_card_reveal"),
    path("p/<str:token>/vcard", public_views.public_vcard, name="public_card_vcard"),
    path("p/<str:token>/qr.svg", public_views.public_qr, name="public_card_qr"),
    path("s/b/<int:pk>", public_views.banner_click, name="signature_banner_click"),
    path(
        "signature-assets/<str:token>",
        public_views.signature_asset,
        name="signature_asset",
    ),
    # Apple Wallet web service (PassKit appends /v1/... to webServiceURL)
    path(
        "wallet/apple/v1/devices/<str:device_id>/registrations/<str:pass_type_id>/<str:serial>",
        public_views.apple_registration,
        name="wallet_apple_registration",
    ),
    path(
        "wallet/apple/v1/devices/<str:device_id>/registrations/<str:pass_type_id>",
        public_views.apple_serials,
        name="wallet_apple_serials",
    ),
    path(
        "wallet/apple/v1/passes/<str:pass_type_id>/<str:serial>",
        public_views.apple_latest_pass,
        name="wallet_apple_latest_pass",
    ),
    path("wallet/apple/<str:serial>", public_views.wallet_apple_download, name="wallet_apple"),
    path("wallet/google/<str:serial>", public_views.wallet_google_download, name="wallet_google"),
]
