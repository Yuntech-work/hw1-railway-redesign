from io import BytesIO
from urllib.parse import urlencode
from datetime import timedelta

import qrcode
import qrcode.image.svg
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LoginForm, PassengerFormSet, ProfileForm, SignupForm
from .models import (
    Announcement,
    Booking,
    FareRule,
    SavedPassenger,
    ServiceStatus,
    Station,
    TicketType,
    TrainType,
    Trip,
    TripCarriage,
)
from .services import (
    SEARCH_WINDOW_DAYS,
    available_ticket_types,
    calculate_fare,
    cancel_booking,
    create_booking,
    next_trip_date,
    parse_date,
    search_window,
    search_trips,
    station_groups,
    station_suggestions,
    trip_is_past,
    upcoming_trip_dates,
)


def _safe_next(request, fallback="railway:my_bookings"):
    target = request.POST.get("next") or request.GET.get("next")
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return reverse(fallback)


def _booking_draft(request, trip_id):
    draft = request.session.get("booking_draft") or {}
    if draft.get("trip_id") != int(trip_id):
        return None
    return draft


def _toggle_url(request, key):
    params = request.GET.copy()
    if params.get(key) == "1":
        params.pop(key)
    else:
        params[key] = "1"
    params.pop("page", None)
    return f"?{params.urlencode()}"


def _set_param_url(request, key, value):
    params = request.GET.copy()
    if value == "":
        params.pop(key, None)
    else:
        params[key] = value
    params.pop("page", None)
    return f"?{params.urlencode()}"


def _toggle_list_url(request, key, value):
    """Add/remove one value in a multi-value query param (e.g. type=TCR&type=CHU)."""
    params = request.GET.copy()
    current = params.getlist(key)
    if value in current:
        current = [item for item in current if item != value]
    else:
        current.append(value)
    if current:
        params.setlist(key, current)
    else:
        params.pop(key, None)
    params.pop("page", None)
    return f"?{params.urlencode()}"


def home(request):
    today = timezone.localdate()
    announcements = [item for item in Announcement.objects.filter(is_active=True)[:5] if item.is_current]
    today_trips = Trip.objects.filter(
        travel_date=today,
        origin__name="臺北",
        destination__name="臺中",
        status__in=["scheduled", "full"],
        departure_time__gt=timezone.localtime().time(),
    ).count()
    # 「今天查不到班次」的根因修正：預設日期改為臺北→臺中最近有班次的一天
    home_origin = Station.objects.filter(code="1000", is_active=True).first()
    home_destination = Station.objects.filter(code="3300", is_active=True).first()
    default_date = next_trip_date(home_origin, home_destination, today)
    _first_day, _last_day = search_window(today)
    mode = request.GET.get("mode", "")
    member_bookings = None
    if request.user.is_authenticated:
        member_bookings = Booking.objects.filter(member=request.user).count()

    context = {
        "today": today,
        "default_date": default_date,
        "max_date": _last_day,
        "default_from_name": "臺北",
        "default_to_name": "臺中",
        "announcements": announcements,
        "today_trips": today_trips,
        "mode": mode,
        "member_bookings": member_bookings,
        "stations": Station.objects.filter(is_active=True),
        "station_groups": station_groups(),
        "ticket_types": available_ticket_types(),
        "page_title": "首頁",
    }
    return render(request, "railway/home.html", context)


