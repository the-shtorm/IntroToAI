"""Execution fields of a benchmark v2 case."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Edge:
    id: str
    source: str
    target: str
    km: float
    minutes: float


@dataclass(frozen=True)
class Station:
    id: str
    node: str
    available: int
    target: int


@dataclass(frozen=True)
class Truck:
    id: str
    start: str
    capacity: int
    initial_load: int


@dataclass(frozen=True)
class Case:
    nodes: frozenset[str]
    edges: dict[str, Edge]
    stations: dict[str, Station]
    trucks: dict[str, Truck]
    deadline: float
    closures: Mapping[str, float]


class CaseError(ValueError):
    """Malformed or unsupported case."""


def identifier(value, field):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} must be a nonempty string")
    return value


def count(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return value


def number(value, field, *, allow_zero=False):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{field} must be a finite number")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{field} must be {'nonnegative' if allow_zero else 'positive'}")
    return float(value)


def objects(data, field):
    items = data[field]
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError(f"{field} must be a list of objects")
    return items


def indexed(data, field):
    result = {}
    for item in objects(data, field):
        item_id = identifier(item["id"], f"{field}.id")
        if item_id in result:
            raise ValueError(f"duplicate ID {item_id!r} in {field}")
        result[item_id] = item
    return result


def parse_case(data: object) -> Case:
    try:
        return _parse_case(data)
    except KeyError as error:
        raise CaseError(f"missing field or travel weight {error}") from error
    except (ValueError, TypeError, OverflowError) as error:
        raise CaseError(str(error)) from error


def _parse_case(data):
    if not isinstance(data, dict):
        raise ValueError("case must be an object")
    if data.get("version", 2) != 2 or data.get("distance_model", "weighted_graph") != "weighted_graph":
        raise ValueError("expected a version 2 weighted graph")
    period = identifier(data["period"], "period")
    if period not in ("morning", "daytime", "evening", "night"):
        raise ValueError(f"unknown period {period!r}")
    deadline = number(data["deadline_minutes"], "deadline_minutes")
    nodes = frozenset(indexed(data, "nodes"))

    def node_id(value, field):
        node = identifier(value, field)
        if node not in nodes:
            raise ValueError(f"{field} refers to unknown node {node!r}")
        return node

    edges = {}
    for edge_id, edge in indexed(data, "edges").items():
        source = node_id(edge["from"], f"{edge_id}.from")
        target = node_id(edge["to"], f"{edge_id}.to")
        if source == target:
            raise ValueError(f"{edge_id}: a road must connect distinct nodes")
        weights = edge["travel_minutes"]
        if not isinstance(weights, dict):
            raise ValueError(f"{edge_id}.travel_minutes must be an object")
        edges[edge_id] = Edge(
            edge_id, source, target,
            number(edge["distance_km"], f"{edge_id}.distance_km"),
            number(weights[period], f"{edge_id}.travel_minutes.{period}"),
        )

    stations = {
        sid: Station(
            sid, node_id(station["node_id"], f"{sid}.node_id"),
            count(station["available"], f"{sid}.available"),
            count(station["target"], f"{sid}.target"),
        )
        for sid, station in indexed(data, "stations").items()
    }
    trucks = {}
    for tid, truck in indexed(data, "trucks").items():
        start = node_id(truck["start_node_id"], f"{tid}.start_node_id")
        capacity = count(truck["capacity"], f"{tid}.capacity", minimum=1)
        load = count(truck["initial_load"], f"{tid}.initial_load")
        if load:
            raise ValueError(f"{tid}: only initially empty trucks are supported")
        trucks[tid] = Truck(tid, start, capacity, load)

    closures = {}
    for event in objects(data, "events"):
        minute = number(event["at_minute"], "at_minute", allow_zero=True)
        road_ids = event["edge_ids"]
        if not isinstance(road_ids, list) or not road_ids:
            raise ValueError("a closure needs a nonempty edge_ids list")
        seen = set()
        for edge_id in road_ids:
            edge_id = identifier(edge_id, "closure edge ID")
            if edge_id not in edges or edge_id in seen:
                raise ValueError(f"unknown or repeated closure edge {edge_id!r}")
            seen.add(edge_id)
            closures[edge_id] = min(closures.get(edge_id, minute), minute)

    return Case(nodes, edges, stations, trucks, deadline, closures)
