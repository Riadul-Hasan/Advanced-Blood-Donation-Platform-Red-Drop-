# donors/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    DonorProfile, BloodRequest,
    DonationHistory, HelpRequester, CustomBloodRequest
)

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email"]

class DonorProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = DonorProfile
        fields = "__all__"

class BloodRequestSerializer(serializers.ModelSerializer):
    requester = UserSerializer(read_only=True)
    donors = UserSerializer(many=True, read_only=True)
    created_at_12h = serializers.ReadOnlyField()

    class Meta:
        model = BloodRequest
        fields = "__all__"

class DonationHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DonationHistory
        fields = "__all__"

class HelpRequesterSerializer(serializers.ModelSerializer):
    class Meta:
        model = HelpRequester
        fields = "__all__"

class CustomBloodRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomBloodRequest
        fields = "__all__"