def search_form(request):
    today = timezone.localdate()
    first_day, last_day = search_window(today)
    station_list = list(Station.objects.filter(is_active=True))
    origin = Station.objects.filter(code="1000", is_active=True).first() or (station_list[0] if station_list else None)
    destination = Station.objects.filter(code="3300", is_active=True).first() or (
        station_list[1] if len(station_list) > 1 else origin
    )
    selected_from = request.GET.get("from") or (origin.name if origin else "")
    selected_to = request.GET.get("to") or (destination.name if destination else "")
    # 使用者指定站名時查 DB；找不到就回到預設站，日期也依「實際要查的站」決定
    origin = Station.objects.filter(name=selected_from, is_active=True).first() or origin
    destination = Station.objects.filter(name=selected_to, is_active=True).first() or destination
    if origin:
        selected_from = origin.name
    if destination:
        selected_to = destination.name
    requested_date = request.GET.get("date")
    if requested_date:
        default_date = requested_date
    else:
        default_date = next_trip_date(origin, destination, today).isoformat()
    context = {
        "today": today,
        "min_date": first_day.isoformat(),
        "max_date": last_day.isoformat(),
        "min_date_label": f"{first_day.month}/{first_day.day}",
        "max_date_label": f"{last_day.month}/{last_day.day}",
        "window_days": SEARCH_WINDOW_DAYS,
        "stations": station_list,
        "station_groups": station_groups(),
        "ticket_types": available_ticket_types(),
        "page_title": "訂票查詢",
        "default_date": default_date,
        "default_from": selected_from,
        "default_to": selected_to,
        "default_start": request.GET.get("start") or "06:00",
        "default_end": request.GET.get("end") or "23:59",
        "default_ticket_type": request.GET.get("ticket_type") or "full",
    }
    return render(request, "railway/search.html", context)


