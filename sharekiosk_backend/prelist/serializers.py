import json

from decimal import Decimal

from datetime import datetime
from django.utils.formats import number_format
from django.utils import translation

from rest_framework import serializers

from ..prelist import models
from sharekiosk_backend.registry.models import Account
from sharekiosk_backend.clients.api.serializers.core import CashInstructionSerializerV2
from sharekiosk_backend.clients.models import CashInstruction


class PrelistModelSerializer(serializers.ModelSerializer):
    symbol = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()
    security_desc = serializers.SerializerMethodField()
    industry_sector = serializers.SerializerMethodField()

    def get_symbol(self, obj):
        return obj.security.symbol

    def get_balance(self, obj):
        return obj.get_balance

    def get_security_desc(self, obj):
        return obj.security.security_desc

    def get_industry_sector(self, obj):
        return obj.security.industry_sector

    def validate(self, attrs):
        quantity = attrs.get('quantity', None)
        listing_date = attrs.get('listing_date', None)
        if quantity:
            if quantity < 1:
                raise serializers.ValidationError("The quantity must be greater or equal to 1")
        if listing_date:
            if listing_date < datetime.now().date():
                raise serializers.ValidationError("Pre-order listing date has passed. The date must be in the future")
        return attrs

    class Meta:
        model = models.PreList
        fields = [
            "id", "security", "quantity", "price", "description", "start", "end",
            "symbol", "balance", "security_desc", "industry_sector", "listing_date",
            "investment_fee", "vat_fee", "image", "created", "modified"
        ]
        read_only_fields = ['created', 'modified', 'id']
        extra_kwargs = {
            'quantity': {'required': True},
            'security': {'required': True},
            'listing_date': {'required': True},
            'price': {'required': True},
            'start': {'required': True},
            'end': {'required': True}
        }


class PreListCommitmentModelSerializer(serializers.ModelSerializer):
    symbol = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField()
    security_id = serializers.SerializerMethodField()
    security_desc = serializers.SerializerMethodField()
    investment_fee = serializers.SerializerMethodField()
    vat_fee = serializers.SerializerMethodField()
    payment_method = serializers.CharField(source='get_payment_method_display')

    def get_symbol(self, obj):
        return obj.prelist.security.symbol

    def get_security_id(self, obj):
        return obj.prelist.security.id

    def get_security_desc(self, obj):
        return obj.prelist.security.security_desc

    def get_total_price(self, obj):
        translation.activate('en-us')
        return number_format(obj.get_total_price, decimal_pos=2, force_grouping=True)

    def get_investment_fee(self, obj):
        translation.activate('en-us')
        return number_format(obj.get_investment_fee, decimal_pos=2, force_grouping=True)


    def get_vat_fee(self, obj):
        translation.activate('en-us')
        return number_format(obj.get_vat_fee, decimal_pos=2, force_grouping=True)

    def validate(self, attrs):
        quantity = attrs.get('quantity', None)
        if quantity:
            if quantity < 1:
                raise serializers.ValidationError("The quantity must be greater or equal to 1")
        return attrs

    def create(self, validated_data):
        data = validated_data.get('account', None)
        prelist = validated_data.get('prelist', None)
        quantity = validated_data.get('quantity', None)
        payment_method = validated_data.pop('get_payment_method_display')
        payment_method_dict = {k: v for v, k in models.PreListCommitment.PAYMENT_METHOD_CHOICES}
        payment_method_value = payment_method_dict[payment_method]
        validated_data.update({'payment_method': payment_method_value})
        account = Account.objects.get(id=data.id)
        bal = account.broker_available
        investment_fee = prelist.price * quantity * (prelist.investment_fee / 100)
        vat_fee = (prelist.vat_fee / 100) * investment_fee
        cost = (prelist.price * quantity) + investment_fee + vat_fee
        share_balance = prelist.get_balance
        if prelist.end < datetime.now().date():
            raise serializers.ValidationError("Prelist end date has passed!")
        if quantity > share_balance:
            raise serializers.ValidationError(f"Only {share_balance} shares available for commitment")
        if payment_method == models.PreListCommitment.PAYMENT_METHOD_CHOICES.Balance:
            if cost > bal:
                raise serializers.ValidationError("Insufficient Funds!")
        payment_status = validated_data.get('payment_status', '')
        # If paid via A-Trade balance set payment status to Paid, if not set
        if payment_method == 'A-Trade Balance':
            validated_data.update({'payment_status': "Paid"})
        if payment_method == 'A-Trade Balance':
            cash_data = {"account": account.id, "type": CashInstruction.TYPE_CHOICES.withdraw,
                         "amount": round(cost, 2),
                         "status": CashInstruction.STATUS_CHOICES.new, "prelist": True}
            serializer_ = CashInstructionSerializerV2(data=cash_data)
            if serializer_.is_valid():
                serializer_.save()
            else:
                breakpoint()
                raise serializers.ValidationError("Withdrawal Cash Instruction not created!")
        return super().create(validated_data)

    def update(self, instance, validated_data):
        account = validated_data.get('account', None)
        if not account:
            account = instance.account
        prelist_id = validated_data.get('prelist', None)
        if not prelist_id:
            prelist_id = instance.prelist.id
        quantity = validated_data.get('quantity', None)
        payment_method = validated_data.get('payment_method', None)
        if not payment_method:
            payment_method = instance.payment_method
        if not quantity:
            quantity = instance.quantity
        prelist = models.PreList.objects.get(id=prelist_id)
        bal = account.broker_available
        investment_fee = prelist.price * quantity * (prelist.investment_fee / 100)
        vat_fee = (prelist.vat_fee / 100) * investment_fee
        cost = (prelist.price * quantity) + investment_fee + vat_fee
        share_balance = prelist.get_balance + instance.quantity
        if prelist.end < datetime.now().date():
            raise serializers.ValidationError("Prelist end date has passed!")
        if quantity > share_balance:
            raise serializers.ValidationError(f"Only {share_balance} shares available for commitment")
        if payment_method == 'A-Trade Balance':
            if cost > bal:
                raise serializers.ValidationError("Insufficient Funds!")
        return super().update(instance, validated_data)

    class Meta:
        model = models.PreListCommitment
        fields = [
            "id", "account", "quantity", "prelist", "symbol", "security_desc", "total_price", "security_id", "payment_status",
            "payment_method", "payment_reference", "vat_fee", "investment_fee", "created", "modified"
        ]
        read_only_fields = ['created', 'modified', 'id']
        extra_kwargs = {
            'quantity': {'required': True},
            'payment_method': {'required': True}
        }
