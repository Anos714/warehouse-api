from datetime import timedelta

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import DailyOccupancySnapshot, Location, MovementLog, Pallet, Shuttle, User
from .permissions import IsAdminRole, IsAuditorOrAdmin, IsTechnicianOrAdmin
from .serializers import (
    CustomTokenObtainPairSerializer,
    DailyOccupancySnapshotSerializer,
    LoadPalletSerializer,
    LocationSerializer,
    MovementLogSerializer,
    PalletSerializer,
    ShuttleSerializer,
    UnloadPalletSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)

TOTAL_STORAGE_LOCATIONS = 24


def sync_today_snapshot() -> None:
    """Keep today's DailyOccupancySnapshot aligned with live storage occupancy."""
    today = timezone.localdate()
    occupied_count = Location.objects.filter(
        is_transfer_point=False,
        current_pallet__isnull=False,
    ).count()
    DailyOccupancySnapshot.objects.update_or_create(
        date=today,
        defaults={
            'occupied_count': occupied_count,
            'free_count': TOTAL_STORAGE_LOCATIONS - occupied_count,
            'notes': 'Live occupancy snapshot',
        },
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    return Response({'status': 'ok'}, status=status.HTTP_200_OK)


class CustomTokenObtainPairView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class WarehouseLocationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        locations = Location.objects.select_related('current_pallet', 'current_pallet__loaded_by').all()
        occupied_count = sum(1 for loc in locations if not loc.is_transfer_point and loc.current_pallet_id is not None)
        free_count = TOTAL_STORAGE_LOCATIONS - occupied_count
        return Response(
            {
                'locations': LocationSerializer(locations, many=True).data,
                'summary': {
                    'total_storage': TOTAL_STORAGE_LOCATIONS,
                    'occupied_count': occupied_count,
                    'free_count': free_count,
                },
            }
        )


class LoadPalletView(APIView):
    permission_classes = [IsTechnicianOrAdmin]

    def post(self, request):
        serializer = LoadPalletSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        dest_code = data['destination_code']
        pallet_number = data['pallet_number']

        try:
            with transaction.atomic():
                location = Location.objects.select_for_update().filter(code=dest_code).first()
                if location is None:
                    return Response(
                        {'detail': f'Location "{dest_code}" does not exist.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if location.is_transfer_point:
                    return Response(
                        {'detail': 'A1 is the transfer point and cannot store pallets.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if location.current_pallet_id is not None:
                    return Response(
                        {'detail': f'Location {dest_code} is already occupied.'},
                        status=status.HTTP_409_CONFLICT,
                    )
                if Pallet.objects.filter(pallet_number=pallet_number).exists():
                    return Response(
                        {'detail': f'Pallet number "{pallet_number}" is already in warehouse stock.'},
                        status=status.HTTP_409_CONFLICT,
                    )

                pallet = Pallet.objects.create(
                    pallet_number=pallet_number,
                    barcode=data['barcode'],
                    item_name=data['item_name'],
                    quantity=data['quantity'],
                    loaded_by=request.user,
                )
                location.current_pallet = pallet
                location.save(update_fields=['current_pallet'])

                MovementLog.objects.create(
                    action=MovementLog.Action.LOAD,
                    location_code=location.code,
                    pallet_number=pallet.pallet_number,
                    barcode=pallet.barcode,
                    item_name=pallet.item_name,
                    quantity=pallet.quantity,
                    performed_by=request.user,
                )
                sync_today_snapshot()
        except IntegrityError:
            return Response(
                {'detail': 'Conflict while loading pallet. Please verify pallet number and location.'},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                'message': f'Pallet {pallet.pallet_number} palletized at A1 and transferred to {location.code}.',
                'location': LocationSerializer(location).data,
            },
            status=status.HTTP_201_CREATED,
        )


class UnloadPalletView(APIView):
    permission_classes = [IsTechnicianOrAdmin]

    def post(self, request):
        serializer = UnloadPalletSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loc_code = serializer.validated_data['location_code']

        with transaction.atomic():
            location = Location.objects.select_for_update().select_related('current_pallet').filter(code=loc_code).first()
            if location is None:
                return Response(
                    {'detail': f'Location "{loc_code}" does not exist.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if location.is_transfer_point:
                return Response(
                    {'detail': 'A1 is the transient transfer point and cannot be unloaded.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if location.current_pallet is None:
                return Response(
                    {'detail': f'Location {loc_code} is already free.'},
                    status=status.HTTP_409_CONFLICT,
                )

            pallet = location.current_pallet
            unloaded_pallet_number = pallet.pallet_number

            MovementLog.objects.create(
                action=MovementLog.Action.UNLOAD,
                location_code=location.code,
                pallet_number=pallet.pallet_number,
                barcode=pallet.barcode,
                item_name=pallet.item_name,
                quantity=pallet.quantity,
                performed_by=request.user,
            )

            location.current_pallet = None
            location.save(update_fields=['current_pallet'])
            pallet.delete()
            sync_today_snapshot()

        return Response(
            {
                'message': f'Pallet {unloaded_pallet_number} returned to A1 from {loc_code} and removed from stock.',
                'location': LocationSerializer(location).data,
            },
            status=status.HTTP_200_OK,
        )


class ShuttleStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shuttle = Shuttle.objects.order_by('id').first()
        if shuttle is None:
            return Response(
                {'detail': 'No shuttle configured in database.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ShuttleSerializer(shuttle).data)


class AuditorDashboardView(APIView):
    permission_classes = [IsAuditorOrAdmin]

    def get(self, request):
        occupied_count = Location.objects.filter(
            is_transfer_point=False,
            current_pallet__isnull=False,
        ).count()
        free_count = TOTAL_STORAGE_LOCATIONS - occupied_count
        occupancy_rate = round((occupied_count / TOTAL_STORAGE_LOCATIONS) * 100, 1)

        today = timezone.localdate()
        start_date = today - timedelta(days=6)
        snapshots = DailyOccupancySnapshot.objects.filter(
            date__gte=start_date,
            date__lte=today,
        ).order_by('date')

        pallets = Pallet.objects.select_related('loaded_by', 'location').all()
        recent_movements = MovementLog.objects.select_related('performed_by').all()[:20]

        return Response(
            {
                'summary': {
                    'total_storage': TOTAL_STORAGE_LOCATIONS,
                    'occupied_count': occupied_count,
                    'free_count': free_count,
                    'occupancy_rate': occupancy_rate,
                },
                'history_7_days': DailyOccupancySnapshotSerializer(snapshots, many=True).data,
                'pallets': PalletSerializer(pallets, many=True).data,
                'recent_movements': MovementLogSerializer(recent_movements, many=True).data,
            }
        )


class UserListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    queryset = User.objects.all().order_by('username')

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return UserCreateSerializer
        return UserSerializer


class UserDetailView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk: int):
        target = get_object_or_404(User, pk=pk)
        serializer = UserUpdateSerializer(target, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        if target.pk == request.user.pk:
            new_role = serializer.validated_data.get('role', target.role)
            new_active = serializer.validated_data.get('is_active', target.is_active)
            if new_role != User.Role.ADMIN or not new_active:
                return Response(
                    {'detail': 'Admins cannot remove their own admin role or deactivate themselves.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer.save()
        return Response(UserSerializer(target).data)

    def delete(self, request, pk: int):
        target = get_object_or_404(User, pk=pk)
        if target.pk == request.user.pk:
            return Response(
                {'detail': 'Admins cannot delete their own account.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