def search_results(request):
    origin_name = request.GET.get("from")
    destination_name = request.GET.get("to")
    requested_params = request.GET.copy()
    requested_date = requested_params.get("date")
    auto_date_applied = False
    if not requested_date:
        # 沒有帶日期就自動選最近有班次的一天，不再默默查「今天」而得到 0 班。
        # 直接在 view 內把日期填進 params（不 redirect），讓 /search/results/ 永遠是 200。
        station_list = list(Station.objects.filter(is_active=True))
        default_origin = Station.objects.filter(code="1000", is_active=True).first() or (station_list[0] if station_list else None)
        default_destination = Station.objects.filter(code="3300", is_active=True).first() or (
            station_list[1] if len(station_list) > 1 else default_origin
        )
        origin = Station.objects.filter(name=origin_name, is_active=True).first() or default_origin
        destination = Station.objects.filter(name=destination_name, is_active=True).first() or default_destination
        auto_date = next_trip_date(origin, destination)
        requested_params["date"] = auto_date.isoformat()
        requested_params["date_auto"] = "1"
        requested_date = auto_date.isoformat()
        auto_date_applied = True
    qs, meta = search_trips(requested_params)
    same_station = meta["origin"] and meta["destination"] and meta["origin"].pk == meta["destination"].pk
    if same_station:
        messages.warning(request, "出發站與抵達站不可相同，已為你顯示預設路線。")
        qs, meta = search_trips({"from": "臺北", "to": "臺中", "date": meta["travel_date"].isoformat()})

    # 未加任何「額外篩選」時的基準查詢：用來做 facet 筆數與「清除篩選」判斷
    base_params = {"from": meta["origin"].name, "to": meta["destination"].name, "date": meta["travel_date"].isoformat()}
    for key in ("start", "end", "ticket_type"):
        if requested_params.get(key):
            base_params[key] = requested_params.get(key)
    base_qs, _ = search_trips(base_params)
    base_count = base_qs.count()
    if base_count == 0 and not meta["train_types"] and not meta["discount"] and not meta["available"] and not meta["pet"]:
        # 原始班次即為 0（例如日期已無資料）：偶爾也查一下基礎條件
        base_count = base_qs.count()

    def facet_qs(exclude=None):
        """base_qs + 目前所有篩選，但排除正在計算筆數的那一項（facet 慣例）。"""
        q = base_qs
        if exclude != "type" and meta["train_types"]:
            q = q.filter(train__train_type__code__in=meta["train_types"])
        if exclude != "discount" and meta["discount"]:
            q = q.filter(has_discount=True)
        if exclude != "available" and meta["available"]:
            q = q.filter(available_seats__gt=0)
        if exclude != "pet" and meta["pet"]:
            q = q.filter(train__has_pet=True)
        return q

    train_types = list(TrainType.objects.all())
    facet_type_counts = {
        item.code: facet_qs(exclude="type").filter(train__train_type__code=item.code).count()
        for item in train_types
    }
    facet_discount = facet_qs(exclude="discount").filter(has_discount=True).count()
    facet_available = facet_qs(exclude="available").filter(available_seats__gt=0).count()
    facet_pet = facet_qs(exclude="pet").filter(train__has_pet=True).count()

    paginator = Paginator(qs, 6)
    page_obj = paginator.get_page(request.GET.get("page"))
    total_count = qs.count()

    page_params = request.GET.copy()
    page_params.pop("page", None)
    filter_links = {
        "discount": _toggle_url(request, "discount"),
        "available": _toggle_url(request, "available"),
        "pet": _toggle_url(request, "pet"),
    }
    type_links = []
    for train_type in train_types:
        selected = train_type.code in meta["train_types"]
        type_links.append(
            {
                "obj": train_type,
                "active": selected,
                "count": facet_type_counts[train_type.code],
                "url": _toggle_list_url(request, "type", train_type.code),
            }
        )

    applied_filters = []
    type_name_by_code = {item.code: item.name for item in train_types}
    for code in meta["train_types"]:
        applied_filters.append(
            {
                "label": type_name_by_code.get(code, code),
                "remove_url": _toggle_list_url(request, "type", code),
                "kind": "type",
            }
        )
    for key, label, active in (
        ("discount", "有優惠票", meta["discount"]),
        ("available", "有座位", meta["available"]),
        ("pet", "可攜帶寵物", meta["pet"]),
    ):
        if active:
            applied_filters.append({"label": label, "remove_url": _toggle_url(request, key), "kind": key})

    has_filters = bool(applied_filters)
    clear_filters_url = f"?from={meta['origin'].name}&to={meta['destination'].name}&date={meta['travel_date'].isoformat()}"
    if requested_params.get("start"):
        clear_filters_url += f"&start={requested_params['start']}"
    if requested_params.get("end"):
        clear_filters_url += f"&end={requested_params['end']}"
    if requested_params.get("ticket_type"):
        clear_filters_url += f"&ticket_type={requested_params['ticket_type']}"

    # 空結果時的替代日期（同路線、從查詢日往後找 3 天）
    alternative_dates = []
    if total_count == 0:
        for alt in upcoming_trip_dates(meta["origin"], meta["destination"], meta["travel_date"]):
            if alt != meta["travel_date"]:
                alternative_dates.append(
                    {
                        "date": alt,
                        "url": f"?from={meta['origin'].name}&to={meta['destination'].name}&date={alt.isoformat()}"
                        + (f"&ticket_type={requested_params['ticket_type']}" if requested_params.get("ticket_type") else ""),
                    }
                )
    # 「直接訂第一班」只能是真正可訂的班次，不能帶到已額滿的建議班次
    first_bookable = next((trip for trip in qs if trip.is_bookable), None)
    context = {
        **meta,
        "trips": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "total_count": total_count,
        "base_count": base_count,
        "train_types": train_types,
        "filter_links": filter_links,
        "type_links": type_links,
        "facet_counts": {"discount": facet_discount, "available": facet_available, "pet": facet_pet},
        "applied_filters": applied_filters,
        "has_filters": has_filters,
        "clear_filters_url": clear_filters_url,
        "first_bookable": first_bookable,
        "alternative_dates": alternative_dates,
        "sort_price_url": _set_param_url(request, "sort", "price"),
        "sort_time_url": _set_param_url(request, "sort", "departure"),
        "page_title": "班次查詢結果",
        "date_auto_applied": auto_date_applied,
        "querystring": request.GET.urlencode(),
        "page_query": page_params.urlencode(),
        "selected_ticket_type": request.GET.get("ticket_type", ""),
    }
    return render(request, "railway/results.html", context)


