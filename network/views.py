from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Switch, Port, Cable
import json


# ═══════════════════════════════════════════
# CREDENTIALS
# ═══════════════════════════════════════════

USERS = {
    'nethaji': {'password': 'nethaji', 'role': 'user'},
    'admin':   {'password': 'admin',   'role': 'admin'},
}


# ── Access control decorators ───────────────

def login_required(view_func):
    """Any logged-in session. Not logged in → /login/"""
    def wrapper(request, *args, **kwargs):
        if not request.session.get('user_role'):
            return redirect('login')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


def admin_required(view_func):
    """Admin only. Not logged in → /login/. Wrong role → /search/"""
    def wrapper(request, *args, **kwargs):
        role = request.session.get('user_role')
        if not role:
            return redirect('login')
        if role != 'admin':
            return redirect('search')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


# ═══════════════════════════════════════════
# AUTH VIEWS
# ═══════════════════════════════════════════

def login_view(request):
    """Show login form (GET) or authenticate (POST)."""
    # Already logged in → bypass login page
    role = request.session.get('user_role')
    if role == 'admin':
        return redirect('admin_portal')
    if role == 'user':
        return redirect('search')

    error = None

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        user     = USERS.get(username)

        if user and user['password'] == password:
            request.session['user_role'] = user['role']
            request.session['username']  = username
            request.session.set_expiry(0)   # session ends when browser closes
            if user['role'] == 'admin':
                return redirect('admin_portal')
            return redirect('search')
        else:
            error = 'Invalid username or password'

    return render(request, 'network/login.html', {'error': error})


def logout_view(request):
    """Clear session and go back to login (home page)."""
    request.session.flush()
    return redirect('login')


# ═══════════════════════════════════════════
# UI PAGES  (protected)
# ═══════════════════════════════════════════

@admin_required
def admin_portal(request):
    return render(request, 'network/admin_portal.html')


@login_required
def search_cable(request):
    result = None
    error  = None

    if request.method == 'POST':
        payroll = request.POST.get('payroll', '').strip()
        try:
            cable = Cable.objects.select_related('port__switch').get(payroll_number=payroll)
            result = {
                'switch_ip':   cable.port.switch.ip_address,
                'switch_name': cable.port.switch.name,
                'port':        cable.port.port_number,
                'status':      cable.port.status,
                'location':    cable.location,
            }
        except Cable.DoesNotExist:
            error = 'Cable not found'

    return render(request, 'network/search.html', {
        'result':   result,
        'error':    error,
        'username': request.session.get('username', ''),
    })


# ═══════════════════════════════════════════
# SWITCH APIs
# ═══════════════════════════════════════════

def get_switches(request):
    data = list(Switch.objects.values('id', 'name', 'ip_address', 'rack_location'))
    return JsonResponse(data, safe=False)


