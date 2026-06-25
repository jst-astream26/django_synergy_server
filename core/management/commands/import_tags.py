from django.core.management.base import BaseCommand
import pandas as pd
from core.models import PlcTag, PlcDevice

from django.conf import settings
import os

class Command(BaseCommand):
    help = "Import PLC tags from Excel"

    def handle(self, *args, **kwargs):

        df = pd.read_excel("plc_tags.xlsx", sheet_name="Sensor tags")
        #file_path = os.path.join(settings.BASE_DIR, "plc_tags.xlsx")
        #df = pd.read_excel(file_path)
        print("Excel loaded successfully")

        objs = []

        for _, row in df.iterrows():

            plc_value = str(row["Tag plc"]).strip()

            if plc_value.isdigit():
                plc = PlcDevice.objects.get(id=int(plc_value))
            else:
                plc = PlcDevice.objects.get(plc_name=plc_value)

            objs.append(
                PlcTag(
                    tag_mem_address=row["Tag mem address"],
                    tag_name=row["Tag name"],
                    tag_description=row["Tag description"],
                    tag_io_address=row["Tag io address"],
                    tag_rtp_address=row["Tag rtp address"],
                    tag_type=row["Tag type"],
                    tag_cur_value=row["Tag cur value"],
                    tag_plc=plc,
                )
            )

        PlcTag.objects.bulk_create(objs, batch_size=1000, ignore_conflicts=True)

        self.stdout.write(
            self.style.SUCCESS(f"Imported {len(objs)} tags successfully")
        )

