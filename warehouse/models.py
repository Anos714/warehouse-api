from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        AUDITOR = 'AUDITOR', 'Auditor'
        TECHNICIAN = 'TECHNICIAN', 'Technician'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TECHNICIAN,
    )

    def __str__(self) -> str:
        return f'{self.username} ({self.role})'


class Pallet(models.Model):
    pallet_number = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=128)
    item_name = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    loaded_at = models.DateTimeField(auto_now_add=True)
    loaded_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='loaded_pallets',
    )

    class Meta:
        ordering = ['pallet_number']

    def __str__(self) -> str:
        return f'{self.pallet_number} - {self.item_name} (qty: {self.quantity})'


class Location(models.Model):
    code = models.CharField(max_length=2, unique=True)
    column = models.CharField(max_length=1)
    row = models.PositiveSmallIntegerField()
    is_transfer_point = models.BooleanField(default=False)
    current_pallet = models.OneToOneField(
        Pallet,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='location',
    )

    class Meta:
        ordering = ['row', 'column']

    @property
    def status(self) -> str:
        if self.is_transfer_point:
            return 'TRANSFER_POINT'
        return 'OCCUPIED' if self.current_pallet_id is not None else 'FREE'

    def __str__(self) -> str:
        return f'{self.code} ({self.status})'


class Shuttle(models.Model):
    class Status(models.TextChoices):
        IDLE = 'IDLE', 'Idle'
        ACTIVE = 'ACTIVE', 'Active'
        CHARGING = 'CHARGING', 'Charging'
        MAINTENANCE = 'MAINTENANCE', 'Maintenance'

    identifier = models.CharField(max_length=32, unique=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IDLE,
    )
    battery_percentage = models.PositiveSmallIntegerField(default=100)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f'{self.identifier} ({self.status}, {self.battery_percentage}%)'


class DailyOccupancySnapshot(models.Model):
    date = models.DateField(unique=True)
    occupied_count = models.PositiveSmallIntegerField()
    free_count = models.PositiveSmallIntegerField()
    notes = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['date']

    def __str__(self) -> str:
        return f'{self.date}: {self.occupied_count} occupied / {self.free_count} free'


class MovementLog(models.Model):
    class Action(models.TextChoices):
        LOAD = 'LOAD', 'Load'
        UNLOAD = 'UNLOAD', 'Unload'

    action = models.CharField(max_length=10, choices=Action.choices)
    location_code = models.CharField(max_length=2)
    pallet_number = models.CharField(max_length=64)
    barcode = models.CharField(max_length=128)
    item_name = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    performed_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='movement_logs',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.action} {self.pallet_number} @ {self.location_code}'
