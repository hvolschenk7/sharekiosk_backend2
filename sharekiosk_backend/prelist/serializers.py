from rest_framework import serializers

from ..prelist import models


class PrelistModelSerializer(serializers.ModelSerializer):

    class Meta:
        model = models.PreList
        fields = [
            "id", "security", "quantity", "price", "start", "end",
            "created", "modified"
        ]
        read_only_fields=['created', 'modified', 'id']
        extra_kwargs = {
            'quantity': {'required': True},
            'security': {'required': True},
            'price': {'required': True},
            'start': {'required': True},
            'end': {'required': True}
        }



class PreListCommitmentModelSerializer(serializers.ModelSerializer):

    class Meta:
        model = models.PreListCommitment
        fields = [
            "id", "account", "quantity", "prelist",
            "created", "modified"
        ]
        read_only_fields=['created', 'modified', 'id']
        extra_kwargs = {
            'account': {'required': True},
            'quantity': {'required': True},
            'prelist': {'required': True}
        }
