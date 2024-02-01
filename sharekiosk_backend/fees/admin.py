from django.contrib import admin

from . import models


@admin.register(models.STT)
class STTAdmin(admin.ModelAdmin):
    list_display = ("rate", "start", "end", "created", "modified")


@admin.register(models.IPL)
class IPLAdmin(admin.ModelAdmin):
    list_display = ("rate", "start", "end", "created", "modified")


@admin.register(models.VAT)
class VATAdmin(admin.ModelAdmin):
    list_display = ("rate", "start", "end", "created", "modified")


@admin.register(models.ExchangeFee)
class ExchangeFeeAdmin(admin.ModelAdmin):
    list_display = (
        "rate",
        "lower_limit",
        "upper_limit",
        "start",
        "end",
        "created",
        "modified",
    )


@admin.register(models.BrokerCommission)
class BrokerCommissionAdmin(admin.ModelAdmin):
    list_display = (
        "broker",
        "client_group",
        "rate",
        "lower_limit",
        "upper_limit",
        "start",
        "end",
        "created",
        "modified",
    )


@admin.register(models.StrateAdVelorumFee)
class StrateAdVelorumFeeAdmin(admin.ModelAdmin):
    list_display = (
        "constant_fee",
        "rate",
        "lower_limit",
        "upper_limit",
        "start",
        "end",
        "created",
        "modified",
    )


@admin.register(models.WithdrawalFee)
class WithdrawalFeeAdmin(admin.ModelAdmin):
    list_display = (
        "constant_fee",
        "lower_limit",
        "upper_limit",
        "start",
        "end",
        "created",
        "modified",
    )
