from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import DailyOccupancySnapshot, Location, MovementLog, Pallet, Shuttle, User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'role', 'is_active', 'date_joined', 'last_login']
        read_only_fields = ['id', 'date_joined', 'last_login']


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'role', 'is_active']
        read_only_fields = ['id']

    def validate_username(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Username cannot be blank.')
        return cleaned

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=6)

    class Meta:
        model = User
        fields = ['email', 'role', 'is_active', 'password']

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = UserSerializer(self.user).data
        return data


class PalletSerializer(serializers.ModelSerializer):
    loaded_by_username = serializers.CharField(source='loaded_by.username', read_only=True, default=None)
    location_code = serializers.CharField(source='location.code', read_only=True, default=None)

    class Meta:
        model = Pallet
        fields = [
            'id',
            'pallet_number',
            'barcode',
            'item_name',
            'quantity',
            'loaded_at',
            'loaded_by_username',
            'location_code',
        ]


class LocationSerializer(serializers.ModelSerializer):
    status = serializers.CharField(read_only=True)
    pallet = PalletSerializer(source='current_pallet', read_only=True)

    class Meta:
        model = Location
        fields = ['id', 'code', 'column', 'row', 'is_transfer_point', 'status', 'pallet']


class LoadPalletSerializer(serializers.Serializer):
    pallet_number = serializers.CharField(max_length=64)
    barcode = serializers.CharField(max_length=128)
    item_name = serializers.CharField(max_length=255)
    quantity = serializers.IntegerField(min_value=1)
    destination_code = serializers.CharField(max_length=2)

    def validate_pallet_number(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Pallet number is required.')
        return cleaned

    def validate_barcode(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Barcode is required.')
        return cleaned

    def validate_item_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Item/product name is required.')
        return cleaned

    def validate_destination_code(self, value: str) -> str:
        return value.strip().upper()


class UnloadPalletSerializer(serializers.Serializer):
    location_code = serializers.CharField(max_length=2)

    def validate_location_code(self, value: str) -> str:
        return value.strip().upper()


class ShuttleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shuttle
        fields = ['id', 'identifier', 'status', 'battery_percentage', 'updated_at']


class DailyOccupancySnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyOccupancySnapshot
        fields = ['date', 'occupied_count', 'free_count', 'notes']


class MovementLogSerializer(serializers.ModelSerializer):
    performed_by_username = serializers.CharField(source='performed_by.username', read_only=True, default=None)

    class Meta:
        model = MovementLog
        fields = [
            'id',
            'action',
            'location_code',
            'pallet_number',
            'barcode',
            'item_name',
            'quantity',
            'performed_by_username',
            'created_at',
        ]
