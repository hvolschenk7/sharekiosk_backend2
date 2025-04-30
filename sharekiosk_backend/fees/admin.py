from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from . import models


@admin.register(models.STT)
class STTAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("rate", "start", "end", "created", "modified")
    history_list_per_page = 100


@admin.register(models.IPL)
class IPLAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("rate", "start", "end", "created", "modified")
    history_list_per_page = 100


@admin.register(models.VAT)
class VATAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("rate", "start", "end", "created", "modified")
    history_list_per_page = 100


@admin.register(models.ExchangeFee)
class ExchangeFeeAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "rate",
        "lower_limit",
        "upper_limit",
        "start",
        "end",
        "created",
        "modified",
    )
    history_list_per_page = 100


@admin.register(models.BrokerCommission)
class BrokerCommissionAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(models.StrateAdVelorumFee)
class StrateAdVelorumFeeAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(models.WithdrawalFee)
class WithdrawalFeeAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "constant_fee",
        "lower_limit",
        "upper_limit",
        "start",
        "end",
        "created",
        "modified",
    )
    history_list_per_page = 100
