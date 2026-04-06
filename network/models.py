from django.db import models


class Switch(models.Model):
    name = models.CharField(max_length=100, unique=True)  # ✅ unique
    ip_address = models.GenericIPAddressField(unique=True)  # ✅ unique
    rack_location = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class Port(models.Model):
    port_number = models.CharField(max_length=50)
    switch = models.ForeignKey(Switch, on_delete=models.CASCADE)
    status = models.CharField(
        max_length=20,
        choices=[('active', 'Active'), ('blocked', 'Blocked')]
    )

    class Meta:
        unique_together = ('port_number', 'switch')  # ✅ IMPORTANT

    def __str__(self):
        return f"{self.switch.name} - {self.port_number}"


class Cable(models.Model):
    payroll_number = models.CharField(max_length=50, unique=True)  # ✅ already correct
    location = models.CharField(max_length=100)
    port = models.OneToOneField(Port, on_delete=models.CASCADE)

    def __str__(self):
        return self.payroll_number