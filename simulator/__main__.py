"""python -m simulator <command> — see simulator/README.md."""
import argparse
import sys
import time
from datetime import datetime, timezone

import requests

from . import anomalies
from .config import env
from .generator import ANOMALY_TYPES, COLLAR_FAULTS, HerdGenerator
from .herd import generate_herd, load_herd, save_herd
from .iotda import IotdaConnectionError
from .senders import HttpSender, IotdaSender

MAX_PENDING = 500  # messages kept while the backend is unreachable


def _farm():
    return float(env("SIM_FARM_LAT", "-22.380")), float(env("SIM_FARM_LON", "18.688"))


def _seed(args):
    return args.seed if args.seed is not None else int(env("SIM_SEED", "42"))


def _tag(animal_arg):
    return f"{int(animal_arg):04d}"


def cmd_init_herd(args):
    animals = generate_herd(args.size, _seed(args))
    path = save_herd(animals)
    sender = HttpSender()
    for a in animals:
        sender.register(a)
    print(f"[SIMULATED] {len(animals)} animals registered, herd saved to {path}")


def cmd_history(args):
    animals = load_herd()
    gen = HerdGenerator(animals, *_farm(), seed=_seed(args))
    sender = HttpSender()
    buffer, totals = [], {"stored": 0, "duplicates": 0}

    def flush():
        result = sender.send(buffer)
        for k in totals:
            totals[k] += result[k]
        buffer.clear()

    end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for i, messages in enumerate(gen.history(end, days=args.days)):
        buffer.extend(messages)
        if len(buffer) >= 500:
            flush()
        if i % 144 == 0 and i // 144 < args.days:
            print(f"  day {i // 144 + 1}/{args.days} ...", flush=True)
    if buffer:
        flush()
    print(f"[SIMULATED] history uploaded: {totals['stored']} stored, {totals['duplicates']} duplicates")


def cmd_stream(args):
    animals = load_herd()
    gen = HerdGenerator(animals, *_farm(), seed=_seed(args) + int(time.time()))
    iotda = None
    if args.via == "iotda":
        iotda = IotdaSender()
        unknown = [n for n in iotda.node_ids if n not in {a["device_id"] for a in animals}]
        if unknown:
            raise SystemExit(f"IOTDA_DEVICES not in the herd: {', '.join(unknown)}")
    needs_http = any(not (iotda and iotda.handles(a["device_id"])) for a in animals)
    http = HttpSender() if needs_http else None
    pending = []
    try:
        if iotda:
            print(f"Connecting to IoTDA {iotda.host}:{iotda.port} (MQTTS) ...")
            try:
                iotda.connect_all()
            except IotdaConnectionError as exc:
                raise SystemExit(f"ERROR: {exc}")
            print(f"Collars {', '.join(iotda.node_ids)} go through IoTDA; the others go over local HTTP.")
        print(f"[SIMULATED] streaming every {args.interval}s — Ctrl+C to stop")
        n = 0
        while args.ticks is None or n < args.ticks:
            active = anomalies.load()
            messages = gen.tick(datetime.now(timezone.utc), {t: a["type"] for t, a in active.items()})
            spikes = [t for t, a in active.items() if a["type"] == "spike"]
            if spikes:  # a spike lasts exactly one tick
                anomalies.save({t: a for t, a in active.items() if t not in spikes})
            via_iotda = [m for m in messages if iotda and iotda.handles(m["device_id"])]
            via_http = [m for m in messages if m not in via_iotda]
            stamp = datetime.now().strftime("%H:%M:%S")
            flag = f" anomalies={sorted(active)}" if active else ""
            iotda_sent = 0
            if via_iotda:
                try:
                    iotda_sent = iotda.send(via_iotda)
                except IotdaConnectionError as exc:
                    print(f"{stamp} iotda publish failed ({exc}){flag}", flush=True)
            # If the backend is unreachable (restarting...), keep the messages and send them with
            # the next tick. Re-sending is safe: a message_id is stored once.
            pending = (pending + via_http)[-MAX_PENDING:]
            try:
                result = http.send(pending) if (http and pending) else {"stored": 0, "duplicates": 0}
                pending = []
                print(f"{stamp} http stored={result['stored']} iotda published={iotda_sent}{flag}", flush=True)
            except requests.RequestException as exc:
                print(f"{stamp} backend unreachable ({type(exc).__name__}); {len(pending)} message(s) "
                      f"kept for the next tick{flag}", flush=True)
            n += 1
            if args.ticks is None or n < args.ticks:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("stopped")
    finally:
        if iotda:
            iotda.close()


