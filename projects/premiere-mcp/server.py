"""Local MCP server for Adobe Premiere Pro via a CEP Bridge extension using FastMCP."""

from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.request
from typing import Any

from fastmcp import FastMCP

BRIDGE_HOST = os.environ.get("PREMIERE_MCP_HOST", "127.0.0.1")
BRIDGE_PORT = int(os.environ.get("PREMIERE_MCP_PORT", "8787"))
BRIDGE_URL = f"http://{BRIDGE_HOST}:{BRIDGE_PORT}"

mcp = FastMCP(
    "premiere",
    instructions=(
        "Local MCP server for Adobe Premiere Pro. Communicates with the 'Premiere MCP Bridge' "
        "CEP panel running inside Premiere Pro (Window -> Extensions -> Premiere MCP Bridge) "
        "over localhost HTTP to inspect projects/sequences/timelines, import media, place clips, "
        "add markers, control the playhead, export sequences, and execute custom ExtendScript."
    ),
)


def _post_action_sync(
    action: str,
    payload: dict[str, Any] | None = None,
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    url = f"{BRIDGE_URL}/action"
    body = json.dumps(
        {"action": action, "payload": payload or {}}, ensure_ascii=False
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.URLError as exc:
        return {
            "success": False,
            "error": (
                f"Could not connect to Premiere MCP Bridge at {BRIDGE_URL} ({exc.reason}). "
                "Make sure Adobe Premiere Pro is running and the panel "
                "'Window -> Extensions -> Premiere MCP Bridge' is open."
            ),
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


async def _call_bridge(
    action: str,
    payload: dict[str, Any] | None = None,
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    return await asyncio.to_thread(_post_action_sync, action, payload, timeout_seconds)


@mcp.tool()
async def premiere_ping() -> dict[str, Any]:
    """Check connection to Adobe Premiere Pro and return app version, build, and project status."""
    return await _call_bridge("ping", {}, timeout_seconds=15)


@mcp.tool()
async def premiere_get_project_info() -> dict[str, Any]:
    """Get active Premiere Pro project info including name, file path, sequences, and project bin items."""
    return await _call_bridge("get_project_info")


@mcp.tool()
async def premiere_open_project(project_path: str) -> dict[str, Any]:
    """Open an existing Adobe Premiere Pro project (.prproj).

    Args:
        project_path: Full path to the .prproj file.
    """
    return await _call_bridge("open_project", {"project_path": project_path}, timeout_seconds=120)


@mcp.tool()
async def premiere_save_project() -> dict[str, Any]:
    """Save the currently active Adobe Premiere Pro project."""
    return await _call_bridge("save_project")


@mcp.tool()
async def premiere_import_media(
    file_paths: list[str],
    bin_name: str | None = None,
) -> dict[str, Any]:
    """Import one or more video, audio, or image files into the active Premiere Pro project.

    Args:
        file_paths: List of full file paths to import.
        bin_name: Optional target bin name (created automatically if it does not exist).
    """
    return await _call_bridge(
        "import_media",
        {"file_paths": file_paths, "bin_name": bin_name},
        timeout_seconds=120,
    )


@mcp.tool()
async def premiere_list_sequences() -> dict[str, Any]:
    """List all sequences in the active Premiere Pro project with track counts and active status."""
    return await _call_bridge("list_sequences")


@mcp.tool()
async def premiere_create_sequence(name: str) -> dict[str, Any]:
    """Create a new sequence in the active Premiere Pro project.

    Args:
        name: Name of the new sequence.
    """
    return await _call_bridge("create_sequence", {"name": name})


@mcp.tool()
async def premiere_set_active_sequence(sequence_name: str) -> dict[str, Any]:
    """Switch the active sequence in Premiere Pro by sequence name or ID.

    Args:
        sequence_name: Name or sequenceID of the target sequence.
    """
    return await _call_bridge("set_active_sequence", {"sequence_name": sequence_name})


@mcp.tool()
async def premiere_get_timeline_info(sequence_name: str | None = None) -> dict[str, Any]:
    """Inspect all video and audio tracks, clips, timestamps, and playhead position of a sequence.

    Args:
        sequence_name: Optional sequence name or ID (defaults to active sequence).
    """
    return await _call_bridge("get_timeline_info", {"sequence_name": sequence_name})


@mcp.tool()
async def premiere_add_clip_to_timeline(
    clip_name_or_id: str,
    track_index: int = 0,
    time_seconds: float = 0.0,
    track_type: str = "video",
    mode: str = "overwrite",
    sequence_name: str | None = None,
) -> dict[str, Any]:
    """Place an imported project clip onto a sequence timeline track.

    Args:
        clip_name_or_id: Project item name or nodeId (from premiere_get_project_info).
        track_index: Zero-based track index (0 = V1/A1, 1 = V2/A2, etc.; default: 0).
        time_seconds: Position on the timeline in seconds (default: 0.0).
        track_type: "video" or "audio" (default: "video").
        mode: "overwrite" or "insert" (default: "overwrite").
        sequence_name: Optional sequence name or ID (defaults to active sequence).
    """
    return await _call_bridge(
        "add_clip_to_timeline",
        {
            "clip_name_or_id": clip_name_or_id,
            "track_index": track_index,
            "time_seconds": time_seconds,
            "track_type": track_type,
            "mode": mode,
            "sequence_name": sequence_name,
        },
    )


@mcp.tool()
async def premiere_add_marker(
    time_seconds: float,
    name: str = "",
    comment: str = "",
    duration_seconds: float = 0.0,
    color_index: int | None = None,
    sequence_name: str | None = None,
) -> dict[str, Any]:
    """Add a marker to a Premiere Pro sequence timeline at a given timestamp.

    Args:
        time_seconds: Timestamp in seconds where the marker is placed.
        name: Optional marker title.
        comment: Optional marker comment/notes.
        duration_seconds: Optional marker duration in seconds (default: 0.0).
        color_index: Optional Premiere marker color index (0..7).
        sequence_name: Optional sequence name or ID (defaults to active sequence).
    """
    return await _call_bridge(
        "add_marker",
        {
            "time_seconds": time_seconds,
            "name": name,
            "comment": comment,
            "duration_seconds": duration_seconds,
            "color_index": color_index,
            "sequence_name": sequence_name,
        },
    )


@mcp.tool()
async def premiere_set_playhead(
    time_seconds: float,
    sequence_name: str | None = None,
) -> dict[str, Any]:
    """Move the sequence playhead to a specific time in seconds.

    Args:
        time_seconds: Target playhead position in seconds.
        sequence_name: Optional sequence name or ID (defaults to active sequence).
    """
    return await _call_bridge(
        "set_playhead",
        {"time_seconds": time_seconds, "sequence_name": sequence_name},
    )


@mcp.tool()
async def premiere_export_sequence(
    output_path: str,
    preset_path: str,
    use_media_encoder: bool = False,
    work_area_type: int = 0,
    sequence_name: str | None = None,
    timeout_seconds: int = 1800,
) -> dict[str, Any]:
    """Export a Premiere Pro sequence directly or queue it in Adobe Media Encoder.

    Args:
        output_path: Destination output video/audio file path (e.g. C:\\exports\\final.mp4).
        preset_path: Path to an Adobe export preset (.epr) file.
        use_media_encoder: If True, queues and starts export in Adobe Media Encoder; otherwise exports directly.
        work_area_type: 0 = Entire Sequence, 1 = In-to-Out, 2 = Work Area (default: 0).
        sequence_name: Optional sequence name or ID (defaults to active sequence).
        timeout_seconds: Maximum wait time in seconds (default: 1800s).
    """
    return await _call_bridge(
        "export_sequence",
        {
            "output_path": output_path,
            "preset_path": preset_path,
            "use_media_encoder": use_media_encoder,
            "work_area_type": work_area_type,
            "sequence_name": sequence_name,
        },
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
async def premiere_execute_extendscript(
    code: str,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Execute custom ExtendScript (ES3 JavaScript) inside Adobe Premiere Pro.

    The script runs as the body of `function(app) { ... }`. Use `return <value>;` to return data.

    Args:
        code: ExtendScript function body to execute inside Premiere Pro.
        timeout_seconds: Maximum execution time in seconds (default: 120s).
    """
    return await _call_bridge(
        "execute_extendscript",
        {"code": code},
        timeout_seconds=timeout_seconds,
    )


if __name__ == "__main__":
    mcp.run()
