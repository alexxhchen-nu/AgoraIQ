"""Discourse and belief network extraction from qualitative annotations."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from agoraiq.models import (
    CodingAnnotation,
    DiscourseEdge,
    DiscourseGraph,
    DiscourseNode,
)


def build_discourse_graph(
    annotations: list[CodingAnnotation],
) -> DiscourseGraph:
    """Build actor-frame endorsement and frame-frame co-occurrence graph."""
    if not annotations:
        return DiscourseGraph(nodes=[], edges=[])

    actor_stances: dict[str, list[float]] = defaultdict(list)
    frame_stances: dict[str, list[float]] = defaultdict(list)
    endorsement_stances: dict[tuple[str, str], list[float]] = defaultdict(list)
    doc_frames: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for ann in annotations:
        actor_id = f"actor:{ann.doc_id}"
        frame_id = f"frame:{ann.code_id}"
        actor_stances[actor_id].append(ann.stance)
        frame_stances[frame_id].append(ann.stance)
        endorsement_stances[(actor_id, frame_id)].append(ann.stance)
        doc_frames[ann.doc_id][frame_id].append(ann.stance)

    edges: list[DiscourseEdge] = []
    incident_neighbors: dict[str, set[str]] = defaultdict(set)

    for (actor_id, frame_id), stances in sorted(endorsement_stances.items()):
        mean_stance = round(sum(stances) / len(stances), 4)
        edges.append(
            DiscourseEdge(
                source=actor_id,
                target=frame_id,
                edge_type="endorsement",
                weight=round(float(len(stances)), 4),
                stance=max(-1.0, min(1.0, mean_stance)),
            )
        )
        incident_neighbors[actor_id].add(frame_id)
        incident_neighbors[frame_id].add(actor_id)

    co_occur_weights: dict[tuple[str, str], list[float]] = defaultdict(list)
    for frames_map in doc_frames.values():
        sorted_frames = sorted(frames_map.keys())
        for f1, f2 in combinations(sorted_frames, 2):
            m1 = sum(frames_map[f1]) / len(frames_map[f1])
            m2 = sum(frames_map[f2]) / len(frames_map[f2])
            alignment = 1.0 - min(2.0, abs(m1 - m2))
            co_occur_weights[(f1, f2)].append(alignment)

    for (f1, f2), alignments in sorted(co_occur_weights.items()):
        avg_align = round(sum(alignments) / len(alignments), 4)
        edges.append(
            DiscourseEdge(
                source=f1,
                target=f2,
                edge_type="co_occurrence",
                weight=round(float(len(alignments)), 4),
                stance=max(-1.0, min(1.0, avg_align)),
            )
        )
        incident_neighbors[f1].add(f2)
        incident_neighbors[f2].add(f1)

    total_nodes = len(actor_stances) + len(frame_stances)
    denom = max(1, total_nodes - 1)
    nodes: list[DiscourseNode] = []

    for actor_id, stances in sorted(actor_stances.items()):
        deg = min(1.0, round(len(incident_neighbors[actor_id]) / denom, 4))
        nodes.append(
            DiscourseNode(
                node_id=actor_id,
                node_type="actor",
                label=actor_id.removeprefix("actor:"),
                weight=round(float(len(stances)), 4),
                mean_stance=max(
                    -1.0, min(1.0, round(sum(stances) / len(stances), 4))
                ),
                degree_centrality=deg,
            )
        )

    for frame_id, stances in sorted(frame_stances.items()):
        deg = min(1.0, round(len(incident_neighbors[frame_id]) / denom, 4))
        nodes.append(
            DiscourseNode(
                node_id=frame_id,
                node_type="frame",
                label=frame_id.removeprefix("frame:"),
                weight=round(float(len(stances)), 4),
                mean_stance=max(
                    -1.0, min(1.0, round(sum(stances) / len(stances), 4))
                ),
                degree_centrality=deg,
            )
        )

    return DiscourseGraph(nodes=nodes, edges=edges)
