from django.shortcuts import render
from .models import Sensor, SensorReading, DashboardSlot, PlcSensorBridge, DriveData, PlcTag, PlcDevice, TagReading

##########................Important to consider this plc read logic..........###################
#Finds all mapped tags with sensors and update its sensor-reading
def update_sensor_reading_from_plc(sensor):
    """
    Read all mapped PLC tags for a sensor, create a new SensorReading entry.
    """
    field_values = {}

    # loop through mappings (each field → PLC tag)
    for mapping in sensor.bridge_sensor.select_related("plc_tag"):
        #plc_value = read_from_plc(mapping.plc_tag.address)  # your own PLC read logic
        field_values[mapping.field_name] = plc_value

    # store into SensorReading
    if field_values:
        reading = SensorReading.objects.create(sensor=sensor, **field_values)
        sensor.last_value = sum(v for v in field_values.values() if v is not None) / len(field_values)
        sensor.last_updated = timezone.now()
        sensor.save(update_fields=["last_value", "last_updated"])
        return reading

##########................Important to consider this plc read logic..........###################
# Create your views here.