def compare(request):
    raw_values = request.GET.getlist("ids")
    if not raw_values:
        raw_values = [request.GET.get("ids", "")]
    ids = []
    for raw in raw_values:
        for value in str(raw).split(","):
            if value.isdigit() and int(value) not in ids:
                ids.append(int(value))
    ids = ids[:3]
    if len(ids) < 2:
        messages.warning(request, "請先從查詢結果勾選 2–3 個班次再進行比較。")
        params = request.GET.copy()
        params.pop("ids", None)
        return redirect(f"{reverse('railway:results')}?{params.urlencode()}")

    trips = list(
        Trip.objects.select_related("train", "train__train_type", "origin", "destination")
        .prefetch_related("tripcarriages__carriage_type")
        .filter(pk__in=ids)
    )
    trips.sort(key=lambda item: ids.index(item.pk))
    if len(trips) < 2:
        messages.warning(request, "找不到足夠的班次可以比較。")
        return redirect("railway:results")

    # 使用者回饋（第 3 組）：建議選擇的班次其實已售完 → 只推薦真的可訂的班次
    recommended_trip = next((trip for trip in trips if trip.is_recommended and trip.is_bookable), None)
    if recommended_trip is None:
        recommended_trip = next((trip for trip in trips if trip.is_bookable), None)
    recommended_is_fallback = bool(recommended_trip) and not recommended_trip.is_recommended
    unavailable = [trip for trip in trips if not trip.is_bookable]

    context = {
        "trips": trips,
        "page_title": "比較車次",
        "first_trip": trips[0],
        "recommended_trip": recommended_trip,
        "recommended_is_fallback": recommended_is_fallback,
        "unavailable": unavailable,
        "all_sold_out": recommended_trip is None,
    }
    return render(request, "railway/compare.html", context)


def fares(request):
    base_rules = FareRule.objects.filter(is_active=True).select_related("origin", "destination", "train_type")
    origin_name = (request.GET.get("from") or "").strip()
    destination_name = (request.GET.get("to") or "").strip()
    station_list = list(Station.objects.filter(is_active=True))
    # 只列出真的有票價規則的車站，避免選到「基隆→屏東」這種查無資料的組合
    rule_stations = Station.objects.filter(
        is_active=True, fare_rules_from__is_active=True
    ).distinct().order_by("sort_order", "code")
    dest_station_ids = set(base_rules.values_list("destination_id", flat=True))
    origin_station_ids = set(base_rules.values_list("origin_id", flat=True))
    eligible_origins = [item for item in station_list if item.pk in origin_station_ids]
    eligible_destinations = [item for item in station_list if item.pk in dest_station_ids]
    if origin_name:
        eligible_destinations = [
            item
            for item in eligible_destinations
            if base_rules.filter(origin__name=origin_name, destination=item).exists()
        ]
    if destination_name:
        eligible_origins = [
            item
            for item in eligible_origins
            if base_rules.filter(origin=item, destination__name=destination_name).exists()
        ]

    rules = base_rules
    if origin_name:
        rules = rules.filter(origin__name=origin_name)
    if destination_name:
        rules = rules.filter(destination__name=destination_name)
    rules = list(rules)
    has_filter = bool(origin_name or destination_name)
    routes = sorted({(rule.origin.name, rule.destination.name) for rule in base_rules})

    context = {
        "rules": rules,
        "rule_count": len(rules),
        "has_filter": has_filter,
        "ticket_types": available_ticket_types(),
        "stations": station_list,
        "eligible_origins": eligible_origins,
        "eligible_destinations": eligible_destinations,
        "route_pairs": routes,
        "selected_from": origin_name,
        "selected_to": destination_name,
        "page_title": "票價與優惠",
    }
    return render(request, "railway/fares.html", context)


