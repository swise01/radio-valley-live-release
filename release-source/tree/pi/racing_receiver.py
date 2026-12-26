"""Optional, dependency-free Forza Data Out decoder and local UDP receiver.

No HA, MQTT, outbound socket, logging of packet payloads, game assets, or cloud
service. The operator explicitly selects a game profile and console IPv4.
The local receiver is disabled until start() is called. Validated values
only, with honest stale/inactive state. Port 5311 is the proposed default
(outside Horizon 6's documented 5200–5300 exclusion).
"""
import ipaddress
import math
import socket
import struct
import threading
import time
from datetime import datetime, timezone
from collections import deque
from copy import deepcopy

GAME_NAME_BY_KEY={"auto":"Auto","fh4":"Forza Horizon 4","fh5":"Forza Horizon 5","fh6":"Forza Horizon 6","fm8":"Forza Motorsport"}
DEFAULT_PORT=5311
LOCAL_NETWORKS=tuple(ipaddress.ip_network(v) for v in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","127.0.0.0/8"))

def player_address(value):
    address=ipaddress.IPv4Address(value)
    if not any(address in net for net in LOCAL_NETWORKS):
        raise ValueError("Choose the console's private local IPv4 address")
    return str(address)

def utc_now():
    return datetime.now(timezone.utc).isoformat()


def clamp(value, low, high):
    return max(low, min(high, value))


def read_float(data, offset):
    if offset + 4 > len(data):
        return None
    value = struct.unpack_from("<f", data, offset)[0]
    if math.isnan(value) or math.isinf(value):
        return None
    return value


def read_i32(data, offset):
    if offset + 4 > len(data):
        return None
    return struct.unpack_from("<i", data, offset)[0]


def read_u32(data, offset):
    if offset + 4 > len(data):
        return None
    return struct.unpack_from("<I", data, offset)[0]


def read_u16(data, offset):
    if offset + 2 > len(data):
        return None
    return struct.unpack_from("<H", data, offset)[0]


def read_u8(data, offset):
    if offset + 1 > len(data):
        return None
    return data[offset]


def read_i8(data, offset):
    if offset + 1 > len(data):
        return None
    return struct.unpack_from("<b", data, offset)[0]


def first_reasonable(candidates, low, high):
    for value in candidates:
        if value is not None and low <= value <= high:
            return value
    return None


# Official FH6 and Motorsport Data Out: see source contract.
# Legacy FH4/FH5 323/324 and FM 311 are explicitly compatibility layouts;
# no guessing based on arbitrary datagram lengths.
WHEELS = ("fl", "fr", "rl", "rr")
LAYOUTS = {
    "fh6": {324: "fh6_dash", 323: "fh6_dash_compat"},
    "fh4": {323: "horizon_legacy_dash", 324: "horizon_legacy_dash"},
    "fh5": {323: "horizon_legacy_dash", 324: "horizon_legacy_dash"},
    "fm8": {232: "motorsport_sled", 311: "motorsport_legacy_dash", 331: "motorsport_dash"},
}
DASH_FIELDS = {
    "position_x": 0, "position_y": 4, "position_z": 8,
    "speed_ms": 12, "power_w": 16, "torque_nm": 20,
    "tire_temp_fl": 24, "tire_temp_fr": 28, "tire_temp_rl": 32, "tire_temp_rr": 36,
    "boost_psi": 40, "fuel_raw": 44, "distance_traveled_m": 48,
    "best_lap_time_s": 52, "last_lap_time_s": 56, "current_lap_time_s": 60,
    "current_race_time_s": 64,
}
COMMON_FLOATS = {
    "engine_max_rpm": 8, "engine_idle_rpm": 12, "rpm": 16,
    "acceleration_x": 20, "acceleration_y": 24, "acceleration_z": 28,
    "velocity_x": 32, "velocity_y": 36, "velocity_z": 40,
    "angular_velocity_x": 44, "angular_velocity_y": 48, "angular_velocity_z": 52,
    "yaw": 56, "pitch": 60, "roll": 64,
}
COMMON_WHEEL_FLOATS = {
    "normalized_suspension_travel": 68, "tire_slip_ratio": 84, "wheel_rotation_speed": 100,
    "surface_rumble": 148, "tire_slip_angle": 164, "tire_combined_slip": 180,
    "suspension_travel_meters": 196,
}
COMMON_INTS = {
    "car_ordinal": 212, "car_class": 216, "car_performance_index": 220,
    "drivetrain_type": 224, "num_cylinders": 228,
}


def parse_packet(data, game="auto", packet_hz=0):
    if game not in GAME_NAME_BY_KEY:raise ValueError("unsupported game profile")
    hint = game if game!="auto" else ""
    length = len(data)
    # Title is not transmitted. 232/311/331 are Motorsport family; 323/324
    # overlap Horizon 4/5/6. Auto only exposes fields shared by every candidate.
    if length in (232,311,331):
        layout = LAYOUTS["fm8"][length]
        key = "fm8" if hint == "fm8" or length == 331 else ""
        game_name = GAME_NAME_BY_KEY["fm8"]
    elif length in (323,324):
        key = hint if hint in ("fh4","fh5","fh6") else ""
        layout = LAYOUTS[key][length] if key else "horizon_shared_dash"
        game_name = GAME_NAME_BY_KEY[key] if key else "Forza Horizon"
    else:
        raise ValueError("unexpected packet size")
    game_confidence = "explicit_title" if key and key == hint else "protocol_family"
    flag = read_i32(data, 0)
    if flag not in (0, 1):
        raise ValueError("invalid IsRaceOn")
    meta = {
        "schema_version": 2, "game": game_name, "game_confidence":game_confidence, "layout": layout,
        "packet_length": len(data), "timestamp_ms": read_u32(data, 4),
        "packet_hz": round(packet_hz, 1), "packet_received_utc": utc_now(),
        "tire_temperature_unit":"unverified_game_raw",
        "is_race_on": bool(flag),
    }
    if not flag:
        # Off packets are transport evidence, never new gameplay samples.
        return dict(meta, playing=False, paused_or_loading=True, fresh=False,
                    mode="inactive", event="inactive", effect="off", available_fields=[])
    dash = layout != "motorsport_sled"
    horizon = layout.startswith(("fh6", "horizon"))
    base = 244 if horizon else 232
    values = {k: read_float(data, o) for k, o in COMMON_FLOATS.items()}
    values.update({k: read_i32(data, o) for k, o in COMMON_INTS.items()})
    # A zero/implausible RPM limit is common in incomplete/loading packets.
    # Electric cars can have zero idle RPM and cylinder count.
    maxrpm, idle, rpm = (values[k] for k in ("engine_max_rpm", "engine_idle_rpm", "rpm"))
    if any(v is None for v in (maxrpm, idle, rpm)) or not (0 < maxrpm <= 100000 and 0 <= idle < maxrpm and 0 <= rpm <= 120000):
        raise ValueError("invalid engine header")
    if not (values["car_ordinal"] > 0 and 0 <= values["car_class"] <= 7
            and 100 <= values["car_performance_index"] <= 999
            and values["drivetrain_type"] in (0, 1, 2) and 0 <= values["num_cylinders"] <= 32):
        raise ValueError("invalid vehicle identity")
    for i, wheel in enumerate(WHEELS):
        for field, offset in COMMON_WHEEL_FLOATS.items():
            values[f"{field}_{wheel}"] = read_float(data, offset + 4*i)
        rumble = read_i32(data, 116+4*i)
        if rumble not in (0, 1):
            raise ValueError("invalid rumble flag")
        values[f"wheel_on_rumble_strip_{wheel}"] = rumble
        if layout.startswith("fh6"):
            puddle = read_i32(data, 132+4*i)
            if puddle not in (0, 1):
                raise ValueError("invalid puddle flag")
            values[f"wheel_in_puddle_{wheel}"] = puddle
        elif layout != "horizon_shared_dash":
            depth = read_float(data, 132+4*i)
            if depth is None or not 0 <= depth <= 1:
                raise ValueError("invalid puddle depth")
            values[f"wheel_in_puddle_depth_{wheel}"] = depth
            values[f"wheel_in_puddle_{wheel}"] = int(depth > 0)
        else:
            values[f"wheel_in_puddle_{wheel}"] = None
            values[f"wheel_in_puddle_depth_{wheel}"] = None
        # Keep signed normalized measurements in addition to magnitude.
        for field in ("tire_slip_ratio", "tire_slip_angle", "tire_combined_slip"):
            signed = values[f"{field}_{wheel}"]
            values[f"{field}_signed_{wheel}"] = signed
            values[f"{field}_{wheel}"] = None if signed is None else abs(signed)
    values.update({k: read_float(data, base+o) if dash else None for k, o in DASH_FIELDS.items()})
    if layout.startswith("fh6"):
        values.update(car_group=read_u32(data, 232), smashable_velocity_loss_ms=read_float(data, 236),
                      smashable_mass_kg=read_float(data, 240))
    else:
        values.update(car_group=None, smashable_velocity_loss_ms=None, smashable_mass_kg=None)
    for i,wheel in enumerate(WHEELS):
        values[f"tire_wear_{wheel}"] = read_float(data,311+4*i) if layout == "motorsport_dash" else None
    values["track_ordinal"] = read_i32(data,327) if layout == "motorsport_dash" else None
    for k,o in {"lap_number":68,"race_position":70,"accel_raw":71,"brake_raw":72,
                "clutch_raw":73,"handbrake_raw":74,"gear_raw":75}.items():
        values[k] = (read_u16 if k=="lap_number" else read_u8)(data,base+o) if dash else None
    for k,o in {"steer_raw":76,"normalized_driving_line":77,"normalized_ai_brake_difference":78}.items():
        values[k] = read_i8(data,base+o) if dash else None
    if dash and (values["speed_ms"] is None or not 0 <= values["speed_ms"] <= 250):
        raise ValueError("invalid dash speed")
    if dash and (values["fuel_raw"] is None or not 0 <= values["fuel_raw"] <= 1):
        raise ValueError("invalid fuel fraction")
    # Any nonfinite physics value is unavailable; not zero. Core header/flags above are mandatory.
    def scale(k, factor, digits=1):
        value=values[k]
        return None if value is None else round(value*factor,digits)
    if not dash:
        components=[values[f"velocity_{axis}"] for axis in "xyz"]
        values["speed_ms"] = math.sqrt(sum(v*v for v in components)) if all(v is not None for v in components) else None
    values.update(speed_mph=scale("speed_ms",2.2369362921), speed_kmh=scale("speed_ms",3.6),
                  speed_source="udp_dash" if dash else "derived_velocity_magnitude",
                  rpm_pct=round(clamp((rpm-idle)/(maxrpm-idle)*100,0,100),1),
                  rpm_bar_pct=round(clamp(rpm/maxrpm*100,0,100),1),
                  throttle=scale("accel_raw",100/255), brake=scale("brake_raw",100/255),
                  clutch=scale("clutch_raw",100/255), handbrake=scale("handbrake_raw",100/255),
                  steer=None if values["steer_raw"] is None else round(clamp(values["steer_raw"]/127*100,-100,100),1),
                  power_hp=scale("power_w",1/745.699872), torque_lbft=scale("torque_nm",0.737562149),
                  fuel=scale("fuel_raw",100),
                  gear=values["gear_raw"])
    # Gear encoding is retained from current integration; zero is reverse while actively driving.
    values["gear_display"] = None if not dash or values["gear_raw"]>32 else ("R" if values["gear_raw"] == 0 else str(values["gear_raw"]))
    values["gear_encoding"] = "legacy_reverse_zero; neutral_unverified" if dash else None
    # Position is the clearest race hint; no race versus freeroam bit in Data Out.
    # Race clocks can be positive in free roam; only retain applicable values.
    race_hint = bool(dash and values["race_position"] and values["race_position"] > 0)
    values["race_fields_valid"] = race_hint
    # Preserve unmodified raw timing fields for later diagnosis; the ordinary
    # display aliases below are applicable only when race context is inferred.
    values["race_raw"]={k:values[k] for k in ("lap_number","race_position","best_lap_time_s","last_lap_time_s","current_lap_time_s","current_race_time_s")} if dash else None
    for k in ("best_lap_time_s","last_lap_time_s","current_lap_time_s","current_race_time_s"):
        if not race_hint or values[k] is None or values[k] <= 0:
            values[k] = None
    if not race_hint:
        values["lap_number"]=None
        values["race_position"]=None
    current_car, known, lookup_game = f"Vehicle #{values['car_ordinal']}", False, ""
    values.update(current_car=current_car, car_name=current_car, car_known=known, car_lookup_game=lookup_game)
    slips=[values[f"tire_slip_ratio_{w}"] for w in WHEELS]
    values["slip"] = round(max(slips)*100,1) if all(v is not None for v in slips) else None
    redline_threshold=88
    speed=values["speed_mph"]
    brake=values["brake"]
    values["redline"]=values["rpm_bar_pct"] >= redline_threshold
    values["redline_threshold_pct"]=redline_threshold
    values["hard_braking"]=None if brake is None or speed is None else brake > 210/255*100 and speed>25
    values["reverse"]=None if not dash else values["gear_raw"] == 0
    values["wet"]=None if layout=="horizon_shared_dash" else any(values[f"wheel_in_puddle_{w}"] for w in WHEELS)
    values["on_rumble"]=any(values[f"wheel_on_rumble_strip_{w}"] for w in WHEELS)
    # These are heuristics, not contact/traction-control status bits.
    values["wheelspin"]=None if not dash or values["throttle"] is None or speed is None or values["slip"] is None else (
         values["throttle"] > 160/255*100 and speed<90 and values["slip"]>15)
    susp=[values[f"normalized_suspension_travel_{w}"] for w in WHEELS]
    values["airborne"]=None if speed is None or values["acceleration_y"] is None or any(v is None for v in susp) else (
        sum(v<0.98 for v in susp)<=1 and abs(values["acceleration_y"])<0.4 and speed>20)
    values["impact"]=None  # Collision strength is supplied separately; do not infer impact from rewind/deceleration.
    effect,event="drive","drive"
    for key,effect_name,event_name in (("redline","redline","redline"),("hard_braking","brake","hard_braking"),
                                      ("reverse","reverse","reverse"),("wheelspin","drive","wheelspin"),
                                      ("airborne","airborne","airborne")):
        if values[key]:
            effect,event=effect_name,event_name
            break
    # Preserve protocol values and expose missing fields as JSON null.
    result=dict(meta, **values, received_utc=meta["packet_received_utc"], fresh=True,
                mode=("race" if race_hint else "freeroam" if horizon and dash else "driving"),
                mode_confidence="inferred" if horizon else "unknown",
                playing=True, paused_or_loading=False, effect=effect, event=event)
    result["available_fields"]=[k for k,v in values.items() if v is not None]
    return result


def snapshot_view(latest, last_sample_at, now, hold_seconds=6):
    """Return honest gameplay age without updating the original sample timestamp."""
    result=dict(latest) or {"mode":"waiting","fresh":False,"playing":False,"effect":"off","available_fields":[]}
    age=None if not last_sample_at else max(0,now-last_sample_at)
    result["sample_age_seconds"]=None if age is None else round(age,3)
    result["hold_remaining_seconds"]=0.0
    if age is None or age > 2 or not result.get("fresh"):
        result.update(fresh=False,playing=False,effect="off")
        if result.get("mode") not in ("inactive", "waiting"):
            result.update(mode="stale",event="stale")
        result={k:v for k,v in result.items() if k in ("schema_version","game","layout","mode","fresh","playing","effect","event","sample_age_seconds","hold_remaining_seconds")}
        result["available_fields"]=[]
        # Absolute deadline measured from last genuine active packet; repeated
        # inactive packets cannot extend it. No hold on never-active startup.
        if age is not None and result.get("mode") in ("inactive","stale"):
            result["hold_remaining_seconds"]=round(max(0.0,min(8.0,float(hold_seconds))-age),3)
    return result


def trip_step(previous, current, prior_distance, elapsed_host):
    """Approximate driven distance only over valid consecutive 3D game samples."""
    if not previous or not current or not 0<elapsed_host<=.5:
        return prior_distance
    if any(previous.get(k)!=current.get(k) for k in ("car_ordinal","layout","game")):
        return prior_distance
    dt=((current["timestamp_ms"]-previous["timestamp_ms"]) & 0xffffffff)/1000
    if not 0<dt<=.5:
        return prior_distance
    coords=[current.get("position_"+k) for k in "xyz"]+[previous.get("position_"+k) for k in "xyz"]
    speeds=[current.get("speed_ms"),previous.get("speed_ms")]
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in coords+speeds) or max(speeds)<.15:
        return prior_distance
    distance=math.dist(coords[:3],coords[3:])
    # A teleport or reset is not trip mileage; only plausible physical motion.
    if distance>max(1.5,max(speeds)*dt*1.5+.5):
        return prior_distance
    return prior_distance+distance



