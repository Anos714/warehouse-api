import os
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from warehouse.models import DailyOccupancySnapshot, Location, MovementLog, Pallet, Shuttle, User
from warehouse.views import TOTAL_STORAGE_LOCATIONS, sync_today_snapshot

COLUMNS = ['A', 'B', 'C', 'D', 'E']
ROWS = [1, 2, 3, 4, 5]

SAMPLE_PALLETS = [
    ('PLT-1001', 'BC-8901001', 'Hydraulic Valves', 24, 'B1'),
    ('PLT-1002', 'BC-8901002', 'Servo Motors', 12, 'C2'),
    ('PLT-1003', 'BC-8901003', 'Steel Fasteners Box', 150, 'D3'),
    ('PLT-1004', 'BC-8901004', 'Optical Sensors', 40, 'A4'),
    ('PLT-1005', 'BC-8901005', 'PLC Control Units', 8, 'E5'),
    ('PLT-1006', 'BC-8901006', 'Conveyor Rollers', 18, 'B4'),
]

# Reproducible 6-day historical occupancy counts (before today) out of 24 storage slots.
HISTORICAL_OCCUPIED_SERIES = [9, 11, 14, 12, 10, 8]


class Command(BaseCommand):
    help = 'Idempotently seed demo users (from EVAL_* env vars), 5x5 warehouse grid, shuttle, sample stock, and 7-day history.'

    @transaction.atomic
    def handle(self, *args, **options):
        self._seed_demo_users()
        self._seed_locations()
        self._seed_shuttle()
        self._seed_sample_stock()
        self._seed_history()
        self.stdout.write(self.style.SUCCESS('Demo environment seeded successfully.'))

    def _seed_demo_users(self):
        demo_specs = [
            ('EVAL_ADMIN_USERNAME', 'EVAL_ADMIN_PASSWORD', User.Role.ADMIN, True),
            ('EVAL_AUDITOR_USERNAME', 'EVAL_AUDITOR_PASSWORD', User.Role.AUDITOR, False),
            ('EVAL_TECHNICIAN_USERNAME', 'EVAL_TECHNICIAN_PASSWORD', User.Role.TECHNICIAN, False),
        ]

        for user_var, pass_var, role, is_staff in demo_specs:
            username = os.environ.get(user_var, '').strip()
            password = os.environ.get(pass_var, '').strip()
            if not username or not password:
                self.stdout.write(
                    self.style.WARNING(f'Skipping {role} seed: {user_var} or {pass_var} not set.')
                )
                continue

            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'role': role,
                    'is_active': True,
                    'is_staff': is_staff,
                    'is_superuser': is_staff,
                },
            )
            user.role = role
            user.is_active = True
            user.is_staff = is_staff
            user.is_superuser = is_staff
            user.set_password(password)
            user.save()
            action = 'Created' if created else 'Updated'
            self.stdout.write(f'{action} demo user "{username}" ({role}).')

    def _seed_locations(self):
        for row in ROWS:
            for col in COLUMNS:
                code = f'{col}{row}'
                Location.objects.get_or_create(
                    code=code,
                    defaults={
                        'column': col,
                        'row': row,
                        'is_transfer_point': (code == 'A1'),
                    },
                )

    def _seed_shuttle(self):
        Shuttle.objects.get_or_create(
            identifier='SHUTTLE-01',
            defaults={
                'status': Shuttle.Status.IDLE,
                'battery_percentage': 88,
            },
        )

    def _seed_sample_stock(self):
        # Only seed sample pallets on a fresh warehouse so existing stock is never overwritten.
        if Pallet.objects.exists() or MovementLog.objects.exists():
            return

        admin_user = User.objects.filter(role=User.Role.ADMIN).first()
        for pallet_number, barcode, item_name, quantity, loc_code in SAMPLE_PALLETS:
            location = Location.objects.get(code=loc_code)
            pallet = Pallet.objects.create(
                pallet_number=pallet_number,
                barcode=barcode,
                item_name=item_name,
                quantity=quantity,
                loaded_by=admin_user,
            )
            location.current_pallet = pallet
            location.save(update_fields=['current_pallet'])

            MovementLog.objects.create(
                action=MovementLog.Action.LOAD,
                location_code=loc_code,
                pallet_number=pallet_number,
                barcode=barcode,
                item_name=item_name,
                quantity=quantity,
                performed_by=admin_user,
            )

    def _seed_history(self):
        today = timezone.localdate()
        for offset, occupied_count in enumerate(HISTORICAL_OCCUPIED_SERIES, start=1):
            day = today - timedelta(days=7 - offset)
            DailyOccupancySnapshot.objects.get_or_create(
                date=day,
                defaults={
                    'occupied_count': occupied_count,
                    'free_count': TOTAL_STORAGE_LOCATIONS - occupied_count,
                    'notes': 'Seeded historical end-of-day occupancy',
                },
            )
        sync_today_snapshot()