@login_required
def booking_carriage(request, trip_id):
    trip = get_object_or_404(
        Trip.objects.select_related("train", "train__train_type", "origin", "destination").prefetch_related(
            "tripcarriages__carriage_type"
        ),
        pk=trip_id,
    )
    if trip_is_past(trip) or trip.status != "scheduled":
        messages.error(request, "這個班次已無法訂購，請重新查詢。")
        return redirect("railway:results")
    if trip.is_sold_out:
        messages.warning(request, "這個班次已售完，為你顯示其他班次。")
        return redirect("railway:results")

    carriages = trip.tripcarriages.select_related("carriage_type").filter(carriage_type__is_active=True)
    preselected_ticket = TicketType.objects.filter(
        code=request.GET.get("ticket_type") or request.POST.get("ticket_type"), is_active=True
    ).first()
    if request.method == "POST":
        carriage = get_object_or_404(TripCarriage, pk=request.POST.get("carriage_id"), trip=trip)
        if carriage.is_sold_out:
            messages.error(request, "這個車廂已售完，請選擇其他車廂。")
        else:
            draft = {
                "trip_id": trip.pk,
                "carriage_id": carriage.pk,
                "passenger_count": 1,
                "e_ticket": False,
            }
            if preselected_ticket:
                draft["ticket_type_id"] = preselected_ticket.pk
            request.session["booking_draft"] = draft
            return redirect("railway:booking_ticket", trip_id=trip.pk)

    context = {
        "trip": trip,
        "carriages": carriages,
        "default_carriage_id": next((carriage.pk for carriage in carriages if carriage.available_seats > 0), None),
        "page_title": "選擇車廂",
        "steps": ["查詢條件", "選擇車廂"],
    }
    return render(request, "railway/carriage.html", context)


@login_required
def booking_ticket(request, trip_id):
    draft = _booking_draft(request, trip_id)
    if not draft:
        messages.warning(request, "請先選擇班次與車廂。")
        return redirect("railway:booking_carriage", trip_id=trip_id)

    trip = get_object_or_404(Trip.objects.select_related("train", "train__train_type", "origin", "destination"), pk=trip_id)
    carriage = get_object_or_404(TripCarriage.objects.select_related("carriage_type"), pk=draft["carriage_id"], trip=trip)
    ticket_types = list(available_ticket_types())

    selected_code = draft.get("ticket_type_id")
    selected_ticket = next((item for item in ticket_types if item.pk == selected_code), ticket_types[0] if ticket_types else None)
    passenger_count = int(draft.get("passenger_count", 1))
    e_ticket = bool(draft.get("e_ticket", False))

    if request.method == "POST":
        ticket = get_object_or_404(TicketType, pk=request.POST.get("ticket_type"), is_active=True)
        try:
            passenger_count = int(request.POST.get("passenger_count", "1"))
        except ValueError:
            passenger_count = 1
        passenger_count = max(1, min(4, passenger_count))
        e_ticket = request.POST.get("e_ticket") == "on"
        if request.POST.get("terms") != "on":
            messages.error(request, "請先閱讀並同意乘車條款與隱私權政策。")
        elif passenger_count > carriage.available_seats:
            messages.error(request, "這個車廂的剩餘座位不足，請減少人數或選擇其他車廂。")
        else:
            draft.update(
                {
                    "ticket_type_id": ticket.pk,
                    "passenger_count": passenger_count,
                    "e_ticket": e_ticket,
                }
            )
            request.session["booking_draft"] = draft
            return redirect("railway:booking_passenger", trip_id=trip.pk)
        selected_ticket = ticket

    ticket_options = [
        {"obj": item, "fare": item.fare_for(carriage.fare), "selected": selected_ticket and item.pk == selected_ticket.pk}
        for item in ticket_types
    ]
    preview = calculate_fare(carriage, selected_ticket, passenger_count, e_ticket) if selected_ticket else {}
    context = {
        "trip": trip,
        "carriage": carriage,
        "ticket_types": ticket_types,
        "ticket_options": ticket_options,
        "passenger_count": passenger_count,
        "e_ticket": e_ticket,
        "preview": preview,
        "page_title": "選擇票種",
        "steps": ["票種", "乘車人", "付款"],
    }
    return render(request, "railway/ticket.html", context)


