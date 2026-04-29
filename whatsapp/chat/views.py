from django.shortcuts import render,redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.contrib.auth import logout as auth_logout
from django.shortcuts import redirect
from .models import Message


def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('/')
    else:
        form = UserCreationForm()
    
    return render(request, 'chat/signup.html', {'form': form})


def logout_view(request):
    """Log out the current user and redirect to the login page."""
    try:
        auth_logout(request)
    except Exception:
        pass
    return redirect('/accounts/login/')


@login_required
def room(request):
    # Raw room parameter from querystring
    raw_room = request.GET.get('room', 'general')

    partner_display = 'General'

    if raw_room == 'general':
        room_name = 'general'
    else:
        # If raw_room already looks like a canonical pair (user1_user2)
        if '_' in raw_room:
            # be robust: allow multiple underscores but only consider the first split into two parts
            parts = raw_room.split('_', 1)
            if len(parts) == 2:
                # compare usernames case-insensitively to avoid falling back when casing differs
                lower_parts = [p.lower() for p in parts]
                if request.user.username.lower() in lower_parts:
                    room_name = raw_room
                    # pick the other part as display name (preserve original casing)
                    partner_display = parts[0] if parts[1].lower() == request.user.username.lower() else parts[1]
                else:
                    # invalid pair, fall back
                    room_name = 'general'
            else:
                room_name = 'general'
        else:
            # raw_room is a single username -> build canonical room
            try:
                other = User.objects.get(username=raw_room)
                pair = sorted([request.user.username, other.username])
                room_name = f"{pair[0]}_{pair[1]}"
                partner_display = other.username
            except User.DoesNotExist:
                room_name = 'general'

    # If opening a private room, mark unread private messages as read immediately
    if room_name != 'general':
        Message.objects.filter(room=room_name, recipient=request.user, read=False).update(read=True)

    # All users for sidebar (exclude current user)
    users = User.objects.exclude(id=request.user.id)

    # Compute unread counts in one query (room -> unread count)
    unread_qs = Message.objects.filter(recipient=request.user, read=False).values('room').annotate(unread=Count('id'))
    unread_map = {item['room']: item['unread'] for item in unread_qs}

    # Build users list with their canonical private room and unread count
    users_data = []
    for u in users:
        pair = sorted([request.user.username, u.username])
        private_room = f"{pair[0]}_{pair[1]}"
        unread = unread_map.get(private_room, 0)
        users_data.append({'user': u, 'room': private_room, 'unread': unread})

    # Load last 200 messages for the room, select_related on user to avoid extra queries
    messages_qs = Message.objects.filter(room=room_name).select_related('user').order_by('timestamp')[:200]

    return render(request, 'chat/room.html', {
        'users_data': users_data,
        'room_name': room_name,
        'messages': messages_qs,
        'partner_display': partner_display,
    })

