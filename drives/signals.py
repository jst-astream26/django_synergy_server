from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db.models import Q
from core.models import TagReading, DriveData
from django.utils import timezone


@receiver(post_save, sender=TagReading)
def update_drive_on_tag_change(sender, instance, created, **kwargs):
    #"""
    #Triggered whenever a TagReading is created.
    #Updates related DriveData objects if tag reading changed.
    #"""

    if not created:
        return  # only react for new readings

    tag = instance.tag
    new_value = instance.current_value

    # Find drives where this tag is used
    related_drives = DriveData.objects.filter(
        Q(ei_tag=tag) |
        Q(fh_tag=tag) |
        Q(lstp_tag=tag) |
        Q(olr_tag=tag) |
        Q(pc_tag=tag) |
        Q(pi_tag=tag) |
        Q(self_tag=tag) |
        Q(interlock_tag=tag)
    )

    for drive in related_drives:
        old_value = drive.drive_cur_value

        # If no change → skip
        if bool(new_value) == bool(old_value):
            continue

        # Update drive status
        drive.drive_cur_value = bool(new_value)
        drive.last_updated = timezone.now()

        # If stopped (1 → 0)
        if old_value is True and new_value == 0:
            drive.last_stopped = timezone.now()

        drive.save(update_fields=["drive_cur_value", "last_updated", "last_stopped"])
