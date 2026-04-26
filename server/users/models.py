import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """
    Custom user model representing our application's users.
    自定义用户模型
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    avatar = models.CharField(max_length=255, blank=True, null=True, verbose_name="头像 URL")
    nickname = models.CharField(max_length=255, blank=True, null=True, verbose_name="昵称")
    description = models.TextField(blank=True, null=True, verbose_name="个人介绍")
    level = models.IntegerField(default=9, verbose_name="等级")
    event_count = models.IntegerField(default=0, verbose_name="动态数")
    follows_count = models.IntegerField(default=0, verbose_name="关注数")
    fans_count = models.IntegerField(default=0, verbose_name="粉丝数")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = "users_user"
        verbose_name = "用户"
        verbose_name_plural = "用户"

    def __str__(self):
        return self.username

from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=User)
def create_default_playlist(sender, instance, created, **kwargs):
    if created:
        from music.models import Playlist # import inside to prevent circular dependency
        Playlist.objects.create(
            user=instance,
            name="喜欢的音乐",
            description=f"{instance.nickname or instance.username}的喜欢的音乐",
        )
