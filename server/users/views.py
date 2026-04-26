from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from django.core.files.storage import default_storage
from django.contrib.auth import get_user_model
from .serializers import RegisterSerializer, ProfileUpdateSerializer

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer


class ProfileUpdateView(generics.UpdateAPIView):
    serializer_class = ProfileUpdateSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        # 强制 partial=True，支持只传部分字段
        kwargs['partial'] = True
        return super().update(request, *args, **kwargs)


class AvatarUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({"error": "No file uploaded"}, status=400)

        # 保存文件
        file_name = default_storage.save(f'avatars/{request.user.id}_{file.name}', file)
        # 拼接为绝对 URL 返回给前端
        file_url = request.build_absolute_uri(default_storage.url(file_name))

        return Response({"code": 200, "url": file_url})
