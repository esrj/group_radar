from django.db import models
from django.utils import timezone

class LineUser(models.Model):
    line_user_id = models.CharField(max_length=64, unique=True)
    display_name = models.CharField(max_length=100, blank=True)
    picture_url = models.URLField(blank=True)   # ⭐ 新增頭貼欄位
    # status_message = models.CharField(max_length=200, blank=True)


    def __str__(self):
        return self.display_name or self.line_user_id

class LineGroup(models.Model):
    line_group_id = models.CharField(max_length=64, unique=True)  # Gxxxx...
    name = models.CharField(max_length=100, blank=True)
    picture_url = models.URLField(blank=True,default="")

    def __str__(self):
        return self.name or self.line_group_id

class GroupMember(models.Model):
    group = models.ForeignKey(LineGroup, on_delete=models.CASCADE)
    user = models.ForeignKey(LineUser, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("group", "user")

class WatchService(models.Model):
    TARGET_TYPE_CHOICES = [
        ("person", "人"),
        ("keyword", "關鍵字"),
    ]

    follower = models.ForeignKey(
        LineUser,
        on_delete=models.CASCADE,
        related_name="watch_services",
    )


    target_text = models.CharField(
        max_length=100,
        blank=True,
        null=True,   # << 建議先給 null=True，避免提示「需要 default」
    )

    target_type = models.CharField(
        max_length=10,
        choices=TARGET_TYPE_CHOICES,
        default="person",
    )

    group = models.ForeignKey(
        LineGroup,
        on_delete=models.CASCADE,
        related_name="watch_services",
    )
    class Meta:
        unique_together = ("follower", "target_text", "target_type", "group")

class Message(models.Model):
    msg = models.TextField()
    name = models.CharField(max_length=100)
    picture_url = models.URLField(blank=True)
    time = models.DateTimeField(default=timezone.now)
    group = models.ForeignKey(
        LineGroup,
        on_delete=models.CASCADE,
        related_name="messages",   # 之後可以 group.messages.all()
    )

    def __str__(self):
        return f"[{self.time:%Y-%m-%d %H:%M}] {self.name}: {self.msg[:20]}"