@login_required
def booking_passenger(request, trip_id):
    draft = _booking_draft(request, trip_id)
    if not draft or not draft.get("ticket_type_id"):
        messages.warning(request, "請先完成票種與人數選擇。")
        return redirect("railway:booking_ticket", trip_id=trip_id)

    trip = get_object_or_404(Trip.objects.select_related("train", "train__train_type", "origin", "destination"), pk=trip_id)
    carriage = get_object_or_404(TripCarriage.objects.select_related("carriage_type"), pk=draft["carriage_id"], trip=trip)
    ticket_type = get_object_or_404(TicketType, pk=draft["ticket_type_id"], is_active=True)
    passenger_count = int(draft.get("passenger_count", 1))
    fare = calculate_fare(carriage, ticket_type, passenger_count, bool(draft.get("e_ticket")))

    saved = list(SavedPassenger.objects.filter(member=request.user)[:passenger_count])
    initial = []
    for index in range(passenger_count):
        if index < len(saved):
            person = saved[index]
            initial.append(
                {
                    "name": person.name,
                    "id_number": person.id_number,
                    "birth_date": person.birth_date,
                    "phone": person.phone,
                    "email": person.email,
                }
            )
        elif index == 0:
            initial.append(
                {
                    "name": request.user.get_full_name() or request.user.username,
                    "id_number": request.user.id_number,
                    "birth_date": request.user.birth_date,
                    "phone": request.user.phone,
                    "email": request.user.email,
                }
            )
        else:
            initial.append({})

    if request.method == "POST":
        formset = PassengerFormSet(request.POST)
        payment_method = request.POST.get("payment_method", "credit_card")
        if payment_method not in dict(Booking.PAYMENT_CHOICES):
            payment_method = "credit_card"
        if formset.is_valid():
            passengers = []
            for form in formset:
                if not form.cleaned_data:
                    continue
                data = form.cleaned_data
                passengers.append(
                    {
                        "name": data["name"],
                        "id_number": data["id_number"],
                        "birth_date": data.get("birth_date"),
                        "phone": data["phone"],
                        "email": data.get("email", ""),
                    }
                )
            if len(passengers) != passenger_count:
                messages.error(request, f"請填寫 {passenger_count} 位乘車人的完整資料。")
            else:
                try:
                    booking = create_booking(
                        member=request.user,
                        trip=trip,
                        carriage=carriage,
                        ticket_type=ticket_type,
                        passenger_count=passenger_count,
                        e_ticket=bool(draft.get("e_ticket")),
                        payment_method=payment_method,
                        passengers=passengers,
                        contact_phone=passengers[0]["phone"],
                        contact_email=passengers[0].get("email", ""),
                    )
                except ValidationError as exc:
                    messages.error(request, exc.messages[0])
                else:
                    request.session.pop("booking_draft", None)
                    messages.success(request, f"訂單 {booking.order_no} 已成立，電子票已準備完成。")
                    return redirect("railway:booking_complete", order_no=booking.order_no)
    else:
        formset = PassengerFormSet(initial=initial)

    context = {
        "trip": trip,
        "carriage": carriage,
        "ticket_type": ticket_type,
        "passenger_count": passenger_count,
        "fare": fare,
        "formset": formset,
        "payment_choices": Booking.PAYMENT_CHOICES,
        "selected_payment": request.POST.get("payment_method", "credit_card"),
        "page_title": "填寫乘車人資料",
        "steps": ["票種", "乘車人", "付款"],
    }
    return render(request, "railway/passenger.html", context)