def cmd_iotda_check(args):
    """Connect the listed collars to IoTDA and publish one message each."""
    animals = {a["device_id"]: a for a in load_herd()}
    iotda = IotdaSender()
    unknown = [n for n in iotda.node_ids if n not in animals]
    if unknown:
        raise SystemExit(f"IOTDA_DEVICES not in the herd: {', '.join(unknown)}")
    print(f"Connecting to IoTDA {iotda.host}:{iotda.port} (MQTTS, CA {iotda.ca_cert.name}) ...")
    try:
        iotda.connect_all()
        gen = HerdGenerator([animals[n] for n in iotda.node_ids], *_farm(), seed=int(time.time()))
        messages = gen.tick(datetime.now(timezone.utc))
        iotda.send(messages)
        for m in messages:
            print(f"  published {m['device_id']} message_id={m['message_id']}")
    except IotdaConnectionError as exc:
        raise SystemExit(f"ERROR: {exc}")
    finally:
        iotda.close()
    print("OK: IoTDA accepted the messages (QoS 1). Now check that Django logged 'IoTDA push'.")


def cmd_trigger(args):
    tag = _tag(args.animal)
    if tag not in {a["tag"] for a in load_herd()}:
        raise SystemExit(f"Animal #{tag} is not in the herd")
    data = anomalies.load()
    data[tag] = {"type": args.type, "since": datetime.now(timezone.utc).isoformat()}
    anomalies.save(data)
    print(f"[SIMULATED] anomaly '{args.type}' triggered on animal #{tag}")


def cmd_clear(args):
    data = anomalies.load()
    data.pop(_tag(args.animal), None)
    anomalies.save(data)
    print(f"anomaly cleared on animal #{_tag(args.animal)}")


def cmd_status(args):
    data = anomalies.load()
    if not data:
        print("no active anomaly")
    for tag, a in sorted(data.items()):
        print(f"#{tag}: {a['type']} since {a['since']}")


def build_parser():
    p = argparse.ArgumentParser(prog="python -m simulator", description="Fictional herd simulator")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("init-herd", help="create and register the fictional herd")
    s.add_argument("--size", type=int, default=20)
    s.add_argument("--seed", type=int)
    s.set_defaults(func=cmd_init_herd)

    s = sub.add_parser("history", help="upload N days of normal history (local HTTP)")
    s.add_argument("--days", type=int, default=14)
    s.add_argument("--seed", type=int)
    s.set_defaults(func=cmd_history)

    s = sub.add_parser("stream", help="send measurements continuously")
    s.add_argument("--interval", type=float, default=10.0, help="real seconds between ticks")
    s.add_argument("--via", choices=["http", "iotda"], default="http")
    s.add_argument("--ticks", type=int, help="stop after N ticks (default: run forever)")
    s.add_argument("--seed", type=int)
    s.set_defaults(func=cmd_stream)

    s = sub.add_parser("iotda-check", help="publish one message per IOTDA_DEVICES collar to IoTDA")
    s.set_defaults(func=cmd_iotda_check)

    s = sub.add_parser("trigger", help="start an anomaly (or a collar fault) on one animal")
    s.add_argument("--animal", required=True, help="animal number, e.g. 7")
    s.add_argument("--type", choices=ANOMALY_TYPES + COLLAR_FAULTS, default="fever")
    s.set_defaults(func=cmd_trigger)

    s = sub.add_parser("clear", help="stop the anomaly on one animal")
    s.add_argument("--animal", required=True)
    s.set_defaults(func=cmd_clear)

    s = sub.add_parser("status", help="list active anomalies")
    s.set_defaults(func=cmd_status)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
