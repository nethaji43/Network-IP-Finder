from django.contrib import admin
from .models import Switch, Port, Cable
from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
import pandas as pd


from .models import Switch, Port, Cable
from .forms import ExcelUploadForm

# ── Inline: Ports inside Switch ──────────────────────────────
class PortInline(admin.TabularInline):
    model = Port
    extra = 3
    fields = ('port_number', 'status')
    show_change_link = True


# ── Inline: Cables inside Port ───────────────────────────────
class CableInline(admin.TabularInline):
    model = Cable
    extra = 2
    fields = ('payroll_number', 'location')
    show_change_link = True


# ── Switch Admin ─────────────────────────────────────────────
@admin.register(Switch)
class SwitchAdmin(admin.ModelAdmin):
    list_display   = ('name', 'ip_address', 'rack_location', 'port_count')
    search_fields  = ('name', 'ip_address', 'rack_location')
    list_filter    = ('rack_location',)
    ordering       = ('name',)
    inlines        = [PortInline]

    def port_count(self, obj):
        return obj.port_set.count()
    port_count.short_description = 'Ports'


# ── Port Admin ───────────────────────────────────────────────
@admin.register(Port)
class PortAdmin(admin.ModelAdmin):
    list_display  = ('port_number', 'switch', 'switch_ip', 'status', 'cable_count')
    search_fields = ('port_number', 'switch__name', 'switch__ip_address')
    list_filter   = ('status', 'switch')
    ordering      = ('switch__name', 'port_number')
    inlines       = [CableInline]

    def switch_ip(self, obj):
        return obj.switch.ip_address
    switch_ip.short_description = 'Switch IP'

    def cable_count(self, obj):
        return obj.cable_set.count()
    cable_count.short_description = 'Cables'


# ── Cable Admin ──────────────────────────────────────────────
@admin.register(Cable)
class CableAdmin(admin.ModelAdmin):
    change_list_template = "admin/cable_changelist.html"

    list_display  = ('payroll_number', 'location', 'port', 'switch_name', 'switch_ip', 'port_status')
    search_fields = ('payroll_number', 'location', 'port__switch__name', 'port__switch__ip_address')
    list_filter   = ('port__status', 'port__switch')
    ordering      = ('payroll_number',)

    # ---------- Custom Upload Feature ----------
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('upload-excel/', self.upload_excel),
        ]
        return custom_urls + urls

    def upload_excel(self, request):
        if request.method == "POST":
            form = ExcelUploadForm(request.POST, request.FILES)

            if form.is_valid():
                file = request.FILES["file"]

                try:
                    df = pd.read_excel(file)

                    for _, row in df.iterrows():
                        switch, _ = Switch.objects.get_or_create(
                            name=row['switch_name'],
                            defaults={
                                'ip_address': row['switch_ip'],
                                'rack_location': 'Default'
                            }
                        )

                        port, _ = Port.objects.get_or_create(
                            port_number=row['port_number'],
                            switch=switch,
                            defaults={'status': row['status']}
                        )

                        Cable.objects.update_or_create(
                            payroll_number=row['payroll_number'],
                            defaults={
                                'port': port,
                                'location': row['location']
                            }
                        )

                    self.message_user(request, "✅ Excel uploaded successfully!")

                except Exception as e:
                    self.message_user(request, f"❌ Error: {str(e)}", level=messages.ERROR)

                return redirect("..")

        else:
            form = ExcelUploadForm()

        return render(request, "admin/upload_excel.html", {"form": form})

    # ---------- Custom Display ----------
    def switch_name(self, obj):
        return obj.port.switch.name
    switch_name.short_description = 'Switch'

    def switch_ip(self, obj):
        return obj.port.switch.ip_address
    switch_ip.short_description = 'Switch IP'

    def port_status(self, obj):
        return obj.port.status
    port_status.short_description = 'Port Status'


# ── Admin site branding ──────────────────────────────────────
admin.site.site_header  = "NIRS — Network Issue Resolution"
admin.site.site_title   = "NIRS Admin"
admin.site.index_title  = "XYZ Company · Network Operations"