def _get_booking_for_user(request, order_no):
    booking = get_object_or_404(
        Booking.objects.select_related(
            "trip", "trip__train", "trip__train__train_type", "trip__origin", "trip__destination",
            "trip_carriage__carriage_type", "ticket_type", "member",
        ).prefetch_related("passengers"),
        order_no=order_no,
    )
    if booking.member_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied
    return booking


@login_required
def booking_complete(request, order_no):
    booking = _get_booking_for_user(request, order_no)
    context = {
        "booking": booking,
        "passengers": booking.passengers.all(),
        "page_title": "訂票完成",
        "steps": ["票種", "乘車人", "付款"],
    }
    return render(request, "railway/complete.html", context)


@login_required
def booking_qr(request, order_no):
    booking = _get_booking_for_user(request, order_no)
    payload = request.build_absolute_uri(reverse("railway:booking_complete", args=[booking.order_no]))
    image = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage)
    buffer = BytesIO()
    image.save(buffer)
    return HttpResponse(buffer.getvalue(), content_type="image/svg+xml")


@login_required
def my_bookings(request):
    status = request.GET.get("status", "all")
    bookings = Booking.objects.filter(member=request.user).select_related(
        "trip", "trip__train", "trip__train__train_type", "trip__origin", "trip__destination",
        "trip_carriage__carriage_type", "ticket_type",
    )
    if status in {"paid", "pending", "cancelled", "used"}:
        bookings = bookings.filter(status=status)
    paginator = Paginator(bookings, 8)
    page_obj = paginator.get_page(request.GET.get("page"))
    counts = Booking.objects.filter(member=request.user).aggregate(
        total=Count("id"),
        paid=Count("id", filter=Q(status="paid")),
        cancelled=Count("id", filter=Q(status="cancelled")),
    )
    context = {
        "page_obj": page_obj,
        "bookings": page_obj.object_list,
        "counts": counts,
        "status": status,
        "page_title": "我的訂票",
    }
    return render(request, "railway/my_bookings.html", context)


@login_required
@require_POST
def cancel_booking_view(request, order_no):
    booking = _get_booking_for_user(request, order_no)
    try:
        cancel_booking(booking)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        messages.success(request, f"訂單 {booking.order_no} 已取消，座位已釋出。")
    return redirect("railway:my_bookings")


@login_required
def profile(request):
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "個人資料已更新。")
            return redirect("railway:profile")
    else:
        form = ProfileForm(instance=request.user)
    context = {
        "form": form,
        "saved_passengers": SavedPassenger.objects.filter(member=request.user),
        "page_title": "會員資料",
    }
    return render(request, "railway/profile.html", context)


def signup(request):
    if request.user.is_authenticated:
        return redirect("railway:my_bookings")
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "註冊成功，歡迎使用臺鐵乘車資訊服務。")
            return redirect("railway:my_bookings")
    else:
        form = SignupForm()
    return render(request, "railway/signup.html", {"form": form, "page_title": "註冊會員"})


def status_page(request):
    statuses = ServiceStatus.objects.filter(is_active=True)
    announcements = [item for item in Announcement.objects.filter(is_active=True)[:5] if item.is_current]
    demo_maintenance = request.GET.get("demo") == "maintenance"
    context = {
        "statuses": statuses,
        "announcements": announcements,
        "demo_maintenance": demo_maintenance,
        "page_title": "服務資訊",
    }
    return render(request, "railway/status.html", context)


def station_search(request):
    query = request.GET.get("q", "").strip()
    data = [
        {"code": station.code, "name": station.name, "name_en": station.name_en, "city": station.city}
        for station in station_suggestions(query)
    ]
    return JsonResponse({"results": data})


def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        database = "ok"
    except Exception:
        database = "error"
    return JsonResponse({"status": "ok" if database == "ok" else "degraded", "database": database})