class RacingReceiver:
    """Opt-in receiver with one bound socket and no background work when off."""
    def __init__(self):
        self.lock=threading.Lock()
        self.worker=None
        self.sock=None
        self.stop_flag=threading.Event()
        self.generation=0
        self.latest={}
        self.last_active=0.0
        self.previous=None
        self.trip=0.0
        self.valid=self.rejected=0
        self.profile="auto"
        self.hold=6
        self.port=None

    def start(self,source,port=DEFAULT_PORT,profile="auto",hold=6,bind="0.0.0.0"):
        source=player_address(source)
        if type(port) is not int or not 1024<=port<=65535 or 5200<=port<=5300:
            raise ValueError("Choose UDP port 1024–65535 outside 5200–5300")
        if profile not in GAME_NAME_BY_KEY or type(hold) is not int or not 0<=hold<=8:
            raise ValueError("Invalid game profile or rewind grace")
        bind="0.0.0.0" if bind=="0.0.0.0" else player_address(bind)
        self.stop()
        sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try:
            sock.bind((bind,port))
            sock.settimeout(.2)
        except OSError:
            sock.close()
            raise
        with self.lock:
            self.generation+=1
            gen=self.generation
            flag=threading.Event()
            self.stop_flag=flag
            self.sock=sock
            self.profile,self.hold,self.port=profile,hold,port
            self.latest={};self.last_active=0.0;self.previous=None;self.trip=0.0
            self.valid=self.rejected=0
            self.worker=threading.Thread(target=self._run,args=(sock,flag,gen,source,profile),daemon=True,name="rvl-racing")
            self.worker.start()

    def stop(self):
        with self.lock:
            worker,sock=self.worker,self.sock
            self.stop_flag.set()
            self.generation+=1
            self.worker=self.sock=self.port=None
            self.latest={};self.last_active=0.0;self.previous=None;self.trip=0.0
        if sock:
            sock.close()
        if worker and worker is not threading.current_thread():
            worker.join(timeout=.5)

    def _run(self,sock,flag,gen,source,profile):
        timestamps=deque(maxlen=120)
        while not flag.is_set():
            try:data,peer=sock.recvfrom(1024)
            except socket.timeout:continue
            except OSError:return
            if peer[0]!=source:
                continue
            now=time.monotonic()
            # Bound work even from the selected console to 120 decoded packets/sec.
            if timestamps and now-timestamps[-1]<1/120:
                continue
            timestamps.append(now)
            while timestamps and now-timestamps[0]>1.5:timestamps.popleft()
            hz=(len(timestamps)-1)/(timestamps[-1]-timestamps[0]) if len(timestamps)>1 and timestamps[-1]>timestamps[0] else 0
            try:value=parse_packet(data,profile,hz)
            except (ValueError,OverflowError,struct.error):
                with self.lock:
                    if gen==self.generation:self.rejected+=1
                continue
            with self.lock:
                if gen!=self.generation:return
                self.valid+=1
                if value["fresh"]:
                    if (not self.previous or now-self.last_active>8 or any(self.previous.get(k)!=value.get(k)
                                    for k in ("car_ordinal","layout","game"))):
                        self.trip=0.0
                    else:
                        self.trip=trip_step(self.previous,value,self.trip,now-self.last_active)
                    value["trip_distance_m"]=round(self.trip,2)
                    value["available_fields"].append("trip_distance_m")
                    value["vehicle_key"]=f"{value['game']}/{value['car_ordinal']}"
                    self.previous=value
                    self.last_active=now
                self.latest=value

    def snapshot(self):
        with self.lock:
            if not self.sock:
                value={"mode":"disabled","fresh":False,"available_fields":[]}
            else:value=snapshot_view(self.latest,self.last_active,time.monotonic(),self.hold)
            return {"latest":deepcopy(value),"enabled":self.sock is not None,"valid_packets":self.valid,"rejected_packets":self.rejected}
