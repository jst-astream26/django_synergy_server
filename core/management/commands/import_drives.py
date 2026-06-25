from django.core.management.base import BaseCommand
import pandas as pd
from core.models import DriveData, PlcTag


class Command(BaseCommand):
    help = "Import DriveData from Excel"

    def handle(self, *args, **kwargs):
        
        df = pd.read_excel("plc_tags.xlsx", sheet_name="Drives")

        self.stdout.write("Excel loaded successfully")

        objs = []

        for _, row in df.iterrows():

            # find Self tag
            self_tag = PlcTag.objects.filter(
                tag_mem_address=row.get("Self tag")
            ).first()

            objs.append(
                DriveData(
                    drive_id=row["Drive id"],
                    drive_name=row["Drive name"],
                    priority_score=row.get("Priority score", 0),
                    dept_working=row.get("Dept working", "none"),

                    wh_plant=row.get("Wh plant"),
                    wh_section=row.get("Wh section"),
                    wh_subsection1=row.get("Wh subsection1"),
                    wh_subsection2=row.get("Wh subsection2"),
                    wh_equipment=row.get("Wh equipment"),

                    self_tag=self_tag
                )
            )

        DriveData.objects.bulk_create(
            objs,
            batch_size=1000,
            ignore_conflicts=True
        )

        self.stdout.write(self.style.SUCCESS("DriveData import completed"))