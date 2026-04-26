from django.urls import path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .serializers import CustomTokenObtainPairSerializer, UserSerializer
from .views import RegisterView, ProfileUpdateView, AvatarUploadView

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_info(request):
    """
    Get current logged in user's profile.
    Wrap it inside a 'profile' key and include 'level' to seamlessly match Netease API structure.
    """
    serializer = UserSerializer(request.user)
    return Response({
        "code": 200,
        "profile": serializer.data,
        "level": request.user.level
    })

urlpatterns = [
    path('login/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('register/', RegisterView.as_view(), name='register'),
    path('refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('me/', get_user_info, name='user_info'),
    path('me/update/', ProfileUpdateView.as_view(), name='user_info_update'),
    path('avatar/upload/', AvatarUploadView.as_view(), name='avatar_upload'),
]
