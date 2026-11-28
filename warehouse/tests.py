import os
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from .models import DailyOccupancySnapshot, Location, Pallet, Shuttle, User


class WarehouseApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.env = {
            'EVAL_ADMIN_USERNAME': 'test_admin',
            'EVAL_ADMIN_PASSWORD': 'AdminPassword123!',
            'EVAL_AUDITOR_USERNAME': 'test_auditor',
            'EVAL_AUDITOR_PASSWORD': 'AuditorPassword123!',
            'EVAL_TECHNICIAN_USERNAME': 'test_tech',
            'EVAL_TECHNICIAN_PASSWORD': 'TechPassword123!',
        }
        with patch.dict(os.environ, self.env):
            call_command('seed_demo')

    def _auth_as(self, username: str, password: str):
        resp = self.client.post(
            '/api/auth/login/',
            {'username': username, 'password': password},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
        return resp.data['user']

    def test_health_endpoint_unauthenticated(self):
        resp = self.client.get('/health/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['status'], 'ok')

    def test_seed_demo_is_idempotent(self):
        initial_pallets = Pallet.objects.count()
        with patch.dict(os.environ, self.env):
            call_command('seed_demo')
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(Location.objects.count(), 25)
        self.assertEqual(Shuttle.objects.count(), 1)
        self.assertEqual(Pallet.objects.count(), initial_pallets)
        self.assertEqual(DailyOccupancySnapshot.objects.count(), 7)

    def test_technician_load_and_unload_workflow(self):
        self._auth_as('test_tech', 'TechPassword123!')

        # Load into free location B2
        load_resp = self.client.post(
            '/api/warehouse/load/',
            {
                'pallet_number': 'PLT-9001',
                'barcode': 'BC-9001',
                'item_name': 'Test Bearings',
                'quantity': 50,
                'destination_code': 'B2',
            },
            format='json',
        )
        self.assertEqual(load_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(load_resp.data['location']['status'], 'OCCUPIED')

        # Cannot load into A1 transfer point
        a1_resp = self.client.post(
            '/api/warehouse/load/',
            {
                'pallet_number': 'PLT-9002',
                'barcode': 'BC-9002',
                'item_name': 'Blocked Item',
                'quantity': 5,
                'destination_code': 'A1',
            },
            format='json',
        )
        self.assertEqual(a1_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Cannot load duplicate pallet number
        dup_resp = self.client.post(
            '/api/warehouse/load/',
            {
                'pallet_number': 'PLT-9001',
                'barcode': 'BC-9999',
                'item_name': 'Duplicate',
                'quantity': 5,
                'destination_code': 'C3',
            },
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_409_CONFLICT)

        # Unload B2
        unload_resp = self.client.post(
            '/api/warehouse/unload/',
            {'location_code': 'B2'},
            format='json',
        )
        self.assertEqual(unload_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(unload_resp.data['location']['status'], 'FREE')
        self.assertFalse(Pallet.objects.filter(pallet_number='PLT-9001').exists())

    def test_rbac_enforcement(self):
        # Auditor can read auditor dashboard and shuttle, but cannot load/unload or manage users
        self._auth_as('test_auditor', 'AuditorPassword123!')
        self.assertEqual(self.client.get('/api/auditor/dashboard/').status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/shuttle/').status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(
                '/api/warehouse/load/',
                {
                    'pallet_number': 'PLT-777',
                    'barcode': 'BC-777',
                    'item_name': 'Forbidden',
                    'quantity': 1,
                    'destination_code': 'B2',
                },
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.get('/api/users/').status_code, status.HTTP_403_FORBIDDEN)

        # Technician cannot view auditor dashboard or manage users
        self._auth_as('test_tech', 'TechPassword123!')
        self.assertEqual(self.client.get('/api/auditor/dashboard/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get('/api/users/').status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_user_management(self):
        self._auth_as('test_admin', 'AdminPassword123!')
        create_resp = self.client.post(
            '/api/users/',
            {
                'username': 'new_worker',
                'email': 'worker@example.com',
                'password': 'WorkerPassword123!',
                'role': 'TECHNICIAN',
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        user_id = create_resp.data['id']

        patch_resp = self.client.patch(
            f'/api/users/{user_id}/',
            {'role': 'AUDITOR', 'is_active': False},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['role'], 'AUDITOR')
        self.assertFalse(patch_resp.data['is_active'])

        del_resp = self.client.delete(f'/api/users/{user_id}/')
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