@csrf_exempt
def add_switch(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data       = json.loads(request.body)
        name       = data.get('name', '').strip()
        ip_address = data.get('ip_address', '').strip()
        rack       = data.get('rack_location', '').strip()

        if not name or not ip_address:
            return JsonResponse({'error': 'Name and IP are required'}, status=400)
        if Switch.objects.filter(ip_address=ip_address).exists():
            return JsonResponse({'error': f'IP {ip_address} is already registered'}, status=400)

        sw = Switch.objects.create(name=name, ip_address=ip_address, rack_location=rack)
        return JsonResponse({'message': 'Switch added', 'id': sw.id})

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def update_switch(request, id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data   = json.loads(request.body)
        sw     = Switch.objects.get(id=id)
        new_ip = data.get('ip_address', sw.ip_address).strip()

        if Switch.objects.filter(ip_address=new_ip).exclude(id=id).exists():
            return JsonResponse({'error': f'IP {new_ip} is already used by another switch'}, status=400)

        sw.name          = data.get('name', sw.name).strip()
        sw.ip_address    = new_ip
        sw.rack_location = data.get('rack_location', sw.rack_location).strip()
        sw.save()
        return JsonResponse({'message': 'Switch updated'})

    except Switch.DoesNotExist:
        return JsonResponse({'error': f'Switch #{id} not found'}, status=404)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def delete_switch(request, id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        sw         = Switch.objects.get(id=id)
        port_count = Port.objects.filter(switch=sw).count()
        if port_count:
            return JsonResponse(
                {'error': f'Cannot delete — switch still has {port_count} port(s) assigned'},
                status=400
            )
        sw.delete()
        return JsonResponse({'message': 'Switch deleted'})

    except Switch.DoesNotExist:
        return JsonResponse({'error': f'Switch #{id} not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ═══════════════════════════════════════════
# PORT APIs
# ═══════════════════════════════════════════

def get_all_ports(request):
    ports = Port.objects.select_related('switch').all()
    data  = [
        {'id': p.id, 'port_number': p.port_number, 'status': p.status, 'switch_id': p.switch_id}
        for p in ports
    ]
    return JsonResponse(data, safe=False)


def get_free_ports(request):
    ports = Port.objects.select_related('switch').filter(cable__isnull=True)
    data  = [
        {'id': p.id, 'port_number': p.port_number, 'status': p.status, 'switch_id': p.switch_id}
        for p in ports
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt
def add_port(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data      = json.loads(request.body)
        switch_id = data.get('switch_id')
        port_num  = data.get('port_number', '').strip()
        status    = data.get('status', 'active')

        if not switch_id or not port_num:
            return JsonResponse({'error': 'switch_id and port_number are required'}, status=400)
        if not Switch.objects.filter(id=switch_id).exists():
            return JsonResponse({'error': f'Switch #{switch_id} not found'}, status=404)
        if Port.objects.filter(port_number=port_num, switch_id=switch_id).exists():
            return JsonResponse({'error': f'Port {port_num} already exists on this switch'}, status=400)

        p = Port.objects.create(port_number=port_num, status=status, switch_id=switch_id)
        return JsonResponse({'message': 'Port added', 'id': p.id})

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def update_port(request, id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data       = json.loads(request.body)
        port       = Port.objects.get(id=id)
        new_num    = data.get('port_number', port.port_number).strip()
        new_sw_id  = data.get('switch_id', port.switch_id)
        new_status = data.get('status', port.status)

        if Port.objects.filter(port_number=new_num, switch_id=new_sw_id).exclude(id=id).exists():
            return JsonResponse({'error': f'Port {new_num} already exists on that switch'}, status=400)

        port.port_number = new_num
        port.switch_id   = new_sw_id
        port.status      = new_status
        port.save()
        return JsonResponse({'message': 'Port updated'})

    except Port.DoesNotExist:
        return JsonResponse({'error': f'Port #{id} not found'}, status=404)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def delete_port(request, id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        port        = Port.objects.get(id=id)
        cable_count = Cable.objects.filter(port=port).count()
        if cable_count:
            return JsonResponse(
                {'error': f'Cannot delete — port still has {cable_count} cable(s) assigned'},
                status=400
            )
        port.delete()
        return JsonResponse({'message': 'Port deleted'})

    except Port.DoesNotExist:
        return JsonResponse({'error': f'Port #{id} not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ═══════════════════════════════════════════
# CABLE APIs
# ═══════════════════════════════════════════

def get_cables(request):
    cables = Cable.objects.select_related('port__switch').all()
    data   = [
        {'id': c.id, 'payroll_number': c.payroll_number, 'location': c.location, 'port_id': c.port_id}
        for c in cables
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt
def add_cable(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data           = json.loads(request.body)
        payroll_number = data.get('payroll_number', '').strip()
        port_id        = data.get('port_id')
        location       = data.get('location', '').strip()

        if not payroll_number or not port_id:
            return JsonResponse({'error': 'payroll_number and port_id are required'}, status=400)
        if Cable.objects.filter(payroll_number=payroll_number).exists():
            return JsonResponse({'error': f'Payroll number {payroll_number} is already registered'}, status=400)

        port = Port.objects.get(id=port_id)
        if Cable.objects.filter(port=port).exists():
            return JsonResponse({'error': f'Port {port.port_number} is already assigned to another cable'}, status=400)

        c = Cable.objects.create(payroll_number=payroll_number, location=location, port=port)
        return JsonResponse({'message': 'Cable added', 'id': c.id})

    except Port.DoesNotExist:
        return JsonResponse({'error': f'Port #{port_id} not found'}, status=404)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def update_cable(request, id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data     = json.loads(request.body)
        cable    = Cable.objects.get(id=id)
        port_id  = data.get('port_id', cable.port_id)
        location = data.get('location', cable.location).strip()

        new_port = Port.objects.get(id=port_id)
        if Cable.objects.filter(port=new_port).exclude(id=id).exists():
            return JsonResponse({'error': f'Port {new_port.port_number} is already assigned to another cable'}, status=400)

        cable.location = location
        cable.port     = new_port
        cable.save()
        return JsonResponse({'message': 'Cable updated'})

    except Cable.DoesNotExist:
        return JsonResponse({'error': f'Cable #{id} not found'}, status=404)
    except Port.DoesNotExist:
        return JsonResponse({'error': f'Port #{port_id} not found'}, status=404)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
def delete_cable(request, id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        Cable.objects.get(id=id).delete()
        return JsonResponse({'message': 'Cable deleted'})
    except Cable.DoesNotExist:
        return JsonResponse({'error': f'Cable #{id} not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)